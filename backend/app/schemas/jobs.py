"""Job queue and SSE progress schemas."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.pipeline import PipelineConfig

JobStatus = Literal["queued", "running", "completed", "failed", "cancelled"]


class JobCreateRequest(BaseModel):
    media_id: str
    config: PipelineConfig = Field(default_factory=PipelineConfig)


class BatchJobCreateRequest(BaseModel):
    media_ids: list[str] = Field(min_length=1)
    config: PipelineConfig = Field(default_factory=PipelineConfig)


class JobRecord(BaseModel):
    job_id: str
    media_id: str
    status: JobStatus
    progress: float = 0.0
    stage: str = "queued"
    message: str = ""
    output_id: Optional[str] = None
    download_url: Optional[str] = None
    preview_url: Optional[str] = None
    error: Optional[str] = None
    created_at: str
    updated_at: str


class JobProgressEvent(BaseModel):
    job_id: str
    status: JobStatus
    progress: float
    stage: str
    message: str = ""
    download_url: Optional[str] = None
    preview_url: Optional[str] = None
    error: Optional[str] = None
