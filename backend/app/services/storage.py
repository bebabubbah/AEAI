"""Media storage behind a small interface (local disk now; object storage later)."""

from __future__ import annotations

import uuid
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings

ALLOWED_AUDIO = {
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
    "audio/ogg": ".ogg",
    "audio/webm": ".webm",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/aac": ".aac",
}


def sniff_audio(head: bytes) -> str | None:
    """Return a canonical MIME type based on magic bytes, or None if not a supported audio file."""
    if head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0):
        return "audio/mpeg"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "audio/wav"
    if head[:4] == b"OggS":
        return "audio/ogg"
    if head[:4] == b"\x1aE\xdf\xa3":
        return "audio/webm"
    if head[4:8] == b"ftyp":
        return "audio/mp4"
    return None


class LocalStorage:
    def __init__(self, root: Path):
        self.root = root
        (self.root / "audio").mkdir(parents=True, exist_ok=True)

    def save_audio(self, data: bytes, mime: str) -> str:
        key = f"audio/{uuid.uuid4().hex}{ALLOWED_AUDIO.get(mime, '.bin')}"
        self.path_for(key).write_bytes(data)
        return key

    def path_for(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not str(path).startswith(str(self.root.resolve())):
            raise ValueError("Invalid storage key")
        return path

    def delete(self, key: str) -> None:
        p = self.path_for(key)
        if p.exists():
            p.unlink()


@lru_cache
def get_storage() -> LocalStorage:
    return LocalStorage(get_settings().media_dir)
