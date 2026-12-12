"""Unit tests for classical image stages and orchestrator caching."""

from __future__ import annotations

import numpy as np

from app.pipeline.orchestrator import PipelineOrchestrator
from app.pipeline.stages.color import ColorStage
from app.pipeline.stages.denoise import DenoiseStage
from app.pipeline.stages.optics import OpticsStage
from app.pipeline.stages.sharpen import SharpenStage
from app.schemas.pipeline import PipelineConfig


def _make_noisy_rgb(h: int = 128, w: int = 128) -> np.ndarray:
    rng = np.random.default_rng(7)
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[:, :, 0] = np.linspace(0.2, 0.8, w, dtype=np.float32)[None, :]
    base[:, :, 1] = np.linspace(0.3, 0.7, h, dtype=np.float32)[:, None]
    base[:, :, 2] = 0.45
    noise = rng.normal(0.0, 0.05, size=base.shape).astype(np.float32)
    return np.clip(base + noise, 0.0, 1.0)


def test_optics_stage_preserves_shape_and_bounds() -> None:
    img = _make_noisy_rgb()
    cfg = PipelineConfig()
    cfg.restoration.chromatic_aberration_fix = True
    out = OpticsStage().process(img, cfg)
    assert out.shape == img.shape
    assert out.dtype == np.float32
    assert float(out.min()) >= 0.0 and float(out.max()) <= 1.0


def test_denoise_bilateral_and_nlm_reduce_variance() -> None:
    img = _make_noisy_rgb()
    for algo in ("bilateral", "nlm"):
        cfg = PipelineConfig()
        cfg.restoration.denoise_algorithm = algo
        cfg.restoration.denoise_strength = 0.6
        cfg.restoration.deblock = 0.2
        out = DenoiseStage().process(img, cfg)
        assert out.shape == img.shape
        assert out.dtype == np.float32
        assert float(out.min()) >= 0.0 and float(out.max()) <= 1.0
        # High-frequency variance should drop after denoising
        diff_in = np.var(img[1:, :, :] - img[:-1, :, :])
        diff_out = np.var(out[1:, :, :] - out[:-1, :, :])
        assert diff_out < diff_in


def test_color_stage_awb_and_clahe() -> None:
    img = _make_noisy_rgb()
    # Add strong green color cast
    cast = img.copy()
    cast[:, :, 1] = np.clip(cast[:, :, 1] * 1.35, 0.0, 1.0)
    cfg = PipelineConfig()
    cfg.color.auto_white_balance = True
    cfg.color.clahe_clip_limit = 1.8
    out = ColorStage().process(cast, cfg)
    assert out.shape == cast.shape
    assert out.dtype == np.float32
    assert float(out.min()) >= 0.0 and float(out.max()) <= 1.0


def test_sharpen_stage_with_grain() -> None:
    img = _make_noisy_rgb()
    cfg = PipelineConfig()
    cfg.detail.sharpen_amount = 0.5
    cfg.detail.sharpen_radius = 1.2
    cfg.detail.grain_amount = 0.1
    out = SharpenStage().process(img, cfg)
    assert out.shape == img.shape
    assert out.dtype == np.float32
    assert float(out.min()) >= 0.0 and float(out.max()) <= 1.0


def test_orchestrator_stage_cache_hit_on_downstream_change() -> None:
    img = _make_noisy_rgb(64, 64)
    orch = PipelineOrchestrator(cache_size=16)
    cfg1 = PipelineConfig()
    cfg1.detail.sharpen_amount = 0.2

    out1 = orch.run(img, cfg1, media_id="m1", is_proxy=True, use_cache=True)
    assert len(orch.cache._store) > 0

    # Spy on denoise stage: tweaking sharpen_amount should NOT recompute denoise
    calls = {"denoise": 0}
    orig_denoise = orch.denoise_stage.process

    def tracked_denoise(image, config, **kwargs):
        calls["denoise"] += 1
        return orig_denoise(image, config, **kwargs)

    orch.denoise_stage.process = tracked_denoise  # type: ignore[method-assign]

    cfg2 = cfg1.model_copy(deep=True)
    cfg2.detail.sharpen_amount = 0.9
    out2 = orch.run(img, cfg2, media_id="m1", is_proxy=True, use_cache=True)

    assert calls["denoise"] == 0
    assert out2.shape == out1.shape
    assert not np.allclose(out1, out2)
