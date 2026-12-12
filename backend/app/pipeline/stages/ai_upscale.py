"""MVP 2 AI Super-Resolution & Artifact Removal stage."""

from __future__ import annotations

from typing import Any, Callable, Optional

import numpy as np

from app.pipeline.stages.base import ImageStage, ensure_rgb_float32
from app.providers.base import AIInferenceProvider
from app.providers.cloud_provider import CloudAPIProvider
from app.providers.device import detect_compute_device
from app.providers.local_provider import LocalModelProvider
from app.schemas.pipeline import PipelineConfig


def select_provider(config: PipelineConfig) -> AIInferenceProvider:
    if config.ai.provider == "cloud":
        return CloudAPIProvider()
    if config.ai.provider == "auto":
        dev = detect_compute_device()
        cloud = CloudAPIProvider()
        if dev.backend == "cpu" and cloud.is_configured():
            return cloud
    return LocalModelProvider()


class AIUpscaleStage(ImageStage):
    """Runs local or cloud AI super-resolution & restoration."""

    name = "ai_upscale"

    def __init__(self, provider: Optional[AIInferenceProvider] = None) -> None:
        self._provider = provider

    def is_enabled(self, config: PipelineConfig) -> bool:
        return config.method in ("hybrid", "ai") and (
            config.ai.upscale_factor > 1
            or config.ai.super_res_model != "none"
            or config.method == "ai"
        )

    def process(self, image: np.ndarray, config: PipelineConfig, **kwargs: Any) -> np.ndarray:
        img = ensure_rgb_float32(image)
        if not self.is_enabled(config):
            return img

        progress_cb: Optional[Callable[[float, str, str], None]] = kwargs.get("progress_cb")
        cancel_cb: Optional[Callable[[], bool]] = kwargs.get("cancel_cb")

        def on_tile(done: int, total: int) -> None:
            if progress_cb is not None and total > 0:
                progress_cb(done / total, "ai_upscale", f"AI tile {done}/{total}")

        provider = self._provider or select_provider(config)
        return provider.upscale_and_restore(
            img,
            config,
            progress_cb=on_tile,
            cancel_cb=cancel_cb,
        )
