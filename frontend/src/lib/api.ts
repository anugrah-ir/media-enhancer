import type {
  AIModelInfo,
  CropBox,
  JobRecord,
  MediaMetadata,
  PipelineConfig,
  SystemCapabilities,
} from "@/types/pipeline";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";

export function resolveApiUrl(path: string): string {
  if (path.startsWith("http://") || path.startsWith("https://") || path.startsWith("blob:")) {
    return path;
  }
  return `${API_BASE}${path}`;
}

export async function fetchCapabilities(): Promise<SystemCapabilities> {
  const res = await fetch(`${API_BASE}/api/system/capabilities`);
  if (!res.ok) throw new Error("Failed to fetch system capabilities");
  return res.json();
}

export async function uploadMedia(file: File): Promise<{ media: MediaMetadata; warnings: string[] }> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/media/upload`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Upload failed" }));
    throw new Error(err.detail || "Upload failed");
  }
  return res.json();
}

export async function fetchPreview(
  mediaId: string,
  config: PipelineConfig,
  options?: { cropBox?: CropBox | null; timestamp?: number | null; signal?: AbortSignal }
): Promise<{ blobUrl: string; processTimeMs: number }> {
  const res = await fetch(`${API_BASE}/api/enhance/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      media_id: mediaId,
      config,
      crop_box: options?.cropBox ?? null,
      timestamp: options?.timestamp ?? null,
    }),
    signal: options?.signal,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Preview failed" }));
    throw new Error(err.detail || "Preview failed");
  }
  const timeHeader = res.headers.get("X-Process-Time-Ms");
  const blob = await res.blob();
  return {
    blobUrl: URL.createObjectURL(blob),
    processTimeMs: timeHeader ? parseFloat(timeHeader) : 0,
  };
}

export async function renderFullImage(
  mediaId: string,
  config: PipelineConfig
): Promise<{
  output_id: string;
  download_url: string;
  filename: string;
  format: string;
  width: number;
  height: number;
  process_time_ms: number;
}> {
  const res = await fetch(`${API_BASE}/api/enhance/render`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ media_id: mediaId, config }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Render failed" }));
    throw new Error(err.detail || "Render failed");
  }
  return res.json();
}

export async function fetchModels(): Promise<AIModelInfo[]> {
  const res = await fetch(`${API_BASE}/api/system/models`);
  if (!res.ok) return [];
  return res.json();
}

export async function downloadModel(name: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/system/models/${name}/download`, {
    method: "POST",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Model download failed" }));
    throw new Error(err.detail || "Model download failed");
  }
}

export async function createRenderJob(
  mediaId: string,
  config: PipelineConfig
): Promise<JobRecord> {
  const res = await fetch(`${API_BASE}/api/jobs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ media_id: mediaId, config }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to submit job" }));
    throw new Error(err.detail || "Failed to submit job");
  }
  return res.json();
}

export async function createBatchJobs(
  mediaIds: string[],
  config: PipelineConfig
): Promise<JobRecord[]> {
  const res = await fetch(`${API_BASE}/api/jobs/batch`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ media_ids: mediaIds, config }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Failed to submit batch" }));
    throw new Error(err.detail || "Failed to submit batch");
  }
  return res.json();
}

export async function cancelJob(jobId: string): Promise<void> {
  await fetch(`${API_BASE}/api/jobs/${jobId}/cancel`, { method: "POST" });
}

export function subscribeJobEvents(
  jobId: string,
  onEvent: (job: JobRecord) => void,
  onError?: () => void
): () => void {
  const es = new EventSource(`${API_BASE}/api/jobs/${jobId}/events`);
  es.onmessage = (evt) => {
    try {
      const parsed = JSON.parse(evt.data) as JobRecord;
      onEvent(parsed);
      if (parsed.status === "completed" || parsed.status === "failed" || parsed.status === "cancelled") {
        es.close();
      }
    } catch {
      // ignore malformed keepalive
    }
  };
  es.onerror = () => {
    es.close();
    onError?.();
  };
  return () => es.close();
}
