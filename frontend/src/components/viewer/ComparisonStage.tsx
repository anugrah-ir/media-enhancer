"use client";

import React, { useRef, useState } from "react";
import { Loader2, ScanSearch } from "lucide-react";
import { SplitSliderView } from "@/components/viewer/SplitSliderView";
import { SideBySideView } from "@/components/viewer/SideBySideView";
import { useStudioStore } from "@/store/useStudioStore";

interface ComparisonStageProps {
  originalUrl: string;
  enhancedUrl: string | null;
  isLoading: boolean;
  processTimeMs: number;
}

export function ComparisonStage({
  originalUrl,
  enhancedUrl,
  isLoading,
  processTimeMs,
}: ComparisonStageProps) {
  const viewerMode = useStudioStore((s) => s.viewerMode);
  const splitPosition = useStudioStore((s) => s.splitPosition);
  const setSplitPosition = useStudioStore((s) => s.setSplitPosition);
  const zoom = useStudioStore((s) => s.zoom);
  const setZoom = useStudioStore((s) => s.setZoom);
  const pan = useStudioStore((s) => s.pan);
  const setPan = useStudioStore((s) => s.setPan);
  const roiEnabled = useStudioStore((s) => s.roiEnabled);
  const setRoiEnabled = useStudioStore((s) => s.setRoiEnabled);
  const activeMedia = useStudioStore((s) => s.activeMedia);

  const [holdingOriginal, setHoldingOriginal] = useState(false);
  const panningRef = useRef<{ startX: number; startY: number; origX: number; origY: number } | null>(
    null
  );

  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.12 : 0.89;
    setZoom(zoom * factor);
  };

  return (
    <div
      onWheel={handleWheel}
      onPointerDown={(e) => {
        if (viewerMode === "hold") {
          setHoldingOriginal(true);
        }
        panningRef.current = {
          startX: e.clientX,
          startY: e.clientY,
          origX: pan.x,
          origY: pan.y,
        };
      }}
      onPointerMove={(e) => {
        if (!panningRef.current) return;
        const dx = e.clientX - panningRef.current.startX;
        const dy = e.clientY - panningRef.current.startY;
        setPan({ x: panningRef.current.origX + dx, y: panningRef.current.origY + dy });
      }}
      onPointerUp={() => {
        panningRef.current = null;
        setHoldingOriginal(false);
      }}
      onPointerLeave={() => {
        panningRef.current = null;
        setHoldingOriginal(false);
      }}
      className="relative w-full h-full overflow-hidden bg-[#0f0f11] cursor-grab active:cursor-grabbing select-none"
    >
      {viewerMode === "split" && (
        <SplitSliderView
          originalUrl={originalUrl}
          enhancedUrl={enhancedUrl}
          splitPosition={splitPosition}
          onSplitChange={setSplitPosition}
          zoom={zoom}
          pan={pan}
        />
      )}

      {viewerMode === "side-by-side" && (
        <SideBySideView
          originalUrl={originalUrl}
          enhancedUrl={enhancedUrl}
          zoom={zoom}
          pan={pan}
        />
      )}

      {viewerMode === "hold" && (
        <div className="relative w-full h-full flex items-center justify-center">
          <img
            src={holdingOriginal ? originalUrl : enhancedUrl || originalUrl}
            alt={holdingOriginal ? "Original" : "Enhanced"}
            draggable={false}
            style={{
              transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
              transformOrigin: "center center",
            }}
            className="max-w-full max-h-full object-contain pointer-events-none"
          />
          <div className="pointer-events-none absolute top-3 left-3 rounded bg-black/70 px-2.5 py-1 text-[11px] font-medium text-zinc-200">
            {holdingOriginal ? "Showing Original (Release to Compare)" : "Hold Canvas for Original"}
          </div>
        </div>
      )}

      {/* Status & ROI HUD */}
      <div className="absolute bottom-3 left-3 flex items-center gap-2 z-30">
        {isLoading && (
          <div className="inline-flex items-center gap-1.5 rounded-full bg-zinc-900/90 border border-zinc-700 px-3 py-1 text-[11px] text-zinc-200 shadow-lg backdrop-blur">
            <Loader2 className="h-3 w-3 animate-spin text-blue-400" />
            Rendering preview...
          </div>
        )}
        {!isLoading && processTimeMs > 0 && (
          <div className="rounded-full bg-zinc-900/80 border border-zinc-800 px-2.5 py-1 text-[11px] font-mono text-zinc-400 backdrop-blur">
            {processTimeMs.toFixed(0)} ms
          </div>
        )}
        {activeMedia?.media_type === "image" && (
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setRoiEnabled(!roiEnabled);
            }}
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors ${
              roiEnabled
                ? "border-blue-500 bg-blue-600/20 text-blue-300"
                : "border-zinc-800 bg-zinc-900/80 text-zinc-400 hover:text-zinc-200"
            }`}
            title="Preview 1:1 512x512 full-resolution center patch (fast for AI modes)"
          >
            <ScanSearch className="h-3 w-3" />
            {roiEnabled ? "1:1 ROI Patch" : "Full Proxy"}
          </button>
        )}
      </div>
    </div>
  );
}
