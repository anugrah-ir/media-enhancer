"""FFprobe metadata inspection, proxy video generation, and exact frame extraction."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np


@dataclass(frozen=True)
class VideoProbeInfo:
    width: int
    height: int
    fps: float
    duration: float
    codec: str
    pix_fmt: str
    has_audio: bool
    interlaced: bool


def require_ffmpeg() -> tuple[str, str]:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError(
            "FFmpeg / ffprobe not found on PATH. Install with `winget install Gyan.FFmpeg` and restart."
        )
    return ffmpeg, ffprobe


def _parse_fps(rate_str: str) -> float:
    if not rate_str or rate_str == "0/0":
        return 30.0
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        d = float(den)
        return float(num) / d if d != 0 else 30.0
    return float(rate_str)


def probe_video(path: Path) -> VideoProbeInfo:
    """Inspect video metadata using ffprobe (with OpenCV fallback if ffprobe is missing)."""
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        cmd = [
            ffprobe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if res.returncode == 0 and res.stdout:
            data = json.loads(res.stdout)
            streams = data.get("streams", [])
            v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
            if v_stream is None:
                raise RuntimeError("No video stream found in file.")
            a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
            field_order = (v_stream.get("field_order") or "progressive").lower()
            interlaced = field_order in ("tt", "bb", "tb", "bt")
            fps = _parse_fps(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate") or "30/1")
            duration = float(
                v_stream.get("duration") or data.get("format", {}).get("duration") or 0.0
            )
            return VideoProbeInfo(
                width=int(v_stream["width"]),
                height=int(v_stream["height"]),
                fps=round(fps, 3),
                duration=round(duration, 3),
                codec=str(v_stream.get("codec_name") or "unknown"),
                pix_fmt=str(v_stream.get("pix_fmt") or "unknown"),
                has_audio=a_stream is not None,
                interlaced=interlaced,
            )

    # OpenCV fallback if ffprobe is not installed
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError("Failed to open video file (and ffprobe is not installed).")
    try:
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
        frame_count = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
        duration = frame_count / fps if fps > 0 else 0.0
        return VideoProbeInfo(
            width=width,
            height=height,
            fps=round(fps, 3),
            duration=round(duration, 3),
            codec="unknown",
            pix_fmt="yuv420p",
            has_audio=False,
            interlaced=False,
        )
    finally:
        cap.release()


def generate_video_proxy(src: Path, dst: Path, max_edge: int = 1280) -> None:
    """Generate a browser-playable H.264 MP4 proxy clip."""
    ffmpeg, _ = require_ffmpeg()
    scale_filter = f"scale='min({max_edge},iw)':'min({max_edge},ih)':force_original_aspect_ratio=decrease,pad=ceil(iw/2)*2:ceil(ih/2)*2"
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(src),
        "-vf",
        f"bwdif=mode=send_frame:parity=auto:deint=interlaced,{scale_filter}",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "24",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        str(dst),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg proxy generation failed: {res.stderr[-400:]}")


def extract_video_frame(
    src: Path,
    timestamp: float = 0.0,
    deinterlace: bool = False,
) -> np.ndarray:
    """Extract an exact RGB uint8 frame at timestamp using FFmpeg or OpenCV fallback."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        vf = "bwdif=mode=send_frame:parity=auto:deint=interlaced" if deinterlace else "null"
        cmd = [
            ffmpeg,
            "-ss",
            f"{max(0.0, timestamp):.3f}",
            "-i",
            str(src),
            "-vf",
            vf,
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-",
        ]
        res = subprocess.run(cmd, capture_output=True, timeout=30)
        if res.returncode == 0 and res.stdout:
            arr = np.frombuffer(res.stdout, dtype=np.uint8)
            bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if bgr is not None:
                return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    cap = cv2.VideoCapture(str(src))
    if not cap.isOpened():
        raise RuntimeError("Unable to open video for frame extraction")
    try:
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, timestamp) * 1000.0)
        ok, frame_bgr = cap.read()
        if not ok or frame_bgr is None:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame_bgr = cap.read()
        if not ok or frame_bgr is None:
            raise RuntimeError("Failed to read video frame")
        return cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    finally:
        cap.release()
