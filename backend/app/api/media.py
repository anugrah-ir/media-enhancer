"""Media ingestion, proxy serving, and download endpoints."""

from __future__ import annotations

import io
import shutil
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import settings
from app.db import (
    delete_media_item,
    get_media_item,
    get_render_output,
    insert_media_item,
    utc_now_iso,
)
from app.schemas.media import MediaMetadata, UploadResponse

router = APIRouter(prefix="/api/media", tags=["media"])

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv"}

IMAGE_MAGIC_SIGNATURES = (
    b"\xff\xd8\xff",  # JPEG
    b"\x89PNG\r\n\x1a\n",  # PNG
    b"RIFF",  # WEBP (RIFF....WEBP)
    b"II*\x00",  # TIFF little-endian
    b"MM\x00*",  # TIFF big-endian
)


def _is_valid_image_magic(head: bytes) -> bool:
    if any(head.startswith(sig) for sig in IMAGE_MAGIC_SIGNATURES):
        if head.startswith(b"RIFF") and len(head) >= 12 and head[8:12] != b"WEBP":
            return False
        return True
    return False


def _row_to_metadata(row: dict) -> MediaMetadata:
    media_id = row["media_id"]
    return MediaMetadata(
        media_id=media_id,
        filename=row["filename"],
        media_type=row["media_type"],
        format=row["format"],
        width=row["width"],
        height=row["height"],
        file_size=row["file_size"],
        created_at=row["created_at"],
        proxy_url=f"/api/media/{media_id}/proxy",
        original_url=f"/api/media/{media_id}/original",
        fps=row.get("fps"),
        duration=row.get("duration"),
        has_audio=row.get("has_audio"),
        interlaced=row.get("interlaced"),
        codec=row.get("codec"),
    )


@router.post("/upload", response_model=UploadResponse)
async def upload_media(file: UploadFile = File(...)) -> UploadResponse:
    settings.ensure_dirs()
    raw_name = Path(file.filename or "upload.png").name
    ext = Path(raw_name).suffix.lower()

    if ext not in IMAGE_EXTENSIONS and ext not in VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext}'. Supported: JPG, PNG, WEBP, TIFF, MP4, MOV, AVI, MKV.",
        )

    max_bytes = settings.max_upload_mb * 1024 * 1024
    media_id = uuid.uuid4().hex
    original_path = settings.uploads_dir / f"{media_id}{ext}"
    warnings: list[str] = []

    # Stream upload to disk with size guard
    total_size = 0
    try:
        with original_path.open("wb") as out_f:
            while chunk := await file.read(1024 * 1024):
                total_size += len(chunk)
                if total_size > max_bytes:
                    out_f.close()
                    original_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds maximum upload limit of {settings.max_upload_mb} MB.",
                    )
                out_f.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        original_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Failed to save upload: {exc}") from exc

    if total_size == 0:
        original_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if ext in IMAGE_EXTENSIONS:
        with original_path.open("rb") as f:
            head = f.read(16)
        if not _is_valid_image_magic(head):
            original_path.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Invalid image file header / magic bytes.")

        try:
            with Image.open(original_path) as im:
                transposed = ImageOps.exif_transpose(im)
                fmt = (im.format or ext.lstrip(".")).upper()
                # Normalize original if EXIF orientation changed dimensions/pixels
                if transposed is not im:
                    save_fmt = "JPEG" if ext in (".jpg", ".jpeg") else fmt
                    if save_fmt == "JPEG" and transposed.mode in ("RGBA", "P"):
                        transposed = transposed.convert("RGB")
                    transposed.save(original_path, format=save_fmt)
                rgb_im = transposed.convert("RGB")
                width, height = rgb_im.size

                # Generate 1280px longest-edge lossless PNG proxy
                proxy_path = settings.proxies_dir / f"{media_id}.png"
                proxy_im = rgb_im.copy()
                max_edge = settings.proxy_max_edge
                if max(width, height) > max_edge:
                    proxy_im.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
                proxy_im.save(proxy_path, format="PNG")
        except UnidentifiedImageError as exc:
            original_path.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Corrupted or unreadable image file.") from exc

        row = {
            "media_id": media_id,
            "filename": raw_name,
            "media_type": "image",
            "format": fmt,
            "width": width,
            "height": height,
            "file_size": total_size,
            "original_path": str(original_path),
            "proxy_path": str(proxy_path),
            "created_at": utc_now_iso(),
        }
        await insert_media_item(row)
        return UploadResponse(media=_row_to_metadata(row), warnings=warnings)

    # Video ingestion (MVP 3)
    from app.pipeline.video.probe import extract_video_frame, generate_video_proxy, probe_video

    try:
        info = probe_video(original_path)
    except RuntimeError as exc:
        original_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    proxy_video_path = settings.proxies_dir / f"{media_id}_proxy.mp4"
    proxy_thumb_path = settings.proxies_dir / f"{media_id}.png"
    try:
        generate_video_proxy(original_path, proxy_video_path, max_edge=settings.proxy_max_edge)
        frame_rgb = extract_video_frame(original_path, timestamp=0.0, deinterlace=info.interlaced)
        Image.fromarray(frame_rgb).save(proxy_thumb_path, format="PNG")
    except Exception as exc:
        warnings.append(f"Video proxy generation warning: {exc}")
        if not proxy_video_path.exists():
            shutil.copyfile(original_path, proxy_video_path)

    row = {
        "media_id": media_id,
        "filename": raw_name,
        "media_type": "video",
        "format": ext.lstrip(".").upper(),
        "width": info.width,
        "height": info.height,
        "file_size": total_size,
        "original_path": str(original_path),
        "proxy_path": str(proxy_video_path),
        "fps": info.fps,
        "duration": info.duration,
        "has_audio": info.has_audio,
        "interlaced": info.interlaced,
        "codec": info.codec,
        "created_at": utc_now_iso(),
    }
    await insert_media_item(row)
    return UploadResponse(media=_row_to_metadata(row), warnings=warnings)


