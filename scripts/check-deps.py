#!/usr/bin/env python3
"""Verify Python, FFmpeg, and GPU/CPU availability for Media Enhancer."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys


def check_python() -> bool:
    major, minor = sys.version_info[:2]
    ok = (major, minor) >= (3, 11)
    print(f"[{'OK' if ok else 'FAIL'}] Python {major}.{minor}.{sys.version_info[2]} (requires >=3.11)")
    return ok


def check_binary(name: str) -> bool:
    path = shutil.which(name)
    if path:
        try:
            out = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=5)
            first_line = out.stdout.splitlines()[0] if out.stdout else path
            print(f"[OK] {name}: {first_line}")
            return True
        except Exception as exc:
            print(f"[WARN] {name} found at {path} but failed to run: {exc}")
            return False
    print(f"[WARN] {name} not found on PATH (required for MVP 3 video processing)")
    return False


def check_compute() -> None:
    has_torch = importlib.util.find_spec("torch") is not None
    has_ort = importlib.util.find_spec("onnxruntime") is not None
    print(f"[INFO] PyTorch installed: {has_torch} | ONNX Runtime installed: {has_ort}")
    if has_torch:
        import torch

        if torch.cuda.is_available():
            print(f"[OK] CUDA GPU: {torch.cuda.get_device_name(0)}")
        else:
            print("[INFO] CUDA not available; CPU / DirectML fallback will be used.")


def main() -> int:
    py_ok = check_python()
    check_binary("ffmpeg")
    check_binary("ffprobe")
    check_compute()
    return 0 if py_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
