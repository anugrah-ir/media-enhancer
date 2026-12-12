"""Abstract AIInferenceProvider interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable, Optional

import numpy as np

from app.schemas.pipeline import PipelineConfig

TileProgressCB = Callable[[int, int], None]
CancelCB = Callable[[], bool]


class AIInferenceProvider(ABC):
    """Interface for local (PyTorch/ONNX) and cloud (Replicate/fal.ai) AI restoration."""

    name: str = "base"

    @abstractmethod
    def upscale_and_restore(
        self,
        image_rgb: np.ndarray,
        config: PipelineConfig,
        *,
        progress_cb: Optional[TileProgressCB] = None,
        cancel_cb: Optional[CancelCB] = None,
    ) -> np.ndarray:
        """Enhance/upscale an RGB float32 [0.0, 1.0] image."""
