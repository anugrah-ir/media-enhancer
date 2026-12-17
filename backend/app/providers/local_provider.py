"""Local tiled AI inference provider with feathered overlap blending."""

from __future__ import annotations

import importlib.util
import logging
import math
from threading import Lock
from typing import Any, Callable, Optional

import cv2
import numpy as np

from app.pipeline.stages.base import ensure_rgb_float32
from app.providers.base import AIInferenceProvider, CancelCB, TileProgressCB
from app.providers.device import detect_compute_device
from app.providers.model_manager import MODEL_REGISTRY, model_manager
from app.schemas.pipeline import PipelineConfig

logger = logging.getLogger(__name__)
TileKernel = Callable[[np.ndarray, int], np.ndarray]

_MODEL_CACHE: dict[tuple[str, str, bool], Any] = {}
_MODEL_CACHE_LOCK = Lock()


def _make_feather_mask(h: int, w: int, pad: int) -> np.ndarray:
    """Create a 2D cosine-feathered weight mask for seamless tile blending."""
    if pad <= 0 or h <= 2 * pad or w <= 2 * pad:
        return np.ones((h, w, 1), dtype=np.float32)

    wy = np.ones(h, dtype=np.float32)
    wx = np.ones(w, dtype=np.float32)
    ramp = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, pad, dtype=np.float32)))
    wy[:pad] = ramp
    wy[-pad:] = ramp[::-1]
    wx[:pad] = ramp
    wx[-pad:] = ramp[::-1]
    mask = wy[:, None] * wx[None, :]
    return np.maximum(mask[:, :, None], 1e-4)


def run_tiled_inference(
    image_rgb: np.ndarray,
    scale: int,
    tile_size: int,
    tile_pad: int,
    tile_fn: TileKernel,
    *,
    progress_cb: Optional[TileProgressCB] = None,
    cancel_cb: Optional[CancelCB] = None,
) -> np.ndarray:
    """Run tile_fn over overlapping tiles and blend with cosine feathering."""
    img = ensure_rgb_float32(image_rgb)
    h, w, c = img.shape
    out_h, out_w = h * scale, w * scale

    if h <= tile_size and w <= tile_size:
        if cancel_cb is not None and cancel_cb():
            raise InterruptedError("Inference cancelled")
        out = tile_fn(img, scale)
        if progress_cb is not None:
            progress_cb(1, 1)
        return ensure_rgb_float32(out)

    step = max(32, tile_size - 2 * tile_pad)
    xs = list(range(0, w, step))
    ys = list(range(0, h, step))
    total_tiles = len(xs) * len(ys)

    acc = np.zeros((out_h, out_w, c), dtype=np.float32)
    weight_acc = np.zeros((out_h, out_w, 1), dtype=np.float32)
    completed = 0

    for y0 in ys:
        for x0 in xs:
            if cancel_cb is not None and cancel_cb():
                raise InterruptedError("Inference cancelled before tile")

            x1 = min(x0 + tile_size, w)
            y1 = min(y0 + tile_size, h)
            x0_adj = max(0, x1 - tile_size)
            y0_adj = max(0, y1 - tile_size)

            tile_in = img[y0_adj:y1, x0_adj:x1]
            tile_out = ensure_rgb_float32(tile_fn(tile_in, scale))

            oh, ow = tile_out.shape[:2]
            feather = _make_feather_mask(oh, ow, tile_pad * scale)

            oy0, ox0 = y0_adj * scale, x0_adj * scale
            oy1, ox1 = oy0 + oh, ox0 + ow

            acc[oy0:oy1, ox0:ox1] += tile_out * feather
            weight_acc[oy0:oy1, ox0:ox1] += feather

            completed += 1
            if progress_cb is not None:
                progress_cb(completed, total_tiles)

    blended = acc / np.maximum(weight_acc, 1e-6)
    return ensure_rgb_float32(blended)


def _deterministic_detail_upscale_kernel(tile_rgb: np.ndarray, scale: int) -> np.ndarray:
    """High-quality detail-preserving fallback kernel when neural weights are unavailable."""
    h, w = tile_rgb.shape[:2]
    # Gentle edge-preserving cleanup before upscaling
    bgr = cv2.cvtColor(tile_rgb, cv2.COLOR_RGB2BGR)
    clean_bgr = cv2.bilateralFilter(bgr, d=5, sigmaColor=0.06, sigmaSpace=3.0)
    clean_rgb = cv2.cvtColor(clean_bgr, cv2.COLOR_BGR2RGB)

    if scale > 1:
        up = cv2.resize(clean_rgb, (w * scale, h * scale), interpolation=cv2.INTER_LANCZOS4)
    else:
        up = clean_rgb

    # Multi-scale unsharp detail recovery
    blurred = cv2.GaussianBlur(up, (0, 0), sigmaX=1.1, sigmaY=1.1)
    enhanced = up + 0.45 * (up - blurred)
    return ensure_rgb_float32(enhanced)


