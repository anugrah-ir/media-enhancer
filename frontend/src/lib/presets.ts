import type { EnhancementLevel, EnhancementMethod, PipelineConfig } from "@/types/pipeline";

export const DEFAULT_PIPELINE_CONFIG: PipelineConfig = {
  method: "classical",
  level: "balanced",
  restoration: {
    denoise_strength: 0.45,
    denoise_algorithm: "bilateral",
    chromatic_aberration_fix: true,
    deblock: 0.2,
    deinterlace: "auto",
  },
  ai: {
    provider: "local",
    upscale_factor: 1,
    super_res_model: "none",
    face_enhance: false,
    face_fidelity: 0.7,
    blend_opacity: 0.85,
  },
  color: {
    auto_white_balance: true,
    clahe_clip_limit: 1.8,
    exposure: 0.0,
    contrast: 0.1,
    highlights: -0.1,
    shadows: 0.15,
    saturation: 0.08,
    vibrance: 0.12,
    camera_profile_lut: "modern_neutral",
    lut_strength: 0.8,
  },
  detail: {
    sharpen_amount: 0.4,
    sharpen_radius: 1.2,
    grain_amount: 0.0,
  },
  video: {
    stabilize: false,
    target_fps: null,
    frame_interpolation: false,
  },
  export: {
    format: "png",
    quality: 92,
    video_codec: "h264",
  },
};

export function applyPresetConfig(
  current: PipelineConfig,
  level: EnhancementLevel,
  methodOverride?: EnhancementMethod
): PipelineConfig {
  const method = methodOverride ?? current.method;
  const next: PipelineConfig = structuredClone(current);
  next.method = method;
  next.level = level;

  if (level === "custom") {
    return next;
  }

  if (level === "light") {
    next.restoration = {
      ...next.restoration,
      denoise_strength: 0.25,
      denoise_algorithm: "bilateral",
      chromatic_aberration_fix: true,
      deblock: 0.1,
    };
    next.color = {
      ...next.color,
      auto_white_balance: true,
      clahe_clip_limit: 1.2,
      exposure: 0.0,
      contrast: 0.05,
      highlights: -0.05,
      shadows: 0.08,
      saturation: 0.04,
      vibrance: 0.06,
      lut_strength: 0.5,
    };
    next.detail = {
      sharpen_amount: 0.2,
      sharpen_radius: 1.0,
      grain_amount: 0.0,
    };
    next.ai = {
      ...next.ai,
      blend_opacity: 0.5,
      face_enhance: false,
      upscale_factor: 1,
      super_res_model: method === "classical" ? "none" : "realesrgan_x2",
    };
  } else if (level === "balanced") {
    next.restoration = {
      ...next.restoration,
      denoise_strength: 0.45,
      denoise_algorithm: "bilateral",
      chromatic_aberration_fix: true,
      deblock: 0.2,
    };
    next.color = {
      ...next.color,
      auto_white_balance: true,
      clahe_clip_limit: 1.8,
      exposure: 0.0,
      contrast: 0.1,
      highlights: -0.1,
      shadows: 0.15,
      saturation: 0.08,
      vibrance: 0.12,
      lut_strength: 0.8,
    };
    next.detail = {
      sharpen_amount: 0.4,
      sharpen_radius: 1.2,
      grain_amount: 0.0,
    };
    next.ai = {
      ...next.ai,
      blend_opacity: 0.85,
      face_enhance: method !== "classical",
      face_fidelity: 0.7,
      upscale_factor: method === "classical" ? 1 : 2,
      super_res_model: method === "classical" ? "none" : "realesrgan_x2",
    };
  } else if (level === "ultra") {
    next.restoration = {
      ...next.restoration,
      denoise_strength: 0.75,
      denoise_algorithm: method === "classical" ? "nlm" : "ai",
      chromatic_aberration_fix: true,
      deblock: 0.4,
    };
    next.color = {
      ...next.color,
      auto_white_balance: true,
      clahe_clip_limit: 2.4,
      exposure: 0.05,
      contrast: 0.16,
      highlights: -0.18,
      shadows: 0.25,
      saturation: 0.12,
      vibrance: 0.18,
      lut_strength: 0.9,
    };
    next.detail = {
      sharpen_amount: 0.65,
      sharpen_radius: 1.3,
      grain_amount: method === "hybrid" ? 0.04 : 0.0,
    };
    next.ai = {
      ...next.ai,
      blend_opacity: 0.95,
      face_enhance: method !== "classical",
      face_fidelity: 0.65,
      upscale_factor: method === "classical" ? 1 : 2,
      super_res_model: method === "classical" ? "none" : "realesrgan_x4",
    };
  }

  return next;
}
