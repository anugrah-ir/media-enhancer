"""Streaming raw RGB24 FFmpeg <-> Python AI video pipe with optional frame interpolation."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from app.pipeline.orchestrator import orchestrator
from app.pipeline.video.ffmpeg_graph import _quality_to_crf
from app.pipeline.video.probe import require_ffmpeg
from app.schemas.pipeline import PipelineConfig


def interpolate_frame_pair(
    prev_rgb_u8: np.ndarray,
    curr_rgb_u8: np.ndarray,
) -> np.ndarray:
    """Synthesize an intermediate frame between prev and curr (optical flow blend)."""
    import cv2

    prev_g = cv2.cvtColor(prev_rgb_u8, cv2.COLOR_RGB2GRAY)
    curr_g = cv2.cvtColor(curr_rgb_u8, cv2.COLOR_RGB2GRAY)
    flow = cv2.calcOpticalFlowFarneback(
        prev_g, curr_g, None, 0.5, 3, 15, 3, 5, 1.2, 0
    )
    h, w = prev_g.shape
    grid_x, grid_y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    map_x = grid_x - 0.5 * flow[:, :, 0]
    map_y = grid_y - 0.5 * flow[:, :, 1]
    warped_prev = cv2.remap(prev_rgb_u8, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    map_x_b = grid_x + 0.5 * flow[:, :, 0]
    map_y_b = grid_y + 0.5 * flow[:, :, 1]
    warped_curr = cv2.remap(curr_rgb_u8, map_x_b, map_y_b, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    return cv2.addWeighted(warped_prev, 0.5, warped_curr, 0.5, 0)


def run_ai_video_pipeline(
    src: Path,
    dst: Path,
    config: PipelineConfig,
    *,
    width: int,
    height: int,
    fps: float = 30.0,
    duration: float = 0.0,
    has_audio: bool = False,
    interlaced: bool = False,
    progress_cb: Optional[Callable[[float, str, str], None]] = None,
    cancel_cb: Optional[Callable[[], bool]] = None,
) -> None:
    """Stream raw RGB24 frames through Python orchestrator and encode via FFmpeg pipe."""
    ffmpeg, _ = require_ffmpeg()
    scale = int(config.ai.upscale_factor) if config.method in ("hybrid", "ai") else 1
    out_w = (width * scale) + ((width * scale) % 2)
    out_h = (height * scale) + ((height * scale) % 2)

    interp_2x = bool(config.video.frame_interpolation)
    target_fps = float(config.video.target_fps or (fps * 2.0 if interp_2x else fps))
    if interp_2x and config.video.target_fps is None:
        target_fps = fps * 2.0

    dec_vf = (
        "bwdif=mode=send_frame:parity=auto:deint=interlaced"
        if (config.restoration.deinterlace == "on" or (config.restoration.deinterlace == "auto" and interlaced))
        else "null"
    )
    dec_cmd = [
        ffmpeg,
        "-i",
        str(src),
        "-vf",
        dec_vf,
        "-f",
        "image2pipe",
        "-pix_fmt",
        "rgb24",
        "-vcodec",
        "rawvideo",
        "-",
    ]

    codec = "libx265" if config.export.video_codec == "h265" else "libx264"
    crf = _quality_to_crf(config.export.quality)

    enc_cmd = [
        ffmpeg,
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{out_w}x{out_h}",
        "-r",
        f"{target_fps:.3f}",
        "-i",
        "-",
    ]
    if has_audio:
        enc_cmd.extend(["-i", str(src), "-map", "0:v:0", "-map", "1:a?", "-c:a", "aac"])
    enc_cmd.extend(
        [
            "-c:v",
            codec,
            "-preset",
            "medium",
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(dst),
        ]
    )

    frame_bytes = width * height * 3
    total_frames = max(1, int(round(duration * fps))) if duration > 0 else 0

    dec_proc = subprocess.Popen(
        dec_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, shell=False
    )
    enc_proc = subprocess.Popen(
        enc_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, shell=False
    )
    assert dec_proc.stdout is not None
    assert enc_proc.stdin is not None

    prev_enhanced_u8: Optional[np.ndarray] = None
    frame_idx = 0

    try:
        while True:
            if cancel_cb is not None and cancel_cb():
                raise InterruptedError("AI video pipeline cancelled")

            raw = dec_proc.stdout.read(frame_bytes)
            if len(raw) < frame_bytes:
                break

            frame_u8 = np.frombuffer(raw, dtype=np.uint8).reshape((height, width, 3))
            frame_f32 = frame_u8.astype(np.float32) / 255.0

            enhanced_f32 = orchestrator.run(
                frame_f32,
                config,
                use_cache=False,
                cancel_cb=cancel_cb,
            )
            enhanced_u8 = np.clip(enhanced_f32 * 255.0 + 0.5, 0, 255).astype(np.uint8)
            # Pad to even dimensions if needed
            if enhanced_u8.shape[0] != out_h or enhanced_u8.shape[1] != out_w:
                padded = np.zeros((out_h, out_w, 3), dtype=np.uint8)
                padded[: enhanced_u8.shape[0], : enhanced_u8.shape[1]] = enhanced_u8
                enhanced_u8 = padded

            if interp_2x and prev_enhanced_u8 is not None:
                mid_u8 = interpolate_frame_pair(prev_enhanced_u8, enhanced_u8)
                enc_proc.stdin.write(mid_u8.tobytes())

            enc_proc.stdin.write(enhanced_u8.tobytes())
            prev_enhanced_u8 = enhanced_u8
            frame_idx += 1

            if progress_cb is not None and total_frames > 0:
                pct = min(0.99, frame_idx / total_frames)
                progress_cb(
                    pct,
                    "ai_video_pipe",
                    f"Processed frame {frame_idx}/{total_frames}",
                )

        enc_proc.stdin.close()
        enc_ret = enc_proc.wait()
        dec_proc.wait()
        if enc_ret != 0:
            err_txt = enc_proc.stderr.read().decode("utf-8", errors="ignore") if enc_proc.stderr else ""
            raise RuntimeError(f"FFmpeg encoder failed (code {enc_ret}): {err_txt[-400:]}")
    finally:
        if dec_proc.poll() is None:
            dec_proc.kill()
        if enc_proc.poll() is None:
            enc_proc.kill()
