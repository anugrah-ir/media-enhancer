"""Base protocol and utilities for float32 RGB [0.0, 1.0] image stages."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import numpy as np

from app.schemas.pipeline import PipelineConfig


class ImageStage(ABC):
    """Abstract base class for a deterministic or AI image processing stage."""

    name: str = "base"

    @abstractmethod
    def is_enabled(self, config: PipelineConfig) -> bool:
        """Return True if this stage should execute for the given config."""

    @abstractmethod
    def process(self, image: np.ndarray, config: PipelineConfig, **kwargs: Any) -> np.ndarray:
        """Process an RGB float32 [0.0, 1.0] image and return an RGB float32 [0.0, 1.0] image."""


def ensure_rgb_float32(image: np.ndarray) -> np.ndarray:
    """Validate and clamp an image array to float32 RGB in [0.0, 1.0]."""
    if image.dtype != np.float32:
        if np.issubdtype(image.dtype, np.integer):
            info = np.iinfo(image.dtype)
            image = image.astype(np.float32) / float(info.max)
        else:
            image = image.astype(np.float32)
    return np.clip(image, 0.0, 1.0)
