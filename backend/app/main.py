"""FastAPI application entrypoint, lifespan DB/dir setup, and ephemeral TTL cleanup."""

from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.enhance import router as enhance_router
from app.api.jobs import router as jobs_router, start_job_worker, stop_job_worker
from app.api.media import router as media_router
from app.api.system import router as system_router
from app.config import settings
from app.db import init_db
from app.pipeline.stages.lut import ensure_builtin_luts


def sweep_expired_files(ttl_hours: int) -> int:
    """Remove expired temporary files in uploads/proxies/outputs older than ttl_hours."""
    if ttl_hours <= 0:
        return 0
    cutoff = time.time() - ttl_hours * 3600
    removed = 0
    for directory in (settings.uploads_dir, settings.proxies_dir, settings.outputs_dir):
        if not directory.exists():
            continue
        for item in directory.iterdir():
            if item.is_file() and item.name != ".gitkeep":
                try:
                    if item.stat().st_mtime < cutoff:
                        item.unlink(missing_ok=True)
                        removed += 1
                except OSError:
                    pass
    return removed


async def _hourly_cleanup_loop() -> None:
    while True:
        await asyncio.sleep(3600)
        sweep_expired_files(settings.ephemeral_ttl_hours)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_dirs()
    ensure_builtin_luts()
    await init_db()
    start_job_worker()
    sweep_expired_files(settings.ephemeral_ttl_hours)
    cleanup_task = asyncio.create_task(_hourly_cleanup_loop())
    try:
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        await stop_job_worker()


app = FastAPI(
    title="Media Enhancer API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Process-Time-Ms"],
)

app.include_router(media_router)
app.include_router(enhance_router)
app.include_router(jobs_router)
app.include_router(system_router)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
