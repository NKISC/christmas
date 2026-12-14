from __future__ import annotations

import hmac
from collections import defaultdict
from datetime import timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse

from ..config import parse_iso_datetime, utc_now, utc_now_iso
from ..database import compute_event_state, get_db, set_runtime_setting
from ..mailer import MailDeliveryError, Mailer
from ..matching import MatchingError, generate_derangement
from ..models import (
    AdminAssignmentItem,
    AdminLoginRequest,
    AdminLoginResponse,
    AdminMatchRequest,
    AdminNotifyResponse,
    AdminOverviewResponse,
    AdminRejectRequest,
    AdminSettingsUpdateRequest,
    AdminSubmissionImageItem,
    AdminSubmissionItem,
)
from ..scheduler import dispatch_pending_reveal_emails
from ..security import (
    SecurityError,
    check_ip_rate_limit,
    create_admin_token,
    verify_admin_token,
)
from ..storage import resolve_stored_file

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def require_admin(
    request: Request,
    authorization: str | None = Header(default=None),
) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="缺少管理员认证凭证。")
    token = authorization[7:].strip()
    settings = request.app.state.settings
    try:
        return verify_admin_token(settings, token)
    except SecurityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


def _row_to_admin_submission(
    row,
    images: list[AdminSubmissionImageItem] | None = None,
) -> AdminSubmissionItem:
    return AdminSubmissionItem(
        id=row["id"],
        email=row["email"],
        nickname=row["nickname"],
        short_description=row["short_description"],
        detailed_description=row["detailed_description"],
        status=row["status"],
        rejection_reason=row["rejection_reason"],
        reviewed_at=row["reviewed_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        images=images or [],
    )


def _fetch_submission_images_map(conn) -> dict[int, list[AdminSubmissionImageItem]]:
    rows = conn.execute(
        """
        SELECT id, submission_id, original_name, content_type, size_bytes, created_at
        FROM submission_images
        ORDER BY id ASC
        """
    ).fetchall()
    grouped: dict[int, list[AdminSubmissionImageItem]] = defaultdict(list)
    for r in rows:
        grouped[int(r["submission_id"])].append(
            AdminSubmissionImageItem(
                id=r["id"],
                original_name=r["original_name"],
                content_type=r["content_type"],
                size_bytes=r["size_bytes"],
                created_at=r["created_at"],
            )
        )
    return grouped


def _fetch_images_for_submission(conn, submission_id: int) -> list[AdminSubmissionImageItem]:
    rows = conn.execute(
        """
        SELECT id, original_name, content_type, size_bytes, created_at
        FROM submission_images
        WHERE submission_id = ?
        ORDER BY id ASC
        """,
        (submission_id,),
    ).fetchall()
    return [
        AdminSubmissionImageItem(
            id=r["id"],
            original_name=r["original_name"],
            content_type=r["content_type"],
            size_bytes=r["size_bytes"],
            created_at=r["created_at"],
        )
        for r in rows
    ]


@router.post("/login", response_model=AdminLoginResponse)
def admin_login(payload: AdminLoginRequest, request: Request) -> AdminLoginResponse:
    settings = request.app.state.settings
    ip = _client_ip(request)
    try:
        check_ip_rate_limit(f"admin_login:{ip}", max_requests=10, window_seconds=300)
    except SecurityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if not hmac.compare_digest(payload.password, settings.admin_password):
        raise HTTPException(status_code=401, detail="管理员密码错误。")

    token = create_admin_token(settings)
    return AdminLoginResponse(
        token=token,
        expires_in_seconds=settings.admin_token_ttl_seconds,
    )


@router.get("/overview", response_model=AdminOverviewResponse)
def admin_overview(
    request: Request,
    _admin: dict = Depends(require_admin),
) -> AdminOverviewResponse:
    settings = request.app.state.settings
    with get_db(settings.database_path) as conn:
        state = compute_event_state(conn)
        sub_rows = conn.execute(
            """
            SELECT id, email, nickname, short_description, detailed_description,
                   status, rejection_reason, reviewed_at, created_at, updated_at
            FROM submissions
            ORDER BY
                CASE status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1 ELSE 2 END,
                updated_at DESC
            """
        ).fetchall()

        images_map = _fetch_submission_images_map(conn)

        assign_rows = conn.execute(
            """
            SELECT
                g.id AS giver_id,
                g.nickname AS giver_nickname,
                g.email AS giver_email,
                g.short_description AS giver_short_description,
                r.id AS receiver_id,
                r.nickname AS receiver_nickname,
                r.email AS receiver_email,
                a.reveal_notified_at
            FROM assignments a
            JOIN submissions g ON g.id = a.giver_id
            JOIN submissions r ON r.id = a.receiver_id
            ORDER BY a.id ASC
            """
        ).fetchall()

    return AdminOverviewResponse(
        phase=state.phase,
        submission_deadline=state.submission_deadline,
        reveal_time=state.reveal_time,
        event_location=state.event_location,
        matching_generated_at=state.matching_generated_at,
        awaiting_match=state.awaiting_match,
        approved_count=state.approved_count,
        pending_count=state.pending_count,
        rejected_count=state.rejected_count,
        matched_count=state.matched_count,
        notified_count=state.notified_count,
        server_time=state.server_time,
        submissions=[
            _row_to_admin_submission(r, images=images_map.get(int(r["id"]), []))
            for r in sub_rows
        ],
        assignments=[AdminAssignmentItem(**dict(r)) for r in assign_rows],
    )


@router.get("/images/{image_id}")
def get_admin_submission_image(
    image_id: int,
    request: Request,
    _admin: dict = Depends(require_admin),
) -> FileResponse:
    settings = request.app.state.settings
    with get_db(settings.database_path) as conn:
        row = conn.execute(
            "SELECT storage_name, content_type FROM submission_images WHERE id = ?",
            (image_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="找不到该图片。")

    file_path = resolve_stored_file(settings.upload_dir, row["storage_name"])
    if file_path is None:
        raise HTTPException(status_code=404, detail="图片文件不存在或已被清理。")

    return FileResponse(
        path=file_path,
        media_type=row["content_type"],
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=3600",
        },
    )


@router.post("/submissions/{submission_id}/approve")
async def approve_submission(
    submission_id: int,
    request: Request,
    _admin: dict = Depends(require_admin),
) -> dict:
    settings = request.app.state.settings
    mailer: Mailer = request.app.state.mailer
    now_iso = utc_now_iso()
    cleared_matching = False

    with get_db(settings.database_path) as conn:
        state = compute_event_state(conn)
        if state.phase == "revealed":
            raise HTTPException(
                status_code=400,
                detail="活动已揭晓，无法修改审核状态。",
            )

        sub = conn.execute(
            "SELECT * FROM submissions WHERE id = ?",
            (submission_id,),
        ).fetchone()
        if sub is None:
            raise HTTPException(status_code=404, detail="找不到该提交记录。")

        conn.execute(
            """
            UPDATE submissions
            SET status = 'approved',
                rejection_reason = NULL,
                reviewed_at = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (now_iso, now_iso, submission_id),
        )

        # Invalidate any unrevealed matching so approved participants stay in sync.
        if state.matching_generated_at is not None:
            conn.execute("DELETE FROM assignments")
            set_runtime_setting(conn, "matching_generated_at", "")
            cleared_matching = True

        updated = conn.execute(
            "SELECT * FROM submissions WHERE id = ?",
            (submission_id,),
        ).fetchone()
        updated_images = _fetch_images_for_submission(conn, submission_id)
        submission_deadline = state.submission_deadline
        reveal_time = state.reveal_time
        event_location = state.event_location

    mail_sent = True
    mail_error: str | None = None
    try:
        await mailer.send_review_approved(
            to_email=updated["email"],
            nickname=updated["nickname"],
            short_description=updated["short_description"],
            reveal_time_iso=reveal_time,
            event_location=event_location,
            deadline_iso=submission_deadline,
        )
    except MailDeliveryError as exc:
        mail_sent = False
        mail_error = str(exc)

    return {
        "message": "已通过审核" + ("（原未揭晓配对已清空，请审核完毕后重新配对）" if cleared_matching else ""),
        "submission": _row_to_admin_submission(updated, images=updated_images),
        "mail_sent": mail_sent,
        "mail_error": mail_error,
        "cleared_matching": cleared_matching,
    }


@router.post("/submissions/{submission_id}/reject")
async def reject_submission(
    submission_id: int,
    payload: AdminRejectRequest,
    request: Request,
    _admin: dict = Depends(require_admin),
) -> dict:
    settings = request.app.state.settings
    mailer: Mailer = request.app.state.mailer
    now_iso = utc_now_iso()
    cleared_matching = False

    with get_db(settings.database_path) as conn:
        state = compute_event_state(conn)
        if state.phase == "revealed":
            raise HTTPException(
                status_code=400,
                detail="活动已揭晓，无法修改审核状态。",
            )

        sub = conn.execute(
            "SELECT * FROM submissions WHERE id = ?",
            (submission_id,),
        ).fetchone()
        if sub is None:
            raise HTTPException(status_code=404, detail="找不到该提交记录。")

        conn.execute(
            """
            UPDATE submissions
            SET status = 'rejected',
                rejection_reason = ?,
                reviewed_at = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (payload.reason, now_iso, now_iso, submission_id),
        )

        if state.matching_generated_at is not None:
            conn.execute("DELETE FROM assignments")
            set_runtime_setting(conn, "matching_generated_at", "")
            cleared_matching = True

        updated = conn.execute(
            "SELECT * FROM submissions WHERE id = ?",
            (submission_id,),
        ).fetchone()
        updated_images = _fetch_images_for_submission(conn, submission_id)
        deadline = state.submission_deadline

    mail_sent = True
    mail_error: str | None = None
    try:
        await mailer.send_review_rejected(
            to_email=updated["email"],
            nickname=updated["nickname"],
            reason=payload.reason,
            deadline_iso=deadline,
        )
    except MailDeliveryError as exc:
        mail_sent = False
        mail_error = str(exc)

    return {
        "message": "已拒绝并记录原因" + ("（原未揭晓配对已清空，请重新配对）" if cleared_matching else ""),
        "submission": _row_to_admin_submission(updated, images=updated_images),
        "mail_sent": mail_sent,
        "mail_error": mail_error,
        "cleared_matching": cleared_matching,
    }


@router.put("/settings")
def update_settings(
    payload: AdminSettingsUpdateRequest,
    request: Request,
    _admin: dict = Depends(require_admin),
) -> dict:
    settings = request.app.state.settings
    try:
        deadline_dt = parse_iso_datetime(payload.submission_deadline)
        reveal_dt = parse_iso_datetime(payload.reveal_time)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="时间格式无效，请使用 ISO-8601 格式。") from exc

    if reveal_dt.astimezone(timezone.utc) <= deadline_dt.astimezone(timezone.utc):
        raise HTTPException(
            status_code=400,
            detail="揭晓时刻必须晚于报名截止时间。",
        )

    with get_db(settings.database_path) as conn:
        set_runtime_setting(conn, "submission_deadline", deadline_dt.isoformat())
        set_runtime_setting(conn, "reveal_time", reveal_dt.isoformat())
        set_runtime_setting(conn, "event_location", payload.event_location.strip())
        state = compute_event_state(conn)

    return {
        "message": "活动时间与配置已更新。",
        "submission_deadline": state.submission_deadline,
        "reveal_time": state.reveal_time,
        "event_location": state.event_location,
        "phase": state.phase,
    }


