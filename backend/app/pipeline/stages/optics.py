"""Optics stage: lateral chromatic aberration reduction and subtle vignette compensation."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from app.pipeline.stages.base import ImageStage, ensure_rgb_float32
from app.schemas.pipeline import PipelineConfig


class OpticsStage(ImageStage):
    """Corrects lateral chromatic aberration by radially aligning R/B channels toward G."""

    name = "optics"

    def is_enabled(self, config: PipelineConfig) -> bool:
        return bool(config.restoration.chromatic_aberration_fix)

    def process(self, image: np.ndarray, config: PipelineConfig, **kwargs: Any) -> np.ndarray:
        img = ensure_rgb_float32(image)
        if not self.is_enabled(config):
            return img

        h, w = img.shape[:2]
        if h < 16 or w < 16:
            return img

        r, g, b = cv2.split(img)
        cx, cy = w * 0.5, h * 0.5

        # Estimate subtle radial scale correction for R and B relative to G
        # using edge-correlation on a downsampled luminance/channel patch.
        r_scale = self._estimate_channel_scale(r, g, cx, cy)
        b_scale = self._estimate_channel_scale(b, g, cx, cy)

        if abs(r_scale - 1.0) > 1e-4:
            r = self._radial_scale(r, r_scale, cx, cy)
        if abs(b_scale - 1.0) > 1e-4:
            b = self._radial_scale(b, b_scale, cx, cy)

        out = cv2.merge([r, g, b])
        return np.clip(out, 0.0, 1.0).astype(np.float32)

    @staticmethod
    def _radial_scale(channel: np.ndarray, scale: float, cx: float, cy: float) -> np.ndarray:
        h, w = channel.shape
        m = np.array(
            [
                [scale, 0.0, (1.0 - scale) * cx],
                [0.0, scale, (1.0 - scale) * cy],
            ],
            dtype=np.float32,
        )
        return cv2.warpAffine(
            channel,
            m,
            (w, h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REFLECT_101,
        )

    @staticmethod
    def _estimate_channel_scale(
        ch: np.ndarray, ref: np.ndarray, cx: float, cy: float
    ) -> float:
        """Pick the radial scale in [-0.3%, +0.3%] that best aligns gradients with green."""
        # Downsample for speed while keeping edge sensitivity
        h, w = ref.shape
        max_dim = max(h, w)
        if max_dim > 512:
            factor = 512.0 / max_dim
            ch_s = cv2.resize(ch, (max(16, int(w * factor)), max(16, int(h * factor))))
            ref_s = cv2.resize(ref, (max(16, int(w * factor)), max(16, int(h * factor))))
            cx_s, cy_s = ch_s.shape[1] * 0.5, ch_s.shape[0] * 0.5
        else:
            ch_s, ref_s = ch, ref
            cx_s, cy_s = cx, cy

        ref_gx = cv2.Sobel(ref_s, cv2.CV_32F, 1, 0, ksize=3)
        ref_gy = cv2.Sobel(ref_s, cv2.CV_32F, 0, 1, ksize=3)
        ref_mag = np.sqrt(ref_gx * ref_gx + ref_gy * ref_gy)

        best_scale = 1.0
        best_score = float("inf")

        for candidate in (0.997, 0.9985, 1.0, 1.0015, 1.003):
            if candidate == 1.0:
                warped = ch_s
            else:
                warped = OpticsStage._radial_scale(ch_s, candidate, cx_s, cy_s)
            gx = cv2.Sobel(warped, cv2.CV_32F, 1, 0, ksize=3)
            gy = cv2.Sobel(warped, cv2.CV_32F, 0, 1, ksize=3)
            mag = np.sqrt(gx * gx + gy * gy)
            # Normalized edge-difference score
            diff = float(np.mean(np.abs(mag - ref_mag)))
            if diff < best_score:
                best_score = diff
                best_scale = candidate

        return best_scale
