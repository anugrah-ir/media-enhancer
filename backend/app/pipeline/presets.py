"""Preset calibration mapping Light / Balanced / Ultra levels to PipelineConfig."""

from __future__ import annotations

from app.schemas.pipeline import EnhancementLevel, EnhancementMethod, PipelineConfig


def apply_level_preset(
    config: PipelineConfig,
    level: EnhancementLevel,
    method: EnhancementMethod | None = None,
) -> PipelineConfig:
    """Return a new PipelineConfig calibrated for the requested level and method."""
    active_method = method or config.method
    updated = config.model_copy(deep=True)
    updated.method = active_method
    updated.level = level

    if level == "custom":
        return updated

    if level == "light":
        updated.restoration.denoise_strength = 0.25
        updated.restoration.denoise_algorithm = "bilateral"
        updated.restoration.chromatic_aberration_fix = True
        updated.restoration.deblock = 0.1
        updated.color.auto_white_balance = True
        updated.color.clahe_clip_limit = 1.2
        updated.color.exposure = 0.0
        updated.color.contrast = 0.05
        updated.color.highlights = -0.05
        updated.color.shadows = 0.08
        updated.color.saturation = 0.04
        updated.color.vibrance = 0.06
        updated.color.lut_strength = 0.5
        updated.detail.sharpen_amount = 0.2
        updated.detail.sharpen_radius = 1.0
        updated.detail.grain_amount = 0.0
        updated.ai.blend_opacity = 0.5
        updated.ai.face_enhance = False
        if active_method == "classical":
            updated.ai.upscale_factor = 1
            updated.ai.super_res_model = "none"
        else:
            updated.ai.upscale_factor = 1
            updated.ai.super_res_model = "realesrgan_x2"

    elif level == "balanced":
        updated.restoration.denoise_strength = 0.45
        updated.restoration.denoise_algorithm = "bilateral"
        updated.restoration.chromatic_aberration_fix = True
        updated.restoration.deblock = 0.2
        updated.color.auto_white_balance = True
        updated.color.clahe_clip_limit = 1.8
        updated.color.exposure = 0.0
        updated.color.contrast = 0.1
        updated.color.highlights = -0.1
        updated.color.shadows = 0.15
        updated.color.saturation = 0.08
        updated.color.vibrance = 0.12
        updated.color.lut_strength = 0.8
        updated.detail.sharpen_amount = 0.4
        updated.detail.sharpen_radius = 1.2
        updated.detail.grain_amount = 0.0
        updated.ai.blend_opacity = 0.85
        updated.ai.face_enhance = active_method in ("hybrid", "ai")
        updated.ai.face_fidelity = 0.7
        if active_method == "classical":
            updated.ai.upscale_factor = 1
            updated.ai.super_res_model = "none"
        else:
            updated.ai.upscale_factor = 2
            updated.ai.super_res_model = "realesrgan_x2"

    elif level == "ultra":
        updated.restoration.denoise_strength = 0.75
        updated.restoration.denoise_algorithm = "nlm" if active_method == "classical" else "ai"
        updated.restoration.chromatic_aberration_fix = True
        updated.restoration.deblock = 0.4
        updated.color.auto_white_balance = True
        updated.color.clahe_clip_limit = 2.4
        updated.color.exposure = 0.05
        updated.color.contrast = 0.16
        updated.color.highlights = -0.18
        updated.color.shadows = 0.25
        updated.color.saturation = 0.12
        updated.color.vibrance = 0.18
        updated.color.lut_strength = 0.9
        updated.detail.sharpen_amount = 0.65
        updated.detail.sharpen_radius = 1.3
        updated.detail.grain_amount = 0.04 if active_method == "hybrid" else 0.0
        updated.ai.blend_opacity = 0.95
        updated.ai.face_enhance = active_method in ("hybrid", "ai")
        updated.ai.face_fidelity = 0.65
        if active_method == "classical":
            updated.ai.upscale_factor = 1
            updated.ai.super_res_model = "none"
        else:
            updated.ai.upscale_factor = 2
            updated.ai.super_res_model = "realesrgan_x4"

    return updated
