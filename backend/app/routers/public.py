from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from starlette.datastructures import UploadFile as StarletteUploadFile

from ..config import utc_now_iso
from ..database import compute_event_state, get_db
from ..mailer import MailDeliveryError, Mailer
from ..models import (
    GiverInfo,
    OtpSendRequest,
    OtpSendResponse,
    PublicStatusResponse,
    QueryRequest,
    QueryResponse,
    RecipientInfo,
    RevealMatchInfo,
    SubmissionCreateRequest,
    SubmissionCreateResponse,
    SubmissionPublicSummary,
)
from ..security import (
    SecurityError,
    check_ip_rate_limit,
    create_otp,
    verify_and_consume_otp,
)
from ..storage import (
    ImageValidationError,
    ValidatedImage,
    delete_stored_files,
    read_and_validate_images,
    save_validated_images,
)

router = APIRouter(prefix="/api/public", tags=["public"])
logger = logging.getLogger("christmas.public")


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _row_to_summary(row, image_count: int = 0) -> SubmissionPublicSummary:
    return SubmissionPublicSummary(
        email=row["email"],
        nickname=row["nickname"],
        short_description=row["short_description"],
        status=row["status"],
        rejection_reason=row["rejection_reason"],
        image_count=image_count,
        updated_at=row["updated_at"],
    )


@router.get("/status", response_model=PublicStatusResponse)
def get_public_status(request: Request) -> PublicStatusResponse:
    settings = request.app.state.settings
    with get_db(settings.database_path) as conn:
        state = compute_event_state(conn)
        nickname_rows = conn.execute(
            """
            SELECT nickname
            FROM submissions
            WHERE status = 'approved'
            ORDER BY COALESCE(reviewed_at, updated_at) ASC, id ASC
            """
        ).fetchall()
        approved_nicknames = [row["nickname"] for row in nickname_rows]

    return PublicStatusResponse(
        phase=state.phase,
        approved_count=state.approved_count,
        approved_nicknames=approved_nicknames,
        submission_deadline=state.submission_deadline,
        reveal_time=state.reveal_time,
        event_location=state.event_location,
        matching_generated=state.matching_generated_at is not None and state.matched_count > 0,
        awaiting_match=state.awaiting_match,
        server_time=state.server_time,
    )


@router.post("/otp/send", response_model=OtpSendResponse)
async def send_otp(payload: OtpSendRequest, request: Request) -> OtpSendResponse:
    settings = request.app.state.settings
    mailer: Mailer = request.app.state.mailer
    ip = _client_ip(request)

    try:
        check_ip_rate_limit(f"otp:{ip}", max_requests=15, window_seconds=600)
    except SecurityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    email = str(payload.email)
    otp_id: int | None = None

    with get_db(settings.database_path) as conn:
        state = compute_event_state(conn)
        existing = conn.execute(
            "SELECT id, status FROM submissions WHERE email = ?",
            (email,),
        ).fetchone()

        if payload.purpose == "submit":
            if state.phase != "open":
                raise HTTPException(
                    status_code=400,
                    detail="报名已截止，当前无法提交新的礼物表单。",
                )
            if existing is not None:
                if existing["status"] == "pending":
                    raise HTTPException(
                        status_code=409,
                        detail="该邮箱已提交表单并正在审核中，无需重复提交，可前往查询审核状态。",
                    )
                if existing["status"] == "approved":
                    raise HTTPException(
                        status_code=409,
                        detail="该邮箱的礼物已通过审核，无需重复提交，请静候揭晓时刻。",
                    )
        else:
            if existing is None:
                raise HTTPException(
                    status_code=404,
                    detail="未找到该邮箱的提交记录，请检查邮箱是否填写正确。",
                )

        try:
            code = create_otp(conn, settings, email, payload.purpose)
        except SecurityError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        otp_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

    try:
        await mailer.send_otp(email, code, payload.purpose)
    except MailDeliveryError as exc:
        if otp_id is not None:
            with get_db(settings.database_path) as conn:
                conn.execute("DELETE FROM otp_codes WHERE id = ?", (otp_id,))
        raise HTTPException(
            status_code=502,
            detail=f"验证码邮件发送失败，请稍后重试（{exc}）。",
        ) from exc

    return OtpSendResponse(
        message="验证码已发送至您的邮箱，请注意查收（如未收到请检查垃圾邮件箱）。",
        cooldown_seconds=settings.otp_cooldown_seconds,
        expires_in_seconds=settings.otp_ttl_seconds,
    )


