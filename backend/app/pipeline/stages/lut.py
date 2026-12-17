"""3D .cube LUT parser, trilinear interpolator, and built-in camera profile LUT generator."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np

from app.pipeline.stages.base import ImageStage, ensure_rgb_float32
from app.schemas.pipeline import PipelineConfig

LUTS_DIR = Path(__file__).resolve().parent.parent.parent / "assets" / "luts"

BUILTIN_LUTS: Dict[str, Tuple[str, str]] = {
    "modern_neutral": (
        "Modern Neutral",
        "Balanced modern CMOS contrast & clean neutral whites",
    ),
    "daylight_crisp": (
        "Daylight Crisp",
        "Punchy micro-contrast, crisp greens & sky separation",
    ),
    "warm_cinema": (
        "Warm Cinema",
        "Golden highlights with neutralized green casts from old scans",
    ),
    "vivid_modern": (
        "Vivid Modern",
        "Modern smartphone HDR-inspired color pop & richness",
    ),
    "vintage_faithful": (
        "Vintage Faithful",
        "Restores clarity while preserving original film/CCD palette",
    ),
}


def parse_cube_lut(path: Path) -> tuple[np.ndarray, int]:
    """Parse an Adobe .cube 3D LUT file into a (N, N, N, 3) float32 array."""
    size = 0
    rows: list[list[float]] = []

    with path.open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            upper = line.upper()
            if upper.startswith("TITLE") or upper.startswith("DOMAIN_MIN") or upper.startswith("DOMAIN_MAX"):
                continue
            if upper.startswith("LUT_3D_SIZE"):
                size = int(line.split()[1])
                continue
            parts = line.split()
            if len(parts) == 3:
                rows.append([float(parts[0]), float(parts[1]), float(parts[2])])

    if size <= 1 or len(rows) != size**3:
        raise ValueError(f"Invalid .cube LUT file {path}: expected {size**3} entries, got {len(rows)}")

    arr = np.asarray(rows, dtype=np.float32)
    # .cube order: R varies fastest, then G, then B -> reshape (B, G, R, 3) then transpose to (R, G, B, 3)
    lut = arr.reshape((size, size, size, 3)).transpose(2, 1, 0, 3)
    return np.ascontiguousarray(lut), size


def _apply_trilinear_lut_chunk(chunk: np.ndarray, lut: np.ndarray) -> np.ndarray:
    size = lut.shape[0]
    scaled = np.clip(chunk, 0.0, 1.0) * (size - 1)

    r_idx = np.minimum(np.floor(scaled[:, :, 0]).astype(np.int32), size - 2)
    g_idx = np.minimum(np.floor(scaled[:, :, 1]).astype(np.int32), size - 2)
    b_idx = np.minimum(np.floor(scaled[:, :, 2]).astype(np.int32), size - 2)

    dr = (scaled[:, :, 0] - r_idx)[:, :, None]
    dg = (scaled[:, :, 1] - g_idx)[:, :, None]
    db = (scaled[:, :, 2] - b_idx)[:, :, None]

    c000 = lut[r_idx, g_idx, b_idx]
    c100 = lut[r_idx + 1, g_idx, b_idx]
    c010 = lut[r_idx, g_idx + 1, b_idx]
    c110 = lut[r_idx + 1, g_idx + 1, b_idx]
    c001 = lut[r_idx, g_idx, b_idx + 1]
    c101 = lut[r_idx + 1, g_idx, b_idx + 1]
    c011 = lut[r_idx, g_idx + 1, b_idx + 1]
    c111 = lut[r_idx + 1, g_idx + 1, b_idx + 1]

    c00 = c000 * (1.0 - dr) + c100 * dr
    c10 = c010 * (1.0 - dr) + c110 * dr
    c01 = c001 * (1.0 - dr) + c101 * dr
    c11 = c011 * (1.0 - dr) + c111 * dr

    c0 = c00 * (1.0 - dg) + c10 * dg
    c1 = c01 * (1.0 - dg) + c11 * dg

    out = c0 * (1.0 - db) + c1 * db
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def apply_trilinear_lut(image: np.ndarray, lut: np.ndarray, chunk_rows: int = 512) -> np.ndarray:
    """Vectorized trilinear interpolation of a 3D LUT in row chunks to bound peak memory."""
    h = image.shape[0]
    if h <= chunk_rows:
        return _apply_trilinear_lut_chunk(image, lut)

    out = np.empty_like(image, dtype=np.float32)
    for y0 in range(0, h, chunk_rows):
        y1 = min(y0 + chunk_rows, h)
        out[y0:y1] = _apply_trilinear_lut_chunk(image[y0:y1], lut)
    return out


@lru_cache(maxsize=16)
def load_lut(name: str) -> np.ndarray:
    ensure_builtin_luts()
    path = LUTS_DIR / f"{name}.cube"
    if not path.exists():
        raise FileNotFoundError(f"LUT '{name}' not found at {path}")
    lut, _ = parse_cube_lut(path)
    return lut


def _write_cube_file(path: Path, title: str, size: int, transform_fn: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f'TITLE "{title}"', f"LUT_3D_SIZE {size}", "DOMAIN_MIN 0.0 0.0 0.0", "DOMAIN_MAX 1.0 1.0 1.0"]
    denom = float(size - 1)
    # .cube order: B outer, G middle, R inner
    for b_i in range(size):
        for g_i in range(size):
            for r_i in range(size):
                rgb = np.array([r_i / denom, g_i / denom, b_i / denom], dtype=np.float32)
                out = np.clip(transform_fn(rgb), 0.0, 1.0)
                lines.append(f"{out[0]:.6f} {out[1]:.6f} {out[2]:.6f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def ensure_builtin_luts(size: int = 17) -> None:
    """Programmatically generate the 5 built-in modern camera .cube LUTs if missing."""
    LUTS_DIR.mkdir(parents=True, exist_ok=True)

    def modern_neutral(rgb: np.ndarray) -> np.ndarray:
        # Subtle S-curve + clean neutral whites
        s = rgb * rgb * (3.0 - 2.0 * rgb)
        return 0.72 * rgb + 0.28 * s

    def daylight_crisp(rgb: np.ndarray) -> np.ndarray:
        lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
        s = rgb * rgb * (3.0 - 2.0 * rgb)
        base = 0.65 * rgb + 0.35 * s
        # Slight cool sky / crisp contrast
        sat = lum + (base - lum) * 1.12
        sat[2] = np.clip(sat[2] * 1.03, 0.0, 1.0)
        return sat

    def warm_cinema(rgb: np.ndarray) -> np.ndarray:
        lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
        out = rgb.copy()
        # Warm highlights, neutralize green cast in midtones
        out[0] = np.clip(out[0] + 0.04 * lum, 0.0, 1.0)
        out[1] = np.clip(out[1] * 0.98, 0.0, 1.0)
        out[2] = np.clip(out[2] + 0.02 * (1.0 - lum) - 0.02 * lum, 0.0, 1.0)
        s = out * out * (3.0 - 2.0 * out)
        return 0.7 * out + 0.3 * s

    def vivid_modern(rgb: np.ndarray) -> np.ndarray:
        lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
        s = rgb * rgb * (3.0 - 2.0 * rgb)
        base = 0.6 * rgb + 0.4 * s
        return lum + (base - lum) * 1.24

    def vintage_faithful(rgb: np.ndarray) -> np.ndarray:
        # Gentle shadow lift + preserved vintage palette
        lifted = 0.02 + 0.98 * rgb
        s = lifted * lifted * (3.0 - 2.0 * lifted)
        return 0.82 * lifted + 0.18 * s

    generators = {
        "modern_neutral": ("Modern Neutral", modern_neutral),
        "daylight_crisp": ("Daylight Crisp", daylight_crisp),
        "warm_cinema": ("Warm Cinema", warm_cinema),
        "vivid_modern": ("Vivid Modern", vivid_modern),
        "vintage_faithful": ("Vintage Faithful", vintage_faithful),
    }

    for key, (title, fn) in generators.items():
        target = LUTS_DIR / f"{key}.cube"
        if not target.exists():
            _write_cube_file(target, title, size, fn)


class LutStage(ImageStage):
    """Applies a selected 3D .cube LUT blended by lut_strength."""

    name = "lut"

    def is_enabled(self, config: PipelineConfig) -> bool:
        return bool(config.color.camera_profile_lut) and config.color.lut_strength > 0.0

    def process(self, image: np.ndarray, config: PipelineConfig, **kwargs: Any) -> np.ndarray:
        img = ensure_rgb_float32(image)
        if not self.is_enabled(config):
            return img

        lut_name = config.color.camera_profile_lut
        if not lut_name or lut_name == "none":
            return img

        try:
            lut = load_lut(lut_name)
        except FileNotFoundError:
            return img

        graded = apply_trilinear_lut(img, lut)
        strength = float(np.clip(config.color.lut_strength, 0.0, 1.0))
        out = img * (1.0 - strength) + graded * strength
        return ensure_rgb_float32(out)