class LocalModelProvider(AIInferenceProvider):
    """Local PyTorch / ONNX tiled super-resolution & restoration provider."""

    name = "local"

    def __init__(self, tile_size: Optional[int] = None, tile_pad: int = 16) -> None:
        self._tile_size = tile_size
        self._tile_pad = tile_pad

    def _get_tile_size(self) -> int:
        if self._tile_size is not None:
            return self._tile_size
        return detect_compute_device().recommended_tile_size

    @staticmethod
    def _resolve_model_name(config: PipelineConfig) -> Optional[str]:
        model_name = config.ai.super_res_model
        if model_name != "none" and model_manager.is_downloaded(model_name):
            return model_name
        if config.method in ("ai", "hybrid") and model_manager.is_downloaded("realesrgan_x2"):
            return "realesrgan_x2"
        return None

    def _build_kernel(self, config: PipelineConfig) -> tuple[TileKernel, int]:
        model_name = self._resolve_model_name(config)
        if model_name is not None:
            native_scale = MODEL_REGISTRY[model_name].scale
            # 1) Try ONNXRuntime if a converted .onnx file is present
            try:
                if importlib.util.find_spec("onnxruntime") is not None:
                    onnx_path = model_manager.model_path(model_name).with_suffix(".onnx")
                    if onnx_path.exists():
                        import onnxruntime as ort

                        sess = ort.InferenceSession(str(onnx_path))
                        input_name = sess.get_inputs()[0].name

                        def onnx_kernel(tile: np.ndarray, scale: int) -> np.ndarray:
                            inp = np.transpose(tile, (2, 0, 1))[None, ...].astype(np.float32)
                            out = sess.run(None, {input_name: inp})[0][0]
                            return ensure_rgb_float32(np.transpose(out, (1, 2, 0)))

                        return onnx_kernel, native_scale
            except Exception as exc:
                logger.warning("ONNX load failed for %s: %s", model_name, exc)

            # 2) PyTorch RRDBNet (.pth) inference
            try:
                if importlib.util.find_spec("torch") is not None:
                    pth_path = model_manager.model_path(model_name)
                    if pth_path.exists():
                        import torch
                        import torch.nn.functional as F

                        from app.providers.rrdbnet import load_realesrgan_model

                        dev_info = detect_compute_device()
                        device = torch.device("cuda" if dev_info.backend == "cuda" else "cpu")
                        use_fp16 = bool(dev_info.fp16 and device.type == "cuda")
                        cache_key = (model_name, str(device), use_fp16)

                        with _MODEL_CACHE_LOCK:
                            model = _MODEL_CACHE.get(cache_key)
                            if model is None:
                                model = load_realesrgan_model(
                                    pth_path,
                                    scale=native_scale,
                                    device=device,
                                    fp16=use_fp16,
                                )
                                _MODEL_CACHE[cache_key] = model

                        def torch_kernel(tile: np.ndarray, scale: int) -> np.ndarray:
                            h, w = tile.shape[:2]
                            # pixel_unshuffle(2) requires even spatial dims
                            mod_pad = 4 if native_scale == 1 else (2 if native_scale == 2 else 1)
                            pad_h = (mod_pad - h % mod_pad) % mod_pad
                            pad_w = (mod_pad - w % mod_pad) % mod_pad

                            tensor = torch.from_numpy(
                                np.transpose(tile, (2, 0, 1))[None, ...]
                            ).to(device=device, dtype=torch.float16 if use_fp16 else torch.float32)
                            if pad_h or pad_w:
                                tensor = F.pad(tensor, (0, pad_w, 0, pad_h), mode="reflect")

                            with torch.inference_mode():
                                out = model(tensor)

                            if pad_h or pad_w:
                                out = out[:, :, : h * native_scale, : w * native_scale]

                            out_np = (
                                out[0]
                                .detach()
                                .float()
                                .clamp(0.0, 1.0)
                                .permute(1, 2, 0)
                                .cpu()
                                .numpy()
                            )
                            return ensure_rgb_float32(out_np)

                        return torch_kernel, native_scale
            except Exception as exc:
                logger.warning("PyTorch Real-ESRGAN load failed for %s: %s", model_name, exc)

        return _deterministic_detail_upscale_kernel, int(config.ai.upscale_factor)

    def upscale_and_restore(
        self,
        image_rgb: np.ndarray,
        config: PipelineConfig,
        *,
        progress_cb: Optional[TileProgressCB] = None,
        cancel_cb: Optional[CancelCB] = None,
    ) -> np.ndarray:
        img = ensure_rgb_float32(image_rgb)
        h, w = img.shape[:2]
        target_scale = int(config.ai.upscale_factor)
        tile_size = self._get_tile_size()
        kernel, native_scale = self._build_kernel(config)

        ai_out = run_tiled_inference(
            img,
            scale=native_scale,
            tile_size=tile_size,
            tile_pad=self._tile_pad,
            tile_fn=kernel,
            progress_cb=progress_cb,
            cancel_cb=cancel_cb,
        )

        # Match requested target_scale when model native scale differs (e.g. 4x model -> 2x or 1x)
        if native_scale != target_scale:
            target_w, target_h = w * target_scale, h * target_scale
            interp = cv2.INTER_AREA if target_scale < native_scale else cv2.INTER_LANCZOS4
            ai_out = cv2.resize(ai_out, (target_w, target_h), interpolation=interp)

        # Blend with bicubic baseline according to ai.blend_opacity
        opacity = float(np.clip(config.ai.blend_opacity, 0.0, 1.0))
        if opacity < 0.999:
            baseline = (
                cv2.resize(img, (w * target_scale, h * target_scale), interpolation=cv2.INTER_CUBIC)
                if target_scale > 1
                else img
            )
            ai_out = baseline * (1.0 - opacity) + ai_out * opacity

        return ensure_rgb_float32(ai_out)
