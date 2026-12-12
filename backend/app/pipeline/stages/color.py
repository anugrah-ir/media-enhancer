"""Color & Dynamic Range stage: AWB, CLAHE, exposure, contrast, highlights/shadows, saturation, vibrance."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from app.pipeline.stages.base import ImageStage, ensure_rgb_float32
from app.schemas.pipeline import PipelineConfig


class ColorStage(ImageStage):
    """Applies white balance, dynamic range expansion, tone, and color grading."""

    name = "color"

    def is_enabled(self, config: PipelineConfig) -> bool:
        c = config.color
        return any(
            [
                c.auto_white_balance,
                c.clahe_clip_limit > 0.0,
                abs(c.exposure) > 1e-4,
                abs(c.contrast) > 1e-4,
                abs(c.highlights) > 1e-4,
                abs(c.shadows) > 1e-4,
                abs(c.saturation) > 1e-4,
                abs(c.vibrance) > 1e-4,
            ]
        )

    def process(self, image: np.ndarray, config: PipelineConfig, **kwargs: Any) -> np.ndarray:
        img = ensure_rgb_float32(image)
        if not self.is_enabled(config):
            return img

        c = config.color

        # 1. Shades-of-Gray Auto White Balance (Minkowski p=6 norm)
        if c.auto_white_balance:
            img = self._shades_of_gray_awb(img, strength=0.75)

        # 2. Exposure (EV stops)
        if abs(c.exposure) > 1e-4:
            gain = float(2.0 ** c.exposure)
            img = np.clip(img * gain, 0.0, 1.0)

        # 3. CLAHE dynamic range expansion on LAB L-channel
        if c.clahe_clip_limit > 0.0:
            img = self._apply_clahe(img, c.clahe_clip_limit)

        # 4. Shadows & Highlights recovery
        if abs(c.shadows) > 1e-4 or abs(c.highlights) > 1e-4:
            img = self._shadows_highlights(img, c.shadows, c.highlights)

        # 5. S-curve contrast around mid-gray (0.5)
        if abs(c.contrast) > 1e-4:
            img = self._apply_contrast(img, c.contrast)

        # 6. Saturation & Vibrance
        if abs(c.saturation) > 1e-4 or abs(c.vibrance) > 1e-4:
            img = self._apply_saturation_vibrance(img, c.saturation, c.vibrance)

        return ensure_rgb_float32(img)

    @staticmethod
    def _shades_of_gray_awb(img: np.ndarray, p: int = 6, strength: float = 0.75) -> np.ndarray:
        # Avoid pure black/clipped white skewing illuminant estimate
        lum = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]
        mask = (lum > 0.02) & (lum < 0.98)
        if np.count_nonzero(mask) < 64:
            return img

        pixels = img[mask]
        powered = np.power(np.clip(pixels, 1e-5, 1.0), p)
        illuminant = np.power(np.mean(powered, axis=0), 1.0 / p)
        mean_illum = float(np.mean(illuminant))
        if mean_illum < 1e-5:
            return img

        gains = mean_illum / np.maximum(illuminant, 1e-5)
        # Clamp extreme gains to prevent unnatural shifts on monochromatic scenes
        gains = np.clip(gains, 0.65, 1.45)
        blended_gains = 1.0 + strength * (gains - 1.0)
        return np.clip(img * blended_gains[None, None, :], 0.0, 1.0).astype(np.float32)

    @staticmethod
    def _apply_clahe(img: np.ndarray, clip_limit: float) -> np.ndarray:
        u8_bgr = np.clip(img[:, :, ::-1] * 255.0, 0, 255).astype(np.uint8)
        lab = cv2.cvtColor(u8_bgr, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=float(clip_limit), tileGridSize=(8, 8))
        l_eq = clahe.apply(l_ch)
        # Blend 70% CLAHE + 30% original L to avoid harsh local halos
        l_blend = cv2.addWeighted(l_eq, 0.7, l_ch, 0.3, 0)
        merged = cv2.merge([l_blend, a_ch, b_ch])
        bgr_out = cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)
        return ensure_rgb_float32(bgr_out[:, :, ::-1].astype(np.float32) / 255.0)

    @staticmethod
    def _shadows_highlights(img: np.ndarray, shadows: float, highlights: float) -> np.ndarray:
        lum = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]
        # Smooth masks for shadows (low lum) and highlights (high lum)
        shadow_mask = np.clip(1.0 - lum * 2.0, 0.0, 1.0) ** 1.5
        highlight_mask = np.clip((lum - 0.5) * 2.0, 0.0, 1.0) ** 1.5

        adj = np.ones_like(lum)
        if abs(shadows) > 1e-4:
            adj += shadows * 0.6 * shadow_mask
        if abs(highlights) > 1e-4:
            adj += highlights * 0.5 * highlight_mask

        return np.clip(img * adj[:, :, None], 0.0, 1.0).astype(np.float32)

    @staticmethod
    def _apply_contrast(img: np.ndarray, contrast: float) -> np.ndarray:
        # Smooth S-curve via weighted linear + cosine S-curve
        factor = 1.0 + contrast * 0.8
        out = (img - 0.5) * factor + 0.5
        return np.clip(out, 0.0, 1.0).astype(np.float32)

    @staticmethod
    def _apply_saturation_vibrance(
        img: np.ndarray, saturation: float, vibrance: float
    ) -> np.ndarray:
        lum = (0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2])[:, :, None]
        max_c = np.max(img, axis=2, keepdims=True)
        min_c = np.min(img, axis=2, keepdims=True)
        sat_est = (max_c - min_c) / np.maximum(max_c, 1e-5)

        # Vibrance boosts low-saturation pixels more than already-saturated ones
        vib_boost = vibrance * (1.0 - sat_est)
        total_sat = 1.0 + saturation + vib_boost
        out = lum + (img - lum) * np.maximum(total_sat, 0.0)
        return np.clip(out, 0.0, 1.0).astype(np.float32)
