"use client";

import React, { useCallback, useRef } from "react";
import { MoveHorizontal } from "lucide-react";

interface SplitSliderViewProps {
  originalUrl: string;
  enhancedUrl: string | null;
  splitPosition: number;
  onSplitChange: (pos: number) => void;
  zoom: number;
  pan: { x: number; y: number };
}

export function SplitSliderView({
  originalUrl,
  enhancedUrl,
  splitPosition,
  onSplitChange,
  zoom,
  pan,
}: SplitSliderViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const draggingRef = useRef(false);

  const updateFromClientX = useCallback(
    (clientX: number) => {
      const el = containerRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const pct = ((clientX - rect.left) / rect.width) * 100;
      onSplitChange(Math.max(0, Math.min(100, pct)));
    },
    [onSplitChange]
  );

  const transformStyle: React.CSSProperties = {
    transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
    transformOrigin: "center center",
  };

  return (
    <div
      ref={containerRef}
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") onSplitChange(Math.max(0, splitPosition - 2));
        if (e.key === "ArrowRight") onSplitChange(Math.min(100, splitPosition + 2));
      }}
      onPointerMove={(e) => {
        if (draggingRef.current) updateFromClientX(e.clientX);
      }}
      onPointerUp={() => {
        draggingRef.current = false;
      }}
      className="relative w-full h-full overflow-hidden select-none outline-none"
    >
      {/* Enhanced (full layer underneath) */}
      <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
        <img
          src={enhancedUrl || originalUrl}
          alt="Enhanced"
          draggable={false}
          style={transformStyle}
          className="max-w-full max-h-full object-contain"
        />
      </div>

      {/* Original (clipped to left of splitPosition) */}
      <div
        className="absolute inset-0 flex items-center justify-center pointer-events-none"
        style={{ clipPath: `inset(0 ${100 - splitPosition}% 0 0)` }}
      >
        <img
          src={originalUrl}
          alt="Original"
          draggable={false}
          style={transformStyle}
          className="max-w-full max-h-full object-contain"
        />
      </div>

      {/* Labels */}
      <div className="pointer-events-none absolute top-3 left-3 rounded bg-black/60 px-2 py-0.5 text-[11px] font-medium text-zinc-200 backdrop-blur">
        Original
      </div>
      <div className="pointer-events-none absolute top-3 right-3 rounded bg-blue-600/80 px-2 py-0.5 text-[11px] font-medium text-white backdrop-blur">
        Enhanced
      </div>

      {/* Draggable curtain handle */}
      <div
        role="slider"
        aria-label="Comparison split slider"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(splitPosition)}
        onPointerDown={(e) => {
          e.stopPropagation();
          draggingRef.current = true;
          (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
          updateFromClientX(e.clientX);
        }}
        onPointerMove={(e) => {
          if (draggingRef.current) {
            e.stopPropagation();
            updateFromClientX(e.clientX);
          }
        }}
        onPointerUp={(e) => {
          draggingRef.current = false;
          e.stopPropagation();
        }}
        style={{ left: `${splitPosition}%` }}
        className="absolute inset-y-0 -translate-x-1/2 w-6 flex items-center justify-center cursor-ew-resize z-20"
      >
        <div className="h-full w-0.5 bg-white/80 shadow-[0_0_8px_rgba(0,0,0,0.8)]" />
        <div className="absolute flex h-8 w-8 items-center justify-center rounded-full border border-white/80 bg-zinc-900/90 text-white shadow-lg">
          <MoveHorizontal className="h-4 w-4" />
        </div>
      </div>
    </div>
  );
}
