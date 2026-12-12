"use client";

import React, { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Pause, Play, Volume2, VolumeX } from "lucide-react";
import { ComparisonStage } from "@/components/viewer/ComparisonStage";
import { useStudioStore } from "@/store/useStudioStore";

interface VideoComparePlayerProps {
  originalFrameUrl: string;
  enhancedFrameUrl: string | null;
  originalVideoUrl: string;
  renderedVideoUrl: string | null;
  isLoading: boolean;
  processTimeMs: number;
}

export function VideoComparePlayer({
  originalFrameUrl,
  enhancedFrameUrl,
  originalVideoUrl,
  renderedVideoUrl,
  isLoading,
  processTimeMs,
}: VideoComparePlayerProps) {
  const activeMedia = useStudioStore((s) => s.activeMedia);
  const videoTimestamp = useStudioStore((s) => s.videoTimestamp);
  const setVideoTimestamp = useStudioStore((s) => s.setVideoTimestamp);
  const splitPosition = useStudioStore((s) => s.splitPosition);
  const setSplitPosition = useStudioStore((s) => s.setSplitPosition);

  const [mode, setMode] = useState<"frame" | "synced">("frame");
  const [playing, setPlaying] = useState(false);
  const [muted, setMuted] = useState(true);

  const origVidRef = useRef<HTMLVideoElement>(null);
  const enhVidRef = useRef<HTMLVideoElement>(null);

  const duration = activeMedia?.duration || 10;
  const fps = activeMedia?.fps || 30;
  const frameStep = 1 / fps;

  // Auto-switch to synced dual playback when a rendered video finishes
  useEffect(() => {
    if (renderedVideoUrl) {
      setMode("synced");
    }
  }, [renderedVideoUrl]);

  // Drift correction loop (<16ms) for synced dual video playback
  useEffect(() => {
    if (mode !== "synced" || !playing) return;
    let rafId = 0;
    const syncLoop = () => {
      const ov = origVidRef.current;
      const ev = enhVidRef.current;
      if (ov && ev) {
        if (Math.abs(ov.currentTime - ev.currentTime) > 0.016) {
          ev.currentTime = ov.currentTime;
        }
        setVideoTimestamp(ov.currentTime);
      }
      rafId = requestAnimationFrame(syncLoop);
    };
    rafId = requestAnimationFrame(syncLoop);
    return () => cancelAnimationFrame(rafId);
  }, [mode, playing, setVideoTimestamp]);

  const togglePlay = () => {
    const ov = origVidRef.current;
    const ev = enhVidRef.current;
    if (!ov || !ev) return;
    if (playing) {
      ov.pause();
      ev.pause();
      setPlaying(false);
    } else {
      ov.play();
      ev.play();
      setPlaying(true);
    }
  };

  return (
    <div className="flex flex-col w-full h-full">
      <div className="flex-1 relative min-h-0">
        {mode === "frame" || !renderedVideoUrl ? (
          <ComparisonStage
            originalUrl={originalFrameUrl}
            enhancedUrl={enhancedFrameUrl}
            isLoading={isLoading}
            processTimeMs={processTimeMs}
          />
        ) : (
          <div className="relative w-full h-full bg-[#0f0f11] flex items-center justify-center overflow-hidden">
            <video
              ref={enhVidRef}
              src={renderedVideoUrl}
              muted={muted}
              loop
              playsInline
              className="absolute inset-0 w-full h-full object-contain"
            />
            <video
              ref={origVidRef}
              src={originalVideoUrl}
              muted
              loop
              playsInline
              style={{ clipPath: `inset(0 ${100 - splitPosition}% 0 0)` }}
              className="absolute inset-0 w-full h-full object-contain"
            />
            <input
              type="range"
              min={0}
              max={100}
              value={splitPosition}
              onChange={(e) => setSplitPosition(parseFloat(e.target.value))}
              aria-label="Video split position"
              className="absolute bottom-3 left-1/2 -translate-x-1/2 w-64 z-30 accent-blue-500"
            />
          </div>
        )}
      </div>

      {/* Video Timeline Controls */}
      <div className="h-12 shrink-0 border-t border-zinc-800 bg-[#141418] px-4 flex items-center gap-3">
        {renderedVideoUrl && (
          <div className="flex items-center rounded bg-zinc-900 border border-zinc-800 p-0.5 text-[11px]">
            <button
              type="button"
              onClick={() => {
                setPlaying(false);
                setMode("frame");
              }}
              className={`px-2 py-0.5 rounded ${
                mode === "frame" ? "bg-zinc-700 text-white" : "text-zinc-400"
              }`}
            >
              Frame Preview
            </button>
            <button
              type="button"
              onClick={() => setMode("synced")}
              className={`px-2 py-0.5 rounded ${
                mode === "synced" ? "bg-zinc-700 text-white" : "text-zinc-400"
              }`}
            >
              Synced Video
            </button>
          </div>
        )}

        {mode === "synced" && renderedVideoUrl ? (
          <>
            <button
              type="button"
              onClick={togglePlay}
              className="rounded-md p-1.5 bg-zinc-800 text-zinc-200 hover:bg-zinc-700"
            >
              {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            </button>
            <button
              type="button"
              onClick={() => setMuted((m) => !m)}
              className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-white"
            >
              {muted ? <VolumeX className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
            </button>
          </>
        ) : (
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setVideoTimestamp(Math.max(0, videoTimestamp - frameStep))}
              title="-1 Frame"
              className="rounded p-1 text-zinc-400 hover:bg-zinc-800 hover:text-white"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => setVideoTimestamp(Math.min(duration, videoTimestamp + frameStep))}
              title="+1 Frame"
              className="rounded p-1 text-zinc-400 hover:bg-zinc-800 hover:text-white"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        )}

        <input
          type="range"
          min={0}
          max={duration}
          step={frameStep}
          value={videoTimestamp}
          onChange={(e) => {
            const t = parseFloat(e.target.value);
            setVideoTimestamp(t);
            if (origVidRef.current) origVidRef.current.currentTime = t;
            if (enhVidRef.current) enhVidRef.current.currentTime = t;
          }}
          className="flex-1 h-1.5 bg-zinc-800 rounded-lg appearance-none cursor-pointer accent-blue-500"
        />

        <span className="font-mono text-[11px] text-zinc-400 shrink-0">
          {videoTimestamp.toFixed(2)}s / {duration.toFixed(2)}s
        </span>
      </div>
    </div>
  );
}
