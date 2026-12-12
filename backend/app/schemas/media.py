"""Media metadata and upload response schemas."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel

MediaKind = Literal["image", "video"]


class MediaMetadata(BaseModel):
    media_id: str
    filename: str
    media_type: MediaKind
    format: str
    width: int
    height: int
    file_size: int
    created_at: str
    proxy_url: str
    original_url: str
    # Video-specific metadata (MVP 3)
    fps: Optional[float] = None
    duration: Optional[float] = None
    has_audio: Optional[bool] = None
    interlaced: Optional[bool] = None
    codec: Optional[str] = None


class UploadResponse(BaseModel):
    media: MediaMetadata
    warnings: list[str] = []
