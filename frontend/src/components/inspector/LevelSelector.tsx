"use client";

import React from "react";
import { useStudioStore } from "@/store/useStudioStore";
import type { EnhancementLevel } from "@/types/pipeline";
import { cn } from "@/lib/utils";

const LEVELS: Array<{ id: EnhancementLevel; label: string }> = [
  { id: "light", label: "Light" },
  { id: "balanced", label: "Balanced" },
  { id: "ultra", label: "Ultra" },
  { id: "custom", label: "Custom" },
];

export function LevelSelector() {
  const level = useStudioStore((s) => s.config.level);
  const selectLevel = useStudioStore((s) => s.selectLevel);

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
          Enhancement Level
        </span>
      </div>
      <div className="grid grid-cols-4 rounded-lg bg-zinc-900 p-1 border border-zinc-800">
        {LEVELS.map((l) => {
          const active = level === l.id;
          return (
            <button
              key={l.id}
              type="button"
              onClick={() => selectLevel(l.id)}
              className={cn(
                "rounded-md py-1.5 text-xs font-medium transition-colors",
                active
                  ? "bg-zinc-700 text-white shadow-sm"
                  : "text-zinc-400 hover:text-zinc-200"
              )}
            >
              {l.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}
