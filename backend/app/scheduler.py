from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

from .config import Settings, utc_now_iso
from .database import compute_event_state, get_db
from .mailer import MailDeliveryError, Mailer

logger = logging.getLogger("christmas.scheduler")


@dataclass
class NotifyResult:
    sent_count: int
    failed_count: int
    already_notified_count: int
    errors: list[str]


async def dispatch_pending_reveal_emails(
    settings: Settings,
    mailer: Mailer,
    *,
    force: bool = False,
) -> NotifyResult:
    """
    Send reveal notification emails to all matched participants who have not yet been notified.
    Safe to invoke repeatedly: tracks per-assignment `reveal_notified_at`.
    """
    with get_db(settings.database_path) as conn:
        state = compute_event_state(conn)
        if not force and state.phase != "revealed":
            return NotifyResult(0, 0, state.notified_count, [])

        rows = conn.execute(
            """
            SELECT a.id AS assignment_id, s.email, s.nickname
            FROM assignments a
            JOIN submissions s ON s.id = a.giver_id
            WHERE a.reveal_notified_at IS NULL
            ORDER BY a.id ASC
            """
        ).fetchall()
        pending = [dict(r) for r in rows]
        already_notified = state.notified_count
        event_location = state.event_location

    sent_count = 0
    failed_count = 0
    errors: list[str] = []

    for item in pending:
        try:
            await mailer.send_reveal_notification(
                to_email=item["email"],
                nickname=item["nickname"],
                event_location=event_location,
            )
            with get_db(settings.database_path) as conn:
                conn.execute(
                    "UPDATE assignments SET reveal_notified_at = ? WHERE id = ?",
                    (utc_now_iso(), item["assignment_id"]),
                )
            sent_count += 1
        except MailDeliveryError as exc:
            failed_count += 1
            err_msg = f"{item['email']}: {exc}"
            errors.append(err_msg)
            logger.warning("Failed sending reveal notification to %s: %s", item["email"], exc)

    return NotifyResult(
        sent_count=sent_count,
        failed_count=failed_count,
        already_notified_count=already_notified,
        errors=errors,
    )


async def reveal_watcher_loop(
    settings: Settings,
    mailer: Mailer,
    stop_event: asyncio.Event,
) -> None:
    interval = settings.reveal_check_interval_seconds
    if interval <= 0:
        return
    logger.info("Reveal email watcher started (interval=%ss)", interval)
    while not stop_event.is_set():
        try:
            result = await dispatch_pending_reveal_emails(settings, mailer, force=False)
            if result.sent_count or result.failed_count:
                logger.info(
                    "Reveal watcher cycle: sent=%d failed=%d already=%d",
                    result.sent_count,
                    result.failed_count,
                    result.already_notified_count,
                )
        except Exception:
            logger.exception("Unexpected error in reveal watcher loop")

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
        except asyncio.TimeoutError:
            continue
