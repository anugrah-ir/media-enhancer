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
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: "classical", label: "Classical", desc: "Deterministic CV", icon: Cpu },
  { id: "hybrid", label: "Hybrid", desc: "AI + Optical LUT", icon: Layers },
  { id: "ai", label: "AI-Powered", desc: "Deep Restoration", icon: Sparkles },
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
                "flex flex-col items-center justify-center rounded-lg border px-2 py-2 text-center transition-all",
                active
                  ? "border-blue-500 bg-blue-600/15 text-white shadow-sm"
                  : "border-zinc-800 bg-zinc-900/60 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
              )}
            >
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
