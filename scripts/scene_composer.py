#!/usr/bin/env python3
"""Universal Composable Headless Blender 4.0.2 Scene Engine ($0.00 CPU).

Replaces hardcoded single-room presets with 5 orthogonal, multiplicative axes:
  1. stage   (7 parameterized architectural/macro spaces)
  2. opener  (7 animated/Start-Covered foreground portals: dilating_iris, swinging_doors, spinning_gears, ...)
  3. props   (any Poly Haven CC0-1.0 photogrammetry GLTF or custom GLB, auto-scaled to target meters)
  4. physics (static | rotate | swing_open | rigidbody_freeze bullet-time | orbit_ring)
  5. camera  (7 PACE auto-aiming camera grammars: push_through, probe_slalom, vertigo_dolly_zoom, ...)

Exports clay_f01.png + clay_f48.png (for Clay-to-Photoreal Frame-0 Pixel-Lock), clip-global Mist Z
(depth_*.png + depth_norm.mp4), AND exact smooth camera-space Normals (normal_*.png) in one fast CPU run.
"""
from __future__ import annotations

import glob
import math
import os
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from scripts.polyhaven_cache import ensure_cc0_gltf


def _read_depth_png_linear(path: str | Path) -> np.ndarray:
    """Read 16-bit linear Mist PNG (`uint16 / 65535`) or legacy 8-bit sRGB PNG (`(u8 / 255)^2.2`)."""
    with Image.open(path) as im:
        raw = np.asarray(im)
    if raw.dtype == np.uint16 or raw.dtype == np.int32:
        arr = raw[..., 0] if raw.ndim == 3 else raw
        return np.clip(arr.astype(np.float32) / 65535.0, 0.0, 1.0)
    gray = raw[..., 0] if raw.ndim == 3 else raw
    return np.power(np.clip(gray.astype(np.float32) / 255.0, 0.0, 1.0), 2.2)


def clear_stale_pngs(directory: Path, patterns: tuple[str, ...]) -> None:
    """Remove leftover frame PNGs before a re-render so shorter runs never pick up old tail frames."""
    if not directory.is_dir():
        return
    for pat in patterns:
        for fp in directory.glob(pat):
            fp.unlink(missing_ok=True)


def normalize_depth_sequence(
    raw_dir: Path,
    out_mp4: Path,
    *,
    fps: int = 16,
    gamma: float = 1.15,
) -> Path:
    """Convert raw Blender Mist depth (16-bit linear or legacy 8-bit sRGB) to clip-global MiDaS-range contrast."""
    files = sorted(glob.glob(str(raw_dir / "depth_*.png")))
    if not files:
        raise FileNotFoundError(f"No depth_*.png frames found in {raw_dir}")
    lin = [_read_depth_png_linear(f) for f in files]
    stack = np.stack(lin, axis=0)
    lo = float(np.percentile(stack, 1.0))
    hi = float(np.percentile(stack, 99.5))
    span = max(0.05, hi - lo)

    norm_dir = raw_dir / "depth_norm"
    norm_dir.mkdir(parents=True, exist_ok=True)
    clear_stale_pngs(norm_dir, ("d_*.png",))
    for idx, a in enumerate(lin, 1):
        n = np.clip((a - lo) / span, 0.0, 1.0)
        u8 = np.clip((0.02 + 0.96 * np.power(n, float(gamma))) * 255.0, 0, 255).astype(np.uint8)
        Image.fromarray(u8, mode="L").convert("RGB").save(norm_dir / f"d_{idx:04d}.png")

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-framerate", str(fps),
            "-i", str(norm_dir / "d_%04d.png"),
            "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        check=True,
    )
    return out_mp4

ALLOWED_STAGES = frozenset({
    "chamber",
    "corridor",
    "colonnade",
    "vertical_shaft",
    "tabletop_macro",
    "open_terrace",
    "void_pedestal",
    "rain_alley",
    "spiral_stairwell",
    "attic_skylight",
    "night_train_car",
    "observatory_dome",
})
ALLOWED_OPENERS = frozenset({
    "none",
    "dilating_iris",
    "swinging_doors",
    "slalom_pillars",
    "spinning_gears",
    "split_monolith",
    "arched_window",
})
ALLOWED_PHYSICS = frozenset({
    "static",
    "rotate",
    "rigidbody_freeze",
    "orbit_ring",
    "sway_pendulum",
    "float_drift",
    "cloth_breeze",
    "water_ripple",
})
ALLOWED_CAMERAS = frozenset({
    "push_through",
    "arc_push",
    "probe_slalom",
    "vertigo_dolly_zoom",
    "bullet_orbit_180",
    "cinebot_plunge",
    "crane_rise",
    "whip_reveal",
})
ALLOWED_CAMERA_EASES = frozenset({
    "linear",
    "breach_settle",
    "slow_surge",
    "pendulum_breath",
})
ALLOWED_LIGHTING_MOODS = frozenset({
    "hopper_moonlight_slash",
    "noir_venetian_slats",
    "candle_chiaroscuro_pool",
    "studio_clay",
})
ALLOWED_KINETIC_ACCENTS = frozenset({
    "none",
    "swaying_lamp",
    "drifting_slats",
})
ALLOWED_LIVING_ZONE_KINDS = frozenset({
    "flame_core",
    "rain_pane",
    "smoke_plume",
    "dust_beam",
})


def _ease_camera_t(t_raw: float, ease: str = "linear") -> float:
    """Map linear normalized time [0, 1] through a cinematic camera velocity curve."""
    t = max(0.0, min(1.0, float(t_raw)))
    if ease == "breach_settle":
        return 1.0 - (1.0 - t) ** 2.4
    if ease == "slow_surge":
        return t ** 2.1
    if ease == "pendulum_breath":
        return 0.5 - 0.5 * math.cos(math.pi * t)
    return t


def validate_scene_spec(spec: dict[str, Any]) -> list[str]:
    """Validate a composable SceneSpec offline ($0.00) before launching Blender."""
    errs: list[str] = []
    if not isinstance(spec, dict):
        return ["scene_spec must be a dict"]
    stage = str(spec.get("stage", "corridor")).strip()
    opener = str(spec.get("opener", "dilating_iris")).strip()
    camera = str(spec.get("camera", "push_through")).strip()
    ease = str(spec.get("camera_ease", "linear")).strip()
    mood = str(spec.get("lighting_mood", "hopper_moonlight_slash")).strip()
    accent = str(spec.get("kinetic_accent", "none")).strip()
    if stage not in ALLOWED_STAGES:
        errs.append(f"invalid stage {stage!r}; allowed={sorted(ALLOWED_STAGES)}")
    if opener not in ALLOWED_OPENERS:
        errs.append(f"invalid opener {opener!r}; allowed={sorted(ALLOWED_OPENERS)}")
    if camera not in ALLOWED_CAMERAS:
        errs.append(f"invalid camera {camera!r}; allowed={sorted(ALLOWED_CAMERAS)}")
    if ease not in ALLOWED_CAMERA_EASES:
        errs.append(f"invalid camera_ease {ease!r}; allowed={sorted(ALLOWED_CAMERA_EASES)}")
    if mood not in ALLOWED_LIGHTING_MOODS:
        errs.append(f"invalid lighting_mood {mood!r}; allowed={sorted(ALLOWED_LIGHTING_MOODS)}")
    if accent not in ALLOWED_KINETIC_ACCENTS:
        errs.append(f"invalid kinetic_accent {accent!r}; allowed={sorted(ALLOWED_KINETIC_ACCENTS)}")
    for idx, pr in enumerate(spec.get("props") or []):
        if not isinstance(pr, dict):
            errs.append(f"props[{idx}] must be a dict")
            continue
        phys = str(pr.get("physics", "static")).strip()
        if phys not in ALLOWED_PHYSICS:
            errs.append(f"props[{idx}]: invalid physics {phys!r}; allowed={sorted(ALLOWED_PHYSICS)}")
        if not (pr.get("polyhaven_id") or pr.get("glb_path") or pr.get("primitive")):
            errs.append(f"props[{idx}]: requires 'polyhaven_id', 'glb_path', or 'primitive'")
    for idx, lz in enumerate(spec.get("living_zones") or []):
        if not isinstance(lz, dict):
            errs.append(f"living_zones[{idx}] must be a dict")
            continue
        kind = str(lz.get("kind", "flame_core")).strip()
        if kind not in ALLOWED_LIVING_ZONE_KINDS:
            errs.append(f"living_zones[{idx}]: invalid kind {kind!r}; allowed={sorted(ALLOWED_LIVING_ZONE_KINDS)}")
        loc = lz.get("loc")
        if not (isinstance(loc, (list, tuple)) and len(loc) == 3):
            errs.append(f"living_zones[{idx}]: requires 3D 'loc' [x, y, z]")
    for idx, vs in enumerate(spec.get("volumetric_shafts") or []):
        if not isinstance(vs, dict):
            errs.append(f"volumetric_shafts[{idx}] must be a dict")
            continue
        loc = vs.get("loc")
        if not (isinstance(loc, (list, tuple)) and len(loc) == 3):
            errs.append(f"volumetric_shafts[{idx}]: requires 3D 'loc' [x, y, z]")
        tgt = vs.get("target")
        if tgt is not None and not (isinstance(tgt, (list, tuple)) and len(tgt) == 3):
            errs.append(f"volumetric_shafts[{idx}]: 'target' must be a 3D [x, y, z] list")
    return errs


def _clamp_pts_for_stage(stage: str, pts: list[tuple[float, float, float]], hy: float) -> list[tuple[float, float, float]]:
    """Keep camera waypoints strictly inside closed cylindrical/shaft stages so walls never block the lens."""
    if stage == "observatory_dome":
        r_max = 2.55  # interior dome ribs sit at r=2.95m around (0, hy)
    elif stage == "spiral_stairwell":
        r_max = 2.25  # circular stone walls sit at r=2.75m around (0, hy)
    elif stage == "vertical_shaft":
        half = 1.85   # 4 shaft walls sit at ±2.20m around (0, hy)
        return [(max(-half, min(half, x)), max(hy - half, min(hy + half, y)), z) for x, y, z in pts]
    else:
        return pts
    clamped: list[tuple[float, float, float]] = []
    for x, y, z in pts:
        dy = y - hy
        r = math.hypot(x, dy)
        if r > r_max:
            sc = r_max / r
            clamped.append((x * sc, hy + dy * sc, z))
        else:
            clamped.append((x, y, z))
    return clamped


