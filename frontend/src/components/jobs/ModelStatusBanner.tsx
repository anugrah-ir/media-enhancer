"use client";

import React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Cloud, Cpu, Download, Loader2 } from "lucide-react";
import { downloadModel, fetchModels } from "@/lib/api";
import { useStudioStore } from "@/store/useStudioStore";
import type { SystemCapabilities } from "@/types/pipeline";

export function ModelStatusBanner({
  capabilities,
}: {
  capabilities?: SystemCapabilities;
}) {
  const method = useStudioStore((s) => s.config.method);
  const queryClient = useQueryClient();

  const { data: models } = useQuery({
    queryKey: ["ai-models"],
    queryFn: fetchModels,
    refetchInterval: (query) => {
      const list = query.state.data;
      return list?.some((m) => m.downloading) ? 1000 : false;
    },
  });

  if (method === "classical") return null;

  const dev = capabilities?.device;

  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900/70 p-3 space-y-2.5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5 text-xs font-medium text-zinc-200">
          <Cpu className="h-3.5 w-3.5 text-blue-400" />
          <span>{dev ? `${dev.backend.toUpperCase()} · ${dev.name}` : "Detecting hardware..."}</span>
        </div>
        {dev?.cloud_configured && (
          <span className="inline-flex items-center gap-1 rounded bg-emerald-950/60 border border-emerald-800/60 px-1.5 py-0.5 text-[10px] text-emerald-300">
            <Cloud className="h-2.5 w-2.5" /> Cloud Ready
          </span>
        )}
      </div>

      {models && models.length > 0 && (
        <div className="space-y-1.5">
          {models.map((m) => (
            <div
              key={m.name}
              className="flex items-center justify-between gap-2 text-[11px] text-zinc-400"
            >
              <span className="truncate">{m.display_name}</span>
              {m.downloaded ? (
                <span className="inline-flex items-center gap-1 text-emerald-400 shrink-0">
                  <CheckCircle2 className="h-3 w-3" /> Ready
                </span>
              ) : m.downloading ? (
                <span className="inline-flex items-center gap-1 text-blue-400 shrink-0">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  {Math.round(m.download_progress * 100)}%
                </span>
              ) : (
                <button
                  type="button"
                  onClick={async () => {
                    await downloadModel(m.name);
                    queryClient.invalidateQueries({ queryKey: ["ai-models"] });
                  }}
                  className="inline-flex items-center gap-1 rounded bg-zinc-800 hover:bg-zinc-700 px-2 py-0.5 text-[10px] text-zinc-200 shrink-0"
                >
                  <Download className="h-2.5 w-2.5" />
                  {m.size_mb} MB
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
