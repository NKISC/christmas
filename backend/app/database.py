from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from .config import Settings, parse_iso_datetime, utc_now

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    nickname TEXT NOT NULL,
    short_description TEXT NOT NULL,
    detailed_description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending', 'approved', 'rejected')),
    rejection_reason TEXT,
    reviewed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_submissions_status ON submissions(status);

CREATE TABLE IF NOT EXISTS submission_images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    submission_id INTEGER NOT NULL REFERENCES submissions(id) ON DELETE CASCADE,
    storage_name TEXT UNIQUE NOT NULL,
    original_name TEXT NOT NULL,
    content_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_submission_images_sub
    ON submission_images(submission_id, id ASC);

CREATE TABLE IF NOT EXISTS otp_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    purpose TEXT NOT NULL CHECK(purpose IN ('submit', 'query')),
    code_hash TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    expires_at TEXT NOT NULL,
    used_at TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_otp_email_purpose_created
    ON otp_codes(email, purpose, created_at DESC);

CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    giver_id INTEGER UNIQUE NOT NULL REFERENCES submissions(id) ON DELETE CASCADE,
    receiver_id INTEGER UNIQUE NOT NULL REFERENCES submissions(id) ON DELETE CASCADE,
    reveal_notified_at TEXT,
    created_at TEXT NOT NULL,
    CHECK(giver_id != receiver_id)
);
"""


@dataclass(frozen=True)
class EventState:
    phase: str  # 'open' | 'waiting' | 'revealed'
    submission_deadline: str
    reveal_time: str
    event_location: str
    matching_generated_at: str | None
    awaiting_match: bool
    approved_count: int
    pending_count: int
    rejected_count: int
    matched_count: int
    notified_count: int
    server_time: str


def _ensure_parent_dir(db_path: str) -> None:
    if db_path == ":memory:":
        return
    Path(db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def connect_db(db_path: str) -> sqlite3.Connection:
    _ensure_parent_dir(db_path)
    conn = sqlite3.connect(db_path, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    if db_path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def get_db(db_path: str) -> Iterator[sqlite3.Connection]:
    conn = connect_db(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(settings: Settings) -> None:
    with get_db(settings.database_path) as conn:
        conn.executescript(SCHEMA_SQL)
        defaults = {
            "submission_deadline": settings.default_submission_deadline,
            "reveal_time": settings.default_reveal_time,
            "event_location": settings.default_event_location,
            "matching_generated_at": "",
        }
        for key, value in defaults.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )


def get_runtime_settings(conn: sqlite3.Connection) -> dict[str, str]:
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {row["key"]: row["value"] for row in rows}


def set_runtime_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        """
        INSERT INTO settings (key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (key, value),
    )


def compute_event_state(
    conn: sqlite3.Connection,
    now: datetime | None = None,
) -> EventState:
    current = (now or utc_now()).astimezone(timezone.utc)
    cfg = get_runtime_settings(conn)

    submission_deadline = cfg.get("submission_deadline", "")
    reveal_time = cfg.get("reveal_time", "")
    event_location = cfg.get("event_location", "")
    matching_generated_at = cfg.get("matching_generated_at", "") or None

    deadline_dt = parse_iso_datetime(submission_deadline).astimezone(timezone.utc)
    reveal_dt = parse_iso_datetime(reveal_time).astimezone(timezone.utc)

    counts = {
        row["status"]: int(row["cnt"])
        for row in conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM submissions GROUP BY status"
        ).fetchall()
    }
    approved_count = counts.get("approved", 0)
    pending_count = counts.get("pending", 0)
    rejected_count = counts.get("rejected", 0)

    assign_row = conn.execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN reveal_notified_at IS NOT NULL THEN 1 ELSE 0 END) AS notified
        FROM assignments
        """
    ).fetchone()
    matched_count = int(assign_row["total"] or 0)
    notified_count = int(assign_row["notified"] or 0)

    has_matching = matching_generated_at is not None and matched_count > 0

    if current >= reveal_dt and has_matching:
        phase = "revealed"
        awaiting_match = False
    elif current < deadline_dt and not has_matching:
        phase = "open"
        awaiting_match = False
    else:
        phase = "waiting"
        awaiting_match = current >= reveal_dt and not has_matching

    return EventState(
        phase=phase,
        submission_deadline=submission_deadline,
        reveal_time=reveal_time,
        event_location=event_location,
        matching_generated_at=matching_generated_at,
        awaiting_match=awaiting_match,
        approved_count=approved_count,
        pending_count=pending_count,
        rejected_count=rejected_count,
        matched_count=matched_count,
        notified_count=notified_count,
        server_time=current.isoformat(),
    )
