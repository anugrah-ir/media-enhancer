"""Hardware compute device detection (CUDA -> DirectML -> CPU) and VRAM tile sizing."""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass


@dataclass(frozen=True)
class ComputeDeviceInfo:
    backend: str  # "cuda" | "directml" | "cpu"
    name: str
    vram_gb: float
    fp16: bool
    recommended_tile_size: int


def detect_compute_device() -> ComputeDeviceInfo:
    """Detect the optimal available compute backend on Windows/Linux."""
    if importlib.util.find_spec("torch") is not None:
        import torch

        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            vram_gb = round(props.total_memory / (1024**3), 2)
            tile_size = 512 if vram_gb >= 6.0 else 256
            return ComputeDeviceInfo(
                backend="cuda",
                name=props.name,
                vram_gb=vram_gb,
                fp16=True,
                recommended_tile_size=tile_size,
            )

        if importlib.util.find_spec("torch_directml") is not None:
            return ComputeDeviceInfo(
                backend="directml",
                name="DirectML GPU",
                vram_gb=4.0,
                fp16=False,
                recommended_tile_size=256,
            )

    if importlib.util.find_spec("onnxruntime") is not None:
        import onnxruntime as ort

        providers = ort.get_available_providers()
        if "CUDAExecutionProvider" in providers:
            return ComputeDeviceInfo(
                backend="cuda",
                name="ONNX CUDA",
                vram_gb=6.0,
                fp16=True,
                recommended_tile_size=512,
            )
        if "DmlExecutionProvider" in providers:
            return ComputeDeviceInfo(
                backend="directml",
                name="ONNX DirectML GPU",
                vram_gb=4.0,
                fp16=False,
                recommended_tile_size=256,
            )

    return ComputeDeviceInfo(
        backend="cpu",
        name="Multi-threaded CPU",
        vram_gb=0.0,
        fp16=False,
        recommended_tile_size=256,
    )


def release_device_memory() -> None:
    """Free unused GPU memory when switching models."""
    if importlib.util.find_spec("torch") is not None:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
