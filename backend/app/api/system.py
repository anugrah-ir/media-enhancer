"""System capabilities, LUT catalog, and AI model management endpoints."""

from __future__ import annotations

import shutil
import sys
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.config import settings
from app.pipeline.stages.lut import BUILTIN_LUTS, ensure_builtin_luts
from app.providers.model_manager import MODEL_REGISTRY, model_manager

router = APIRouter(prefix="/api/system", tags=["system"])


def _find_ffmpeg() -> tuple[bool, bool, str]:
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    if ffmpeg_path and ffprobe_path:
        return True, True, ffmpeg_path
    return bool(ffmpeg_path), bool(ffprobe_path), ffmpeg_path or ""


@router.get("/capabilities")
async def get_capabilities() -> dict[str, Any]:
    ensure_builtin_luts()
    has_ffmpeg, has_ffprobe, ffmpeg_path = _find_ffmpeg()

    # Check compute device (lazy import to avoid slowing down startup)
    device_info: dict[str, Any] = {
        "backend": "cpu",
        "name": "CPU",
        "fp16": False,
        "recommended_tile_size": 256,
        "cloud_configured": bool(settings.replicate_api_token or settings.fal_key),
    }
    try:
        from app.providers.device import detect_compute_device

        dev = detect_compute_device()
        device_info.update(
            {
                "backend": dev.backend,
                "name": dev.name,
                "fp16": dev.fp16,
                "recommended_tile_size": dev.recommended_tile_size,
            }
        )
    except Exception:
        pass

    luts = [
        {"id": key, "name": label, "description": desc}
        for key, (label, desc) in BUILTIN_LUTS.items()
    ]

    return {
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "ffmpeg_available": has_ffmpeg,
        "ffprobe_available": has_ffprobe,
        "ffmpeg_path": ffmpeg_path,
        "ffmpeg_install_hint": (
            "Install FFmpeg on Windows with `winget install Gyan.FFmpeg` and restart your terminal."
            if not (has_ffmpeg and has_ffprobe)
            else None
        ),
        "device": device_info,
        "luts": luts,
    }


@router.get("/models")
async def list_models() -> list[dict[str, Any]]:
    return model_manager.list_models()


@router.post("/models/{name}/download")
async def trigger_model_download(
    name: str, background_tasks: BackgroundTasks
) -> dict[str, Any]:
    if name not in MODEL_REGISTRY:
        raise HTTPException(status_code=404, detail=f"Model '{name}' not found")
    if model_manager.is_downloaded(name):
        return {"name": name, "status": "already_downloaded"}
    background_tasks.add_task(model_manager.download_model, name)
    return {"name": name, "status": "downloading"}
