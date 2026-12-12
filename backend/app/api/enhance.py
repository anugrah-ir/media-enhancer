"""Synchronous preview and full-resolution photo render endpoints."""

from __future__ import annotations

import io
import time
import uuid
from pathlib import Path
from typing import Tuple

import numpy as np
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from PIL import Image
from pydantic import BaseModel

from app.config import settings
from app.db import get_media_item, insert_render_output, utc_now_iso
from app.pipeline.orchestrator import orchestrator
from app.schemas.pipeline import ExportFormat, PreviewRequest, RenderRequest

router = APIRouter(prefix="/api/enhance", tags=["enhance"])


def load_rgb_float32(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        return np.asarray(rgb, dtype=np.float32) / 255.0


def encode_image_bytes(
    rgb_float: np.ndarray, fmt: ExportFormat, quality: int
) -> Tuple[bytes, str, str]:
    u8 = np.clip(rgb_float * 255.0 + 0.5, 0, 255).astype(np.uint8)
    pil_img = Image.fromarray(u8, mode="RGB")
    buf = io.BytesIO()

    if fmt == "jpg":
        pil_img.save(buf, format="JPEG", quality=quality, optimize=True)
        return buf.getvalue(), "image/jpeg", ".jpg"
    if fmt == "webp":
        pil_img.save(buf, format="WEBP", quality=quality, method=4)
        return buf.getvalue(), "image/webp", ".webp"
    pil_img.save(buf, format="PNG")
    return buf.getvalue(), "image/png", ".png"


@router.post("/preview")
async def preview_enhancement(req: PreviewRequest) -> Response:
    row = await get_media_item(req.media_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Media item not found")

    t0 = time.perf_counter()
    crop_key = "full"

    if row["media_type"] == "video":
        from app.pipeline.video.probe import extract_video_frame

        ts = req.timestamp if req.timestamp is not None else 0.0
        frame_rgb = extract_video_frame(
            Path(row["original_path"]),
            timestamp=ts,
            deinterlace=bool(row.get("interlaced")),
        )
        img_float = frame_rgb.astype(np.float32) / 255.0
        is_proxy = True
        crop_key = f"frame_{ts:.3f}"
    elif req.crop_box is not None:
        # 1:1 ROI patch preview on original full-resolution image (ideal for AI modes)
        img_float = load_rgb_float32(Path(row["original_path"]))
        h, w = img_float.shape[:2]
        x0 = min(req.crop_box.x, max(0, w - 1))
        y0 = min(req.crop_box.y, max(0, h - 1))
        x1 = min(x0 + req.crop_box.width, w)
        y1 = min(y0 + req.crop_box.height, h)
        img_float = img_float[y0:y1, x0:x1]
        is_proxy = False
        crop_key = f"roi_{x0}_{y0}_{x1}_{y1}"
    else:
        img_float = load_rgb_float32(Path(row["proxy_path"]))
        is_proxy = True

    result = orchestrator.run(
        img_float,
        req.config,
        media_id=req.media_id,
        is_proxy=is_proxy,
        crop_key=crop_key,
        use_cache=True,
    )

    png_bytes, mime, _ = encode_image_bytes(result, "png", 95)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return Response(
        content=png_bytes,
        media_type=mime,
        headers={
            "X-Process-Time-Ms": f"{elapsed_ms:.1f}",
            "Cache-Control": "no-store",
        },
    )


class RenderResponse(BaseModel):
    output_id: str
    download_url: str
    filename: str
    format: str
    width: int
    height: int
    process_time_ms: float


@router.post("/render", response_model=RenderResponse)
async def render_full_image(req: RenderRequest) -> RenderResponse:
    row = await get_media_item(req.media_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Media item not found")
    if row["media_type"] != "image":
        raise HTTPException(
            status_code=400,
            detail="Use /api/jobs for asynchronous video rendering.",
        )

    settings.ensure_dirs()
    t0 = time.perf_counter()
    full_rgb = load_rgb_float32(Path(row["original_path"]))
    enhanced = orchestrator.run(
        full_rgb,
        req.config,
        media_id=req.media_id,
        is_proxy=False,
        crop_key="full",
        use_cache=False,
    )

    fmt = req.config.export.format
    if fmt == "mp4":
        fmt = "png"
    raw_bytes, _, ext = encode_image_bytes(enhanced, fmt, req.config.export.quality)

    output_id = uuid.uuid4().hex
    stem = Path(row["filename"]).stem
    out_filename = f"{stem}_enhanced{ext}"
    out_path = settings.outputs_dir / f"{output_id}{ext}"
    out_path.write_bytes(raw_bytes)

    await insert_render_output(
        {
            "output_id": output_id,
            "media_id": req.media_id,
            "file_path": str(out_path),
            "filename": out_filename,
            "format": fmt.upper(),
            "created_at": utc_now_iso(),
        }
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    h, w = enhanced.shape[:2]
    return RenderResponse(
        output_id=output_id,
        download_url=f"/api/media/{output_id}/download",
        filename=out_filename,
        format=fmt.upper(),
        width=w,
        height=h,
        process_time_ms=round(elapsed_ms, 1),
    )