async def _parse_submission_request(
    request: Request,
    max_count: int,
    max_size_bytes: int,
) -> tuple[SubmissionCreateRequest, list[ValidatedImage]]:
    content_type = request.headers.get("content-type", "").lower()
    images: list[ValidatedImage] = []

    if "multipart/form-data" in content_type:
        form = await request.form()
        raw_fields = {
            "email": str(form.get("email") or ""),
            "otp_code": str(form.get("otp_code") or ""),
            "nickname": str(form.get("nickname") or ""),
            "short_description": str(form.get("short_description") or ""),
            "detailed_description": str(form.get("detailed_description") or ""),
        }
        try:
            payload = SubmissionCreateRequest.model_validate(raw_fields)
        except ValidationError as exc:
            first_msg = exc.errors()[0].get("msg", "表单信息格式不正确。")
            raise HTTPException(status_code=422, detail=first_msg) from exc

        uploads = [
            item
            for item in form.getlist("images")
            if isinstance(item, StarletteUploadFile)
        ]
        try:
            images = await read_and_validate_images(
                uploads,
                max_count=max_count,
                max_size_bytes=max_size_bytes,
            )
        except ImageValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return payload, images

    try:
        raw_json = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="请求体格式无效。") from exc

    try:
        payload = SubmissionCreateRequest.model_validate(raw_json)
    except ValidationError as exc:
        first_msg = exc.errors()[0].get("msg", "表单信息格式不正确。")
        raise HTTPException(status_code=422, detail=first_msg) from exc
    return payload, images


@router.post("/submissions", response_model=SubmissionCreateResponse)
async def submit_gift(
    request: Request,
) -> SubmissionCreateResponse:
    settings = request.app.state.settings
    mailer: Mailer = request.app.state.mailer
    payload, validated_images = await _parse_submission_request(
        request,
        max_count=settings.max_images_per_submission,
        max_size_bytes=settings.max_image_size_bytes,
    )
    email = str(payload.email)
    now_iso = utc_now_iso()
    saved_files: list[tuple[str, ValidatedImage]] = []
    old_storage_names: list[str] = []

    try:
        with get_db(settings.database_path) as conn:
            state = compute_event_state(conn)
            if state.phase != "open":
                raise HTTPException(
                    status_code=400,
                    detail="报名已截止，当前无法提交表单。",
                )

            existing = conn.execute(
                "SELECT id, status FROM submissions WHERE email = ?",
                (email,),
            ).fetchone()
            if existing is not None and existing["status"] in ("pending", "approved"):
                msg = (
                    "该邮箱已提交表单并正在审核中，请等待审核结果。"
                    if existing["status"] == "pending"
                    else "该邮箱的礼物已通过审核，不可重复提交。"
                )
                raise HTTPException(status_code=409, detail=msg)

            try:
                verify_and_consume_otp(conn, settings, email, "submit", payload.otp_code)
            except SecurityError as exc:
                raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

            saved_files = save_validated_images(settings.upload_dir, validated_images)

            if existing is not None and existing["status"] == "rejected":
                submission_id = int(existing["id"])
                old_rows = conn.execute(
                    "SELECT storage_name FROM submission_images WHERE submission_id = ?",
                    (submission_id,),
                ).fetchall()
                old_storage_names = [r["storage_name"] for r in old_rows]
                conn.execute(
                    "DELETE FROM submission_images WHERE submission_id = ?",
                    (submission_id,),
                )
                # Overwrite previously rejected submission as requested.
                conn.execute(
                    """
                    UPDATE submissions
                    SET nickname = ?,
                        short_description = ?,
                        detailed_description = ?,
                        status = 'pending',
                        rejection_reason = NULL,
                        reviewed_at = NULL,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        payload.nickname,
                        payload.short_description,
                        payload.detailed_description,
                        now_iso,
                        submission_id,
                    ),
                )
                message = "已覆盖原记录并重新提交，请耐心等待管理员审核，结果将发送至您的邮箱。"
            else:
                cursor = conn.execute(
                    """
                    INSERT INTO submissions (
                        email, nickname, short_description, detailed_description,
                        status, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, 'pending', ?, ?)
                    """,
                    (
                        email,
                        payload.nickname,
                        payload.short_description,
                        payload.detailed_description,
                        now_iso,
                        now_iso,
                    ),
                )
                submission_id = int(cursor.lastrowid)
                message = "礼物表单已提交成功！审核结果将通过邮件通知您。"

            for storage_name, img in saved_files:
                conn.execute(
                    """
                    INSERT INTO submission_images (
                        submission_id, storage_name, original_name,
                        content_type, size_bytes, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        submission_id,
                        storage_name,
                        img.original_name,
                        img.content_type,
                        img.size_bytes,
                        now_iso,
                    ),
                )

            saved = conn.execute(
                """
                SELECT email, nickname, short_description, status, rejection_reason, updated_at
                FROM submissions WHERE id = ?
                """,
                (submission_id,),
            ).fetchone()
            image_count = len(saved_files)
            submission_deadline = state.submission_deadline
    except Exception:
        if saved_files:
            delete_stored_files(settings.upload_dir, [name for name, _ in saved_files])
        raise

    if old_storage_names:
        delete_stored_files(settings.upload_dir, old_storage_names)

    try:
        await mailer.send_submission_received(
            to_email=saved["email"],
            nickname=saved["nickname"],
            short_description=saved["short_description"],
            deadline_iso=submission_deadline,
        )
    except MailDeliveryError as exc:
        logger.warning(
            "Failed sending submission confirmation to %s: %s",
            saved["email"],
            exc,
        )

    return SubmissionCreateResponse(
        message=message,
        submission=_row_to_summary(saved, image_count=image_count),
    )