def _camera_curve_for_spec(spec: dict[str, Any]) -> dict[str, Any]:
    """PACE-style bounding-box camera solver (arXiv:2609.19853): frames any hero target cleanly."""
    stage = str(spec.get("stage", "corridor")).strip()
    cam = str(spec.get("camera", "push_through")).strip()
    hx, hy, hz = [float(v) for v in spec.get("hero_pos", (0.0, 3.10, 1.06))]
    hero_h = max(0.18, float(spec.get("hero_height_m", 0.42)))
    standoff = max(0.65, min(2.2, hero_h * 2.45))

    if cam == "push_through":
        cfg = {
            "lens": float(spec.get("lens", 24.0)),
            "lens_end": float(spec.get("lens_end", 32.0)),
            "vertigo_lock": False,
            "bank_deg": float(spec.get("bank_deg", 3.5)),
            "mist_start": 0.14,
            "mist_depth": 11.0,
            "pts": [
                (-0.18, -1.65, hz + 0.18),
                (-0.08, -0.52, hz + 0.14),
                (0.03, 0.55, hz + 0.10),
                (0.06, hy - standoff * 1.45, hz + 0.06),
                (0.02, hy - standoff * 1.08, hz + 0.03),
                (0.0, hy - standoff * 0.88, hz + 0.02),
            ],
            "tgt_start": (hx, hy - 0.65, hz + 0.08),
            "tgt_end": (hx, hy, hz),
        }
    elif cam == "arc_push":
        cfg = {
            "lens": float(spec.get("lens", 24.0)),
            "lens_end": float(spec.get("lens_end", 31.0)),
            "vertigo_lock": False,
            "bank_deg": float(spec.get("bank_deg", 2.2)),
            "mist_start": 0.14,
            "mist_depth": 11.0,
            "pts": [
                (-0.34, -1.55, hz + 0.12),
                (-0.24, -0.45, hz + 0.18),
                (-0.02, 0.62, hz + 0.22),
                (0.24, hy - standoff * 1.48, hz + 0.14),
                (0.16, hy - standoff * 1.12, hz + 0.06),
                (0.04, hy - standoff * 0.90, hz + 0.02),
            ],
            "tgt_start": (hx - 0.06, hy - 0.55, hz + 0.06),
            "tgt_end": (hx, hy, hz),
        }
    elif cam == "probe_slalom":
        cfg = {
            "lens": float(spec.get("lens", 22.0)),
            "lens_end": float(spec.get("lens_end", 28.0)),
            "vertigo_lock": False,
            "bank_deg": float(spec.get("bank_deg", 4.5)),
            "mist_start": 0.10,
            "mist_depth": 8.0,
            "pts": [
                (-0.30, -0.45, hz - 0.06),
                (0.24, 0.35, hz - 0.04),
                (-0.20, 1.15, hz - 0.02),
                (0.10, 1.85, hz),
                (0.02, hy - standoff * 0.95, hz + 0.02),
                (0.0, hy - standoff * 0.78, hz + 0.02),
            ],
            "tgt_start": (hx, hy - 0.50, hz),
            "tgt_end": (hx, hy, hz),
        }
    elif cam == "vertigo_dolly_zoom":
        cfg = {
            "lens": float(spec.get("lens", 24.0)),
            "lens_end": float(spec.get("lens_end", 72.0)),
            "vertigo_lock": True,
            "bank_deg": 0.0,
            "mist_start": 0.15,
            "mist_depth": 14.0,
            "pts": [
                (hx, hy - 1.35, hz + 0.04),
                (hx, hy - 1.90, hz + 0.04),
                (hx, hy - 2.45, hz + 0.04),
                (hx, hy - 3.00, hz + 0.04),
                (hx, hy - 3.55, hz + 0.04),
                (hx, hy - 4.05, hz + 0.04),
            ],
            "tgt_start": (hx, hy, hz),
            "tgt_end": (hx, hy, hz),
        }
    elif cam == "bullet_orbit_180":
        r = max(1.15, standoff * 1.25)
        angles = [math.radians(-145 + i * 36.0) for i in range(6)]
        pts = [(hx + r * math.sin(a), hy - r * math.cos(a), hz + 0.12 + 0.06 * math.sin(i)) for i, a in enumerate(angles)]
        cfg = {
            "lens": float(spec.get("lens", 35.0)),
            "lens_end": float(spec.get("lens_end", 38.0)),
            "vertigo_lock": False,
            "bank_deg": float(spec.get("bank_deg", 3.0)),
            "mist_start": 0.14,
            "mist_depth": 10.5,
            "pts": pts,
            "tgt_start": (hx, hy, hz),
            "tgt_end": (hx, hy, hz),
        }
    elif cam == "cinebot_plunge":
        cfg = {
            "lens": float(spec.get("lens", 26.0)),
            "lens_end": float(spec.get("lens_end", 36.0)),
            "vertigo_lock": False,
            "bank_deg": float(spec.get("bank_deg", 6.0)),
            "mist_start": 0.14,
            "mist_depth": 12.0,
            "pts": [
                (hx + 0.06, hy - 0.15, hz + 2.05),
                (hx + 0.52, hy - 0.60, hz + 1.48),
                (hx + 0.65, hy - 1.05, hz + 0.86),
                (hx + 0.40, hy - 1.32, hz + 0.38),
                (hx + 0.12, hy - standoff * 1.15, hz + 0.12),
                (hx, hy - standoff * 0.92, hz + 0.04),
            ],
            "tgt_start": (hx, hy, hz - 0.05),
            "tgt_end": (hx, hy, hz),
        }
    elif cam == "crane_rise":
        cfg = {
            "lens": float(spec.get("lens", 28.0)),
            "lens_end": float(spec.get("lens_end", 24.0)),
            "vertigo_lock": False,
            "bank_deg": 1.2,
            "mist_start": 0.14,
            "mist_depth": 12.0,
            "pts": [
                (hx, hy - standoff * 0.95, hz - 0.10),
                (hx - 0.15, hy - standoff * 1.15, hz + 0.25),
                (hx - 0.20, hy - standoff * 1.45, hz + 0.72),
                (hx - 0.10, hy - standoff * 1.75, hz + 1.28),
                (hx, hy - standoff * 2.00, hz + 1.78),
                (hx, hy - standoff * 2.20, hz + 2.15),
            ],
            "tgt_start": (hx, hy, hz),
            "tgt_end": (hx, hy + 0.35, hz + 0.08),
        }
    else:  # whip_reveal
        cfg = {
            "lens": float(spec.get("lens", 24.0)),
            "lens_end": float(spec.get("lens_end", 35.0)),
            "vertigo_lock": False,
            "bank_deg": float(spec.get("bank_deg", 7.0)),
            "mist_start": 0.14,
            "mist_depth": 11.0,
            "pts": [
                (hx - 1.45, hy - 2.20, hz + 0.14),
                (hx - 0.85, hy - 1.75, hz + 0.12),
                (hx - 0.25, hy - 1.40, hz + 0.08),
                (hx + 0.12, hy - standoff * 1.18, hz + 0.05),
                (hx + 0.04, hy - standoff * 0.98, hz + 0.03),
                (hx, hy - standoff * 0.88, hz + 0.02),
            ],
            "tgt_start": (hx - 0.90, hy + 0.60, hz + 0.15),
            "tgt_end": (hx, hy, hz),
        }
    cfg["pts"] = _clamp_pts_for_stage(stage, cfg["pts"], hy)
    return cfg


def _eval_spec_pos_tgt(spec: dict[str, Any], t: float) -> tuple[np.ndarray, np.ndarray, float]:
    cfg = _camera_curve_for_spec(spec)
    pts = [np.array(p, dtype=np.float64) for p in cfg["pts"]]
    t_c = max(0.0, min(1.0, float(t)))
    seg_f = t_c * (len(pts) - 1)
    idx = min(int(seg_f), len(pts) - 2)
    u = seg_f - idx
    p0, p1, p2, p3 = pts[max(0, idx - 1)], pts[idx], pts[idx + 1], pts[min(len(pts) - 1, idx + 2)]
    pos = 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * u
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * (u * u)
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * (u * u * u)
    )
    wb = min(1.0, t_c / 0.55)
    wb = wb * wb * (3.0 - 2.0 * wb)
    tgt = np.array(cfg["tgt_start"], dtype=np.float64) * (1.0 - wb) + np.array(cfg["tgt_end"], dtype=np.float64) * wb
    return pos, tgt, t_c


def eval_spec_lens(spec: dict[str, Any], t: float) -> float:
    """Analytical focal length (mm) for any composed SceneSpec at t in [0, 1]."""
    cfg = _camera_curve_for_spec(spec)
    lens0, lens1 = float(cfg["lens"]), float(cfg["lens_end"])
    if cfg.get("vertigo_lock"):
        pos0, tgt0, _ = _eval_spec_pos_tgt(spec, 0.0)
        pos_t, tgt_t, _ = _eval_spec_pos_tgt(spec, t)
        d0 = max(1e-6, float(np.linalg.norm(tgt0 - pos0)))
        return lens0 * (float(np.linalg.norm(tgt_t - pos_t)) / d0)
    t_c = max(0.0, min(1.0, float(t)))
    s = t_c * t_c * (3.0 - 2.0 * t_c)
    return lens0 + (lens1 - lens0) * s


def eval_spec_focus_distance(spec: dict[str, Any], t: float) -> float:
    """Exact optical focus distance (meters) from camera to hero target at t in [0, 1]."""
    pos, tgt, _ = _eval_spec_pos_tgt(spec, t)
    return max(0.15, float(np.linalg.norm(tgt - pos)))


