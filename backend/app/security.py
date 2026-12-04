from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from datetime import timedelta

from .config import Settings, parse_iso_datetime, utc_now

_IP_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


class SecurityError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def check_ip_rate_limit(key: str, max_requests: int, window_seconds: int) -> None:
    now = time.monotonic()
    bucket = _IP_RATE_BUCKETS[key]
    cutoff = now - window_seconds
    while bucket and bucket[0] < cutoff:
        bucket.popleft()
    if len(bucket) >= max_requests:
        raise SecurityError("请求过于频繁，请稍后再试。", status_code=429)
    bucket.append(now)


def reset_rate_limits() -> None:
    """Clear in-memory rate limit buckets (intended for tests)."""
    _IP_RATE_BUCKETS.clear()


def generate_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp_code(secret_key: str, email: str, purpose: str, code: str) -> str:
    payload = f"{email.lower()}:{purpose}:{code}".encode("utf-8")
    return hmac.new(secret_key.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def create_otp(
    conn: sqlite3.Connection,
    settings: Settings,
    email: str,
    purpose: str,
) -> str:
    now = utc_now()
    latest = conn.execute(
        """
        SELECT created_at FROM otp_codes
        WHERE email = ? AND purpose = ?
        ORDER BY id DESC LIMIT 1
        """,
        (email, purpose),
    ).fetchone()

    if latest is not None:
        last_dt = parse_iso_datetime(latest["created_at"])
        elapsed = (now - last_dt).total_seconds()
        if elapsed < settings.otp_cooldown_seconds:
            remaining = max(1, int(settings.otp_cooldown_seconds - elapsed + 0.999))
            raise SecurityError(
                f"验证码发送过于频繁，请在 {remaining} 秒后重试。",
                status_code=429,
            )

    code = generate_otp_code()
    code_hash = hash_otp_code(settings.secret_key, email, purpose, code)
    expires_at = (now + timedelta(seconds=settings.otp_ttl_seconds)).isoformat()

    conn.execute(
        """
        INSERT INTO otp_codes (email, purpose, code_hash, attempts, expires_at, created_at)
        VALUES (?, ?, ?, 0, ?, ?)
        """,
        (email, purpose, code_hash, expires_at, now.isoformat()),
    )
    return code


def verify_and_consume_otp(
    conn: sqlite3.Connection,
    settings: Settings,
    email: str,
    purpose: str,
    code: str,
) -> None:
    now = utc_now()
    row = conn.execute(
        """
        SELECT id, code_hash, attempts, expires_at, used_at
        FROM otp_codes
        WHERE email = ? AND purpose = ? AND used_at IS NULL
        ORDER BY id DESC LIMIT 1
        """,
        (email, purpose),
    ).fetchone()

    if row is None:
        raise SecurityError("请先获取邮箱验证码。", status_code=400)

    if now > parse_iso_datetime(row["expires_at"]):
        raise SecurityError("验证码已过期，请重新获取。", status_code=400)

    if int(row["attempts"]) >= settings.otp_max_attempts:
        raise SecurityError("验证码错误次数过多，请重新获取。", status_code=400)

    expected_hash = hash_otp_code(settings.secret_key, email, purpose, code.strip())
    if not hmac.compare_digest(row["code_hash"], expected_hash):
        conn.execute(
            "UPDATE otp_codes SET attempts = attempts + 1 WHERE id = ?",
            (row["id"],),
        )
        # Persist the incremented attempt counter immediately.
        conn.commit()
        remaining = max(0, settings.otp_max_attempts - int(row["attempts"]) - 1)
        if remaining == 0:
            raise SecurityError("验证码错误次数过多，请重新获取。", status_code=400)
        raise SecurityError(f"验证码不正确，还可以尝试 {remaining} 次。", status_code=400)

    conn.execute(
        "UPDATE otp_codes SET used_at = ? WHERE id = ?",
        (now.isoformat(), row["id"]),
    )


def create_admin_token(settings: Settings) -> str:
    now_ts = int(time.time())
    payload = {
        "role": "admin",
        "iat": now_ts,
        "exp": now_ts + settings.admin_token_ttl_seconds,
        "nonce": secrets.token_hex(8),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64_payload = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(
        settings.secret_key.encode("utf-8"),
        b64_payload.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{b64_payload}.{sig}"


def verify_admin_token(settings: Settings, token: str) -> dict:
    try:
        b64_payload, sig = token.split(".", 1)
    except ValueError as exc:
        raise SecurityError("管理员凭证无效，请重新登录。", status_code=401) from exc

    expected_sig = hmac.new(
        settings.secret_key.encode("utf-8"),
        b64_payload.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise SecurityError("管理员凭证无效，请重新登录。", status_code=401)

    padding = "=" * (-len(b64_payload) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(b64_payload + padding).decode("utf-8"))
    except Exception as exc:
        raise SecurityError("管理员凭证解析失败，请重新登录。", status_code=401) from exc

    if payload.get("role") != "admin" or int(payload.get("exp", 0)) < int(time.time()):
        raise SecurityError("管理员登录已过期，请重新登录。", status_code=401)
    return payload
