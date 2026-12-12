"""Asynchronous full-render job queue with SSE progress streaming and batch zip download."""

from __future__ import annotations

import asyncio
import io
import json
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.api.enhance import encode_image_bytes, load_rgb_float32
from app.config import settings
from app.db import (
    get_job,
    get_media_item,
    get_render_output,
    insert_job,
    insert_render_output,
    list_jobs,
    update_job,
    utc_now_iso,
)
from app.pipeline.orchestrator import orchestrator
from app.schemas.jobs import (
    BatchJobCreateRequest,
    JobCreateRequest,
    JobProgressEvent,
    JobRecord,
)
from app.schemas.pipeline import PipelineConfig

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="render-worker")
_job_queue: Optional[asyncio.Queue[str]] = None
_worker_task: Optional[asyncio.Task] = None
_cancel_flags: Dict[str, bool] = {}
_subscribers: Dict[str, List[asyncio.Queue[JobProgressEvent]]] = {}


def _row_to_job_record(row: dict[str, Any]) -> JobRecord:
    return JobRecord(
        job_id=row["job_id"],
        media_id=row["media_id"],
        status=row["status"],
        progress=row["progress"],
        stage=row["stage"],
        message=row["message"],
        output_id=row.get("output_id"),
        download_url=row.get("download_url"),
        preview_url=row.get("preview_url"),
        error=row.get("error"),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _broadcast_event(event: JobProgressEvent) -> None:
    queues = _subscribers.get(event.job_id, [])
    for q in queues:
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass


def _run_job_sync(
    job_id: str,
    media_row: dict[str, Any],
    config: PipelineConfig,
    loop: asyncio.AbstractEventLoop,
) -> dict[str, Any]:
    """Execute image or video render synchronously inside the single-worker executor."""
    settings.ensure_dirs()

    def is_cancelled() -> bool:
        return _cancel_flags.get(job_id, False)

    def report_progress(progress: float, stage: str, message: str) -> None:
        ev = JobProgressEvent(
            job_id=job_id,
            status="running",
            progress=round(float(progress), 4),
            stage=stage,
            message=message,
        )
        loop.call_soon_threadsafe(_broadcast_event, ev)

    if media_row["media_type"] == "image":
        full_rgb = load_rgb_float32(Path(media_row["original_path"]))
        enhanced = orchestrator.run(
            full_rgb,
            config,
            media_id=media_row["media_id"],
            is_proxy=False,
            crop_key="full",
            use_cache=False,
            progress_cb=report_progress,
            cancel_cb=is_cancelled,
        )
        fmt = config.export.format
        if fmt == "mp4":
            fmt = "png"
        raw_bytes, _, ext = encode_image_bytes(enhanced, fmt, config.export.quality)
        output_id = uuid.uuid4().hex
        stem = Path(media_row["filename"]).stem
        out_filename = f"{stem}_enhanced{ext}"
        out_path = settings.outputs_dir / f"{output_id}{ext}"
        out_path.write_bytes(raw_bytes)
        return {
            "output_id": output_id,
            "file_path": str(out_path),
            "filename": out_filename,
            "format": fmt.upper(),
        }

    # Video job (MVP 3)
    output_id = uuid.uuid4().hex
    stem = Path(media_row["filename"]).stem
    out_filename = f"{stem}_enhanced.mp4"
    out_path = settings.outputs_dir / f"{output_id}.mp4"
    src_path = Path(media_row["original_path"])

    if config.method == "classical" and not config.video.frame_interpolation:
        from app.pipeline.video.ffmpeg_graph import run_classical_video_pipeline

        run_classical_video_pipeline(
            src_path,
            out_path,
            config,
            duration=media_row.get("duration") or 0.0,
            interlaced=bool(media_row.get("interlaced")),
            progress_cb=report_progress,
            cancel_cb=is_cancelled,
        )
    else:
        from app.pipeline.video.frame_pipe import run_ai_video_pipeline

        run_ai_video_pipeline(
            src_path,
            out_path,
            config,
            width=media_row["width"],
            height=media_row["height"],
            fps=media_row.get("fps") or 30.0,
            duration=media_row.get("duration") or 0.0,
            has_audio=bool(media_row.get("has_audio")),
            interlaced=bool(media_row.get("interlaced")),
            progress_cb=report_progress,
            cancel_cb=is_cancelled,
        )

    return {
        "output_id": output_id,
        "file_path": str(out_path),
        "filename": out_filename,
        "format": "MP4",
    }


async def _worker_loop() -> None:
    assert _job_queue is not None
    loop = asyncio.get_running_loop()
    while True:
        job_id = await _job_queue.get()
        try:
            row = await get_job(job_id)
            if row is None or _cancel_flags.get(job_id, False):
                await update_job(job_id, status="cancelled", stage="cancelled", message="Cancelled")
                _broadcast_event(
                    JobProgressEvent(
                        job_id=job_id, status="cancelled", progress=0.0, stage="cancelled"
                    )
                )
                continue

            media_row = await get_media_item(row["media_id"])
            if media_row is None:
                await update_job(job_id, status="failed", error="Media item not found")
                _broadcast_event(
                    JobProgressEvent(
                        job_id=job_id,
                        status="failed",
                        progress=0.0,
                        stage="failed",
                        error="Media item not found",
                    )
                )
                continue

            await update_job(job_id, status="running", progress=0.01, stage="starting", message="Starting render")
            _broadcast_event(
                JobProgressEvent(
                    job_id=job_id,
                    status="running",
                    progress=0.01,
                    stage="starting",
                    message="Starting render",
                )
            )

            cfg = PipelineConfig.model_validate_json(row["config_json"])
            out_meta = await loop.run_in_executor(
                _executor, _run_job_sync, job_id, media_row, cfg, loop
            )

            await insert_render_output(
                {
                    "output_id": out_meta["output_id"],
                    "media_id": row["media_id"],
                    "file_path": out_meta["file_path"],
                    "filename": out_meta["filename"],
                    "format": out_meta["format"],
                    "created_at": utc_now_iso(),
                }
            )
            dl_url = f"/api/media/{out_meta['output_id']}/download"
            await update_job(
                job_id,
                status="completed",
                progress=1.0,
                stage="completed",
                message="Render complete",
                output_id=out_meta["output_id"],
                download_url=dl_url,
            )
            _broadcast_event(
                JobProgressEvent(
                    job_id=job_id,
                    status="completed",
                    progress=1.0,
                    stage="completed",
                    message="Render complete",
                    download_url=dl_url,
                )
            )
        except InterruptedError:
            await update_job(job_id, status="cancelled", stage="cancelled", message="Cancelled by user")
            _broadcast_event(
                JobProgressEvent(
                    job_id=job_id,
                    status="cancelled",
                    progress=0.0,
                    stage="cancelled",
                    message="Cancelled by user",
                )
            )
        except Exception as exc:
            await update_job(job_id, status="failed", stage="failed", error=str(exc), message=str(exc))
            _broadcast_event(
                JobProgressEvent(
                    job_id=job_id,
                    status="failed",
                    progress=0.0,
                    stage="failed",
                    error=str(exc),
                    message=str(exc),
                )
            )
        finally:
            _cancel_flags.pop(job_id, None)
            _job_queue.task_done()


def start_job_worker() -> None:
    global _job_queue, _worker_task
    if _job_queue is None:
        _job_queue = asyncio.Queue()
    if _worker_task is None or _worker_task.done():
        _worker_task = asyncio.create_task(_worker_loop())


async def stop_job_worker() -> None:
    global _worker_task
    if _worker_task is not None and not _worker_task.done():
        _worker_task.cancel()
        try:
            await _worker_task
        except asyncio.CancelledError:
            pass
    _worker_task = None


async def _enqueue_single(media_id: str, config: PipelineConfig) -> JobRecord:
    media = await get_media_item(media_id)
    if media is None:
        raise HTTPException(status_code=404, detail=f"Media '{media_id}' not found")
    start_job_worker()
    assert _job_queue is not None

    job_id = uuid.uuid4().hex
    now = utc_now_iso()
    record = {
        "job_id": job_id,
        "media_id": media_id,
        "config": config.model_dump(),
        "status": "queued",
        "progress": 0.0,
        "stage": "queued",
        "message": "Queued",
        "created_at": now,
        "updated_at": now,
    }
    await insert_job(record)
    await _job_queue.put(job_id)
    row = await get_job(job_id)
    assert row is not None
    return _row_to_job_record(row)


@router.post("", response_model=JobRecord)
async def create_job(req: JobCreateRequest) -> JobRecord:
    return await _enqueue_single(req.media_id, req.config)


@router.post("/batch", response_model=list[JobRecord])
async def create_batch_jobs(req: BatchJobCreateRequest) -> list[JobRecord]:
    created: list[JobRecord] = []
    for mid in req.media_ids:
        created.append(await _enqueue_single(mid, req.config))
    return created


@router.get("", response_model=list[JobRecord])
async def get_all_jobs() -> list[JobRecord]:
    rows = await list_jobs(limit=50)
    return [_row_to_job_record(r) for r in rows]


@router.get("/{job_id}", response_model=JobRecord)
async def get_job_status(job_id: str) -> JobRecord:
    row = await get_job(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return _row_to_job_record(row)


@router.post("/{job_id}/cancel")
async def cancel_job(job_id: str) -> dict[str, bool]:
    row = await get_job(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Job not found")
    _cancel_flags[job_id] = True
    return {"cancelling": True}


@router.get("/{job_id}/events")
async def stream_job_events(job_id: str) -> StreamingResponse:
    row = await get_job(job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Job not found")

    q: asyncio.Queue[JobProgressEvent] = asyncio.Queue(maxsize=64)
    _subscribers.setdefault(job_id, []).append(q)

    async def event_generator():
        try:
            # Emit current snapshot immediately
            initial = _row_to_job_record(row)
            yield f"data: {initial.model_dump_json()}\n\n"
            if initial.status in ("completed", "failed", "cancelled"):
                return

            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15.0)
                    payload = {
                        "job_id": ev.job_id,
                        "media_id": row["media_id"],
                        "status": ev.status,
                        "progress": ev.progress,
                        "stage": ev.stage,
                        "message": ev.message,
                        "download_url": ev.download_url,
                        "preview_url": ev.preview_url,
                        "error": ev.error,
                        "created_at": row["created_at"],
                        "updated_at": utc_now_iso(),
                    }
                    yield f"data: {json.dumps(payload)}\n\n"
                    if ev.status in ("completed", "failed", "cancelled"):
                        break
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            subs = _subscribers.get(job_id, [])
            if q in subs:
                subs.remove(q)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


class BatchZipRequest(BaseModel):
    output_ids: list[str]


@router.post("/batch/zip")
async def download_batch_zip(req: BatchZipRequest) -> StreamingResponse:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for oid in req.output_ids:
            out = await get_render_output(oid)
            if out and Path(out["file_path"]).exists():
                zf.write(out["file_path"], arcname=out["filename"])
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="media_enhancer_batch.zip"'},
    )
