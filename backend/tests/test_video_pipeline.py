"""Tests for MVP 3 video filtergraph, frame interpolation, and FFmpeg pipeline."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from app.pipeline.video.ffmpeg_graph import build_classical_vf_chain, run_classical_video_pipeline
from app.pipeline.video.frame_pipe import interpolate_frame_pair, run_ai_video_pipeline
from app.pipeline.video.probe import extract_video_frame, probe_video
from app.schemas.pipeline import PipelineConfig

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def test_build_classical_vf_chain_includes_expected_filters() -> None:
    cfg = PipelineConfig()
    cfg.restoration.deinterlace = "auto"
    cfg.restoration.denoise_strength = 0.5
    cfg.color.camera_profile_lut = "modern_neutral"
    cfg.detail.sharpen_amount = 0.4

    vf = build_classical_vf_chain(cfg, interlaced=True)
    assert "bwdif=" in vf
    assert "hqdn3d=" in vf
    assert "lut3d=" in vf
    assert "unsharp=" in vf


def test_interpolate_frame_pair_shape_and_dtype() -> None:
    f1 = np.zeros((64, 64, 3), dtype=np.uint8)
    f2 = np.zeros((64, 64, 3), dtype=np.uint8)
    f1[:, :32] = 200
    f2[:, 16:48] = 200
    mid = interpolate_frame_pair(f1, f2)
    assert mid.shape == (64, 64, 3)
    assert mid.dtype == np.uint8


@pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg/ffprobe not installed on host PATH")
def test_end_to_end_synthetic_video_pipeline(tmp_path: Path) -> None:
    src = tmp_path / "synthetic.mp4"
    # Generate 1-second 320x240 @ 15fps testsrc + sine audio
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1:size=320x240:rate=15",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(src),
        ],
        check=True,
        capture_output=True,
    )

    info = probe_video(src)
    assert info.width == 320
    assert info.height == 240
    assert info.has_audio is True

    frame = extract_video_frame(src, timestamp=0.2)
    assert frame.shape == (240, 320, 3)

    # Classical filtergraph
    out_classical = tmp_path / "classical.mp4"
    cfg = PipelineConfig()
    run_classical_video_pipeline(src, out_classical, cfg, duration=info.duration)
    c_info = probe_video(out_classical)
    assert c_info.width == 320
    assert c_info.has_audio is True

    # AI frame pipe + 2x interpolation
    out_ai = tmp_path / "ai_interp.mp4"
    cfg_ai = PipelineConfig()
    cfg_ai.method = "hybrid"
    cfg_ai.ai.upscale_factor = 1
    cfg_ai.video.frame_interpolation = True
    run_ai_video_pipeline(
        src,
        out_ai,
        cfg_ai,
        width=info.width,
        height=info.height,
        fps=info.fps,
        duration=info.duration,
        has_audio=info.has_audio,
    )
    ai_info = probe_video(out_ai)
    assert ai_info.fps > info.fps
    assert ai_info.has_audio is True
