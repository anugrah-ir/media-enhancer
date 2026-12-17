"""Classical FFmpeg filtergraph builder & progress parser."""

from __future__ import annotations

import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Callable, IO, Optional

from app.pipeline.stages.lut import LUTS_DIR, ensure_builtin_luts
from app.pipeline.video.probe import require_ffmpeg
from app.schemas.pipeline import PipelineConfig


def build_classical_vf_chain(
    config: PipelineConfig,
    *,
    interlaced: bool = False,
    trf_path: Optional[Path] = None,
) -> str:
    """Translate PipelineConfig into an ordered native FFmpeg video filtergraph."""
    filters: list[str] = []

    # 1. Deinterlacing
    if config.restoration.deinterlace == "on" or (
        config.restoration.deinterlace == "auto" and interlaced
    ):
        filters.append("bwdif=mode=send_frame:parity=auto:deint=interlaced")

    # 2. Stabilization (pass 2)
    if trf_path is not None:
        escaped_trf = str(trf_path).replace("\\", "/").replace(":", "\\:")
        filters.append(f"vidstabtransform=input='{escaped_trf}':smoothing=15:crop=black:zoom=3")

    # 3. Denoise
    denoise = float(config.restoration.denoise_strength)
    if denoise > 0.0:
        if config.restoration.denoise_algorithm == "nlm":
            s = round(1.0 + denoise * 4.0, 2)
            filters.append(f"nlmeans=s={s}:p=5:r=9")
        else:
            luma = round(1.5 + denoise * 6.0, 2)
            chroma = round(2.0 + denoise * 8.0, 2)
            filters.append(f"hqdn3d={luma}:{chroma}:4:5")

    # 4. Tone & Color (eq)
    c = config.color
    eq_parts: list[str] = []
    if abs(c.exposure) > 1e-3:
        eq_parts.append(f"brightness={round(c.exposure * 0.15, 3)}")
    if abs(c.contrast) > 1e-3:
        eq_parts.append(f"contrast={round(1.0 + c.contrast * 0.6, 3)}")
    if abs(c.saturation) > 1e-3:
        eq_parts.append(f"saturation={round(max(0.0, 1.0 + c.saturation), 3)}")
    if eq_parts:
        filters.append("eq=" + ":".join(eq_parts))

    # 5. 3D .cube LUT
    if c.camera_profile_lut and c.camera_profile_lut != "none" and c.lut_strength > 0.0:
        ensure_builtin_luts()
        lut_file = LUTS_DIR / f"{c.camera_profile_lut}.cube"
        if lut_file.exists():
            escaped_lut = str(lut_file).replace("\\", "/").replace(":", "\\:")
            filters.append(f"lut3d=file='{escaped_lut}':interp=trilinear")

    # 6. Sharpen
    if config.detail.sharpen_amount > 0.0:
        amount = round(min(2.5, config.detail.sharpen_amount * 1.4), 2)
        filters.append(f"unsharp=5:5:{amount}:5:5:0.0")

    # Ensure even dimensions + yuv420p compatibility
    filters.append("pad=ceil(iw/2)*2:ceil(ih/2)*2")
    return ",".join(filters)


def _start_text_stderr_drain(stream: Optional[IO[str]], max_chars: int = 16384) -> tuple[Optional[threading.Thread], list[str]]:
    """Drain a text-mode subprocess stderr pipe on a daemon thread to avoid pipe buffer deadlocks."""
    chunks: list[str] = []
    if stream is None:
        return None, chunks

    def _reader() -> None:
        total = 0
        try:
            while True:
                chunk = stream.read(4096)
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
                while total > max_chars and len(chunks) > 1:
                    removed = chunks.pop(0)
                    total -= len(removed)
        except Exception:
            pass
        finally:
            try:
                stream.close()
            except Exception:
                pass

    t = threading.Thread(target=_reader, name="ffmpeg-graph-stderr-drain", daemon=True)
    t.start()
    return t, chunks


def _quality_to_crf(quality: int) -> int:
    # Map 50..100 quality -> 28..14 CRF
    return max(12, min(32, int(round(32 - (quality - 40) * 0.3))))


def run_classical_video_pipeline(
    src: Path,
    dst: Path,
    config: PipelineConfig,
    *,
    duration: float = 0.0,
    interlaced: bool = False,
    progress_cb: Optional[Callable[[float, str, str], None]] = None,
    cancel_cb: Optional[Callable[[], bool]] = None,
) -> None:
    """Execute native FFmpeg classical filtergraph with real-time -progress pipe:1."""
    ffmpeg, _ = require_ffmpeg()
    codec = "libx265" if config.export.video_codec == "h265" else "libx264"
    crf = _quality_to_crf(config.export.quality)

    with tempfile.TemporaryDirectory() as tmpdir:
        trf_path: Optional[Path] = None
        if config.video.stabilize:
            trf_path = Path(tmpdir) / "transforms.trf"
            escaped_trf = str(trf_path).replace("\\", "/").replace(":", "\\:")
            if progress_cb is not None:
                progress_cb(0.05, "stabilize_detect", "Analyzing camera motion (pass 1)")
            detect_cmd = [
                ffmpeg,
                "-y",
                "-i",
                str(src),
                "-vf",
                f"vidstabdetect=shakiness=5:accuracy=10:result='{escaped_trf}'",
                "-f",
                "null",
                "-",
            ]
            subprocess.run(detect_cmd, capture_output=True, check=True)

        vf = build_classical_vf_chain(config, interlaced=interlaced, trf_path=trf_path)
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(src),
            "-vf",
            vf,
            "-c:v",
            codec,
            "-preset",
            "medium",
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-map",
            "0:v:0",
            "-map",
            "0:a?",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            "-progress",
            "pipe:1",
            "-nostats",
            str(dst),
        ]

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=False,
        )
        assert proc.stdout is not None
        stderr_thread, stderr_chunks = _start_text_stderr_drain(proc.stderr)
        try:
            for line in proc.stdout:
                if cancel_cb is not None and cancel_cb():
                    proc.terminate()
                    raise InterruptedError("Video encode cancelled")
                line = line.strip()
                if line.startswith("out_time_ms=") and duration > 0:
                    try:
                        out_ms = int(line.split("=", 1)[1])
                        pct = min(0.99, (out_ms / 1_000_000.0) / duration)
                        if progress_cb is not None:
                            progress_cb(pct, "ffmpeg_encode", f"Encoding video ({int(pct * 100)}%)")
                    except ValueError:
                        pass
            ret = proc.wait()
            if stderr_thread is not None:
                stderr_thread.join(timeout=5.0)
            if ret != 0:
                err_txt = "".join(stderr_chunks)
                raise RuntimeError(f"FFmpeg encode failed (code {ret}): {err_txt[-400:]}")
        finally:
            if proc.poll() is None:
                proc.kill()
            if stderr_thread is not None:
                stderr_thread.join(timeout=2.0)
