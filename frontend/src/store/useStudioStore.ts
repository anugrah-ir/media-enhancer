import { create } from "zustand";
import { applyPresetConfig, DEFAULT_PIPELINE_CONFIG } from "@/lib/presets";
import type {
  CropBox,
  EnhancementLevel,
  EnhancementMethod,
  JobRecord,
  MediaMetadata,
  PipelineConfig,
} from "@/types/pipeline";

export type ViewerMode = "split" | "side-by-side" | "hold";
export type ZoomPreset = "fit" | "100" | "200";

interface StudioState {
  activeMedia: MediaMetadata | null;
  mediaLibrary: MediaMetadata[];
  config: PipelineConfig;
  history: PipelineConfig[];
  future: PipelineConfig[];

  viewerMode: ViewerMode;
  splitPosition: number;
  zoom: number;
  pan: { x: number; y: number };
  roiEnabled: boolean;
  roiBox: CropBox | null;
  videoTimestamp: number;
  renderedVideoUrl: string | null;

  jobs: JobRecord[];
  batchDrawerOpen: boolean;

  setActiveMedia: (media: MediaMetadata | null) => void;
  addMediaToLibrary: (media: MediaMetadata) => void;
  setConfig: (updater: (prev: PipelineConfig) => PipelineConfig, recordHistory?: boolean) => void;
  selectMethod: (method: EnhancementMethod) => void;
  selectLevel: (level: EnhancementLevel) => void;
  undo: () => void;
  redo: () => void;
  resetConfig: () => void;

  setViewerMode: (mode: ViewerMode) => void;
  setSplitPosition: (pos: number) => void;
  setZoom: (zoom: number) => void;
  setPan: (pan: { x: number; y: number }) => void;
  resetView: () => void;
  setRoiEnabled: (enabled: boolean) => void;
  setRoiBox: (box: CropBox | null) => void;
  setVideoTimestamp: (ts: number) => void;
  setRenderedVideoUrl: (url: string | null) => void;

  upsertJob: (job: JobRecord) => void;
  setBatchDrawerOpen: (open: boolean) => void;
}

const MAX_HISTORY = 30;

export const useStudioStore = create<StudioState>((set) => ({
  activeMedia: null,
  mediaLibrary: [],
  config: DEFAULT_PIPELINE_CONFIG,
  history: [],
  future: [],

  viewerMode: "split",
  splitPosition: 50,
  zoom: 1,
  pan: { x: 0, y: 0 },
  roiEnabled: false,
  roiBox: null,
  videoTimestamp: 0,
  renderedVideoUrl: null,

  jobs: [],
  batchDrawerOpen: false,

  setActiveMedia: (media) =>
    set((state) => ({
      activeMedia: media,
      renderedVideoUrl: null,
      videoTimestamp: 0,
      zoom: 1,
      pan: { x: 0, y: 0 },
      roiBox:
        media && media.media_type === "image"
          ? {
              x: Math.max(0, Math.floor(media.width / 2 - 256)),
              y: Math.max(0, Math.floor(media.height / 2 - 256)),
              width: Math.min(512, media.width),
              height: Math.min(512, media.height),
            }
          : null,
      config:
        media?.media_type === "video"
          ? {
              ...state.config,
              export: { ...state.config.export, format: "mp4" },
            }
          : state.config.export.format === "mp4"
            ? {
                ...state.config,
                export: { ...state.config.export, format: "png" },
              }
            : state.config,
    })),

  addMediaToLibrary: (media) =>
    set((state) => ({
      mediaLibrary: [
        media,
        ...state.mediaLibrary.filter((m) => m.media_id !== media.media_id),
      ],
    })),

  setConfig: (updater, recordHistory = true) =>
    set((state) => {
      const next = updater(state.config);
      if (!recordHistory) {
        return { config: next };
      }
      const nextHistory = [...state.history, state.config].slice(-MAX_HISTORY);
      return { config: next, history: nextHistory, future: [] };
    }),

  selectMethod: (method) =>
    set((state) => {
      const nextHistory = [...state.history, state.config].slice(-MAX_HISTORY);
      const next = applyPresetConfig(
        state.config,
        state.config.level === "custom" ? "balanced" : state.config.level,
        method
      );
      return { config: next, history: nextHistory, future: [] };
    }),

  selectLevel: (level) =>
    set((state) => {
      const nextHistory = [...state.history, state.config].slice(-MAX_HISTORY);
      const next = applyPresetConfig(state.config, level);
      return { config: next, history: nextHistory, future: [] };
    }),

  undo: () =>
    set((state) => {
      if (state.history.length === 0) return state;
      const previous = state.history[state.history.length - 1];
      return {
        config: previous,
        history: state.history.slice(0, -1),
        future: [state.config, ...state.future].slice(0, MAX_HISTORY),
      };
    }),

  redo: () =>
    set((state) => {
      if (state.future.length === 0) return state;
      const next = state.future[0];
      return {
        config: next,
        history: [...state.history, state.config].slice(-MAX_HISTORY),
        future: state.future.slice(1),
      };
    }),

  resetConfig: () =>
    set((state) => ({
      config: DEFAULT_PIPELINE_CONFIG,
      history: [...state.history, state.config].slice(-MAX_HISTORY),
      future: [],
    })),

  setViewerMode: (viewerMode) => set({ viewerMode }),
  setSplitPosition: (pos) =>
    set({ splitPosition: Math.max(0, Math.min(100, pos)) }),
  setZoom: (zoom) => set({ zoom: Math.max(0.25, Math.min(8, zoom)) }),
  setPan: (pan) => set({ pan }),
  resetView: () => set({ zoom: 1, pan: { x: 0, y: 0 } }),
  setRoiEnabled: (roiEnabled) => set({ roiEnabled }),
  setRoiBox: (roiBox) => set({ roiBox }),
  setVideoTimestamp: (videoTimestamp) => set({ videoTimestamp }),
  setRenderedVideoUrl: (renderedVideoUrl) => set({ renderedVideoUrl }),

  upsertJob: (job) =>
    set((state) => {
      const exists = state.jobs.some((j) => j.job_id === job.job_id);
      return {
        jobs: exists
          ? state.jobs.map((j) => (j.job_id === job.job_id ? job : j))
          : [job, ...state.jobs],
      };
    }),

  setBatchDrawerOpen: (batchDrawerOpen) => set({ batchDrawerOpen }),
}));
