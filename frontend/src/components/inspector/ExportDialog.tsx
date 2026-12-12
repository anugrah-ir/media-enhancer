"use client";

import React, { useState } from "react";
import { Download, Loader2 } from "lucide-react";
import { ModalDialog, SliderRow } from "@/components/ui/StudioPrimitives";
import { createRenderJob, renderFullImage, resolveApiUrl, subscribeJobEvents } from "@/lib/api";
import { useStudioStore } from "@/store/useStudioStore";
import type { ExportFormat, VideoCodec } from "@/types/pipeline";

interface ExportDialogProps {
  open: boolean;
  onClose: () => void;
}

export function ExportDialog({ open, onClose }: ExportDialogProps) {
  const activeMedia = useStudioStore((s) => s.activeMedia);
  const config = useStudioStore((s) => s.config);
  const setConfig = useStudioStore((s) => s.setConfig);
  const upsertJob = useStudioStore((s) => s.upsertJob);
  const setBatchDrawerOpen = useStudioStore((s) => s.setBatchDrawerOpen);
  const setRenderedVideoUrl = useStudioStore((s) => s.setRenderedVideoUrl);

  const [rendering, setRendering] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [downloadResult, setDownloadResult] = useState<{
    url: string;
    filename: string;
    meta: string;
  } | null>(null);

  if (!activeMedia) return null;
  const isVideo = activeMedia.media_type === "video";
  const needsAsyncJob = isVideo || config.method !== "classical";

  const handleRender = async () => {
    setRendering(true);
    setError(null);
    setDownloadResult(null);
    try {
      if (needsAsyncJob) {
        const job = await createRenderJob(activeMedia.media_id, config);
        upsertJob(job);
        setBatchDrawerOpen(true);
        subscribeJobEvents(job.job_id, (updated) => {
          upsertJob(updated);
          if (updated.status === "completed" && updated.download_url) {
            if (isVideo) {
              setRenderedVideoUrl(resolveApiUrl(updated.download_url));
            }
          }
        });
        onClose();
      } else {
        const res = await renderFullImage(activeMedia.media_id, config);
        setDownloadResult({
          url: resolveApiUrl(res.download_url),
          filename: res.filename,
          meta: `${res.width}x${res.height} ${res.format} (${res.process_time_ms} ms)`,
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed");
    } finally {
      setRendering(false);
    }
  };

  return (
    <ModalDialog open={open} onClose={onClose} title="Export Enhanced Media">
      <div className="space-y-4">
        <div className="rounded-lg bg-zinc-900/90 border border-zinc-800 px-3 py-2 text-xs text-zinc-300">
          <div className="font-medium text-white truncate">{activeMedia.filename}</div>
          <div className="text-zinc-400 mt-0.5">
            Source: {activeMedia.width}×{activeMedia.height} {activeMedia.format}
            {config.ai.upscale_factor > 1 && config.method !== "classical"
              ? ` → ${activeMedia.width * config.ai.upscale_factor}×${activeMedia.height * config.ai.upscale_factor}`
              : ""}
          </div>
        </div>

        {!isVideo ? (
          <div className="space-y-3">
            <div className="space-y-1">
              <label className="text-xs text-zinc-300">Output Format</label>
              <select
                value={config.export.format === "mp4" ? "png" : config.export.format}
                onChange={(e) =>
                  setConfig((p) => ({
                    ...p,
                    export: { ...p.export, format: e.target.value as ExportFormat },
                  }))
                }
                className="w-full rounded-md border border-zinc-800 bg-zinc-900 px-2.5 py-2 text-xs text-zinc-200"
              >
                <option value="png">PNG (Lossless)</option>
                <option value="jpg">JPEG (Compact)</option>
                <option value="webp">WebP (Modern)</option>
              </select>
            </div>

            {config.export.format !== "png" && (
              <SliderRow
                label="Encoding Quality"
                value={config.export.quality}
                min={50}
                max={100}
                step={1}
                defaultValue={92}
                unit="%"
                onChange={(v) =>
                  setConfig((p) => ({
                    ...p,
                    export: { ...p.export, quality: Math.round(v) },
                  }))
                }
              />
            )}
          </div>
        ) : (
          <div className="space-y-3">
            <div className="space-y-1">
              <label className="text-xs text-zinc-300">Video Codec</label>
              <select
                value={config.export.video_codec}
                onChange={(e) =>
                  setConfig((p) => ({
                    ...p,
                    export: { ...p.export, format: "mp4", video_codec: e.target.value as VideoCodec },
                  }))
                }
                className="w-full rounded-md border border-zinc-800 bg-zinc-900 px-2.5 py-2 text-xs text-zinc-200"
              >
                <option value="h264">MP4 H.264 (Universal Compatibility)</option>
                <option value="h265">MP4 H.265 / HEVC (High Efficiency)</option>
              </select>
            </div>
            <SliderRow
              label="Video Quality"
              value={config.export.quality}
              min={50}
              max={100}
              step={1}
              defaultValue={92}
              unit="%"
              onChange={(v) =>
                setConfig((p) => ({
                  ...p,
                  export: { ...p.export, quality: Math.round(v) },
                }))
              }
            />
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-red-800/70 bg-red-950/40 px-3 py-2 text-xs text-red-300">
            {error}
          </div>
        )}

        {downloadResult && (
          <div className="rounded-lg border border-emerald-800/70 bg-emerald-950/30 p-3 flex items-center justify-between gap-3">
            <div className="text-xs">
              <div className="font-medium text-emerald-200">{downloadResult.filename}</div>
              <div className="text-emerald-400/80">{downloadResult.meta}</div>
            </div>
            <a
              href={downloadResult.url}
              download={downloadResult.filename}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500"
            >
              <Download className="h-3.5 w-3.5" />
              Save
            </a>
          </div>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-zinc-700 px-3.5 py-2 text-xs font-medium text-zinc-300 hover:bg-zinc-800"
          >
            Close
          </button>
          <button
            type="button"
            disabled={rendering}
            onClick={handleRender}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
          >
            {rendering && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            {needsAsyncJob ? "Queue Full Render" : "Render & Export"}
          </button>
        </div>
      </div>
    </ModalDialog>
  );
}
