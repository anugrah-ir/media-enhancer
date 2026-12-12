"use client";

import React from "react";
import { Archive, CheckCircle2, Download, Loader2, Play, X, XCircle } from "lucide-react";
import {
  API_BASE,
  cancelJob,
  createBatchJobs,
  resolveApiUrl,
  subscribeJobEvents,
} from "@/lib/api";
import { useStudioStore } from "@/store/useStudioStore";

export function BatchQueueDrawer() {
  const open = useStudioStore((s) => s.batchDrawerOpen);
  const setOpen = useStudioStore((s) => s.setBatchDrawerOpen);
  const jobs = useStudioStore((s) => s.jobs);
  const mediaLibrary = useStudioStore((s) => s.mediaLibrary);
  const config = useStudioStore((s) => s.config);
  const upsertJob = useStudioStore((s) => s.upsertJob);
  const setActiveMedia = useStudioStore((s) => s.setActiveMedia);

  if (!open) return null;

  const completedOutputIds = jobs
    .filter((j) => j.status === "completed" && j.output_id)
    .map((j) => j.output_id as string);

  const handleBatchProcessAll = async () => {
    if (mediaLibrary.length === 0) return;
    const created = await createBatchJobs(
      mediaLibrary.map((m) => m.media_id),
      config
    );
    for (const job of created) {
      upsertJob(job);
      subscribeJobEvents(job.job_id, (updated) => upsertJob(updated));
    }
  };

  const handleDownloadZip = async () => {
    if (completedOutputIds.length === 0) return;
    const res = await fetch(`${API_BASE}/api/jobs/batch/zip`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ output_ids: completedOutputIds }),
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "media_enhancer_batch.zip";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="fixed inset-y-0 right-0 z-50 w-96 border-l border-zinc-800 bg-[#16161a] shadow-2xl flex flex-col">
      <div className="flex items-center justify-between border-b border-zinc-800 px-4 py-3.5">
        <div>
          <h2 className="text-sm font-semibold text-white">Render Queue & Batch</h2>
          <p className="text-[11px] text-zinc-400">
            {mediaLibrary.length} media item(s) loaded
          </p>
        </div>
        <button
          type="button"
          onClick={() => setOpen(false)}
          className="rounded-md p-1 text-zinc-400 hover:bg-zinc-800 hover:text-white"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Batch Actions */}
      <div className="p-3 border-b border-zinc-800 flex items-center gap-2">
        <button
          type="button"
          disabled={mediaLibrary.length === 0}
          onClick={handleBatchProcessAll}
          className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-500 disabled:opacity-40"
        >
          <Play className="h-3.5 w-3.5" />
          Render All ({mediaLibrary.length})
        </button>
        <button
          type="button"
          disabled={completedOutputIds.length === 0}
          onClick={handleDownloadZip}
          className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-700 disabled:opacity-40"
        >
          <Archive className="h-3.5 w-3.5" />
          ZIP ({completedOutputIds.length})
        </button>
      </div>

      {/* Loaded Media Switcher */}
      {mediaLibrary.length > 1 && (
        <div className="p-3 border-b border-zinc-800 space-y-1.5">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
            Session Media
          </div>
          <div className="max-h-28 overflow-y-auto space-y-1">
            {mediaLibrary.map((m) => (
              <button
                key={m.media_id}
                type="button"
                onClick={() => setActiveMedia(m)}
                className="w-full flex items-center justify-between rounded px-2 py-1 text-left text-xs text-zinc-300 hover:bg-zinc-800"
              >
                <span className="truncate">{m.filename}</span>
                <span className="text-[10px] text-zinc-500 ml-2 shrink-0">
                  {m.media_type.toUpperCase()}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Jobs List */}
      <div className="flex-1 overflow-y-auto p-3 space-y-2.5">
        {jobs.length === 0 ? (
          <div className="text-center py-12 text-xs text-zinc-500">
            No render jobs queued yet.
          </div>
        ) : (
          jobs.map((job) => {
            const media = mediaLibrary.find((m) => m.media_id === job.media_id);
            const pct = Math.round((job.progress || 0) * 100);
            return (
              <div
                key={job.job_id}
                className="rounded-lg border border-zinc-800 bg-zinc-900/80 p-3 space-y-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-zinc-200 truncate">
                    {media?.filename ?? job.media_id}
                  </span>
                  {job.status === "running" || job.status === "queued" ? (
                    <button
                      type="button"
                      onClick={() => cancelJob(job.job_id)}
                      className="text-[11px] text-red-400 hover:text-red-300"
                    >
                      Cancel
                    </button>
                  ) : job.status === "completed" && job.download_url ? (
                    <a
                      href={resolveApiUrl(job.download_url)}
                      download
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-400 hover:text-emerald-300"
                    >
                      <Download className="h-3 w-3" /> Save
                    </a>
                  ) : null}
                </div>

                <div className="w-full h-1.5 rounded-full bg-zinc-800 overflow-hidden">
                  <div
                    className={`h-full transition-all ${
                      job.status === "failed"
                        ? "bg-red-500"
                        : job.status === "completed"
                          ? "bg-emerald-500"
                          : "bg-blue-500"
                    }`}
                    style={{ width: `${job.status === "completed" ? 100 : pct}%` }}
                  />
                </div>

                <div className="flex items-center justify-between text-[11px] text-zinc-400">
                  <span className="flex items-center gap-1 truncate">
                    {job.status === "running" && <Loader2 className="h-3 w-3 animate-spin text-blue-400" />}
                    {job.status === "completed" && <CheckCircle2 className="h-3 w-3 text-emerald-400" />}
                    {(job.status === "failed" || job.status === "cancelled") && (
                      <XCircle className="h-3 w-3 text-red-400" />
                    )}
                    {job.message || job.stage}
                  </span>
                  <span className="font-mono">{pct}%</span>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
