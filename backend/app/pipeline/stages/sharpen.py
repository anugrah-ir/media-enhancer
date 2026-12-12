"""Detail stage: Luminance-only Unsharp Mask + optional fine monochromatic sensor grain."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from app.pipeline.stages.base import ImageStage, ensure_rgb_float32
from app.schemas.pipeline import PipelineConfig


class SharpenStage(ImageStage):
    """Applies luminance-only unsharp masking and optional subtle film/sensor grain."""

    name = "sharpen"

    def is_enabled(self, config: PipelineConfig) -> bool:
        return config.detail.sharpen_amount > 0.0 or config.detail.grain_amount > 0.0

    def process(self, image: np.ndarray, config: PipelineConfig, **kwargs: Any) -> np.ndarray:
        img = ensure_rgb_float32(image)
        if not self.is_enabled(config):
            return img

        amount = float(config.detail.sharpen_amount)
        radius = float(config.detail.sharpen_radius)
        grain = float(config.detail.grain_amount)

        if amount > 0.0:
            # Luminance-only unsharp mask to prevent color fringes on high-contrast edges
            bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
            l_ch, a_ch, b_ch = cv2.split(lab)
            blurred_l = cv2.GaussianBlur(l_ch, (0, 0), sigmaX=radius, sigmaY=radius)
            l_sharp = np.clip(l_ch + amount * (l_ch - blurred_l), 0.0, 100.0).astype(np.float32)
            merged_lab = cv2.merge([l_sharp, a_ch, b_ch])
            merged_bgr = cv2.cvtColor(merged_lab, cv2.COLOR_LAB2BGR)
            img = ensure_rgb_float32(cv2.cvtColor(merged_bgr, cv2.COLOR_BGR2RGB))

        if grain > 0.0:
            rng = np.random.default_rng(42)
            noise = rng.normal(0.0, grain * 0.035, size=(img.shape[0], img.shape[1], 1)).astype(
                np.float32
            )
            # Attenuate grain in deep shadows and clipped highlights
            lum = (0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2])[:, :, None]
            weight = 4.0 * lum * (1.0 - lum)
            img = ensure_rgb_float32(img + noise * weight)

        return img
