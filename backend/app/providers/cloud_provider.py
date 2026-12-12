"""Optional Cloud API fallback provider (Replicate / fal.ai) when no local GPU is available."""

from __future__ import annotations

import base64
import io
from typing import Optional

import httpx
import numpy as np
from PIL import Image

from app.config import settings
from app.pipeline.stages.base import ensure_rgb_float32
from app.providers.base import AIInferenceProvider, CancelCB, TileProgressCB
from app.providers.local_provider import LocalModelProvider
from app.schemas.pipeline import PipelineConfig


class CloudAPIProvider(AIInferenceProvider):
    """Cloud API adapter with automatic fallback to LocalModelProvider if unconfigured."""

    name = "cloud"

    def is_configured(self) -> bool:
        return bool(settings.replicate_api_token or settings.fal_key)

    def upscale_and_restore(
        self,
        image_rgb: np.ndarray,
        config: PipelineConfig,
        *,
        progress_cb: Optional[TileProgressCB] = None,
        cancel_cb: Optional[CancelCB] = None,
    ) -> np.ndarray:
        if not self.is_configured():
            return LocalModelProvider().upscale_and_restore(
                image_rgb, config, progress_cb=progress_cb, cancel_cb=cancel_cb
            )

        if cancel_cb is not None and cancel_cb():
            raise InterruptedError("Cloud inference cancelled")

        img = ensure_rgb_float32(image_rgb)
        u8 = np.clip(img * 255.0 + 0.5, 0, 255).astype(np.uint8)
        buf = io.BytesIO()
        Image.fromarray(u8, mode="RGB").save(buf, format="PNG")
        b64_uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

        if settings.fal_key:
            return self._call_fal(b64_uri, config, img, progress_cb)
        return self._call_replicate(b64_uri, config, img, progress_cb)

    def _call_fal(
        self,
        data_uri: str,
        config: PipelineConfig,
        fallback_img: np.ndarray,
        progress_cb: Optional[TileProgressCB],
    ) -> np.ndarray:
        try:
            with httpx.Client(timeout=120.0) as client:
                resp = client.post(
                    "https://fal.run/fal-ai/esrgan",
                    headers={"Authorization": f"Key {settings.fal_key}"},
                    json={"image_url": data_uri, "scale": config.ai.upscale_factor},
                )
                resp.raise_for_status()
                out_url = resp.json()["image"]["url"]
                img_resp = client.get(out_url)
                img_resp.raise_for_status()
                with Image.open(io.BytesIO(img_resp.content)) as im:
                    arr = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
                if progress_cb is not None:
                    progress_cb(1, 1)
                return ensure_rgb_float32(arr)
        except Exception:
            return LocalModelProvider().upscale_and_restore(fallback_img, config)

    def _call_replicate(
        self,
        data_uri: str,
        config: PipelineConfig,
        fallback_img: np.ndarray,
        progress_cb: Optional[TileProgressCB],
    ) -> np.ndarray:
        try:
            with httpx.Client(timeout=120.0) as client:
                resp = client.post(
                    "https://api.replicate.com/v1/predictions",
                    headers={"Authorization": f"Bearer {settings.replicate_api_token}"},
                    json={
                        "version": "42fed1c4974146d4d2414e2be2c5277c7fcf05fcc3a73abf41610695738c1d7b",
                        "input": {
                            "image": data_uri,
                            "scale": config.ai.upscale_factor,
                            "face_enhance": config.ai.face_enhance,
                        },
                    },
                )
                resp.raise_for_status()
                pred = resp.json()
                get_url = pred["urls"]["get"]
                for _ in range(60):
                    poll = client.get(
                        get_url,
                        headers={"Authorization": f"Bearer {settings.replicate_api_token}"},
                    )
                    poll.raise_for_status()
                    pdata = poll.json()
                    if pdata["status"] == "succeeded":
                        out_url = pdata["output"]
                        img_resp = client.get(out_url)
                        img_resp.raise_for_status()
                        with Image.open(io.BytesIO(img_resp.content)) as im:
                            arr = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
                        if progress_cb is not None:
                            progress_cb(1, 1)
                        return ensure_rgb_float32(arr)
                    if pdata["status"] in ("failed", "canceled"):
                        break
        except Exception:
            pass
        return LocalModelProvider().upscale_and_restore(fallback_img, config)
