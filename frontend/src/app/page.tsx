"use client";

import React, { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Columns2,
  Download,
  Eye,
  ListChecks,
  Redo2,
  RotateCcw,
  SplitSquareHorizontal,
  Undo2,
} from "lucide-react";
import { ExportDialog } from "@/components/inspector/ExportDialog";
import { FilterPresetGrid } from "@/components/inspector/FilterPresetGrid";
import { FineControlsAccordion } from "@/components/inspector/FineControlsAccordion";
import { LevelSelector } from "@/components/inspector/LevelSelector";
import { MethodSelector } from "@/components/inspector/MethodSelector";
import { MediaDropzone } from "@/components/upload/MediaDropzone";
import { ComparisonStage } from "@/components/viewer/ComparisonStage";
import { VideoComparePlayer } from "@/components/viewer/VideoComparePlayer";
import { ModelStatusBanner } from "@/components/jobs/ModelStatusBanner";
import { BatchQueueDrawer } from "@/components/jobs/BatchQueueDrawer";
import { fetchCapabilities, fetchPreview, resolveApiUrl } from "@/lib/api";
import { useStudioStore, type ViewerMode } from "@/store/useStudioStore";
import { cn } from "@/lib/utils";

export default function StudioPage() {
  const activeMedia = useStudioStore((s) => s.activeMedia);
  const config = useStudioStore((s) => s.config);
  const history = useStudioStore((s) => s.history);
  const future = useStudioStore((s) => s.future);
  const undo = useStudioStore((s) => s.undo);
  const redo = useStudioStore((s) => s.redo);
  const resetConfig = useStudioStore((s) => s.resetConfig);

  const viewerMode = useStudioStore((s) => s.viewerMode);
  const setViewerMode = useStudioStore((s) => s.setViewerMode);
  const zoom = useStudioStore((s) => s.zoom);
  const setZoom = useStudioStore((s) => s.setZoom);
  const resetView = useStudioStore((s) => s.resetView);

  const roiEnabled = useStudioStore((s) => s.roiEnabled);
  const roiBox = useStudioStore((s) => s.roiBox);
  const videoTimestamp = useStudioStore((s) => s.videoTimestamp);
  const renderedVideoUrl = useStudioStore((s) => s.renderedVideoUrl);
  const jobs = useStudioStore((s) => s.jobs);
  const setBatchDrawerOpen = useStudioStore((s) => s.setBatchDrawerOpen);

  const [enhancedUrl, setEnhancedUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [processTimeMs, setProcessTimeMs] = useState(0);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [exportOpen, setExportOpen] = useState(false);

  const prevBlobRef = useRef<string | null>(null);

  const { data: capabilities } = useQuery({
    queryKey: ["capabilities"],
    queryFn: fetchCapabilities,
  });

  // Debounced (200ms) preview fetch without unmounting/flashing previous frame
  useEffect(() => {
    if (!activeMedia) {
      setEnhancedUrl(null);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setPreviewLoading(true);
      setErrorBanner(null);
      try {
        const res = await fetchPreview(activeMedia.media_id, config, {
          cropBox: roiEnabled && activeMedia.media_type === "image" ? roiBox : null,
          timestamp: activeMedia.media_type === "video" ? videoTimestamp : null,
          signal: controller.signal,
        });
        if (prevBlobRef.current) {
          URL.revokeObjectURL(prevBlobRef.current);
        }
        prevBlobRef.current = res.blobUrl;
        setEnhancedUrl(res.blobUrl);
        setProcessTimeMs(res.processTimeMs);
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setErrorBanner(err instanceof Error ? err.message : "Preview failed");
        }
      } finally {
        setPreviewLoading(false);
      }
    }, 200);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [activeMedia, config, roiEnabled, roiBox, videoTimestamp]);

  const originalDisplayUrl = activeMedia
    ? activeMedia.media_type === "video"
      ? resolveApiUrl(`/api/media/${activeMedia.media_id}/frame?timestamp=${videoTimestamp}`)
      : resolveApiUrl(activeMedia.proxy_url)
    : "";

  const viewModes: Array<{
    id: ViewerMode;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
  }> = [
    { id: "split", label: "Split", icon: SplitSquareHorizontal },
    { id: "side-by-side", label: "Side-by-Side", icon: Columns2 },
    { id: "hold", label: "Hold Original", icon: Eye },
  ];

  return (
    <div className="flex flex-col h-screen bg-[#0f0f11] text-zinc-100">
      {/* Top Bar */}
      <header className="h-13 shrink-0 border-b border-zinc-800/90 bg-[#141418] px-4 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <div className="h-6 w-6 rounded-md bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center text-xs font-bold text-white">
              ME
            </div>
            <span className="text-sm font-semibold tracking-tight text-white">
              Media Enhancer
            </span>
          </div>
          <div className="h-4 w-px bg-zinc-800" />
          <MediaDropzone compact onError={setErrorBanner} />
          {activeMedia && (
            <span className="hidden md:inline-block text-xs text-zinc-400 truncate max-w-[200px]">
              {activeMedia.filename} ({activeMedia.width}×{activeMedia.height})
            </span>
          )}
        </div>

        {/* View Mode & Zoom */}
        <div className="flex items-center gap-2">
          <div className="flex items-center rounded-lg bg-zinc-900 border border-zinc-800 p-0.5">
            {viewModes.map((vm) => {
              const Icon = vm.icon;
              return (
                <button
                  key={vm.id}
                  type="button"
                  onClick={() => setViewerMode(vm.id)}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors",
                    viewerMode === vm.id
                      ? "bg-zinc-700 text-white"
                      : "text-zinc-400 hover:text-zinc-200"
                  )}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">{vm.label}</span>
                </button>
              );
            })}
          </div>

          <div className="hidden sm:flex items-center rounded-lg bg-zinc-900 border border-zinc-800 p-0.5 text-xs">
            <button
              type="button"
              onClick={resetView}
              className="px-2 py-1 rounded text-zinc-300 hover:bg-zinc-800"
            >
              Fit
            </button>
            <button
              type="button"
              onClick={() => setZoom(1)}
              className={cn(
                "px-2 py-1 rounded",
                Math.abs(zoom - 1) < 0.05 ? "bg-zinc-700 text-white" : "text-zinc-400 hover:text-zinc-200"
              )}
            >
              100%
            </button>
            <button
              type="button"
              onClick={() => setZoom(2)}
              className={cn(
                "px-2 py-1 rounded",
                Math.abs(zoom - 2) < 0.05 ? "bg-zinc-700 text-white" : "text-zinc-400 hover:text-zinc-200"
              )}
            >
              200%
            </button>
          </div>
        </div>

        {/* History, Queue & Export */}
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={history.length === 0}
            onClick={undo}
            title="Undo"
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-white disabled:opacity-30"
          >
            <Undo2 className="h-4 w-4" />
          </button>
          <button
            type="button"
            disabled={future.length === 0}
            onClick={redo}
            title="Redo"
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-white disabled:opacity-30"
          >
            <Redo2 className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={resetConfig}
            title="Reset all adjustments"
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-white"
          >
            <RotateCcw className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setBatchDrawerOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-800/80 px-2.5 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-700"
          >
            <ListChecks className="h-3.5 w-3.5" />
            Queue{jobs.length > 0 ? ` (${jobs.length})` : ""}
          </button>
          <button
            type="button"
            disabled={!activeMedia}
            onClick={() => setExportOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-500 disabled:opacity-40"
          >
            <Download className="h-3.5 w-3.5" />
            Export
          </button>
        </div>
      </header>

      {errorBanner && (
        <div className="bg-red-950/80 border-b border-red-800 px-4 py-1.5 text-xs text-red-200 flex items-center justify-between">
          <span>{errorBanner}</span>
          <button
            type="button"
            onClick={() => setErrorBanner(null)}
            className="text-red-300 hover:text-white underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main Workspace */}
      <div className="flex-1 flex min-h-0">
        {/* Center Canvas */}
        <main className="flex-1 relative flex items-center justify-center bg-[#0f0f11] min-w-0">
          {!activeMedia ? (
            <div className="p-6 flex items-center justify-center w-full">
              <MediaDropzone onError={setErrorBanner} />
            </div>
          ) : activeMedia.media_type === "video" ? (
            <VideoComparePlayer
              originalFrameUrl={originalDisplayUrl}
              enhancedFrameUrl={enhancedUrl}
              originalVideoUrl={resolveApiUrl(activeMedia.proxy_url)}
              renderedVideoUrl={renderedVideoUrl}
              isLoading={previewLoading}
              processTimeMs={processTimeMs}
            />
          ) : (
            <ComparisonStage
              originalUrl={originalDisplayUrl}
              enhancedUrl={enhancedUrl}
              isLoading={previewLoading}
              processTimeMs={processTimeMs}
            />
          )}
        </main>

        {/* Right Inspector */}
        <aside className="w-80 lg:w-96 shrink-0 border-l border-zinc-800/90 bg-[#16161a] flex flex-col min-h-0">
          <div className="flex-1 overflow-y-auto p-4 space-y-5">
            {capabilities && !capabilities.ffmpeg_available && activeMedia?.media_type === "video" && (
              <div className="rounded-lg border border-amber-700/60 bg-amber-950/40 p-2.5 text-[11px] text-amber-200">
                {capabilities.ffmpeg_install_hint}
              </div>
            )}
            <MethodSelector />
            <ModelStatusBanner capabilities={capabilities} />
            <LevelSelector />
            <FilterPresetGrid luts={capabilities?.luts} />
            <FineControlsAccordion />
          </div>
        </aside>
      </div>

      <BatchQueueDrawer />
      <ExportDialog open={exportOpen} onClose={() => setExportOpen(false)} />
    </div>
  );
}
