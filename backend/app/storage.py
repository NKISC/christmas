from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from fastapi import UploadFile

logger = logging.getLogger("christmas.storage")

_CHUNK_SIZE = 256 * 1024  # 256 KB
_SAFE_STORAGE_NAME_RE = re.compile(r"^[a-f0-9]{32}\.(jpg|png|webp|gif)$")


class ImageValidationError(ValueError):
    """Raised when an uploaded file fails image count, size, or format checks."""


@dataclass(frozen=True)
class ValidatedImage:
    original_name: str
    content_type: str
    extension: str
    data: bytes

    @property
    def size_bytes(self) -> int:
        return len(self.data)


def detect_image_format(data: bytes) -> tuple[str, str] | None:
    """Detect supported raster image formats strictly from magic bytes."""
    if len(data) < 12:
        return None
    if data.startswith(b"\xff\xd8\xff"):
        return ("image/jpeg", "jpg")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ("image/png", "png")
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ("image/webp", "webp")
    if data.startswith((b"GIF87a", b"GIF89a")):
        return ("image/gif", "gif")
    return None


def _sanitize_original_name(raw_name: str | None, fallback_ext: str) -> str:
    base = Path(raw_name or f"image.{fallback_ext}").name.strip()
    if not base:
        return f"image.{fallback_ext}"
    return base[:120]


async def read_and_validate_images(
    files: Iterable[UploadFile],
    *,
    max_count: int,
    max_size_bytes: int,
) -> list[ValidatedImage]:
    file_list = [f for f in files if f is not None and (f.filename or f.size)]
    if len(file_list) > max_count:
        raise ImageValidationError(f"最多只能上传 {max_count} 张图片。")

    max_mb = max_size_bytes / (1024 * 1024)
    validated: list[ValidatedImage] = []

    for idx, upload in enumerate(file_list, start=1):
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = await upload.read(_CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > max_size_bytes:
                raise ImageValidationError(
                    f"第 {idx} 张图片超过大小限制（单张最大 {max_mb:g} MB）。"
                )
            chunks.append(chunk)

        if total == 0:
            raise ImageValidationError(f"第 {idx} 张图片内容为空，请重新选择。")

        raw = b"".join(chunks)
        detected = detect_image_format(raw)
        if detected is None:
            raise ImageValidationError(
                f"第 {idx} 张文件不是受支持的图片格式（仅支持 JPG、PNG、WebP、GIF）。"
            )

        content_type, ext = detected
        validated.append(
            ValidatedImage(
                original_name=_sanitize_original_name(upload.filename, ext),
                content_type=content_type,
                extension=ext,
                data=raw,
            )
        )

    return validated


def save_validated_images(
    upload_dir: str,
    images: list[ValidatedImage],
) -> list[tuple[str, ValidatedImage]]:
    """Persist validated images under randomized filenames inside upload_dir."""
    if not images:
        return []

    root = Path(upload_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    saved: list[tuple[str, ValidatedImage]] = []

    try:
        for img in images:
            storage_name = f"{uuid.uuid4().hex}.{img.extension}"
            target = root / storage_name
            target.write_bytes(img.data)
            saved.append((storage_name, img))
    except Exception:
        delete_stored_files(upload_dir, [name for name, _ in saved])
        raise

    return saved


def resolve_stored_file(upload_dir: str, storage_name: str) -> Path | None:
    """Safely resolve a stored image filename inside upload_dir."""
    if not _SAFE_STORAGE_NAME_RE.match(storage_name):
        return None
    root = Path(upload_dir).expanduser().resolve()
    candidate = (root / storage_name).resolve()
    if candidate.parent != root or not candidate.is_file():
        return None
    return candidate


def delete_stored_files(upload_dir: str, storage_names: Iterable[str]) -> None:
    for name in storage_names:
        path = resolve_stored_file(upload_dir, name)
        if path is not None:
            try:
                path.unlink(missing_ok=True)
            except OSError as exc:
                logger.warning("Failed to remove old image %s: %s", path, exc)
