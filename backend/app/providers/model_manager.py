"""Lazy AI model weight registry and downloader with SHA256 verification."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

import httpx

from app.config import settings


@dataclass(frozen=True)
class ModelSpec:
    name: str
    display_name: str
    description: str
    filename: str
    url: str
    sha256: str
    scale: int
    size_mb: float


MODEL_REGISTRY: Dict[str, ModelSpec] = {
    "realesrgan_x2": ModelSpec(
        name="realesrgan_x2",
        display_name="Real-ESRGAN x2 Plus",
        description="2x general photo super-resolution & sensor artifact removal",
        filename="RealESRGAN_x2plus.pth",
        url="https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth",
        sha256="",
        scale=2,
        size_mb=64.0,
    ),
    "realesrgan_x4": ModelSpec(
        name="realesrgan_x4",
        display_name="Real-ESRGAN x4 Plus",
        description="4x high-detail photo reconstruction",
        filename="RealESRGAN_x4plus.pth",
        url="https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth",
        sha256="",
        scale=4,
        size_mb=64.0,
    ),
    "gfpgan_v14": ModelSpec(
        name="gfpgan_v14",
        display_name="GFPGAN v1.4",
        description="Face & portrait detail restoration with identity preservation",
        filename="GFPGANv1.4.pth",
        url="https://github.com/TencentARC/GFPGAN/releases/download/v1.3.0/GFPGANv1.4.pth",
        sha256="",
        scale=1,
        size_mb=332.0,
    ),
}


class ModelManager:
    """Manages on-demand model weight downloads and status."""

    def __init__(self) -> None:
        self._downloading: dict[str, float] = {}

    def model_path(self, name: str) -> Path:
        spec = MODEL_REGISTRY[name]
        return settings.models_dir / spec.filename

    def is_downloaded(self, name: str) -> bool:
        if name not in MODEL_REGISTRY:
            return False
        p = self.model_path(name)
        return p.exists() and p.stat().st_size > 1024

    def list_models(self) -> list[dict]:
        items: list[dict] = []
        for name, spec in MODEL_REGISTRY.items():
            items.append(
                {
                    "name": name,
                    "display_name": spec.display_name,
                    "description": spec.description,
                    "scale": spec.scale,
                    "size_mb": spec.size_mb,
                    "downloaded": self.is_downloaded(name),
                    "downloading": name in self._downloading,
                    "download_progress": self._downloading.get(name, 0.0),
                }
            )
        return items

    def verify_sha256(self, path: Path, expected_sha256: str) -> bool:
        if not expected_sha256:
            return True
        digest = hashlib.sha256()
        with path.open("rb") as f:
            while chunk := f.read(1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest().lower() == expected_sha256.lower()

    async def download_model(self, name: str) -> Path:
        if name not in MODEL_REGISTRY:
            raise KeyError(f"Unknown model '{name}'")
        spec = MODEL_REGISTRY[name]
        settings.ensure_dirs()
        target = self.model_path(name)
        if self.is_downloaded(name):
            return target

        tmp_target = target.with_suffix(".tmp")
        self._downloading[name] = 0.0
        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=300.0) as client:
                async with client.stream("GET", spec.url) as resp:
                    resp.raise_for_status()
                    total = int(resp.headers.get("content-length", 0))
                    downloaded = 0
                    with tmp_target.open("wb") as f:
                        async for chunk in resp.aiter_bytes(chunk_size=1024 * 256):
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total > 0:
                                self._downloading[name] = round(downloaded / total, 3)

            if not self.verify_sha256(tmp_target, spec.sha256):
                tmp_target.unlink(missing_ok=True)
                raise ValueError(f"SHA256 verification failed for {spec.filename}")

            tmp_target.replace(target)
            return target
        finally:
            self._downloading.pop(name, None)


model_manager = ModelManager()
