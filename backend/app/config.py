from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from urllib.parse import urlparse

from pydantic_settings import BaseSettings, SettingsConfigDict

SHANGHAI_TZ = timezone(timedelta(hours=8))


def normalize_origin(raw: str) -> str:
    """Normalize a URL or origin to scheme://netloc for strict CORS matching."""
    cleaned = raw.strip().rstrip("/")
    if not cleaned or cleaned == "*":
        return cleaned
    parsed = urlparse(cleaned)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return cleaned


def parse_iso_datetime(value: str) -> datetime:
    """Parse an ISO-8601 timestamp string into a timezone-aware datetime."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=SHANGHAI_TZ)
    return dt


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    return utc_now().isoformat()


def format_display_time(iso_str: str) -> str:
    """Format an ISO timestamp in UTC+8 for user-facing emails."""
    dt = parse_iso_datetime(iso_str).astimezone(SHANGHAI_TZ)
    return dt.strftime("%Y年%m月%d日 %H:%M (UTC+8)")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    secret_key: str = "dev-insecure-secret-key-change-in-production"
    admin_password: str = "christmas-admin-2026"
    admin_token_ttl_seconds: int = 86400

    database_path: str = "./data/christmas.db"
    upload_dir: str = "./data/uploads"
    max_images_per_submission: int = 5
    max_image_size_bytes: int = 10 * 1024 * 1024  # 10 MB per image

    frontend_url: str = "http://localhost:5173/"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    default_submission_deadline: str = "2026-12-23T23:59:00+08:00"
    default_reveal_time: str = "2026-12-25T13:00:00+08:00"
    default_event_location: str = "公能楼 A203"

    otp_ttl_seconds: int = 600
    otp_cooldown_seconds: int = 60
    otp_max_attempts: int = 5

    mail_backend: str = "console"  # console | himalaya | smtp
    mail_from: str = "gift-exchange@outlook.com"
    mail_from_name: str = "Christmas Gift Exchange"

    himalaya_bin: str = "himalaya"
    himalaya_account: str = ""
    himalaya_config: str = ""

    smtp_host: str = "smtp-mail.outlook.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False

    reveal_check_interval_seconds: int = 30

    @property
    def cors_origin_list(self) -> list[str]:
        origins: list[str] = []
        for item in self.cors_origins.split(","):
            norm = normalize_origin(item)
            if norm and norm not in origins:
                origins.append(norm)
        fe_origin = normalize_origin(self.frontend_url)
        if fe_origin and fe_origin not in origins:
            origins.append(fe_origin)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