def eval_spec_mist_bounds(spec: dict[str, Any]) -> tuple[float, float]:
    """Return (mist_start_m, mist_depth_m) for a composed SceneSpec."""
    cfg = _camera_curve_for_spec(spec)
    return float(cfg["mist_start"]), float(cfg["mist_depth"])


def build_composed_blender_script(
    spec: dict[str, Any],
    *,
    resolved_gltfs: dict[int, str] | None = None,
    num_frames: int = 65,
    width: int = 480,
    height: int = 832,
    clay_frames: tuple[int, ...] = (1, 24, 48),
    export_normals: bool = True,
    painterly_clay: bool = False,
    painterly_geometry: bool = False,
    stop_before_render: bool = False,
) -> str:
    """Compile a declarative SceneSpec into a self-contained headless Blender 4.0.2 Python script."""
    errs = validate_scene_spec(spec)
    if errs:
        raise ValueError("Invalid SceneSpec:\n  - " + "\n  - ".join(errs))

    stage = str(spec.get("stage", "corridor")).strip()
    opener = str(spec.get("opener", "dilating_iris")).strip()
    ease = str(spec.get("camera_ease", "linear")).strip()
    show_pedestal = bool(spec.get("show_pedestal", True))
    mood = str(spec.get("lighting_mood", "hopper_moonlight_slash")).strip()
    accent = str(spec.get("kinetic_accent", "none")).strip()
    hx, hy, hz = [float(v) for v in spec.get("hero_pos", (0.0, 3.10, 1.06))]
    cfg = _camera_curve_for_spec(spec)
    n_frames = ((max(5, int(num_frames)) - 1) // 4) * 4 + 1
    w, h = (int(width) // 16) * 16, (int(height) // 16) * 16
    p_clay = bool(painterly_clay or spec.get("painterly_clay", False))
    p_geom = bool(painterly_geometry or spec.get("painterly_geometry", False))
    use_clay_frames = tuple(int(f) for f in (spec.get("clay_frames") or clay_frames))
    living_zones = [dict(lz) for lz in (spec.get("living_zones") or [])]
    volumetric_shafts = [dict(vs) for vs in (spec.get("volumetric_shafts") or [])]
    if not volumetric_shafts and bool(spec.get("volumetric_shaft", False)):
        volumetric_shafts = [
            {
                "loc": [hx - 1.45, hy - 0.55, hz + 1.85],
                "target": [hx + 0.35, hy + 0.35, max(0.0, hz - 0.70)],
                "radius_top": 0.22,
                "radius_bottom": 1.15,
                "intensity": 0.78,
            }
        ]
    props_list: list[dict[str, Any]] = []
    gltfs = resolved_gltfs or {}
    for idx, pr in enumerate(spec.get("props") or []):
        entry = dict(pr)
        if idx in gltfs:
            entry["_gltf"] = gltfs[idx]
        elif pr.get("glb_path"):
            entry["_gltf"] = str(pr["glb_path"])
        props_list.append(entry)

    return f'''import math, os
from pathlib import Path
import bpy, bmesh
from mathutils import Matrix, Vector

OUT_DIR = Path(os.environ["OUT_DIR"])
OUT_DIR.mkdir(parents=True, exist_ok=True)
N_FRAMES, W, H = {n_frames}, {w}, {h}
STAGE, OPENER = {stage!r}, {opener!r}
CAMERA_EASE, SHOW_PEDESTAL = {ease!r}, {show_pedestal!r}
LIGHTING_MOOD, KINETIC_ACCENT = {mood!r}, {accent!r}
HERO_POS = Vector(({hx!r}, {hy!r}, {hz!r}))
PTS = [Vector(p) for p in {cfg["pts"]!r}]
TGT_START, TGT_END = Vector({cfg["tgt_start"]!r}), Vector({cfg["tgt_end"]!r})
LENS_START, LENS_END, VERTIGO_LOCK = {float(cfg["lens"])!r}, {float(cfg["lens_end"])!r}, {bool(cfg["vertigo_lock"])!r}
MIST_START, MIST_DEPTH, BANK_DEG = {float(cfg["mist_start"])!r}, {float(cfg["mist_depth"])!r}, {float(cfg["bank_deg"])!r}
CLAY_FRAMES = {use_clay_frames!r}
EXPORT_NORMALS = {bool(export_normals)!r}
PAINTERLY_CLAY = {p_clay!r}
PAINTERLY_GEOM = {p_geom!r}
STOP_BEFORE_RENDER = {bool(stop_before_render)!r}
PROPS = {props_list!r}
LIVING_ZONES = {living_zones!r}
VOLUMETRIC_SHAFTS = {volumetric_shafts!r}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def mat(name, col, rough=0.72, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m

def box(n, loc, sz, m, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = n; o.scale = (sz[0]/2, sz[1]/2, sz[2]/2); o.data.materials.append(m); return o

def cyl(n, loc, r, d, m, rot=(0,0,0), v=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = n; o.data.materials.append(m); return o

def add_gear(name, loc, r_outer, r_inner, teeth, thick, m, rot=(math.pi/2, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    steps = teeth * 4
    pts_o, pts_i = [], []
    for k in range(steps):
        ang = (k / steps) * math.tau
        rad = r_outer if (k % 4 in (1, 2)) else (r_outer * 0.86)
        pts_o.append((math.cos(ang) * rad, math.sin(ang) * rad))
        pts_i.append((math.cos(ang) * r_inner, math.sin(ang) * r_inner))
    z0, z1 = -thick / 2.0, thick / 2.0
    vo0 = [bm.verts.new((x, y, z0)) for x, y in pts_o]
    vo1 = [bm.verts.new((x, y, z1)) for x, y in pts_o]
    vi0 = [bm.verts.new((x, y, z0)) for x, y in pts_i]
    vi1 = [bm.verts.new((x, y, z1)) for x, y in pts_i]
    for k in range(steps):
        kn = (k + 1) % steps
        bm.faces.new((vo0[k], vo0[kn], vo1[kn], vo1[k]))
        bm.faces.new((vi0[kn], vi0[k], vi1[k], vi1[kn]))
        bm.faces.new((vi0[k], vo0[k], vo0[kn], vi0[kn]))
        bm.faces.new((vo1[k], vi1[k], vi1[kn], vo1[kn]))
    bm.normal_update(); bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.location = loc; obj.rotation_euler = rot; obj.data.materials.append(m)
    return obj

m_stone = mat("Stone", (0.42, 0.42, 0.44), 0.82, 0.05)
m_wood = mat("Wood", (0.24, 0.15, 0.10), 0.52, 0.0)
m_plaster = mat("Plaster", (0.62, 0.58, 0.52), 0.80, 0.0)
m_iron = mat("Iron", (0.14, 0.15, 0.17), 0.40, 0.85)
m_brass = mat("Brass", (0.76, 0.56, 0.24), 0.26, 0.92)
m_brick = mat("Brick", (0.30, 0.24, 0.22), 0.84, 0.0)

# --- 1) PARAMETERIZED STAGE ---
hy_val = HERO_POS.y
if STAGE == "corridor":
    box("Floor", (0, 3.0, -0.05), (4.4, 12.0, 0.12), m_stone)
    box("Ceil", (0, 3.0, 3.45), (4.4, 12.0, 0.14), m_stone)
    box("WallL", (-2.15, 3.0, 1.72), (0.24, 12.0, 3.6), m_stone)
    box("WallR", (2.15, 3.0, 1.72), (0.24, 12.0, 3.6), m_stone)
    box("WallB", (0, 8.2, 1.72), (4.4, 0.26, 3.6), m_stone)
    for ry in (-0.8, 0.8, 2.2, 3.6, 5.0, 6.4):
        box(f"RibT_{{ry}}", (0, ry, 3.24), (4.0, 0.28, 0.34), m_stone)
        for sx in (-1.82, 1.82):
            box(f"RibP_{{sx}}_{{ry}}", (sx, ry, 1.70), (0.32, 0.34, 3.38), m_stone)
    # Recessed tall architectural slit window on far back wall
    for mx in (-0.32, 0.0, 0.32):
        box(f"BackMullion_{{mx}}", (mx, 7.95, 1.85), (0.06, 0.10, 2.30), m_iron)
    for mz in (1.25, 1.85, 2.45):
        box(f"BackTransom_{{mz}}", (0, 7.95, mz), (1.30, 0.09, 0.06), m_iron)
    if SHOW_PEDESTAL:
        box("Pedestal", (HERO_POS.x, hy_val, (HERO_POS.z - 0.18)/2.0), (0.92, 0.72, max(0.30, HERO_POS.z - 0.18)), m_stone)
elif STAGE == "colonnade":
    box("Floor", (0, 4.0, -0.05), (7.6, 13.5, 0.12), m_stone)
    box("Ceil", (0, 4.0, 3.85), (7.6, 13.5, 0.14), m_stone)
    box("WallB", (0, 9.8, 1.90), (7.6, 0.26, 3.9), m_stone)
    for cy in (0.6, 2.0, 3.4, 4.8, 6.2, 7.6):
        box(f"Beam_{{cy}}", (0, cy, 3.55), (7.2, 0.28, 0.32), m_stone)
        for sx in (-1.75, 1.75):
            cyl(f"Col_{{sx}}_{{cy}}", (sx, cy, 1.82), 0.22, 3.64, m_stone, v=24)
    if SHOW_PEDESTAL:
        box("Pedestal", (HERO_POS.x, hy_val, (HERO_POS.z - 0.18)/2.0), (1.10, 0.80, max(0.30, HERO_POS.z - 0.18)), m_stone)
elif STAGE == "vertical_shaft":
    box("Floor", (0, hy_val, -0.05), (5.0, 5.0, 0.12), m_stone)
    for sx in (-2.2, 2.2):
        box(f"ShaftX_{{sx}}", (sx, hy_val, 3.5), (0.24, 5.0, 7.2), m_stone)
    for sy in (hy_val - 2.2, hy_val + 2.2):
        box(f"ShaftY_{{sy}}", (0, sy, 3.5), (5.0, 0.24, 7.2), m_stone)
    for rz in (1.2, 2.4, 3.6, 4.8):
        box(f"RingL_{{rz}}", (-1.95, hy_val, rz), (0.32, 4.4, 0.18), m_iron)
        box(f"RingR_{{rz}}", (1.95, hy_val, rz), (0.32, 4.4, 0.18), m_iron)
    if SHOW_PEDESTAL:
        box("Pedestal", (HERO_POS.x, hy_val, (HERO_POS.z - 0.18)/2.0), (1.0, 0.8, max(0.30, HERO_POS.z - 0.18)), m_stone)
elif STAGE == "tabletop_macro":
    box("Floor", (0, 2.4, -0.05), (6.0, 7.0, 0.12), m_wood)
    box("WallB", (0, 6.2, 1.70), (6.0, 0.24, 3.5), m_plaster)
    if SHOW_PEDESTAL:
        box("LongDesk", (0, 2.2, HERO_POS.z - 0.22), (2.2, 5.4, 0.08), m_wood)
elif STAGE == "open_terrace":
    box("Floor", (0, 3.5, -0.05), (10.0, 12.0, 0.12), m_stone)
    box("Parapet", (0, 8.4, 0.55), (10.0, 0.34, 1.10), m_stone)
    for sx in (-2.4, 2.4):
        box(f"Pier_{{sx}}", (sx, 8.2, 1.85), (0.48, 0.48, 3.70), m_stone)
    if SHOW_PEDESTAL:
        box("Pedestal", (HERO_POS.x, hy_val, (HERO_POS.z - 0.18)/2.0), (0.96, 0.76, max(0.30, HERO_POS.z - 0.18)), m_stone)
elif STAGE == "void_pedestal":
    box("Floor", (0, 3.0, -0.05), (12.0, 12.0, 0.12), m_iron)
    if SHOW_PEDESTAL:
        cyl("Pedestal", (HERO_POS.x, hy_val, (HERO_POS.z - 0.18)/2.0), 0.48, max(0.30, HERO_POS.z - 0.18), m_stone, v=32)
elif STAGE == "rain_alley":
    # Narrow nocturnal European stone lane with receding pilasters, iron overhead arch, and lamp plinth
    box("Floor", (0, 5.0, -0.05), (4.6, 16.0, 0.12), m_stone)
    box("WallL", (-2.10, 5.0, 2.40), (0.34, 16.0, 5.0), m_brick)
    box("WallR", (2.10, 5.0, 2.40), (0.34, 16.0, 5.0), m_brick)
    box("WallB", (0, 11.8, 2.40), (4.6, 0.36, 5.0), m_stone)
    for ay in (0.4, 2.4, 4.6, 6.8, 9.0):
        for sx in (-1.82, 1.82):
            box(f"FacadeP_{{sx}}_{{ay}}", (sx, ay, 2.2), (0.28, 0.42, 4.4), m_stone)
        box(f"AlleyArch_{{ay}}", (0, ay, 3.65), (3.9, 0.28, 0.34), m_stone)
    box("AlleyCurbL", (-1.52, 5.0, 0.08), (0.72, 15.0, 0.16), m_stone)
    box("AlleyCurbR", (1.52, 5.0, 0.08), (0.72, 15.0, 0.16), m_stone)
    if SHOW_PEDESTAL:
        box("Pedestal", (HERO_POS.x, hy_val, (HERO_POS.z - 0.18)/2.0), (0.86, 0.68, max(0.30, HERO_POS.z - 0.18)), m_stone)
elif STAGE == "spiral_stairwell":
    # Curved stone stairwell ascending around a central cast-iron column and arched wall alcoves
    box("Floor", (0, hy_val, -0.05), (6.4, 6.4, 0.12), m_stone)
    cyl("WellCore", (0.0, hy_val + 1.15, 2.4), 0.24, 5.2, m_iron, v=24)
    for k in range(16):
        ang = (k / 16.0) * math.tau
        box(f"WellWall_{{k}}", (math.cos(ang)*2.75, hy_val + math.sin(ang)*2.75, 2.4), (1.18, 0.26, 5.2), m_stone, rot=(0, 0, ang + math.pi/2))
    for st in range(14):
        sa = -1.2 + st * 0.34
        sz = 0.14 + st * 0.22
        box(f"Step_{{st}}", (math.cos(sa)*1.35, hy_val + 1.15 + math.sin(sa)*1.35, sz), (1.28, 0.38, 0.12), m_stone, rot=(0, 0, sa))
        cyl(f"Baluster_{{st}}", (math.cos(sa)*0.78, hy_val + 1.15 + math.sin(sa)*0.78, sz + 0.45), 0.025, 0.90, m_iron, v=12)
    if SHOW_PEDESTAL:
        box("Pedestal", (HERO_POS.x, hy_val, (HERO_POS.z - 0.18)/2.0), (0.94, 0.72, max(0.30, HERO_POS.z - 0.18)), m_wood)
elif STAGE == "attic_skylight":
    # Steep bohemian garret with angled timber rafters and a recessed sloped skylight frame
    box("Floor", (0, 3.6, -0.05), (6.0, 8.2, 0.12), m_wood)
    box("WallL", (-2.65, 3.6, 1.30), (0.24, 8.2, 2.7), m_plaster)
    box("WallR", (2.65, 3.6, 1.30), (0.24, 8.2, 2.7), m_plaster)
    box("WallB", (0, 7.2, 1.90), (6.0, 0.26, 3.9), m_plaster)
    box("SlopeL", (-1.45, 3.6, 2.85), (3.1, 8.2, 0.16), m_wood, rot=(0, 0.56, 0))
    box("SlopeR", (1.45, 3.6, 2.85), (3.1, 8.2, 0.16), m_wood, rot=(0, -0.56, 0))
    for ry in (0.6, 2.1, 3.6, 5.1, 6.4):
        box(f"RafterL_{{ry}}", (-1.30, ry, 2.68), (2.9, 0.16, 0.20), m_wood, rot=(0, 0.56, 0))
        box(f"RafterR_{{ry}}", (1.30, ry, 2.68), (2.9, 0.16, 0.20), m_wood, rot=(0, -0.56, 0))
    for mx in (-0.32, 0.0, 0.32):
        box(f"SkyM_{{mx}}", (mx, 6.85, 2.05), (0.05, 0.07, 1.95), m_iron)
    if SHOW_PEDESTAL:
        box("DeskTop", (HERO_POS.x, hy_val, HERO_POS.z - 0.22), (1.68, 0.92, 0.08), m_wood)
elif STAGE == "night_train_car":
    # Intimate vintage nocturnal sleeping-car booth with dark timber paneling, booths, and framed back window
    box("Floor", (0, 3.4, -0.05), (3.0, 9.6, 0.12), m_wood)
    box("Ceil", (0, 3.4, 2.75), (3.0, 9.6, 0.14), m_wood)
    box("WallL", (-1.48, 3.4, 1.35), (0.18, 9.6, 2.8), m_wood)
    box("WallR", (1.48, 3.4, 1.35), (0.18, 9.6, 2.8), m_wood)
    box("WallB", (0, 7.6, 1.35), (3.0, 0.22, 2.8), m_wood)
    # Recessed compartment observation window frame & mullions at back wall
    box("TrainWinFrameL", (-0.82, 7.22, 1.72), (0.18, 0.26, 1.90), m_wood)
    box("TrainWinFrameR", (0.82, 7.22, 1.72), (0.18, 0.26, 1.90), m_wood)
    box("TrainWinSill", (0.0, 7.18, 0.80), (1.84, 0.34, 0.12), m_wood)
    box("TrainWinHeader", (0.0, 7.22, 2.52), (1.84, 0.28, 0.20), m_wood)
    for mx in (-0.36, 0.0, 0.36):
        box(f"TrainWinM_{{mx}}", (mx, 7.36, 1.66), (0.045, 0.06, 1.68), m_iron)
    for mz in (1.30, 1.95):
        box(f"TrainWinT_{{mz}}", (0.0, 7.36, mz), (1.56, 0.06, 0.045), m_iron)
    for wy in (0.4, 1.9, 3.4, 4.9, 6.4):
        box(f"TrainRibL_{{wy}}", (-1.34, wy, 1.35), (0.12, 0.16, 2.65), m_wood)
        box(f"TrainRibR_{{wy}}", (1.34, wy, 1.35), (0.12, 0.16, 2.65), m_wood)
        box(f"TrainBeam_{{wy}}", (0, wy, 2.60), (2.75, 0.16, 0.14), m_wood)
    # Velvet/wood compartment booth benches + high backs + brass-bracket luggage shelves
    box("BoothBenchL", (-1.02, hy_val, 0.38), (0.72, 1.36, 0.76), m_brick)
    box("BoothBackL", (-1.28, hy_val, 0.92), (0.18, 1.36, 0.98), m_brick)
    box("BoothBenchR", (1.02, hy_val, 0.38), (0.72, 1.36, 0.76), m_brick)
    box("BoothBackR", (1.28, hy_val, 0.92), (0.18, 1.36, 0.98), m_brick)
    box("LuggageRackL", (-1.12, 3.6, 2.18), (0.42, 6.4, 0.05), m_iron)
    box("LuggageRackR", (1.12, 3.6, 2.18), (0.42, 6.4, 0.05), m_iron)
    if SHOW_PEDESTAL:
        box("DeskTop", (HERO_POS.x, hy_val, HERO_POS.z - 0.22), (1.16, 0.84, 0.07), m_wood)
elif STAGE == "observatory_dome":
    # Ribbed nocturnal plaster dome with tall zenith skylight slit and circular brass/stone plinth
    box("Floor", (0, hy_val, -0.05), (7.4, 7.4, 0.12), m_stone)
    for k in range(14):
        ang = (k / 14.0) * math.tau
        box(f"DomeWall_{{k}}", (math.cos(ang)*3.35, hy_val + math.sin(ang)*3.35, 2.1), (1.58, 0.26, 4.4), m_plaster, rot=(0, 0, ang + math.pi/2))
        box(f"DomeRib_{{k}}", (math.cos(ang)*2.95, hy_val + math.sin(ang)*2.95, 2.3), (0.22, 0.28, 4.5), m_iron, rot=(0, 0, ang + math.pi/2))
    box("ZenithL", (-0.95, hy_val + 1.8, 3.85), (1.35, 4.2, 0.20), m_iron, rot=(0, 0.32, 0))
    box("ZenithR", (0.95, hy_val + 1.8, 3.85), (1.35, 4.2, 0.20), m_iron, rot=(0, -0.32, 0))
    if SHOW_PEDESTAL:
        cyl("Pedestal", (HERO_POS.x, hy_val, (HERO_POS.z - 0.18)/2.0), 0.72, max(0.30, HERO_POS.z - 0.18), m_wood, v=32)
else:  # chamber (default rich library/archive hall)
    box("Floor", (0, 3.6, -0.05), (6.2, 7.8, 0.12), m_wood)
    box("Ceil", (0, 3.6, 3.55), (6.2, 7.8, 0.14), m_plaster)
    box("WallL", (-2.95, 3.6, 1.75), (0.22, 7.8, 3.7), m_plaster)
    box("WallR", (2.95, 3.6, 1.75), (0.22, 7.8, 3.7), m_plaster)
    box("WallB", (0, 7.25, 1.75), (6.2, 0.24, 3.7), m_plaster)
    for px in (-1.6, -0.78, 0.78, 1.6):
        box(f"Pil_{{px}}", (px, 6.55, 1.68), (0.22, 0.30, 3.28), m_wood)
    for mx in (-0.34, 0.0, 0.34):
        box(f"WinM_{{mx}}", (mx, 6.95, 1.96), (0.045, 0.06, 2.08), m_iron)
    for mz in (1.42, 1.96, 2.50):
        box(f"WinT_{{mz}}", (0, 6.95, mz), (1.32, 0.06, 0.045), m_iron)
    if SHOW_PEDESTAL:
        box("DeskTop", (HERO_POS.x, hy_val, HERO_POS.z - 0.22), (1.72, 0.96, 0.08), m_wood)

# --- 2) COMPOSABLE ANIMATED START-COVERED OPENER ---
if OPENER == "dilating_iris":
    # Heavy circular metallic aperture housing at Y = 0.05 with 8 interlocking rotating brass shutter blades!
    for k in range(16):
        ang = (k / 16.0) * math.tau
        box(f"IrisRing_{{k}}", (math.cos(ang)*1.08, 0.05, HERO_POS.z + 0.10 + math.sin(ang)*1.08), (0.58, 0.32, 0.34), m_iron, rot=(0, ang, 0))
    # Outer surround bulkhead blocking full peripheral view on frame 1
    box("BulkL", (-2.25, 0.05, 1.65), (2.75, 0.36, 4.4), m_stone)
    box("BulkR", (2.25, 0.05, 1.65), (2.75, 0.36, 4.4), m_stone)
    box("BulkT", (0.0, 0.05, 3.15), (2.20, 0.36, 1.85), m_stone)
    box("BulkB", (0.0, 0.05, -0.35), (2.20, 0.36, 1.15), m_stone)
    n_blades = 8
    pivot_r = 0.78
    for bi in range(n_blades):
        ang = (bi / n_blades) * math.tau
        piv = bpy.data.objects.new(f"IrisPivot_{{bi}}", None)
        scene.collection.objects.link(piv)
        piv.location = (math.cos(ang) * pivot_r, 0.06 + (bi % 2) * 0.028, HERO_POS.z + 0.10 + math.sin(ang) * pivot_r)
        blade = box(f"IrisBlade_{{bi}}", (0.0, 0.0, 0.0), (1.06, 0.035, 0.64), m_brass)
        blade.parent = piv
        blade.location = (-0.42, 0.0, -0.06)
        for f in range(1, N_FRAMES + 1):
            t = (f - 1) / max(1, N_FRAMES - 1)
            # Frame 1: crisp octagonal aperture revealing the illuminated hero inside, rapidly dilating wide open by t=0.40!
            u = min(1.0, max(0.0, (t - 0.02) / 0.36))
            ease = u * u * (3.0 - 2.0 * u)
            open_ang = ang + math.radians(25.0 + 68.0 * ease)
            piv.rotation_euler = (0.0, -open_ang, 0.0)
            piv.keyframe_insert("rotation_euler", frame=f)
elif OPENER == "swinging_doors":
    box("PortL", (-2.6, 0.0, 1.75), (3.9, 0.58, 4.2), m_stone)
    box("PortR", (2.6, 0.0, 1.75), (3.9, 0.58, 4.2), m_stone)
    box("PortT", (0.0, 0.0, 3.20), (1.5, 0.62, 1.3), m_stone)
    for side in (-1, 1):
        hinge = bpy.data.objects.new(f"DoorHinge_{{side}}", None)
        scene.collection.objects.link(hinge)
        hinge.location = (side * 0.64, 0.12, 1.28)
        door = box(f"SwingDoor_{{side}}", (-side * 0.32, 0.0, 0.0), (0.64, 0.09, 2.46), m_iron)
        door.parent = hinge
        for f in range(1, N_FRAMES + 1):
            t = (f - 1) / max(1, N_FRAMES - 1)
            u = min(1.0, max(0.0, t / 0.45))
            ease = u * u * (3.0 - 2.0 * u)
            ang = side * math.radians(14.0 + 70.0 * ease)
            hinge.rotation_euler = (0.0, 0.0, ang)
            hinge.keyframe_insert("rotation_euler", frame=f)
elif OPENER == "spinning_gears":
    g1 = add_gear("GearForeL", (-0.52, 0.25, HERO_POS.z + 0.05), 0.58, 0.36, 20, 0.08, m_brass)
    g2 = add_gear("GearForeR", (0.52, 0.72, HERO_POS.z + 0.12), 0.52, 0.30, 16, 0.08, m_iron)
    g3 = add_gear("GearRingC", (0.0, 1.25, HERO_POS.z + 0.08), 0.88, 0.56, 28, 0.09, m_brass)
    for f in range(1, N_FRAMES + 1):
        t = (f - 1) / max(1, N_FRAMES - 1)
        g1.rotation_euler = (math.pi/2, t * math.radians(120.0), 0)
        g2.rotation_euler = (math.pi/2, -t * math.radians(150.0), 0)
        g3.rotation_euler = (math.pi/2, t * math.radians(85.0), 0)
        for g in (g1, g2, g3):
            g.keyframe_insert("rotation_euler", frame=f)
elif OPENER == "slalom_pillars":
    box("SlalomL1", (-0.42, 0.25, HERO_POS.z), (0.34, 0.28, 1.40), m_stone, rot=(0, 0, 0.16))
    cyl("SlalomR1", (0.42, 0.95, HERO_POS.z), 0.16, 1.50, m_brass, v=24)
    box("SlalomL2", (-0.46, 1.55, HERO_POS.z), (0.30, 0.26, 1.30), m_iron, rot=(0, 0, -0.14))
elif OPENER == "split_monolith":
    for side in (-1, 1):
        slab = box(f"MonoSlab_{{side}}", (side * 0.45, 0.25, HERO_POS.z + 0.20), (0.85, 0.28, 2.80), m_stone)
        for f in range(1, N_FRAMES + 1):
            t = (f - 1) / max(1, N_FRAMES - 1)
            u = min(1.0, max(0.0, t / 0.42))
            ease = u * u * (3.0 - 2.0 * u)
            slab.location.x = side * (0.46 + 0.62 * ease)
            slab.keyframe_insert("location", frame=f)
elif OPENER == "arched_window":
    box("WinWallL", (-2.6, 0.0, 1.65), (3.8, 0.44, 4.2), m_brick)
    box("WinWallR", (2.6, 0.0, 1.65), (3.8, 0.44, 4.2), m_brick)
    box("WinSill", (0.0, 0.0, 0.48), (1.8, 0.56, 0.14), m_stone)
    box("WinTop", (0.0, 0.0, 3.25), (1.8, 0.48, 1.4), m_brick)

# --- 3) REAL CC0 / CUSTOM 3D PROPS + PHYSICS ENGINE ---
def import_and_fit_gltf(path_str, target_loc, target_h, rot_deg=(0,0,0), name_prefix="Prop"):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path_str))
    bpy.context.view_layer.update()
    new_objs = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in new_objs if o.parent is None]
    holder = bpy.data.objects.new(f"{{name_prefix}}_Holder", None)
    scene.collection.objects.link(holder)
    for r in roots:
        r.parent = holder
    bpy.context.view_layer.update()
    meshes = [o for o in new_objs if o.type == "MESH"]
    if meshes:
        pts_w = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
        min_v = Vector((min(p.x for p in pts_w), min(p.y for p in pts_w), min(p.z for p in pts_w)))
        max_v = Vector((max(p.x for p in pts_w), max(p.y for p in pts_w), max(p.z for p in pts_w)))
        cur_h = max(1e-4, max_v.z - min_v.z)
        sc = float(target_h) / cur_h
        holder.scale = (sc, sc, sc)
        bpy.context.view_layer.update()
        pts_w2 = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
        min_v2 = Vector((min(p.x for p in pts_w2), min(p.y for p in pts_w2), min(p.z for p in pts_w2)))
        max_v2 = Vector((max(p.x for p in pts_w2), max(p.y for p in pts_w2), max(p.z for p in pts_w2)))
        cx, cy = (min_v2.x + max_v2.x) * 0.5, (min_v2.y + max_v2.y) * 0.5
        holder.location = (target_loc[0] - cx, target_loc[1] - cy, target_loc[2] - min_v2.z)
    else:
        holder.location = target_loc
    holder.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.context.view_layer.update()
    return holder

for idx, pr in enumerate(PROPS):
    loc = tuple(float(v) for v in pr.get("loc", (HERO_POS.x, HERO_POS.y, HERO_POS.z - 0.18)))
    rot_deg = tuple(float(v) for v in pr.get("rot_deg", (0.0, 0.0, 0.0)))
    th = float(pr.get("height_m", 0.36))
    phys = str(pr.get("physics", "static"))
    if pr.get("_gltf"):
        obj = import_and_fit_gltf(pr["_gltf"], loc, th, rot_deg=rot_deg, name_prefix=f"Prop_{{idx}}")
    else:
        prim = str(pr.get("primitive", "brass_prism"))
        if prim == "gear":
            obj = add_gear(f"PropGear_{{idx}}", loc, th * 0.5, th * 0.25, 18, th * 0.14, m_brass)
        elif prim == "curtain":
            cw = float(pr.get("width_m", max(0.75, th * 0.55)))
            bpy.ops.mesh.primitive_grid_add(x_subdivisions=20, y_subdivisions=28, size=1.0, location=(loc[0], loc[1], loc[2] + th * 0.5))
            obj = bpy.context.active_object
            obj.name = f"PropCurtain_{{idx}}"
            obj.scale = (cw, th, 1.0)
            obj.rotation_euler = (math.radians(90.0 + rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2]))
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            # Soft vertical drapery pleats baked into rest mesh
            for _v in obj.data.vertices:
                _u = (_v.co.x - loc[0]) / max(0.1, cw)
                _v.co.y += 0.045 * math.sin(_u * math.tau * 3.5)
            obj.data.update()
            obj.data.materials.append(m_stone)
            for _p in obj.data.polygons:
                _p.use_smooth = True
        elif prim == "water_plane":
            ww = float(pr.get("width_m", 3.6))
            wd = float(pr.get("depth_m", 4.8))
            bpy.ops.mesh.primitive_grid_add(x_subdivisions=28, y_subdivisions=36, size=1.0, location=(loc[0], loc[1], loc[2]))
            obj = bpy.context.active_object
            obj.name = f"PropWater_{{idx}}"
            obj.scale = (ww, wd, 1.0)
            obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            obj.data.materials.append(m_stone)
            for _p in obj.data.polygons:
                _p.use_smooth = True
        elif prim == "shard_ring":
            obj = bpy.data.objects.new(f"ShardRing_{{idx}}", None)
            scene.collection.objects.link(obj)
            obj.location = loc
            for si in range(14):
                sa = (si / 14.0) * math.tau
                sr = 0.42 + (si % 3) * 0.16
                sz = 0.08 + ((si * 7) % 11) * 0.055
                sh = box(
                    f"Shard_{{idx}}_{{si}}",
                    (math.cos(sa) * sr, math.sin(sa) * sr * 0.65, sz),
                    (0.08 + (si % 3) * 0.03, 0.025, 0.11 + (si % 2) * 0.05),
                    m_brass if si % 2 == 0 else m_iron,
                    rot=(0.35 * si, 0.52 * si, sa),
                )
                sh.parent = obj
        else:
            obj = cyl(f"PropPrim_{{idx}}", (loc[0], loc[1], loc[2] + th * 0.5), th * 0.28, th, m_brass, v=24)

    if phys == "rotate":
        for f in range(1, N_FRAMES + 1):
            t = (f - 1) / max(1, N_FRAMES - 1)
            obj.rotation_euler.z = math.radians(rot_deg[2]) + t * math.radians(float(pr.get("spin_deg", 180.0)))
            obj.keyframe_insert("rotation_euler", frame=f)
    elif phys == "orbit_ring":
        for f in range(1, N_FRAMES + 1):
            t = (f - 1) / max(1, N_FRAMES - 1)
            obj.rotation_euler.z = t * math.radians(42.0)
            obj.location.z = loc[2] + 0.03 * math.sin(t * math.tau)
            obj.keyframe_insert("rotation_euler", frame=f)
            obj.keyframe_insert("location", frame=f)
    elif phys == "rigidbody_freeze":
        # Real Blender rigid-body cascade frozen mid-air in Matrix bullet-time!
        rb_objs = []
        if scene.rigidbody_world is None:
            bpy.ops.rigidbody.world_add()
        floor_o = bpy.data.objects.get("Pedestal") or bpy.data.objects.get("Floor")
        if floor_o is not None:
            bpy.context.view_layer.objects.active = floor_o
            bpy.ops.rigidbody.object_add(type="PASSIVE")
        for bi in range(14):
            ba = (bi / 14.0) * math.tau
            br = 0.26 + (bi % 4) * 0.10
            piece = box(
                f"RB_{{idx}}_{{bi}}",
                (loc[0] + math.cos(ba) * br, loc[1] + math.sin(ba) * br * 0.65, loc[2] + 0.55 + (bi % 5) * 0.18),
                (0.085, 0.085, 0.022),
                m_brass if bi % 2 == 0 else m_stone,
                rot=(0.3 * bi, 0.45 * bi, ba),
            )
            bpy.context.view_layer.objects.active = piece
            bpy.ops.rigidbody.object_add(type="ACTIVE")
            rb_objs.append(piece)
        # Step real Bullet physics 14 frames, then capture frozen mid-air bullet-time poses!
        for sf in range(1, 15):
            scene.frame_set(sf)
        bpy.context.view_layer.update()
        frozen = [(o, o.matrix_world.copy()) for o in rb_objs]
        bpy.ops.rigidbody.world_remove()
        for o, mw in frozen:
            o.matrix_world = mw
            # Subtle 2mm zero-gravity drift across the shot so frozen debris feels cinematic
            for f in range(1, N_FRAMES + 1):
                t = (f - 1) / max(1, N_FRAMES - 1)
                o.location = mw.translation + Vector((0.0, 0.0, -0.025 * t))
                o.keyframe_insert("location", frame=f)
    elif phys == "sway_pendulum":
        # Hang & sway around top pivot (e.g. Chandelier_01 / lantern_chandelier_01) — auto-locked by Sticky-UV!
        piv = bpy.data.objects.new(f"SwayPivot_{{idx}}", None)
        scene.collection.objects.link(piv)
        pz = float(pr.get("pivot_z", loc[2] + th))
        piv.location = (loc[0], loc[1], pz)
        obj.parent = piv
        obj.matrix_parent_inverse = piv.matrix_world.inverted()
        sway_rad = math.radians(float(pr.get("sway_deg", 8.5)))
        cycles = float(pr.get("sway_cycles", 1.0))
        for f in range(1, N_FRAMES + 1):
            t = (f - 1) / max(1, N_FRAMES - 1)
            piv.rotation_euler = (
                0.28 * sway_rad * math.cos(t * math.tau * cycles),
                sway_rad * math.sin(t * math.tau * cycles),
                0.0,
            )
            piv.keyframe_insert("rotation_euler", frame=f)
    elif phys == "float_drift":
        # Gentle zero-gravity drift & slow tilt for dream/portal tableaux — auto-locked by Sticky-UV!
        base_p = obj.location.copy()
        base_r = obj.rotation_euler.copy()
        drift_m = float(pr.get("drift_m", 0.06))
        tilt_rad = math.radians(float(pr.get("tilt_deg", 7.0)))
        for f in range(1, N_FRAMES + 1):
            t = (f - 1) / max(1, N_FRAMES - 1)
            obj.location = base_p + Vector((0.0, 0.0, drift_m * math.sin(t * math.tau)))
            obj.rotation_euler = (
                base_r.x + tilt_rad * math.sin(t * math.tau),
                base_r.y + 0.7 * tilt_rad * math.cos(t * math.tau),
                base_r.z + 0.5 * tilt_rad * math.sin(t * math.tau),
            )
            obj.keyframe_insert("location", frame=f)
            obj.keyframe_insert("rotation_euler", frame=f)
    elif phys in ("cloth_breeze", "water_ripple"):
        # Organic deforming world motion with VFX Rest-Position pinning (zero texture sliding!)
        _targets = [obj] if obj.type == "MESH" else [o for o in scene.objects if o.type == "MESH" and o.parent == obj]
        _wind_emp = bpy.data.objects.new(f"DeformDriver_{{idx}}", None)
        scene.collection.objects.link(_wind_emp)
        _speed = float(pr.get("speed", 1.2 if phys == "cloth_breeze" else 0.9))
        for f in range(1, N_FRAMES + 1):
            t = (f - 1) / max(1, N_FRAMES - 1)
            if phys == "cloth_breeze":
                _wind_emp.location = (0.85 * _speed * t, 0.25 * math.sin(t * math.tau), -0.55 * _speed * t)
            else:
                _wind_emp.location = (0.45 * _speed * t, 0.55 * _speed * t, 0.12 * math.sin(t * math.tau))
            _wind_emp.keyframe_insert("location", frame=f)
        _tex = bpy.data.textures.new(f"DeformTex_{{idx}}", type="CLOUDS")
        _tex.noise_scale = float(pr.get("noise_scale", 0.72 if phys == "cloth_breeze" else 0.42))
        _amp = float(pr.get("amplitude_m", 0.085 if phys == "cloth_breeze" else 0.024))
        for _mo in _targets:
            _mo["rcp_deforming"] = phys
            # Store world rest positions before displacement so painted brushwork bends WITH cloth/water!
            _mw = _mo.matrix_world.copy()
            _rest = _mo.data.attributes.get("rcp_rest_pos") or _mo.data.attributes.new("rcp_rest_pos", "FLOAT_VECTOR", "POINT")
            _zs = [(_mw @ _v.co).z for _v in _mo.data.vertices]
            _zmin, _zmax = (min(_zs), max(_zs)) if _zs else (0.0, 1.0)
            _vg = _mo.vertex_groups.new(name="BreezeWeight") if phys == "cloth_breeze" else None
            for _vi, _v in enumerate(_mo.data.vertices):
                _wp = _mw @ _v.co
                _rest.data[_vi].vector = _wp
                if _vg is not None:
                    # Top rod pinned (0.0), bottom hem flows freely (1.0)
                    _w_pin = max(0.0, min(1.0, (_zmax - _wp.z) / max(0.05, _zmax - _zmin)))
                    _vg.add([_vi], _w_pin ** 1.25, "REPLACE")
            _dm = _mo.modifiers.new("WorldDeform", "DISPLACE")
            _dm.texture = _tex
            _dm.texture_coords = "OBJECT"
            _dm.texture_coords_object = _wind_emp
            _dm.direction = "NORMAL" if phys == "cloth_breeze" else "Z"
            _dm.strength = _amp
            _dm.mid_level = 0.5
            if _vg is not None:
                _dm.vertex_group = _vg.name

# --- 3B) ORGANIC PAINTERLY GEOMETRY BREAKUP (eliminates ruler-straight CAD walls & edges) ---
if PAINTERLY_GEOM:
    disp_tex = bpy.data.textures.new("PainterlyClouds", type="CLOUDS")
    disp_tex.noise_scale = 0.55
    for obj_g in list(scene.objects):
        if obj_g.type != "MESH":
            continue
        # Only roughen architectural/stage boxes softly (keep precision Poly Haven prop silhouettes crisp!)
        if any(obj_g.name.startswith(pref) for pref in ("Wall", "Pil_", "Floor", "Ceil", "Desk", "Pedestal", "Slope", "Facade", "Alley", "Well", "Dome")):
            sub = obj_g.modifiers.new("PaintSub", "SUBSURF")
            sub.subdivision_type = "SIMPLE"
            sub.levels = 2; sub.render_levels = 2
            dm = obj_g.modifiers.new("PaintDisp", "DISPLACE")
            dm.texture = disp_tex
            dm.strength = 0.018
            dm.mid_level = 0.5

# --- 3C) 3D-TRACKED LIVING ZONES (flames, rain panes, smoke plumes, dust shafts for LivingMask pass) ---
for _lzi, _lz in enumerate(LIVING_ZONES):
    _lkind = str(_lz.get("kind", "flame_core"))
    _lloc = tuple(float(v) for v in _lz["loc"])
    _lrot = tuple(math.radians(float(v)) for v in (_lz.get("rot_deg") or (0.0, 0.0, 0.0)))
    if _lkind == "flame_core":
        _rad = float(_lz.get("radius", 0.10))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=1.0 if _lz.get("size") else _rad, location=_lloc, rotation=_lrot)
        _lo = bpy.context.active_object
        if _lz.get("size"):
            _sz = tuple(float(v) for v in _lz["size"])
            _lo.scale = (_sz[0] * 0.5, _sz[1] * 0.5, _sz[2] * 0.5)
    elif _lkind == "smoke_plume":
        _rad = float(_lz.get("radius", 0.16))
        _ht = float(_lz.get("height", 0.72))
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=_rad, depth=_ht, location=_lloc, rotation=_lrot)
        _lo = bpy.context.active_object
    else:  # rain_pane / dust_beam
        _sz = tuple(float(v) for v in (_lz.get("size") or (1.35, 0.08, 1.85)))
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=_lloc, rotation=_lrot)
        _lo = bpy.context.active_object
        _lo.scale = (_sz[0] / 2.0, _sz[1] / 2.0, _sz[2] / 2.0)
    _lo.name = f"LivingZone_{{_lzi}}_{{_lkind}}"
    _lo["rcp_living_zone"] = _lkind
    _lo.hide_render = True
    _lo.hide_viewport = True

# --- 3D) 3D DEPTH-OCCLUDED VOLUMETRIC LIGHT SHAFTS (rendered in separate $0.00 Cycles holdout pass) ---
for _vsi, _vs in enumerate(VOLUMETRIC_SHAFTS):
    _vloc = Vector(tuple(float(v) for v in _vs["loc"]))
    _vtgt = Vector(tuple(float(v) for v in (_vs.get("target") or (HERO_POS.x, HERO_POS.y, max(0.0, HERO_POS.z - 0.65)))))
    _vdir = _vtgt - _vloc
    _vlen = max(0.4, _vdir.length)
    _vmid = (_vloc + _vtgt) * 0.5
    _r_top = float(_vs.get("radius_top", 0.22))
    _r_bot = float(_vs.get("radius_bottom", 1.15))
    bpy.ops.mesh.primitive_cone_add(
        vertices=24, radius1=_r_bot, radius2=_r_top, depth=_vlen, end_fill_type="NOTHING", location=_vmid
    )
    _vo = bpy.context.active_object
    _vo.rotation_euler = (-_vdir.normalized()).to_track_quat("Z", "Y").to_euler()
    for _p in _vo.data.polygons:
        _p.use_smooth = True
    _vo.name = f"VolumetricShaft_{{_vsi}}"
    _vo["rcp_volumetric_shaft"] = True
    _vo["rcp_shaft_intensity"] = float(_vs.get("intensity", 0.78))
    _vo.hide_render = True
    _vo.hide_viewport = True

# --- 4) LIGHTING MOODS, KINETIC ACCENTS & CAMERA ---
world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
bg_node = world.node_tree.nodes.get("Background")
if LIGHTING_MOOD == "hopper_moonlight_slash":
    bg_node.inputs["Color"].default_value = (0.018, 0.028, 0.048, 1.0)
    bg_node.inputs["Strength"].default_value = 0.25
    # Bold raking diagonal Prussian-slate moonlight spot from upper-left
    moon_d = bpy.data.lights.new("MoonSlash", "SPOT")
    moon_d.energy = 620; moon_d.color = (0.48, 0.62, 0.88); moon_d.spot_size = math.radians(38.0); moon_d.spot_blend = 0.28; moon_d.shadow_soft_size = 0.14
    moon_o = bpy.data.objects.new("MoonSlash", moon_d); scene.collection.objects.link(moon_o)
    moon_o.location = (HERO_POS.x - 2.2, HERO_POS.y - 1.2, HERO_POS.z + 2.1)
    moon_o.rotation_euler = (Vector((HERO_POS.x + 0.35, HERO_POS.y + 2.6, HERO_POS.z + 0.15)) - moon_o.location).normalized().to_track_quat("-Z", "Y").to_euler()
    # Tight intimate warm burnt-ochre lantern/practical pool
    warm_d = bpy.data.lights.new("WarmPool", "POINT")
    warm_d.energy = 115; warm_d.color = (1.0, 0.68, 0.34); warm_d.shadow_soft_size = 0.08
    warm_o = bpy.data.objects.new("WarmPool", warm_d); scene.collection.objects.link(warm_o)
    warm_o.location = (HERO_POS.x + 0.02, HERO_POS.y - 0.18, HERO_POS.z + 0.16)
elif LIGHTING_MOOD == "noir_venetian_slats":
    bg_node.inputs["Color"].default_value = (0.015, 0.022, 0.036, 1.0)
    bg_node.inputs["Strength"].default_value = 0.18
    _narrow = STAGE in ("night_train_car", "corridor", "spiral_stairwell")
    _spot_dx = -1.32 if _narrow else -2.60
    _gobo_dx = -1.04 if _narrow else -1.55
    slat_d = bpy.data.lights.new("NoirSpot", "SPOT")
    slat_d.energy = 680 if _narrow else 850
    slat_d.color = (0.64, 0.74, 0.90); slat_d.spot_size = math.radians(58.0 if _narrow else 46.0); slat_d.spot_blend = 0.18; slat_d.shadow_soft_size = 0.035
    slat_o = bpy.data.objects.new("NoirSpot", slat_d); scene.collection.objects.link(slat_o)
    slat_o.location = (HERO_POS.x + _spot_dx, HERO_POS.y - 0.65, HERO_POS.z + 1.18)
    slat_o.rotation_euler = (Vector((HERO_POS.x + 0.45, HERO_POS.y + 0.55, HERO_POS.z - 0.15)) - slat_o.location).normalized().to_track_quat("-Z", "Y").to_euler()
    # Real physical shadow-only gobo slats casting crisp diagonal noir bars (invisible to camera!)
    gobo_root = bpy.data.objects.new("GoboRoot", None); scene.collection.objects.link(gobo_root)
    gobo_root.location = (HERO_POS.x + _gobo_dx, HERO_POS.y - 0.40, HERO_POS.z + 0.95)
    for si in range(7):
        sb = box(f"GoboSlat_{{si}}", (0.0, 0.0, (si - 3) * 0.14), (0.03, 2.2, 0.055), m_iron, rot=(0.0, 0.28, 0.20))
        sb.parent = gobo_root
        sb.visible_camera = False
        sb.visible_diffuse = False
        sb.visible_glossy = False
        sb["rcp_gobo_only"] = True
    warm_d = bpy.data.lights.new("WarmPool", "POINT")
    warm_d.energy = 75; warm_d.color = (1.0, 0.68, 0.34); warm_d.shadow_soft_size = 0.09
    warm_o = bpy.data.objects.new("WarmPool", warm_d); scene.collection.objects.link(warm_o)
    warm_o.location = (HERO_POS.x + 0.12, HERO_POS.y - 0.25, HERO_POS.z + 0.18)
elif LIGHTING_MOOD == "candle_chiaroscuro_pool":
    bg_node.inputs["Color"].default_value = (0.010, 0.012, 0.018, 1.0)
    bg_node.inputs["Strength"].default_value = 0.12
    warm_d = bpy.data.lights.new("WarmPool", "POINT")
    warm_d.energy = 140; warm_d.color = (1.0, 0.64, 0.28); warm_d.shadow_soft_size = 0.06
    warm_o = bpy.data.objects.new("WarmPool", warm_d); scene.collection.objects.link(warm_o)
    warm_o.location = (HERO_POS.x + 0.02, HERO_POS.y - 0.16, HERO_POS.z + 0.14)
else:  # studio_clay (legacy balanced lookdev)
    bg_node.inputs["Color"].default_value = (0.05, 0.09, 0.16, 1.0)
    for nm, lloc, en, col in [
        ("Key", (HERO_POS.x + 0.6, HERO_POS.y - 0.5, HERO_POS.z + 1.3), 260, (1.0, 0.78, 0.46)),
        ("Rim", (HERO_POS.x - 0.8, HERO_POS.y + 1.6, HERO_POS.z + 1.1), 180, (0.45, 0.68, 1.0)),
        ("Portal", (0.0, -1.5, 2.2), 140, (0.55, 0.68, 0.92)),
    ]:
        ld = bpy.data.lights.new(nm, "POINT"); ld.energy = en; ld.color = col
        lo = bpy.data.objects.new(nm, ld); scene.collection.objects.link(lo); lo.location = lloc

# Subtle kinetic lighting/shadow animations
if KINETIC_ACCENT == "swaying_lamp":
    wp = bpy.data.objects.get("WarmPool") or bpy.data.objects.get("Key")
    if wp is not None:
        base_loc = wp.location.copy()
        for f in range(1, N_FRAMES + 1):
            t = (f - 1) / max(1, N_FRAMES - 1)
            wp.location = base_loc + Vector((0.18 * math.sin(t * math.tau * 1.1), 0.0, 0.03 * math.cos(t * math.tau * 2.2)))
            wp.keyframe_insert("location", frame=f)
elif KINETIC_ACCENT == "drifting_slats":
    gr = bpy.data.objects.get("GoboRoot") or bpy.data.objects.get("MoonSlash")
    if gr is not None:
        base_loc = gr.location.copy()
        for f in range(1, N_FRAMES + 1):
            t = (f - 1) / max(1, N_FRAMES - 1)
            gr.location = base_loc + Vector((0.0, 0.35 * t, -0.22 * t))
            gr.keyframe_insert("location", frame=f)

cd = bpy.data.cameras.new("Cam"); cd.lens = LENS_START; cd.clip_start = 0.05; cd.clip_end = 60.0
cam = bpy.data.objects.new("Cam", cd); scene.collection.objects.link(cam); scene.camera = cam
scene.frame_start, scene.frame_end, scene.render.fps = 1, N_FRAMES, 16

def _ease_cam(t_raw):
    t = max(0.0, min(1.0, float(t_raw)))
    if CAMERA_EASE == "breach_settle":
        return 1.0 - (1.0 - t) ** 2.4
    if CAMERA_EASE == "slow_surge":
        return t ** 2.1
    if CAMERA_EASE == "pendulum_breath":
        return 0.5 - 0.5 * math.cos(math.pi * t)
    return t

d0 = max(1e-6, (TGT_START - PTS[0]).length)
for f in range(1, N_FRAMES + 1):
    t = _ease_cam((f - 1) / max(1, N_FRAMES - 1))
    seg = t * (len(PTS) - 1); idx = min(int(seg), len(PTS) - 2); u = seg - idx
    p0, p1, p2, p3 = PTS[max(0,idx-1)], PTS[idx], PTS[idx+1], PTS[min(len(PTS)-1,idx+2)]
    pos = 0.5 * ((2*p1) + (-p0+p2)*u + (2*p0-5*p1+4*p2-p3)*u*u + (-p0+3*p1-3*p2+p3)*u*u*u)
    w_b = min(1.0, t/0.55); w_b = w_b*w_b*(3-2*w_b)
    tgt = TGT_START.lerp(TGT_END, w_b)
    roll = math.radians(BANK_DEG * math.sin(math.pi * min(1.0, max(0.0, (t-0.15)/0.75))))
    rot_m = (tgt - pos).normalized().to_track_quat("-Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, "Z")
    cam.location = pos; cam.rotation_euler = rot_m.to_euler()
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
    if VERTIGO_LOCK:
        cd.lens = LENS_START * ((tgt - pos).length / d0)
        cd.keyframe_insert("lens", frame=f)
    elif abs(LENS_END - LENS_START) > 1e-6:
        sl = t * t * (3.0 - 2.0 * t)
        cd.lens = LENS_START + (LENS_END - LENS_START) * sl
        cd.keyframe_insert("lens", frame=f)

scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.cycles.use_denoising = False
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = W, H, 100
scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGB"

if not STOP_BEFORE_RENDER:
    # Clay lookdev stills (for Clay-to-Painting / Clay-to-Photoreal Pixel-Lock & visual QA)
    scene.cycles.samples = 8; scene.cycles.max_bounces = 2
    if PAINTERLY_CLAY:
        try:
            scene.use_nodes = True; nt_c = scene.node_tree; nt_c.nodes.clear()
            rl_c = nt_c.nodes.new("CompositorNodeRLayers")
            kuw = nt_c.nodes.new("CompositorNodeKuwahara")
            kuw.variation = "ANISOTROPIC"
            kuw.size = 5
            if hasattr(kuw, "uniformity"):
                kuw.uniformity = 3
            comp_c = nt_c.nodes.new("CompositorNodeComposite")
            nt_c.links.new(rl_c.outputs["Image"], kuw.inputs["Image"])
            nt_c.links.new(kuw.outputs["Image"], comp_c.inputs["Image"])
        except Exception:
            scene.use_nodes = False
    else:
        scene.use_nodes = False
    for cf in CLAY_FRAMES:
        if 1 <= cf <= N_FRAMES:
            scene.frame_set(cf); scene.render.filepath = str(OUT_DIR / f"clay_f{{cf:02d}}.png")
            bpy.ops.render.render(write_still=True)

    # 1-sample geometric Mist Z + optional analytical Normal pass in ONE pass!
    scene.cycles.samples = 1; scene.cycles.max_bounces = 0; scene.cycles.diffuse_bounces = 0; scene.cycles.glossy_bounces = 0
    scene.view_layers[0].use_pass_mist = True
    scene.view_layers[0].use_pass_normal = EXPORT_NORMALS
    scene.world.mist_settings.use_mist = True
    scene.world.mist_settings.falloff = "LINEAR"; scene.world.mist_settings.start = MIST_START; scene.world.mist_settings.depth = MIST_DEPTH
    scene.use_nodes = True; nt = scene.node_tree; nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    inv = nt.nodes.new("CompositorNodeInvert")
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Mist"], inv.inputs["Color"])
    nt.links.new(inv.outputs["Color"], comp.inputs["Image"])
    if EXPORT_NORMALS:
        # Map world/camera normals [-1, 1] -> [0, 1] in 16-bit linear RGB PNG (zero 8-bit stair-stepping!)
        fout = nt.nodes.new("CompositorNodeOutputFile")
        fout.base_path = str(OUT_DIR)
        fout.format.file_format = "PNG"
        fout.format.color_mode = "RGB"
        fout.format.color_depth = "16"
        fout.format.color_management = "OVERRIDE"
        fout.format.view_settings.view_transform = "Raw"
        fout.format.view_settings.look = "None"
        fout.file_slots[0].path = "normal_"
        scale_n = nt.nodes.new("CompositorNodeMixRGB")
        scale_n.blend_type = "MULTIPLY"
        scale_n.inputs[2].default_value = (0.5, 0.5, 0.5, 1.0)
        bias_n = nt.nodes.new("CompositorNodeMixRGB")
        bias_n.blend_type = "ADD"
        bias_n.inputs[2].default_value = (0.5, 0.5, 0.5, 1.0)
        nt.links.new(rl.outputs["Normal"], scale_n.inputs[1])
        nt.links.new(scale_n.outputs["Image"], bias_n.inputs[1])
        nt.links.new(bias_n.outputs["Image"], fout.inputs[0])
    scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "BW"; scene.render.image_settings.color_depth = "16"
    scene.view_settings.view_transform = "Raw"; scene.view_settings.look = "None"
    scene.render.filepath = str(OUT_DIR / "depth_")
    bpy.ops.render.render(animation=True)
'''


def render_composed_scene(
    spec: dict[str, Any],
    out_dir: Path,
    *,
    num_frames: int = 65,
    width: int = 480,
    height: int = 832,
    export_normals: bool = True,
    painterly_clay: bool = False,
    painterly_geometry: bool = False,
) -> dict[str, Any]:
    """Resolve any Poly Haven CC0 props, run headless Blender locally ($0.00), and return depth/normal/clay paths."""
    errs = validate_scene_spec(spec)
    if errs:
        raise ValueError("Invalid SceneSpec:\n  - " + "\n  - ".join(errs))
    out_dir.mkdir(parents=True, exist_ok=True)
    clear_stale_pngs(out_dir, ("depth_*.png", "normal_*.png"))
    resolved_gltfs: dict[int, str] = {}
    for idx, pr in enumerate(spec.get("props") or []):
        if pr.get("polyhaven_id"):
            gltf_p = ensure_cc0_gltf(str(pr["polyhaven_id"]), resolution=str(pr.get("resolution", "1k")))
            resolved_gltfs[idx] = str(gltf_p)
        elif pr.get("glb_path"):
            resolved_gltfs[idx] = str(Path(pr["glb_path"]).resolve())

    use_p_clay = bool(painterly_clay or spec.get("painterly_clay", False))
    use_p_geom = bool(painterly_geometry or spec.get("painterly_geometry", False))
    script_p = out_dir / "composed_scene.py"
    script_p.write_text(
        build_composed_blender_script(
            spec,
            resolved_gltfs=resolved_gltfs,
            num_frames=num_frames,
            width=width,
            height=height,
            export_normals=export_normals,
            painterly_clay=use_p_clay,
            painterly_geometry=use_p_geom,
        ),
        encoding="utf-8",
    )
    env = {**os.environ, "OUT_DIR": str(out_dir)}
    subprocess.run(["blender", "--background", "--python-exit-code", "1", "--python", str(script_p)], env=env, check=True)
    depth_mp4 = normalize_depth_sequence(out_dir, out_dir / "composed_depth_norm.mp4")
    return {
        "depth_mp4": depth_mp4,
        "rig_dir": out_dir,
        "clay_f01": out_dir / "clay_f01.png",
        "clay_f48": out_dir / "clay_f48.png",
        "resolved_gltfs": resolved_gltfs,
    }