@router.get("/{media_id}", response_model=MediaMetadata)
async def get_media(media_id: str) -> MediaMetadata:
    row = await get_media_item(media_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Media item not found")
    return _row_to_metadata(row)


@router.get("/{media_id}/proxy")
async def get_media_proxy(media_id: str) -> FileResponse:
    row = await get_media_item(media_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Media item not found")
    proxy_path = Path(row["proxy_path"])
    if not proxy_path.exists():
        raise HTTPException(status_code=404, detail="Proxy file missing")
    media_type = "video/mp4" if row["media_type"] == "video" else "image/png"
    return FileResponse(proxy_path, media_type=media_type)


@router.get("/{media_id}/original")
async def get_media_original(media_id: str) -> FileResponse:
    row = await get_media_item(media_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Media item not found")
    original_path = Path(row["original_path"])
    if not original_path.exists():
        raise HTTPException(status_code=404, detail="Original file missing")
    return FileResponse(original_path, filename=row["filename"])


@router.get("/{media_id}/frame")
async def get_video_frame(
    media_id: str,
    timestamp: float = Query(default=0.0, ge=0.0),
) -> Response:
    """Extract an exact deinterlaced RGB PNG frame at timestamp for video previewing."""
    row = await get_media_item(media_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Media item not found")
    if row["media_type"] != "video":
        raise HTTPException(status_code=400, detail="Frame extraction is only supported for video media")

    from app.pipeline.video.probe import extract_video_frame

    original_path = Path(row["original_path"])
    frame_rgb = extract_video_frame(
        original_path,
        timestamp=timestamp,
        deinterlace=bool(row.get("interlaced")),
    )
    buf = io.BytesIO()
    Image.fromarray(frame_rgb).save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})


@router.get("/{output_id}/download")
async def download_output(output_id: str) -> FileResponse:
    out = await get_render_output(output_id)
    if out is None:
        raise HTTPException(status_code=404, detail="Render output not found")
    file_path = Path(out["file_path"])
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Rendered file missing from disk")
    return FileResponse(file_path, filename=out["filename"])


@router.delete("/{media_id}")
async def remove_media(media_id: str) -> dict[str, bool]:
    row = await get_media_item(media_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Media item not found")
    for key in ("original_path", "proxy_path"):
        p = Path(row[key])
        p.unlink(missing_ok=True)
    deleted = await delete_media_item(media_id)
    return {"deleted": deleted}