@router.post("/match")
def trigger_manual_matching(
    payload: AdminMatchRequest,
    request: Request,
    _admin: dict = Depends(require_admin),
) -> dict:
    settings = request.app.state.settings
    now = utc_now()
    now_iso = now.isoformat()

    with get_db(settings.database_path) as conn:
        state = compute_event_state(conn, now=now)
        if state.phase == "revealed":
            raise HTTPException(
                status_code=400,
                detail="活动已进入揭晓阶段，配对结果已锁定，不可重新生成。",
            )

        deadline_dt = parse_iso_datetime(state.submission_deadline).astimezone(timezone.utc)
        if now < deadline_dt and not payload.allow_before_deadline:
            raise HTTPException(
                status_code=400,
                detail="尚未到达报名截止时间。如需提前锁定并配对，请勾选「允许提前配对」。",
            )

        if state.pending_count > 0 and not payload.allow_with_pending:
            raise HTTPException(
                status_code=400,
                detail=f"仍有 {state.pending_count} 份表单待审核。请先审核完毕，或勾选「忽略待审核表单强制配对」。",
            )

        approved_rows = conn.execute(
            "SELECT id FROM submissions WHERE status = 'approved' ORDER BY id ASC"
        ).fetchall()
        approved_ids = [int(r["id"]) for r in approved_rows]

        try:
            pairs = generate_derangement(approved_ids)
        except MatchingError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        conn.execute("DELETE FROM assignments")
        for giver_id, receiver_id in pairs:
            conn.execute(
                """
                INSERT INTO assignments (giver_id, receiver_id, created_at)
                VALUES (?, ?, ?)
                """,
                (giver_id, receiver_id, now_iso),
            )
        set_runtime_setting(conn, "matching_generated_at", now_iso)
        new_state = compute_event_state(conn, now=now)

    return {
        "message": f"手动配对完成！共为 {len(pairs)} 位通过审核的参与者生成单向配对。",
        "matched_count": len(pairs),
        "matching_generated_at": now_iso,
        "phase": new_state.phase,
    }


@router.post("/notify-reveal", response_model=AdminNotifyResponse)
async def trigger_reveal_notifications(
    request: Request,
    _admin: dict = Depends(require_admin),
) -> AdminNotifyResponse:
    settings = request.app.state.settings
    mailer: Mailer = request.app.state.mailer

    with get_db(settings.database_path) as conn:
        state = compute_event_state(conn)
        if state.matching_generated_at is None or state.matched_count == 0:
            raise HTTPException(status_code=400, detail="尚未生成配对，无法发送揭晓通知。")
        if state.phase != "revealed":
            raise HTTPException(
                status_code=400,
                detail="尚未到达揭晓时刻。如需立即揭晓，请先调整揭晓时间。",
            )

    result = await dispatch_pending_reveal_emails(settings, mailer, force=True)
    return AdminNotifyResponse(
        message=(
            f"揭晓通知处理完成：本次发送 {result.sent_count} 封，"
            f"此前已发 {result.already_notified_count} 封，失败 {result.failed_count} 封。"
        ),
        sent_count=result.sent_count,
        failed_count=result.failed_count,
        already_notified_count=result.already_notified_count,
        errors=result.errors,
    )
