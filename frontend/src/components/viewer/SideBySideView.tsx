"use client";

import React from "react";

interface SideBySideViewProps {
  originalUrl: string;
  enhancedUrl: string | null;
  zoom: number;
  pan: { x: number; y: number };
}

export function SideBySideView({
  originalUrl,
  enhancedUrl,
  zoom,
  pan,
}: SideBySideViewProps) {
  const transformStyle: React.CSSProperties = {
    transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
    transformOrigin: "center center",
  };

  return (
    <div className="grid grid-cols-2 gap-1 w-full h-full bg-zinc-950">
      <div className="relative overflow-hidden flex items-center justify-center bg-[#0f0f11]">
        <img
          src={originalUrl}
          alt="Original"
          draggable={false}
          style={transformStyle}
          className="max-w-full max-h-full object-contain pointer-events-none"
        />
        <span className="pointer-events-none absolute top-3 left-3 rounded bg-black/60 px-2 py-0.5 text-[11px] font-medium text-zinc-200">
          Original
        </span>
      </div>
      <div className="relative overflow-hidden flex items-center justify-center bg-[#0f0f11]">
        <img
          src={enhancedUrl || originalUrl}
          alt="Enhanced"
          draggable={false}
          style={transformStyle}
          className="max-w-full max-h-full object-contain pointer-events-none"
        />
        <span className="pointer-events-none absolute top-3 left-3 rounded bg-blue-600/80 px-2 py-0.5 text-[11px] font-medium text-white">
          Enhanced
        </span>
      </div>
    </div>
  );
}
