"""Tests for MVP 3 video filtergraph, frame interpolation, and FFmpeg pipeline."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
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


def test_ai_video_pipeline_does_not_deadlock_on_large_stderr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression test: encoder writing >256KB to stderr must not deadlock, and VFR flags/progress must hold."""
    import app.pipeline.video.frame_pipe as fp

    width, height = 16, 16
    frame_bytes = width * height * 3
    emitted_frames = 12  # Intentionally > round(duration * fps) = 10 to verify progress never shows X > Y

    dec_script = (
        f"import sys; sys.stdout.buffer.write(b'\\x80' * {frame_bytes * emitted_frames}); sys.stdout.buffer.flush()"
    )
    # Write 256 KB to stderr (well above 4KB-64KB OS pipe buffers) while draining stdin.
    enc_script = (
        "import sys\n"
        "chunk = b'frame=  100 fps= 20.0 q=20.0 size=   1024kB time=00:00:05.00 bitrate=1677.7kbits/s\\n'\n"
        "for _ in range(3200):\n"
        "    sys.stderr.buffer.write(chunk)\n"
        "sys.stderr.buffer.flush()\n"
        "while sys.stdin.buffer.read(65536):\n"
        "    pass\n"
    )

    real_popen = subprocess.Popen
    captured_cmds: list[list[str]] = []

    def fake_popen(cmd, *args, **kwargs):
        captured_cmds.append(list(cmd))
        if len(captured_cmds) == 1:
            return real_popen([sys.executable, "-c", dec_script], *args, **kwargs)
        return real_popen([sys.executable, "-c", enc_script], *args, **kwargs)

    monkeypatch.setattr(fp, "require_ffmpeg", lambda: ("ffmpeg", "ffprobe"))
    monkeypatch.setattr(fp.subprocess, "Popen", fake_popen)

    cfg = PipelineConfig()
    cfg.method = "hybrid"
    cfg.ai.upscale_factor = 1

    progress_messages: list[str] = []

    def on_progress(pct: float, stage: str, msg: str) -> None:
        assert 0.0 <= pct <= 1.0
        progress_messages.append(msg)

    fp.run_ai_video_pipeline(
        tmp_path / "dummy_src.mp4",
        tmp_path / "dummy_dst.mp4",
        cfg,
        width=width,
        height=height,
        fps=29.809,
        duration=10.0 / 29.809,
        progress_cb=on_progress,
    )

    assert len(captured_cmds) == 2
    dec_cmd, enc_cmd = captured_cmds
    assert "-fps_mode" in dec_cmd
    assert dec_cmd[dec_cmd.index("-fps_mode") + 1] == "passthrough"
    assert "fps=29.809" in dec_cmd[dec_cmd.index("-vf") + 1]
    assert "-nostats" in enc_cmd

    frame_msgs = [m for m in progress_messages if m.startswith("Processed frame ")]
    assert len(frame_msgs) == emitted_frames
    for msg in frame_msgs:
        m = re.match(r"Processed frame (\d+)/(\d+)$", msg)
        assert m is not None
        curr, total = int(m.group(1)), int(m.group(2))
        assert curr <= total


@pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg/ffprobe not installed on host PATH")
def test_ai_video_pipeline_vfr_does_not_overshoot_frame_count(tmp_path: Path) -> None:
    """Regression test: VFR video with avg_frame_rate < r_frame_rate should not inflate frame count."""
    vfr_src = tmp_path / "vfr_input.mp4"
    # Create a VFR video: drop every 5th frame of a 30fps stream while keeping timestamps (avg ~24fps, r_frame_rate 30fps)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=2:size=128x96:rate=30",
            "-vf",
            "select='mod(n,5)'",
            "-fps_mode",
            "vfr",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(vfr_src),
        ],
        check=True,
        capture_output=True,
    )

    info = probe_video(vfr_src)
    expected_frames = max(1, int(round(info.duration * info.fps)))

    cfg = PipelineConfig()
    cfg.method = "hybrid"
    cfg.ai.upscale_factor = 1

    frame_msgs: list[tuple[int, int]] = []

    def on_progress(_pct: float, _stage: str, msg: str) -> None:
        m = re.match(r"Processed frame (\d+)/(\d+)$", msg)
        if m:
            frame_msgs.append((int(m.group(1)), int(m.group(2))))

    out_ai = tmp_path / "vfr_enhanced.mp4"
    run_ai_video_pipeline(
        vfr_src,
        out_ai,
        cfg,
        width=info.width,
        height=info.height,
        fps=info.fps,
        duration=info.duration,
        has_audio=info.has_audio,
        progress_cb=on_progress,
    )

    assert out_ai.exists() and out_ai.stat().st_size > 0
    assert len(frame_msgs) > 0
    # Processed count should stay close to duration * avg_fps, not inflate to 30fps (60 frames)
    assert abs(len(frame_msgs) - expected_frames) <= 2
    assert all(curr <= total for curr, total in frame_msgs)
