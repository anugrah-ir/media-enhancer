"""SQLite database persistence for MediaItem, RenderOutput, and RenderJob."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import aiosqlite

from app.config import settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def init_db(db_path: Optional[Path] = None) -> None:
    path = db_path or settings.db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(path) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS media_items (
                media_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                media_type TEXT NOT NULL,
                format TEXT NOT NULL,
                width INTEGER NOT NULL,
                height INTEGER NOT NULL,
                file_size INTEGER NOT NULL,
                original_path TEXT NOT NULL,
                proxy_path TEXT NOT NULL,
                fps REAL,
                duration REAL,
                has_audio INTEGER,
                interlaced INTEGER,
                codec TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS render_outputs (
                output_id TEXT PRIMARY KEY,
                media_id TEXT NOT NULL,
                file_path TEXT NOT NULL,
                filename TEXT NOT NULL,
                format TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS render_jobs (
                job_id TEXT PRIMARY KEY,
                media_id TEXT NOT NULL,
                config_json TEXT NOT NULL,
                status TEXT NOT NULL,
                progress REAL NOT NULL DEFAULT 0.0,
                stage TEXT NOT NULL DEFAULT 'queued',
                message TEXT NOT NULL DEFAULT '',
                output_id TEXT,
                download_url TEXT,
                preview_url TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        await db.execute(
            """
            UPDATE render_jobs
            SET status = 'failed',
                error = COALESCE(error, 'Render interrupted (server restarted)'),
                message = 'Render interrupted (server restarted)'
            WHERE status IN ('queued', 'running')
            """
        )
        await db.commit()


async def insert_media_item(item: dict[str, Any], db_path: Optional[Path] = None) -> None:
    path = db_path or settings.db_path
    async with aiosqlite.connect(path) as db:
        await db.execute(
            """
            INSERT INTO media_items (
                media_id, filename, media_type, format, width, height, file_size,
                original_path, proxy_path, fps, duration, has_audio, interlaced, codec, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["media_id"],
                item["filename"],
                item["media_type"],
                item["format"],
                item["width"],
                item["height"],
                item["file_size"],
                item["original_path"],
                item["proxy_path"],
                item.get("fps"),
                item.get("duration"),
                None if item.get("has_audio") is None else int(bool(item["has_audio"])),
                None if item.get("interlaced") is None else int(bool(item["interlaced"])),
                item.get("codec"),
                item["created_at"],
            ),
        )
        await db.commit()


async def get_media_item(media_id: str, db_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    path = db_path or settings.db_path
    async with aiosqlite.connect(path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM media_items WHERE media_id = ?", (media_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row is None:
                return None
            data = dict(row)
            if data.get("has_audio") is not None:
                data["has_audio"] = bool(data["has_audio"])
            if data.get("interlaced") is not None:
                data["interlaced"] = bool(data["interlaced"])
            return data


async def delete_media_item(media_id: str, db_path: Optional[Path] = None) -> bool:
    path = db_path or settings.db_path
    async with aiosqlite.connect(path) as db:
        cursor = await db.execute("DELETE FROM media_items WHERE media_id = ?", (media_id,))
        await db.commit()
        return cursor.rowcount > 0


async def insert_render_output(output: dict[str, Any], db_path: Optional[Path] = None) -> None:
    path = db_path or settings.db_path
    async with aiosqlite.connect(path) as db:
        await db.execute(
            """
            INSERT INTO render_outputs (output_id, media_id, file_path, filename, format, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                output["output_id"],
                output["media_id"],
                output["file_path"],
                output["filename"],
                output["format"],
                output["created_at"],
            ),
        )
        await db.commit()


async def get_render_output(output_id: str, db_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    path = db_path or settings.db_path
    async with aiosqlite.connect(path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM render_outputs WHERE output_id = ?", (output_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row is not None else None


async def insert_job(job: dict[str, Any], db_path: Optional[Path] = None) -> None:
    path = db_path or settings.db_path
    async with aiosqlite.connect(path) as db:
        await db.execute(
            """
            INSERT INTO render_jobs (
                job_id, media_id, config_json, status, progress, stage, message,
                output_id, download_url, preview_url, error, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job["job_id"],
                job["media_id"],
                json.dumps(job["config"]),
                job["status"],
                job.get("progress", 0.0),
                job.get("stage", "queued"),
                job.get("message", ""),
                job.get("output_id"),
                job.get("download_url"),
                job.get("preview_url"),
                job.get("error"),
                job["created_at"],
                job["updated_at"],
            ),
        )
        await db.commit()


async def update_job(
    job_id: str,
    *,
    status: Optional[str] = None,
    progress: Optional[float] = None,
    stage: Optional[str] = None,
    message: Optional[str] = None,
    output_id: Optional[str] = None,
    download_url: Optional[str] = None,
    preview_url: Optional[str] = None,
    error: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> None:
    path = db_path or settings.db_path
    fields: list[str] = []
    values: list[Any] = []
    for col, val in (
        ("status", status),
        ("progress", progress),
        ("stage", stage),
        ("message", message),
        ("output_id", output_id),
        ("download_url", download_url),
        ("preview_url", preview_url),
        ("error", error),
    ):
        if val is not None:
            fields.append(f"{col} = ?")
            values.append(val)
    fields.append("updated_at = ?")
    values.append(utc_now_iso())
    values.append(job_id)

    async with aiosqlite.connect(path) as db:
        await db.execute(
            f"UPDATE render_jobs SET {', '.join(fields)} WHERE job_id = ?",
            tuple(values),
        )
        await db.commit()


async def get_job(job_id: str, db_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    path = db_path or settings.db_path
    async with aiosqlite.connect(path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM render_jobs WHERE job_id = ?", (job_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row is not None else None


async def list_jobs(limit: int = 50, db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    path = db_path or settings.db_path
    async with aiosqlite.connect(path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM render_jobs ORDER BY created_at DESC LIMIT ?", (limit,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]
