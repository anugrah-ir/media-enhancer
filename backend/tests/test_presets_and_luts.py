"""Unit tests for preset calibration and 3D .cube LUT parsing/application."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from app.pipeline.presets import apply_level_preset
from app.pipeline.stages.lut import (
    BUILTIN_LUTS,
    LUTS_DIR,
    LutStage,
    apply_trilinear_lut,
    ensure_builtin_luts,
    parse_cube_lut,
)
from app.schemas.pipeline import PipelineConfig


def test_builtin_luts_generated_and_valid() -> None:
    ensure_builtin_luts()
    for name in BUILTIN_LUTS:
        path = LUTS_DIR / f"{name}.cube"
        assert path.exists(), f"Missing built-in LUT: {path}"
        lut, size = parse_cube_lut(path)
        assert size == 17
        assert lut.shape == (17, 17, 17, 3)


def test_trilinear_identity_lut(tmp_path: Path) -> None:
    size = 9
    lines = ["LUT_3D_SIZE 9"]
    for b in range(size):
        for g in range(size):
            for r in range(size):
                lines.append(f"{r / (size - 1):.6f} {g / (size - 1):.6f} {b / (size - 1):.6f}")
    cube_path = tmp_path / "identity.cube"
    cube_path.write_text("\n".join(lines), encoding="utf-8")

    lut, parsed_size = parse_cube_lut(cube_path)
    assert parsed_size == size

    rng = np.random.default_rng(123)
    img = rng.uniform(0.0, 1.0, size=(32, 32, 3)).astype(np.float32)
    out = apply_trilinear_lut(img, lut)
    assert np.allclose(img, out, atol=1e-4)


def test_lut_stage_blends_strength() -> None:
    rng = np.random.default_rng(9)
    img = rng.uniform(0.1, 0.9, size=(32, 32, 3)).astype(np.float32)

    cfg_zero = PipelineConfig()
    cfg_zero.color.camera_profile_lut = "vivid_modern"
    cfg_zero.color.lut_strength = 0.0
    assert np.allclose(LutStage().process(img, cfg_zero), img)

    cfg_full = PipelineConfig()
    cfg_full.color.camera_profile_lut = "vivid_modern"
    cfg_full.color.lut_strength = 1.0
    out_full = LutStage().process(img, cfg_full)
    assert not np.allclose(out_full, img)


def test_apply_level_presets() -> None:
    base = PipelineConfig()
    light = apply_level_preset(base, "light", "classical")
    balanced = apply_level_preset(base, "balanced", "classical")
    ultra = apply_level_preset(base, "ultra", "classical")

    assert light.restoration.denoise_strength < balanced.restoration.denoise_strength
    assert balanced.restoration.denoise_strength < ultra.restoration.denoise_strength
    assert ultra.restoration.denoise_algorithm == "nlm"
