export type EnhancementMethod = "classical" | "hybrid" | "ai";
export type EnhancementLevel = "light" | "balanced" | "ultra" | "custom";
export type DenoiseAlgorithm = "bilateral" | "nlm" | "ai";
export type DeinterlaceMode = "auto" | "on" | "off";
export type AIProviderType = "auto" | "local" | "cloud";
export type SuperResModel = "none" | "realesrgan_x2" | "realesrgan_x4";
export type ExportFormat = "png" | "jpg" | "webp" | "mp4";
export type VideoCodec = "h264" | "h265";

export interface RestorationConfig {
  denoise_strength: number;
  denoise_algorithm: DenoiseAlgorithm;
  chromatic_aberration_fix: boolean;
  deblock: number;
  deinterlace: DeinterlaceMode;
}

export interface AIConfig {
  provider: AIProviderType;
  upscale_factor: 1 | 2 | 4;
  super_res_model: SuperResModel;
  face_enhance: boolean;
  face_fidelity: number;
  blend_opacity: number;
}

export interface ColorConfig {
  auto_white_balance: boolean;
  clahe_clip_limit: number;
  exposure: number;
  contrast: number;
  highlights: number;
  shadows: number;
  saturation: number;
  vibrance: number;
  camera_profile_lut: string | null;
  lut_strength: number;
}

export interface DetailConfig {
  sharpen_amount: number;
  sharpen_radius: number;
  grain_amount: number;
}

export interface VideoConfig {
  stabilize: boolean;
  target_fps: number | null;
  frame_interpolation: boolean;
}

export interface ExportConfig {
  format: ExportFormat;
  quality: number;
  video_codec: VideoCodec;
}

export interface PipelineConfig {
  method: EnhancementMethod;
  level: EnhancementLevel;
  restoration: RestorationConfig;
  ai: AIConfig;
  color: ColorConfig;
  detail: DetailConfig;
  video: VideoConfig;
  export: ExportConfig;
}

export interface CropBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface MediaMetadata {
  media_id: string;
  filename: string;
  media_type: "image" | "video";
  format: string;
  width: number;
  height: number;
  file_size: number;
  created_at: string;
  proxy_url: string;
  original_url: string;
  fps?: number | null;
  duration?: number | null;
  has_audio?: boolean | null;
  interlaced?: boolean | null;
  codec?: string | null;
}

export type JobStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface JobRecord {
  job_id: string;
  media_id: string;
  status: JobStatus;
  progress: number;
  stage: string;
  message: string;
  output_id?: string | null;
  download_url?: string | null;
  preview_url?: string | null;
  error?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SystemCapabilities {
  python_version: string;
  ffmpeg_available: boolean;
  ffprobe_available: boolean;
  ffmpeg_path: string;
  ffmpeg_install_hint?: string | null;
  device: {
    backend: string;
    name: string;
    fp16: boolean;
    recommended_tile_size: number;
    cloud_configured: boolean;
  };
  luts: Array<{
    id: string;
    name: string;
    description: string;
  }>;
}

export interface AIModelInfo {
  name: string;
  display_name: string;
  description: string;
  scale: number;
  downloaded: boolean;
  size_mb: number;
  downloading: boolean;
  download_progress: number;
}
