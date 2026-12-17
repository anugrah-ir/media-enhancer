"""Pipeline orchestrator executing ordered stages on RGB float32 [0.0, 1.0] arrays with LRU stage caching."""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from threading import Lock
from typing import Any, Callable, Optional

import numpy as np

from app.pipeline.stages.ai_face import AIFaceStage
from app.pipeline.stages.ai_upscale import AIUpscaleStage
from app.pipeline.stages.base import ImageStage, ensure_rgb_float32
from app.pipeline.stages.color import ColorStage
from app.pipeline.stages.denoise import DenoiseStage
from app.pipeline.stages.lut import LutStage
from app.pipeline.stages.optics import OpticsStage
from app.pipeline.stages.sharpen import SharpenStage
from app.schemas.pipeline import PipelineConfig


class StageLRUCache:
    """Thread-safe bounded LRU cache for intermediate stage numpy arrays."""

    def __init__(self, max_entries: int = 32) -> None:
        self._max_entries = max_entries
        self._store: OrderedDict[str, np.ndarray] = OrderedDict()
        self._lock = Lock()

    def get(self, key: str) -> Optional[np.ndarray]:
        with self._lock:
            arr = self._store.get(key)
            if arr is None:
                return None
            self._store.move_to_end(key)
            return arr

    def put(self, key: str, value: np.ndarray) -> None:
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = value
            while len(self._store) > self._max_entries:
                self._store.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


class PipelineOrchestrator:
    """Runs the composable enhancement pipeline with per-stage upstream-hashed caching."""

    def __init__(self, cache_size: int = 32) -> None:
        self.cache = StageLRUCache(max_entries=cache_size)
        self.optics_stage = OpticsStage()
        self.denoise_stage = DenoiseStage()
        self.color_stage = ColorStage()
        self.lut_stage = LutStage()
        self.sharpen_stage = SharpenStage()
        # MVP 2 AI stages
        self.ai_upscale_stage: Optional[ImageStage] = AIUpscaleStage()
        self.ai_face_stage: Optional[ImageStage] = AIFaceStage()

    def register_ai_stages(
        self, upscale_stage: ImageStage, face_stage: ImageStage
    ) -> None:
        self.ai_upscale_stage = upscale_stage
        self.ai_face_stage = face_stage

    def _ordered_stages(self, config: PipelineConfig) -> list[tuple[str, ImageStage, dict[str, Any]]]:
        """Return (stage_key, stage_instance, relevant_config_slice) in deterministic order."""
        stages: list[tuple[str, ImageStage, dict[str, Any]]] = []

        if config.method in ("classical", "hybrid"):
            stages.append(("optics", self.optics_stage, {"ca": config.restoration.chromatic_aberration_fix}))
            stages.append(
                (
                    "denoise",
                    self.denoise_stage,
                    {
                        "strength": config.restoration.denoise_strength,
                        "algo": config.restoration.denoise_algorithm,
                        "deblock": config.restoration.deblock,
                    },
                )
            )

        if config.method in ("hybrid", "ai"):
            if self.ai_upscale_stage is not None:
                stages.append(("ai_upscale", self.ai_upscale_stage, config.ai.model_dump()))
            if self.ai_face_stage is not None:
                stages.append(("ai_face", self.ai_face_stage, config.ai.model_dump()))

        stages.append(("color", self.color_stage, config.color.model_dump(exclude={"camera_profile_lut", "lut_strength"})))
        stages.append(
            (
                "lut",
                self.lut_stage,
                {
                    "lut": config.color.camera_profile_lut,
                    "strength": config.color.lut_strength,
                },
            )
        )
        stages.append(("sharpen", self.sharpen_stage, config.detail.model_dump()))
        return stages

    @staticmethod
    def _hash_dict(data: Any) -> str:
        payload = json.dumps(data, sort_keys=True, separators=(",", ":"))
        return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]

    def run(
        self,
        image_rgb_float: np.ndarray,
        config: PipelineConfig,
        *,
        media_id: Optional[str] = None,
        is_proxy: bool = True,
        crop_key: str = "full",
        use_cache: bool = True,
        progress_cb: Optional[Callable[[float, str, str], None]] = None,
        cancel_cb: Optional[Callable[[], bool]] = None,
    ) -> np.ndarray:
        """Execute enabled stages in order on an RGB float32 [0.0, 1.0] array."""
        current = ensure_rgb_float32(image_rgb_float)
        stages = self._ordered_stages(config)
        total = max(len(stages), 1)
        upstream_hashes: list[str] = []

        for idx, (stage_name, stage, stage_cfg) in enumerate(stages):
            if cancel_cb is not None and cancel_cb():
                raise InterruptedError("Pipeline execution cancelled")

            stage_hash = self._hash_dict({"stage": stage_name, "cfg": stage_cfg})
            upstream_hashes.append(stage_hash)
            cache_key = (
                f"{media_id}:{int(is_proxy)}:{crop_key}:{stage_name}:{'-'.join(upstream_hashes)}"
            )

            if use_cache and is_proxy and media_id is not None:
                cached = self.cache.get(cache_key)
                if cached is not None:
                    current = cached
                    if progress_cb is not None:
                        progress_cb((idx + 1) / total, stage_name, f"Cached {stage_name}")
                    continue

            if stage.is_enabled(config):
                if progress_cb is not None:
                    progress_cb(idx / total, stage_name, f"Running {stage_name}")
                current = stage.process(
                    current,
                    config,
                    progress_cb=progress_cb,
                    cancel_cb=cancel_cb,
                )
                current = ensure_rgb_float32(current)

            if use_cache and is_proxy and media_id is not None:
                self.cache.put(cache_key, current)

            if progress_cb is not None:
                progress_cb((idx + 1) / total, stage_name, f"Completed {stage_name}")

        return current


orchestrator = PipelineOrchestrator()
