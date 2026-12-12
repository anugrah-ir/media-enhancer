"""Denoise stage: Bilateral & Non-Local Means in LAB space + optional deblocking."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from app.pipeline.stages.base import ImageStage, ensure_rgb_float32
from app.schemas.pipeline import PipelineConfig


class DenoiseStage(ImageStage):
    """Edge-preserving denoising in LAB color space (stronger chroma, gentler luma)."""

    name = "denoise"

    def is_enabled(self, config: PipelineConfig) -> bool:
        return config.restoration.denoise_strength > 0.0 or config.restoration.deblock > 0.0

    def process(self, image: np.ndarray, config: PipelineConfig, **kwargs: Any) -> np.ndarray:
        img = ensure_rgb_float32(image)
        if not self.is_enabled(config):
            return img

        strength = float(config.restoration.denoise_strength)
        deblock = float(config.restoration.deblock)
        algo = config.restoration.denoise_algorithm

        # Gentle pre-deblocking if requested (smooths 8x8 DCT block boundaries)
        if deblock > 0.0:
            d = 5
            sigma = 8.0 + deblock * 22.0
            bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            deblocked = cv2.bilateralFilter(bgr, d=d, sigmaColor=sigma / 255.0, sigmaSpace=3.0)
            img = cv2.cvtColor(deblocked, cv2.COLOR_BGR2RGB)
            img = ensure_rgb_float32(img)

        if strength <= 0.0:
            return img

        if algo == "nlm":
            return self._denoise_nlm(img, strength)
        # Default / bilateral (also used as fast proxy fallback when algo == "ai" in classical path)
        return self._denoise_bilateral(img, strength)

    @staticmethod
    def _denoise_bilateral(img: np.ndarray, strength: float) -> np.ndarray:
        # Convert RGB float32 [0,1] -> BGR -> LAB
        bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)

        # Stronger chroma smoothing for CCD/MPEG color noise, gentler luma smoothing
        l_sigma = 4.0 + strength * 18.0
        c_sigma = 8.0 + strength * 35.0
        d_l = 5 if strength < 0.6 else 7
        d_c = 7 if strength < 0.6 else 9

        l_clean = cv2.bilateralFilter(l_ch, d=d_l, sigmaColor=l_sigma, sigmaSpace=5.0)
        a_clean = cv2.bilateralFilter(a_ch, d=d_c, sigmaColor=c_sigma, sigmaSpace=7.0)
        b_clean = cv2.bilateralFilter(b_ch, d=d_c, sigmaColor=c_sigma, sigmaSpace=7.0)

        merged_lab = cv2.merge([l_clean, a_clean, b_clean])
        merged_bgr = cv2.cvtColor(merged_lab, cv2.COLOR_LAB2BGR)
        out_rgb = cv2.cvtColor(merged_bgr, cv2.COLOR_BGR2RGB)
        return ensure_rgb_float32(out_rgb)

    @staticmethod
    def _denoise_nlm(img: np.ndarray, strength: float) -> np.ndarray:
        # OpenCV fastNlMeansDenoisingColored operates on uint8
        u8_bgr = np.clip(img[:, :, ::-1] * 255.0, 0, 255).astype(np.uint8)
        h_luma = 2.0 + strength * 10.0
        h_color = 4.0 + strength * 16.0
        denoised_bgr = cv2.fastNlMeansDenoisingColored(
            u8_bgr,
            None,
            h=h_luma,
            hColor=h_color,
            templateWindowSize=7,
            searchWindowSize=21,
        )
        out_rgb = denoised_bgr[:, :, ::-1].astype(np.float32) / 255.0
        return ensure_rgb_float32(out_rgb)
