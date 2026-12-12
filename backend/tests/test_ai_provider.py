"""Unit tests for MVP 2 AI tiling, seam blending, cancellation, fallback, and Hybrid pipeline."""

from __future__ import annotations

import numpy as np
import pytest

from app.pipeline.orchestrator import PipelineOrchestrator
from app.pipeline.stages.ai_face import AIFaceStage
from app.pipeline.stages.ai_upscale import AIUpscaleStage, select_provider
from app.providers.cloud_provider import CloudAPIProvider
from app.providers.local_provider import LocalModelProvider, run_tiled_inference
from app.schemas.pipeline import PipelineConfig


def test_tiled_inference_seamless_constant_color() -> None:
    """Constant-color image tiled with overlap must produce zero grid seam artifacts."""
    img = np.full((320, 320, 3), 0.42, dtype=np.float32)

    def identity_2x(tile: np.ndarray, scale: int) -> np.ndarray:
        h, w = tile.shape[:2]
        return np.broadcast_to(tile[0, 0], (h * scale, w * scale, 3)).copy()

    calls: list[tuple[int, int]] = []
    out = run_tiled_inference(
        img,
        scale=2,
        tile_size=128,
        tile_pad=16,
        tile_fn=identity_2x,
        progress_cb=lambda done, total: calls.append((done, total)),
    )
    assert out.shape == (640, 640, 3)
    assert len(calls) > 1
    assert calls[-1][0] == calls[-1][1]
    assert np.allclose(out, 0.42, atol=1e-4)


def test_tiled_inference_cancellation_mid_tile() -> None:
    img = np.zeros((300, 300, 3), dtype=np.float32)
    counter = {"n": 0}

    def cancel_after_one() -> bool:
        counter["n"] += 1
        return counter["n"] > 1

    with pytest.raises(InterruptedError):
        run_tiled_inference(
            img,
            scale=1,
            tile_size=128,
            tile_pad=16,
            tile_fn=lambda t, s: t,
            cancel_cb=cancel_after_one,
        )


def test_cloud_provider_falls_back_to_local_when_unconfigured() -> None:
    cfg = PipelineConfig()
    cfg.method = "ai"
    cfg.ai.provider = "cloud"
    cfg.ai.upscale_factor = 2
    img = np.full((32, 32, 3), 0.5, dtype=np.float32)
    out = CloudAPIProvider().upscale_and_restore(img, cfg)
    assert out.shape == (64, 64, 3)


def test_hybrid_pipeline_composition() -> None:
    orch = PipelineOrchestrator(cache_size=8)
    cfg = PipelineConfig()
    cfg.method = "hybrid"
    cfg.ai.upscale_factor = 2
    cfg.ai.super_res_model = "realesrgan_x2"
    cfg.ai.face_enhance = True

    img = np.random.default_rng(1).uniform(0.1, 0.9, size=(64, 64, 3)).astype(np.float32)
    out = orch.run(img, cfg, use_cache=False)
    assert out.shape == (128, 128, 3)
    assert out.dtype == np.float32
    assert float(out.min()) >= 0.0 and float(out.max()) <= 1.0
