"use client";

import React from "react";
import { Cpu, Layers, Sparkles } from "lucide-react";
import { useStudioStore } from "@/store/useStudioStore";
import type { EnhancementMethod } from "@/types/pipeline";
import { cn } from "@/lib/utils";

const METHODS: Array<{
  id: EnhancementMethod;
  label: string;
  desc: string;
  tier: string;
  tierClass: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  {
    id: "classical",
    label: "Classical",
    desc: "Deterministic CV",
    tier: "Basic",
    tierClass: "bg-zinc-800 text-zinc-400 border-zinc-700/60",
    icon: Cpu,
  },
  {
    id: "ai",
    label: "AI-Powered",
    desc: "Deep Restoration",
    tier: "High",
    tierClass: "bg-blue-500/15 text-blue-300 border-blue-500/30",
    icon: Sparkles,
  },
  {
    id: "hybrid",
    label: "Hybrid",
    desc: "AI + Optical LUT",
    tier: "Best",
    tierClass: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    icon: Layers,
  },
];

export function MethodSelector() {
  const method = useStudioStore((s) => s.config.method);
  const selectMethod = useStudioStore((s) => s.selectMethod);

  return (
    <div className="space-y-2">
      <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
        Enhancement Method
      </div>
      <div className="grid grid-cols-3 gap-1.5">
        {METHODS.map((m) => {
          const Icon = m.icon;
          const active = method === m.id;
          return (
            <button
              key={m.id}
              type="button"
              onClick={() => selectMethod(m.id)}
              className={cn(
                "relative flex flex-col items-center justify-center rounded-lg border px-2 pt-2.5 pb-2 text-center transition-all",
                active
                  ? "border-blue-500 bg-blue-600/15 text-white shadow-sm"
                  : "border-zinc-800 bg-zinc-900/60 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
              )}
            >
              <span
                className={cn(
                  "mb-1.5 rounded-full border px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wider leading-tight",
                  m.tierClass
                )}
              >
                {m.tier}
              </span>
              <Icon className={cn("h-4 w-4 mb-1", active ? "text-blue-400" : "text-zinc-500")} />
              <span className="text-xs font-medium leading-tight">{m.label}</span>
              <span className="text-[10px] text-zinc-500 leading-tight mt-0.5">{m.desc}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