@router.post("/query", response_model=QueryResponse)
def query_status_or_reveal(
    payload: QueryRequest,
    request: Request,
) -> QueryResponse:
    settings = request.app.state.settings
    email = str(payload.email)

    with get_db(settings.database_path) as conn:
        state = compute_event_state(conn)
        sub = conn.execute(
            """
            SELECT id, email, nickname, short_description, status, rejection_reason, updated_at
            FROM submissions WHERE email = ?
            """,
            (email,),
        ).fetchone()

        if sub is None:
            raise HTTPException(
                status_code=404,
                detail="未找到该邮箱的提交记录。",
            )

        try:
            verify_and_consume_otp(conn, settings, email, "query", payload.otp_code)
        except SecurityError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        img_count_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM submission_images WHERE submission_id = ?",
            (sub["id"],),
        ).fetchone()
        image_count = int(img_count_row["cnt"] if img_count_row else 0)

        match_info: RevealMatchInfo | None = None
        if state.phase == "revealed" and sub["status"] == "approved":
            give_row = conn.execute(
                """
                SELECT r.nickname, r.email
                FROM assignments a
                JOIN submissions r ON r.id = a.receiver_id
                WHERE a.giver_id = ?
                """,
                (sub["id"],),
            ).fetchone()
            receive_row = conn.execute(
                """
                SELECT g.nickname, g.email, g.short_description
                FROM assignments a
                JOIN submissions g ON g.id = a.giver_id
                WHERE a.receiver_id = ?
                """,
                (sub["id"],),
            ).fetchone()

            if give_row is not None and receive_row is not None:
                match_info = RevealMatchInfo(
                    give_to=RecipientInfo(
                        nickname=give_row["nickname"],
                        email=give_row["email"],
                    ),
                    receive_from=GiverInfo(
                        nickname=receive_row["nickname"],
                        email=receive_row["email"],
                        short_description=receive_row["short_description"],
                    ),
                )

    return QueryResponse(
        phase=state.phase,
        reveal_time=state.reveal_time,
        event_location=state.event_location,
        submission=_row_to_summary(sub, image_count=image_count),
        match=match_info,
    )
