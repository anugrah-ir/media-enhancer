"use client";

import React from "react";
import { SliderRow } from "@/components/ui/StudioPrimitives";
import { useStudioStore } from "@/store/useStudioStore";
import { cn } from "@/lib/utils";

interface LutItem {
  id: string;
  name: string;
  description: string;
}

const DEFAULT_LUTS: LutItem[] = [
  { id: "modern_neutral", name: "Modern Neutral", description: "Balanced CMOS contrast" },
  { id: "daylight_crisp", name: "Daylight Crisp", description: "Punchy sky & greens" },
  { id: "warm_cinema", name: "Warm Cinema", description: "Golden highlights" },
  { id: "vivid_modern", name: "Vivid Modern", description: "Smartphone HDR pop" },
  { id: "vintage_faithful", name: "Vintage Faithful", description: "Preserves film palette" },
];

const SWATCH_GRADIENTS: Record<string, string> = {
  modern_neutral: "from-zinc-600 via-slate-500 to-zinc-300",
  daylight_crisp: "from-sky-600 via-emerald-500 to-amber-300",
  warm_cinema: "from-amber-700 via-orange-500 to-yellow-200",
  vivid_modern: "from-indigo-600 via-pink-500 to-amber-400",
  vintage_faithful: "from-stone-600 via-amber-700 to-stone-300",
};

export function FilterPresetGrid({ luts }: { luts?: LutItem[] }) {
  const activeLut = useStudioStore((s) => s.config.color.camera_profile_lut);
  const lutStrength = useStudioStore((s) => s.config.color.lut_strength);
  const setConfig = useStudioStore((s) => s.setConfig);

  const items = luts && luts.length > 0 ? luts : DEFAULT_LUTS;

  return (
    <div className="space-y-2.5">
      <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
        Camera Profile / LUT
      </div>
      <div className="grid grid-cols-3 gap-1.5">
        <button
          type="button"
          onClick={() =>
            setConfig((prev) => ({
              ...prev,
              level: "custom",
              color: { ...prev.color, camera_profile_lut: null },
            }))
          }
          className={cn(
            "rounded-lg border p-2 text-left transition-all",
            !activeLut
              ? "border-blue-500 bg-blue-600/15"
              : "border-zinc-800 bg-zinc-900/60 hover:border-zinc-700"
          )}
        >
          <div className="h-4 w-full rounded bg-zinc-800 mb-1.5" />
          <div className="text-[11px] font-medium text-zinc-200 truncate">None</div>
        </button>

        {items.map((lut) => {
          const selected = activeLut === lut.id;
          return (
            <button
              key={lut.id}
              type="button"
              title={lut.description}
              onClick={() =>
                setConfig((prev) => ({
                  ...prev,
                  level: "custom",
                  color: { ...prev.color, camera_profile_lut: lut.id },
                }))
              }
              className={cn(
                "rounded-lg border p-2 text-left transition-all",
                selected
                  ? "border-blue-500 bg-blue-600/15"
                  : "border-zinc-800 bg-zinc-900/60 hover:border-zinc-700"
              )}
            >
              <div
                className={cn(
                  "h-4 w-full rounded bg-gradient-to-r mb-1.5",
                  SWATCH_GRADIENTS[lut.id] ?? "from-zinc-600 to-zinc-300"
                )}
              />
              <div className="text-[11px] font-medium text-zinc-200 truncate">{lut.name}</div>
            </button>
          );
        })}
      </div>

      {activeLut && (
        <SliderRow
          label="LUT Intensity"
          value={lutStrength}
          min={0}
          max={1}
          step={0.05}
          defaultValue={0.8}
          onChange={(v) =>
            setConfig((prev) => ({
              ...prev,
              level: "custom",
              color: { ...prev.color, lut_strength: v },
            }))
          }
        />
      )}
    </div>
  );
}
