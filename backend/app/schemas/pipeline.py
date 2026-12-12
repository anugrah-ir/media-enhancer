"""Shared PipelineConfig contract mirroring frontend/src/types/pipeline.ts."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

EnhancementMethod = Literal["classical", "hybrid", "ai"]
EnhancementLevel = Literal["light", "balanced", "ultra", "custom"]
DenoiseAlgorithm = Literal["bilateral", "nlm", "ai"]
DeinterlaceMode = Literal["auto", "on", "off"]
AIProviderType = Literal["auto", "local", "cloud"]
SuperResModel = Literal["none", "realesrgan_x2", "realesrgan_x4"]
ExportFormat = Literal["png", "jpg", "webp", "mp4"]
VideoCodec = Literal["h264", "h265"]


class RestorationConfig(BaseModel):
    denoise_strength: float = Field(default=0.45, ge=0.0, le=1.0)
    denoise_algorithm: DenoiseAlgorithm = "bilateral"
    chromatic_aberration_fix: bool = True
    deblock: float = Field(default=0.2, ge=0.0, le=1.0)
    deinterlace: DeinterlaceMode = "auto"


class AIConfig(BaseModel):
    provider: AIProviderType = "local"
    upscale_factor: Literal[1, 2, 4] = 1
    super_res_model: SuperResModel = "none"
    face_enhance: bool = False
    face_fidelity: float = Field(default=0.7, ge=0.0, le=1.0)
    blend_opacity: float = Field(default=0.85, ge=0.0, le=1.0)


class ColorConfig(BaseModel):
    auto_white_balance: bool = True
    clahe_clip_limit: float = Field(default=1.8, ge=0.0, le=6.0)
    exposure: float = Field(default=0.0, ge=-2.0, le=2.0)
    contrast: float = Field(default=0.1, ge=-1.0, le=1.0)
    highlights: float = Field(default=-0.1, ge=-1.0, le=1.0)
    shadows: float = Field(default=0.15, ge=-1.0, le=1.0)
    saturation: float = Field(default=0.08, ge=-1.0, le=1.0)
    vibrance: float = Field(default=0.12, ge=-1.0, le=1.0)
    camera_profile_lut: Optional[str] = "modern_neutral"
    lut_strength: float = Field(default=0.8, ge=0.0, le=1.0)


class DetailConfig(BaseModel):
    sharpen_amount: float = Field(default=0.4, ge=0.0, le=2.0)
    sharpen_radius: float = Field(default=1.2, ge=0.3, le=5.0)
    grain_amount: float = Field(default=0.0, ge=0.0, le=1.0)


class VideoConfig(BaseModel):
    stabilize: bool = False
    target_fps: Optional[int] = Field(default=None, ge=12, le=120)
    frame_interpolation: bool = False


class ExportConfig(BaseModel):
    format: ExportFormat = "png"
    quality: int = Field(default=92, ge=1, le=100)
    video_codec: VideoCodec = "h264"


class PipelineConfig(BaseModel):
    method: EnhancementMethod = "classical"
    level: EnhancementLevel = "balanced"
    restoration: RestorationConfig = Field(default_factory=RestorationConfig)
    ai: AIConfig = Field(default_factory=AIConfig)
    color: ColorConfig = Field(default_factory=ColorConfig)
    detail: DetailConfig = Field(default_factory=DetailConfig)
    video: VideoConfig = Field(default_factory=VideoConfig)
    export: ExportConfig = Field(default_factory=ExportConfig)


class CropBox(BaseModel):
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class PreviewRequest(BaseModel):
    media_id: str
    config: PipelineConfig = Field(default_factory=PipelineConfig)
    crop_box: Optional[CropBox] = None
    timestamp: Optional[float] = Field(default=None, ge=0.0)


class RenderRequest(BaseModel):
    media_id: str
    config: PipelineConfig = Field(default_factory=PipelineConfig)
