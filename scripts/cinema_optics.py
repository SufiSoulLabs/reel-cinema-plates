#!/usr/bin/env python3
"""Color & Look Single Source of Truth (v6.1 — Non-Destructive Look Presets + OKLab Palette Lock).

Provides:
  - `LOOK_PRESETS`: Non-destructive tone/color/grain presets shared with `cinema_worker.py` H100 GPU finish.
  - `EXHIBIT_B_BANNED_LIGHT_EVENTS`: Brand safety guard for `exhibit-b` (`graphic_twilight`).
  - `srgb_to_oklab` / `oklab_to_srgb` / `match_shot_palette`: Perceptual cross-shot OKLab pigment lock ($0.00 CPU).
"""
from __future__ import annotations

import numpy as np

_SRGB_U8_GRID = np.linspace(0.0, 1.0, 256, dtype=np.float32)
_SRGB_TO_LIN_U8_LUT = np.where(
    _SRGB_U8_GRID <= 0.04045,
    _SRGB_U8_GRID / 12.92,
    np.power((_SRGB_U8_GRID + 0.055) / 1.055, 2.4),
).astype(np.float32)

ALLOWED_PAINTED_LIGHT_EVENTS = frozenset({
    "hearth_breath",
    "passing_lantern",
    "lighthouse_sweep",
    "storm_flash",
    "venetian_drift",
})
EXHIBIT_B_BANNED_LIGHT_EVENTS = frozenset({"venetian_drift"})

# Single Source of Truth: Non-destructive v6.1 Look Presets (no sRGB blue-kill or 0.82 peak crush!)
# `grain_strength` adds subtle luma-weighted organic paper/film micro-grain on H100 (<0.5ms/f) to kill plastic RIFE sheen.
LOOK_PRESETS: dict[str, dict[str, float | bool]] = {
    "graphic_twilight": {
        "blue_restraint": 0.0,
        "sat_scale": 1.02,
        "black_floor": 0.012,
        "white_scale": 0.968,
        "gamma": 1.02,
        "halation": 0.04,
        "vignette_strength": 0.12,
        "grain_strength": 0.008,
        "exhibit_b_safe": True,
    },
    "optical_nocturne": {
        "blue_restraint": 0.0,
        "sat_scale": 1.04,
        "black_floor": 0.008,
        "white_scale": 0.980,
        "gamma": 1.00,
        "halation": 0.07,
        "vignette_strength": 0.14,
        "grain_strength": 0.007,
        "exhibit_b_safe": False,
    },
    "noir_painted": {
        "blue_restraint": 0.08,
        "sat_scale": 0.95,
        "black_floor": 0.016,
        "white_scale": 0.900,
        "gamma": 1.04,
        "halation": 0.03,
        "vignette_strength": 0.16,
        "grain_strength": 0.012,
        "exhibit_b_safe": False,
    },
    "custom": {
        "blue_restraint": 0.0,
        "sat_scale": 1.00,
        "black_floor": 0.000,
        "white_scale": 1.000,
        "gamma": 1.00,
        "halation": 0.02,
        "vignette_strength": 0.08,
        "grain_strength": 0.000,
        "exhibit_b_safe": False,
    },
}


def srgb_to_oklab(rgb: np.ndarray) -> np.ndarray:
    """Convert uint8 [0, 255] or float32 sRGB [0, 1] (..., 3) to perceptual OKLab (L in [0,1], a, b)."""
    if rgb.dtype == np.uint8:
        lin = _SRGB_TO_LIN_U8_LUT[rgb]
    else:
        c = np.clip(rgb.astype(np.float32), 0.0, 1.0)
        lin = np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4))
    r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]
    l = np.cbrt(np.maximum(0.0, 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b))
    m = np.cbrt(np.maximum(0.0, 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b))
    s = np.cbrt(np.maximum(0.0, 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b))
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return np.stack([L, A, B], axis=-1).astype(np.float32)


def oklab_to_srgb(lab: np.ndarray) -> np.ndarray:
    """Convert perceptual OKLab (..., 3) back to clipped float32 sRGB [0, 1]."""
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    l_ = L + 0.3963377774 * A + 0.2158037573 * B
    m_ = L - 0.1055613458 * A - 0.0638541728 * B
    s_ = L - 0.0894841775 * A - 1.2914855480 * B
    l, m, s = l_ * l_ * l_, m_ * m_ * m_, s_ * s_ * s_
    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    lin = np.clip(np.stack([r, g, b], axis=-1), 0.0, 1.0)
    srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1.0 / 2.4) - 0.055)
    return np.clip(srgb, 0.0, 1.0).astype(np.float32)


def match_shot_palette(
    frames: list[np.ndarray],
    ref_rgb: np.ndarray,
    *,
    strength: float = 0.65,
) -> list[np.ndarray]:
    """Harmonize a shot sequence's OKLab pigment board (shadow floor, ceiling, chroma) to a reference painting."""
    if not frames or strength <= 1e-4:
        return frames
    s = float(np.clip(strength, 0.0, 1.0))
    ref_sub = ref_rgb[::2, ::2] if min(ref_rgb.shape[:2]) >= 256 else ref_rgb
    ref_lab = srgb_to_oklab(ref_sub)
    r_mean = ref_lab.reshape(-1, 3).mean(axis=0)
    r_std = np.maximum(ref_lab.reshape(-1, 3).std(axis=0), 1e-3)

    sample_idx = sorted(set([0, len(frames) // 2, len(frames) - 1]))
    src_labs = []
    for si in sample_idx:
        fr = frames[si]
        fr_sub = fr[::2, ::2] if min(fr.shape[:2]) >= 256 else fr
        src_labs.append(srgb_to_oklab(fr_sub).reshape(-1, 3))
    cat = np.concatenate(src_labs, axis=0)
    s_mean = cat.mean(axis=0)
    s_std = np.maximum(cat.std(axis=0), 1e-3)
    gain = np.clip(r_std / s_std, 0.78, 1.30).astype(np.float32)

    out: list[np.ndarray] = []
    for fr in frames:
        is_u8 = fr.dtype == np.uint8
        lab = srgb_to_oklab(fr)
        matched = (lab - s_mean) * gain + r_mean
        blended = lab * (1.0 - s) + matched * s
        rgb_out = oklab_to_srgb(blended)
        if is_u8:
            out.append(np.clip(rgb_out * 255.0, 0.0, 255.0).round().astype(np.uint8))
        else:
            out.append(rgb_out)
    return out
