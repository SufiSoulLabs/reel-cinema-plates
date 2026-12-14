#!/usr/bin/env python3
"""Parameterized Headless Blender 4.0.2 camera rigs + MiDaS-range temporal depth normalizer.

Runs locally on CPU ($0.00) to generate deterministic 3D depth passes, clay lookdev keyframes,
and exact analytical camera pose matrices (shared with scripts/depth_title.py for 3D occluded titles).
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

ALLOWED_RIGS = frozenset({
    "window_dive",
    "bullet_orbit_180",
    "subtle_dolly_push",
    "gods_eye_pullback",
    "desk_macro_push",
    "archival_flyover",
    "vault_breach",
    "probe_slalom",
    "vertigo_dolly_zoom",
    "cinebot_plunge",
})

RIG_CONFIGS: dict[str, dict[str, Any]] = {
    "window_dive": {
        "scene_preset": "window_study",
        "lens": 26.0,
        "mist_start": 0.20,
        "mist_depth": 12.0,
        "pts": [
            (-0.62, -4.55, 1.32), (-0.18, -1.65, 1.48), (0.04, 0.45, 1.46),
            (1.28, 1.72, 1.32), (1.42, 3.18, 1.18), (0.68, 4.30, 1.24),
        ],
        "tgt_start": (0.0, 1.80, 1.38),
        "tgt_end": (0.0, 2.85, 1.06),
        "bank_deg": 5.5,
    },
    "bullet_orbit_180": {
        "scene_preset": "window_study",
        "lens": 35.0,
        "mist_start": 0.20,
        "mist_depth": 9.0,
        "pts": [
            (-1.65, 1.35, 1.25), (-0.85, 1.05, 1.18), (0.45, 1.10, 1.15),
            (1.55, 1.95, 1.18), (1.58, 3.35, 1.22), (0.65, 4.35, 1.28),
        ],
        "tgt_start": (0.0, 2.85, 1.04),
        "tgt_end": (0.0, 2.85, 1.04),
        "bank_deg": 2.5,
    },
    "subtle_dolly_push": {
        "scene_preset": "window_study",
        "lens": 35.0,
        "mist_start": 0.20,
        "mist_depth": 10.0,
        "pts": [
            (-0.35, 0.70, 1.28), (-0.22, 1.15, 1.24), (-0.10, 1.55, 1.20),
            (0.02, 1.85, 1.16), (0.12, 2.08, 1.14), (0.20, 2.22, 1.12),
        ],
        "tgt_start": (0.0, 2.85, 1.05),
        "tgt_end": (0.0, 2.85, 1.02),
        "bank_deg": 0.8,
    },
    "gods_eye_pullback": {
        "scene_preset": "window_study",
        "lens": 28.0,
        "mist_start": 0.20,
        "mist_depth": 11.0,
        "pts": [
            (0.0, 2.80, 1.55), (0.0, 2.78, 1.85), (0.0, 2.72, 2.25),
            (0.0, 2.65, 2.68), (0.0, 2.58, 3.02), (0.0, 2.52, 3.22),
        ],
        "tgt_start": (0.0, 2.85, 0.88),
        "tgt_end": (0.0, 2.85, 0.82),
        "bank_deg": 0.0,
    },
    "desk_macro_push": {
        "scene_preset": "window_study",
        "lens": 40.0,
        "mist_start": 0.15,
        "mist_depth": 6.5,
        "pts": [
            (-0.95, 1.55, 1.06), (-0.64, 1.82, 1.03), (-0.36, 2.06, 1.01),
            (-0.14, 2.24, 1.00), (0.02, 2.38, 1.00), (0.10, 2.46, 1.01),
        ],
        "tgt_start": (0.0, 2.85, 0.96),
        "tgt_end": (0.0, 2.85, 0.98),
        "bank_deg": 1.2,
    },
    "archival_flyover": {
        "scene_preset": "window_study",
        "lens": 28.0,
        "mist_start": 0.20,
        "mist_depth": 11.5,
        "pts": [
            (-0.90, 0.40, 2.48), (-0.52, 1.05, 2.22), (-0.20, 1.62, 1.92),
            (0.02, 2.05, 1.66), (0.14, 2.34, 1.46), (0.18, 2.48, 1.36),
        ],
        "tgt_start": (0.0, 2.75, 1.02),
        "tgt_end": (0.0, 2.85, 0.96),
        "bank_deg": 2.0,
    },
    "vault_breach": {
        "scene_preset": "vault_chamber",
        "lens": 24.0,
        "lens_end": 32.0,
        "mist_start": 0.18,
        "mist_depth": 10.5,
        "pts": [
            (-0.32, -2.15, 1.36), (-0.14, -0.78, 1.32), (0.04, 0.42, 1.28),
            (0.10, 1.32, 1.22), (0.04, 1.88, 1.16), (0.0, 2.14, 1.14),
        ],
        "tgt_start": (0.0, 1.40, 1.28),
        "tgt_end": (0.0, 3.12, 1.12),
        "bank_deg": 3.5,
    },
    "probe_slalom": {
        "scene_preset": "probe_corridor",
        "lens": 22.0,
        "lens_end": 28.0,
        "mist_start": 0.10,
        "mist_depth": 6.2,
        "pts": [
            (-0.24, 0.12, 0.98), (0.16, 0.78, 0.96), (-0.12, 1.38, 0.98),
            (0.02, 1.94, 1.00), (0.02, 2.32, 1.04), (0.0, 2.48, 1.06),
        ],
        "tgt_start": (0.0, 2.25, 1.02),
        "tgt_end": (0.0, 3.05, 1.06),
        "bank_deg": 4.2,
    },
    "vertigo_dolly_zoom": {
        "scene_preset": "archive_hall",
        "lens": 24.0,
        "lens_end": 72.0,
        "vertigo_lock": True,
        "mist_start": 0.18,
        "mist_depth": 13.5,
        "pts": [
            (0.0, 1.45, 1.10), (0.0, 0.92, 1.10), (0.0, 0.35, 1.10),
            (0.0, -0.22, 1.10), (0.0, -0.80, 1.10), (0.0, -1.35, 1.10),
        ],
        "tgt_start": (0.0, 2.85, 1.08),
        "tgt_end": (0.0, 2.85, 1.08),
        "bank_deg": 0.0,
    },
    "cinebot_plunge": {
        "scene_preset": "archive_hall",
        "lens": 26.0,
        "lens_end": 36.0,
        "mist_start": 0.18,
        "mist_depth": 12.0,
        "pts": [
            (0.08, 2.72, 2.98), (0.55, 2.30, 2.48), (0.72, 1.85, 1.88),
            (0.48, 1.56, 1.42), (0.18, 1.68, 1.16), (0.0, 1.98, 1.08),
        ],
        "tgt_start": (0.0, 2.85, 0.98),
        "tgt_end": (0.0, 2.85, 1.08),
        "bank_deg": 6.0,
    },
}


def _eval_pos_tgt(cfg: dict[str, Any], t: float) -> tuple[np.ndarray, np.ndarray, float]:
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


def eval_rig_lens(rig_name: str, t: float) -> float:
    """Return exact analytical focal length (mm) for the rig at t in [0, 1] (supports Vertigo lock)."""
    if rig_name not in RIG_CONFIGS:
        raise ValueError(f"Unknown Blender rig {rig_name!r}; allowed={sorted(ALLOWED_RIGS)}")
    cfg = RIG_CONFIGS[rig_name]
    lens0 = float(cfg["lens"])
    lens1 = float(cfg.get("lens_end", lens0))
    if cfg.get("vertigo_lock"):
        pos0, tgt0, _ = _eval_pos_tgt(cfg, 0.0)
        pos_t, tgt_t, _ = _eval_pos_tgt(cfg, t)
        d0 = max(1e-6, float(np.linalg.norm(tgt0 - pos0)))
        dt = float(np.linalg.norm(tgt_t - pos_t))
        return lens0 * (dt / d0)
    if abs(lens1 - lens0) < 1e-6:
        return lens0
    t_c = max(0.0, min(1.0, float(t)))
    s = t_c * t_c * (3.0 - 2.0 * t_c)
    return lens0 + (lens1 - lens0) * s


def eval_rig_focus_distance(rig_name: str, t: float) -> float:
    """Return exact optical focus distance in meters from camera to hero target at t in [0, 1]."""
    if rig_name not in RIG_CONFIGS:
        raise ValueError(f"Unknown Blender rig {rig_name!r}; allowed={sorted(ALLOWED_RIGS)}")
    pos, tgt, _ = _eval_pos_tgt(RIG_CONFIGS[rig_name], t)
    return max(0.15, float(np.linalg.norm(tgt - pos)))


def eval_rig_mist_bounds(rig_name: str) -> tuple[float, float]:
    """Return (mist_start_m, mist_depth_m) used by Blender's linear Mist pass for meter Z recovery."""
    if rig_name not in RIG_CONFIGS:
        raise ValueError(f"Unknown Blender rig {rig_name!r}; allowed={sorted(ALLOWED_RIGS)}")
    cfg = RIG_CONFIGS[rig_name]
    return float(cfg["mist_start"]), float(cfg["mist_depth"])


def eval_rig_camera(rig_name: str, t: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return exact Catmull-Rom camera pose (pos, right, up, forward) matching Blender's rig at t in [0, 1]."""
    if rig_name not in RIG_CONFIGS:
        raise ValueError(f"Unknown Blender rig {rig_name!r}; allowed={sorted(ALLOWED_RIGS)}")
    cfg = RIG_CONFIGS[rig_name]
    pos, tgt, t_c = _eval_pos_tgt(cfg, t)
    fwd = tgt - pos
    fwd /= max(1e-9, float(np.linalg.norm(fwd)))
    world_up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    if abs(float(np.dot(fwd, world_up))) > 0.995:
        world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    right = np.cross(fwd, world_up)
    right /= max(1e-9, float(np.linalg.norm(right)))
    up = np.cross(right, fwd)
    roll = math.radians(float(cfg["bank_deg"]) * math.sin(math.pi * min(1.0, max(0.0, (t_c - 0.15) / 0.75))))
    c, s = math.cos(roll), math.sin(roll)
    return pos, (right * c - up * s), (right * s + up * c), fwd


_SCENE_PRESETS: dict[str, str] = {
    "window_study": '''
box("FrontL", (-3.44,0.0,1.5), (5.12,0.42,6.2), m_brick); box("FrontR", (3.44,0.0,1.5), (5.12,0.42,6.2), m_brick)
box("FrontB", (0.0,0.0,-0.54), (1.84,0.42,2.12), m_brick); box("FrontT", (0.0,0.0,3.64), (1.84,0.42,1.92), m_brick)
box("Sill", (0.0,-0.08,0.48), (2.06,0.62,0.14), m_stone); box("CorniceT", (0.0,-0.35,3.15), (10.0,0.42,0.26), m_stone)
box("RailT", (0.0,-0.42,0.92), (1.96,0.05,0.05), m_iron); box("RailB", (0.0,-0.42,0.50), (1.96,0.05,0.05), m_iron)
for i in range(11): cyl(f"Bal_{i}", (-0.90+i*0.18,-0.42,0.71), 0.014, 0.44, m_iron, v=10)
for k in range(9):
    ang = math.radians(15.0 + k*(150.0/8.0))
    box(f"Arch_{k}", (math.cos(ang)*0.94,-0.05,2.02+math.sin(ang)*0.72), (0.28,0.52,0.18), m_stone, rot=(0,ang-math.pi/2,0))
for side in (-1, 1):
    az = side * math.radians(68.0)
    cx, cy = side*0.84 - side*0.39*math.cos(abs(az)), 0.16 + 0.39*math.sin(abs(az))
    for u in (-0.46, 0.46): box(f"Stile_{side}_{u}", (cx+u*0.78*(-side*math.cos(abs(az))), cy+u*0.78*math.sin(abs(az)), 1.56), (0.07,0.06,2.02), m_wood, rot=(0,0,az))
    for zh in (0.58, 1.22, 1.88, 2.54): box(f"Bar_{side}_{zh}", (cx, cy, zh), (0.78,0.055,0.06), m_wood, rot=(0,0,az))

box("Floor", (0,3.2,-0.05), (6.0,6.8,0.12), m_wood); box("Ceil", (0,3.2,3.38), (6.0,6.8,0.14), m_plaster)
box("WallL", (-2.85,3.2,1.68), (0.2,6.8,3.5), m_plaster); box("WallR", (2.85,3.2,1.68), (0.2,6.8,3.5), m_plaster); box("WallB", (0,6.45,1.68), (6.0,0.22,3.5), m_plaster)
for by in (1.1,2.3,3.5,4.7,5.8): box(f"Beam_{by}", (0,by,3.22), (5.7,0.18,0.22), m_wood)
for sz in (0.35,0.85,1.35,1.85,2.35,2.85): box(f"Shelf_{sz}", (-2.48,3.2,sz), (0.42,3.1,0.05), m_wood)
box("DeskTop", (0,2.85,0.80), (1.72,0.96,0.07), m_wood)
for lx in (-0.76,0.76):
    for ly in (2.46,3.24): box(f"Leg_{lx}_{ly}", (lx,ly,0.39), (0.08,0.08,0.78), m_wood)
cyl("Carafe", (0,2.82,0.93), 0.095, 0.18, m_plaster); cone("Dripper", (0,2.82,1.15), 0.03, 0.082, 0.14, m_brass)
cone("Kettle", (0.34,2.76,0.935), 0.085, 0.058, 0.19, m_brass)
cyl("LampStem", (-0.52,2.98,1.08), 0.015, 0.42, m_brass); box("LampShade", (-0.44,2.96,1.28), (0.24,0.14,0.09), m_brass, rot=(0,math.radians(-18),0))
cyl("Cup", (0.18,2.55,0.885), 0.042, 0.095, m_plaster); box("Journal", (0.48,3.06,0.85), (0.30,0.22,0.022), m_plaster, rot=(0,0,-0.22))
cyl("Cord", (0,2.85,2.75), 0.008, 1.35, m_iron, v=10); cone("Dome", (0,2.85,2.02), 0.28, 0.06, 0.22, m_brass)
''',
    "vault_chamber": '''
# Heavy recessed stone/brass vault portal at Y=0.0 (Start-Covered breach)
box("VaultWallL", (-2.62,0.0,1.75), (4.00,0.68,4.2), m_stone); box("VaultWallR", (2.62,0.0,1.75), (4.00,0.68,4.2), m_stone)
box("VaultLintel", (0.0,0.0,3.20), (1.44,0.74,1.30), m_stone); box("VaultThresh", (0.0,0.0,0.03), (1.60,0.82,0.08), m_iron)
for side in (-1, 1):
    box(f"Jamb_{side}", (side*0.64,0.0,1.32), (0.14,0.78,2.60), m_brass)
    az = side * math.radians(66.0)
    dx, dy = side*0.58 - side*0.32*math.cos(abs(az)), 0.18 + 0.32*math.sin(abs(az))
    box(f"VaultDoor_{side}", (dx, dy, 1.28), (0.64,0.09,2.46), m_iron, rot=(0,0,az))
    cyl(f"DoorWheel_{side}", (dx - side*0.08, dy - 0.07, 1.24), 0.14, 0.06, m_brass, rot=(math.pi/2,0,az), v=18)
for k in range(7):
    ang = math.radians(20.0 + k*(140.0/6.0))
    box(f"VaultArch_{k}", (math.cos(ang)*0.68,-0.04,2.10+math.sin(ang)*0.48), (0.24,0.76,0.16), m_stone, rot=(0,ang-math.pi/2,0))
# Outer vestibule corridor behind Y<0 for clean depth continuity
box("VestFloor", (0,-1.8,-0.05), (4.8,3.6,0.12), m_stone); box("VestCeil", (0,-1.8,3.45), (4.8,3.6,0.14), m_stone)
box("VestWallL", (-2.2,-1.8,1.72), (0.22,3.6,3.6), m_brick); box("VestWallR", (2.2,-1.8,1.72), (0.22,3.6,3.6), m_brick)
# Vaulted amber archive chamber (Y in [0.35, 7.2])
box("Floor", (0,3.8,-0.05), (6.2,7.2,0.12), m_wood); box("Ceil", (0,3.8,3.55), (6.2,7.2,0.14), m_plaster)
box("WallL", (-2.95,3.8,1.75), (0.22,7.2,3.7), m_plaster); box("WallR", (2.95,3.8,1.75), (0.22,7.2,3.7), m_plaster)
box("WallB", (0,7.25,1.75), (6.2,0.24,3.7), m_plaster)
for ry in (1.55, 2.95, 4.35, 5.75):
    box(f"RibCeil_{ry}", (0,ry,3.34), (5.8,0.22,0.28), m_wood)
    for sx in (-2.35, 2.35):
        box(f"Col_{sx}_{ry}", (sx,ry,1.68), (0.34,0.34,3.36), m_wood)
for sx in (-2.62, 2.62):
    for sz in (0.45, 1.05, 1.65, 2.25, 2.85):
        box(f"ArchiveShelf_{sx}_{sz}", (sx,3.8,sz), (0.40,5.2,0.05), m_wood)
# Sculpted back-wall architecture (Y in [6.3, 7.1]) eliminating flat charcoal backdrop without blocky artifacts:
box("BackDado", (0,6.68,0.42), (5.6,0.34,0.84), m_wood)
box("BackCornice", (0,6.58,3.22), (5.8,0.42,0.20), m_wood)
for px in (-1.62, -0.78, 0.78, 1.62):
    box(f"BackPilaster_{px}", (px,6.48,1.68), (0.20,0.28,3.26), m_wood)
# Clean recessed central tall leaded archival window frame (X in [-0.66, 0.66], Y=6.92)
box("WinSillB", (0,6.76,0.88), (1.44,0.36,0.10), m_stone)
box("WinLintelB", (0,6.74,3.04), (1.46,0.38,0.16), m_stone)
for mx in (-0.34, 0.0, 0.34):
    box(f"WinMullion_{mx}", (mx,6.92,1.96), (0.04,0.06,2.08), m_iron)
for mz in (1.42, 1.96, 2.50):
    box(f"WinTransom_{mz}", (0,6.92,mz), (1.30,0.06,0.04), m_iron)
# Refined recessed mahogany library bays flanking the central window (varied dark leather spines)
for side in (-1, 1):
    for bay_x in (side*1.20, side*2.04):
        for sz in (0.94, 1.36, 1.78, 2.20, 2.62):
            box(f"BackShelf_{bay_x}_{sz}", (bay_x,6.66,sz), (0.72,0.30,0.035), m_wood)
            for bi, (bx_off, bh, bd) in enumerate(((-0.27,0.26,0.20), (-0.16,0.31,0.22), (-0.04,0.23,0.19), (0.08,0.29,0.21), (0.20,0.25,0.20), (0.29,0.28,0.22))):
                box(f"BackBook_{bay_x}_{sz}_{bi}", (bay_x+bx_off, 6.66 + (bi % 3)*0.015, sz+0.02+bh/2), (0.085, bd, bh), m_brick if (bi % 2 == 0) else m_wood)
    cyl(f"Sconce_{side}", (side*0.78, 6.28, 2.12), 0.042, 0.22, m_brass, v=14)
# Hero archive desk & sculpted brass balance scale centerpiece at Y=3.12 (aligned with right-side banker's lamp)
box("DeskTop", (0,3.12,0.80), (1.72,0.96,0.08), m_wood)
for lx in (-0.74, 0.74):
    for ly in (2.74, 3.50): box(f"Leg_{lx}_{ly}", (lx,ly,0.39), (0.09,0.09,0.78), m_wood)
cyl("ScaleBase", (0,3.12,0.88), 0.13, 0.08, m_brass, v=24); cyl("ScaleCol", (0,3.12,1.18), 0.024, 0.56, m_brass, v=16)
box("ScaleBeam", (0,3.12,1.40), (0.48,0.024,0.028), m_brass, rot=(0,math.radians(3.5),0))
cone("ScalePanL", (-0.21,3.12,1.03), 0.04, 0.11, 0.045, m_brass); cone("ScalePanR", (0.21,3.12,1.07), 0.04, 0.11, 0.045, m_brass)
cyl("ScaleRodL", (-0.21,3.12,1.22), 0.008, 0.34, m_brass, v=10); cyl("ScaleRodR", (0.21,3.12,1.24), 0.008, 0.32, m_brass, v=10)
cyl("LampStem", (0.50,3.26,1.06), 0.018, 0.40, m_brass); box("LampShade", (0.42,3.24,1.24), (0.26,0.16,0.10), m_brass, rot=(0,math.radians(16),0))
box("LedgerStack", (-0.50,3.18,0.91), (0.30,0.22,0.14), m_brick, rot=(0,0,0.18))
cyl("Cord", (0,3.12,2.85), 0.010, 1.35, m_iron, v=10); cone("Dome", (0,3.12,2.16), 0.30, 0.07, 0.24, m_brass)
''',
    "probe_corridor": '''
# Intimate mahogany probe-lens corridor with alternating foreground monoliths + hollow brass arch + back bookcases
box("Floor", (0,2.5,-0.05), (5.6,7.0,0.12), m_wood); box("Ceil", (0,2.5,3.20), (5.6,7.0,0.14), m_plaster)
box("WallL", (-2.6,2.5,1.60), (0.2,7.0,3.3), m_plaster); box("WallR", (2.6,2.5,1.60), (0.2,7.0,3.3), m_plaster)
box("WallB", (0,5.85,1.60), (5.6,0.22,3.3), m_plaster)
for px in (-1.45, -0.68, 0.68, 1.45):
    box(f"BackPilaster_{px}", (px,5.42,1.58), (0.22,0.34,3.05), m_stone)
for mx in (-0.28, 0.0, 0.28):
    box(f"WinMullion_{mx}", (mx,5.64,1.88), (0.05,0.08,1.86), m_iron)
for mz in (1.38, 1.88, 2.38):
    box(f"WinTransom_{mz}", (0,5.64,mz), (1.16,0.07,0.05), m_iron)
for side in (-1, 1):
    for sz in (0.95, 1.42, 1.89, 2.36):
        box(f"BackShelf_{side}_{sz}", (side*1.08,5.50,sz), (0.68,0.34,0.045), m_wood)
        for bi, (bx_off, bh) in enumerate(((-0.20,0.28), (0.0,0.33), (0.20,0.26))):
            box(f"BackBook_{side}_{sz}_{bi}", (side*1.08+bx_off, 5.46, sz+0.02+bh/2), (0.15,0.24,bh), m_brick if bi != 1 else m_wood)
box("LongDesk", (0,2.15,0.78), (1.90,5.20,0.08), m_wood)
# Start-Covered foreground monoliths (left -> right -> hollow brass archway)
box("MonoLedgerL", (-0.42,0.62,1.06), (0.36,0.28,0.48), m_brick, rot=(0,0,0.14))
cyl("MonoBrassR", (0.42,1.24,1.10), 0.13, 0.56, m_brass, v=24)
box("MonoBoxL2", (-0.50,1.52,1.02), (0.28,0.26,0.40), m_wood, rot=(0,0,-0.12))
# Hollow brass arch at Y=1.90 the 22mm probe lens physically flies through
cyl("ArchLegL", (-0.36,1.90,1.12), 0.035, 0.62, m_brass, v=16); cyl("ArchLegR", (0.36,1.90,1.12), 0.035, 0.62, m_brass, v=16)
box("ArchTop", (0.0,1.90,1.42), (0.80,0.07,0.07), m_brass)
# Centerpiece brass balance scale at Y=3.05 (bowl pans + rods + right-side banker lamp)
cyl("ScaleBase", (0,3.05,0.86), 0.14, 0.08, m_brass, v=24); cyl("ScaleCol", (0,3.05,1.16), 0.024, 0.54, m_brass, v=16)
box("ScaleBeam", (0,3.05,1.38), (0.46,0.024,0.028), m_brass, rot=(0,math.radians(-3.5),0))
cone("ScalePanL", (-0.20,3.05,1.02), 0.04, 0.11, 0.045, m_brass); cone("ScalePanR", (0.20,3.05,1.06), 0.04, 0.11, 0.045, m_brass)
cyl("ScaleRodL", (-0.20,3.05,1.20), 0.008, 0.34, m_brass, v=10); cyl("ScaleRodR", (0.20,3.05,1.22), 0.008, 0.32, m_brass, v=10)
cyl("LampStem", (0.50,3.20,1.06), 0.018, 0.42, m_brass); box("LampShade", (0.42,3.18,1.26), (0.25,0.16,0.09), m_brass, rot=(0,math.radians(16),0))
box("BackLedger", (-0.48,3.14,0.91), (0.30,0.22,0.14), m_brick, rot=(0,0,0.20))
''',
    "archive_hall": '''
# Deep symmetrical vaulted archive hall with 6 pairs of rhythmic columns + sculpted back Gothic window & library bays
box("Floor", (0,3.5,-0.05), (6.8,12.8,0.12), m_wood); box("Ceil", (0,3.5,3.60), (6.8,12.8,0.14), m_plaster)
box("WallL", (-3.25,3.5,1.80), (0.22,12.8,3.8), m_plaster); box("WallR", (3.25,3.5,1.80), (0.22,12.8,3.8), m_plaster)
box("WallB", (0,9.65,1.80), (6.8,0.24,3.8), m_stone)
for cy in (0.95, 2.35, 3.75, 5.15, 6.55, 7.95):
    box(f"HallBeam_{cy}", (0,cy,3.34), (6.4,0.24,0.28), m_wood)
    for sx in (-1.78, 1.78):
        box(f"HallCol_{sx}_{cy}", (sx,cy,1.72), (0.34,0.34,3.44), m_stone)
for sx in (-2.85, 2.85):
    for sz in (0.45, 1.05, 1.65, 2.25, 2.85):
        box(f"HallShelf_{sx}_{sz}", (sx,4.4,sz), (0.44,8.6,0.06), m_wood)
# Back-wall Gothic arched lancet window + flanking library stacks at Y=9.15 (visible during Vertigo zoom & Cinebot plunge)
for px in (-1.55, -0.78, 0.78, 1.55):
    box(f"HallBackPilaster_{px}", (px,9.02,1.76), (0.26,0.42,3.42), m_stone)
for mx in (-0.36, 0.0, 0.36):
    box(f"HallWinMullion_{mx}", (mx,9.32,2.04), (0.06,0.10,2.24), m_iron)
for mz in (1.42, 2.02, 2.62):
    box(f"HallWinTransom_{mz}", (0,9.32,mz), (1.36,0.09,0.06), m_iron)
for k in range(7):
    ang = math.radians(18.0 + k*(144.0/6.0))
    box(f"HallBackArch_{k}", (math.cos(ang)*0.76,9.10,2.58+math.sin(ang)*0.58), (0.24,0.44,0.18), m_stone, rot=(0,ang-math.pi/2,0))
for side in (-1, 1):
    for sz in (0.90, 1.44, 1.98, 2.52):
        box(f"HallBackShelf_{side}_{sz}", (side*1.18,9.12,sz), (0.72,0.38,0.05), m_wood)
        for bi, (bx_off, bh) in enumerate(((-0.22,0.34), (0.0,0.38), (0.22,0.31))):
            box(f"HallBackBook_{side}_{sz}_{bi}", (side*1.18+bx_off, 9.06, sz+0.025+bh/2), (0.16,0.26,bh), m_brick if bi != 1 else m_wood)
# Hero archive desk & sculpted brass balance scale at Y=2.85 (bowl pans + rods + right-side lamp)
box("DeskTop", (0,2.85,0.80), (1.68,0.96,0.08), m_wood)
for lx in (-0.72, 0.72):
    for ly in (2.48, 3.22): box(f"Leg_{lx}_{ly}", (lx,ly,0.39), (0.09,0.09,0.78), m_wood)
cyl("ScaleBase", (0,2.85,0.88), 0.14, 0.08, m_brass, v=24); cyl("ScaleCol", (0,2.85,1.18), 0.024, 0.56, m_brass, v=16)
box("ScaleBeam", (0,2.85,1.40), (0.48,0.024,0.028), m_brass, rot=(0,math.radians(3.5),0))
cone("ScalePanL", (-0.21,2.85,1.03), 0.04, 0.11, 0.045, m_brass); cone("ScalePanR", (0.21,2.85,1.07), 0.04, 0.11, 0.045, m_brass)
cyl("ScaleRodL", (-0.21,2.85,1.22), 0.008, 0.34, m_brass, v=10); cyl("ScaleRodR", (0.21,2.85,1.24), 0.008, 0.32, m_brass, v=10)
cyl("LampStem", (0.50,2.98,1.08), 0.018, 0.42, m_brass); box("LampShade", (0.42,2.96,1.28), (0.25,0.16,0.09), m_brass, rot=(0,math.radians(16),0))
box("LedgerStack", (-0.48,2.94,0.92), (0.30,0.22,0.14), m_brick, rot=(0,0,0.22))
''',
}


def build_blender_rig_script(
    rig_name: str,
    *,
    num_frames: int = 65,
    width: int = 480,
    height: int = 832,
    clay_frames: tuple[int, ...] = (1, 48),
) -> str:
    """Emit a self-contained Headless Blender 4.0.2 Python script for the requested camera rig."""
    if rig_name not in ALLOWED_RIGS:
        raise ValueError(f"Unknown Blender rig {rig_name!r}; allowed={sorted(ALLOWED_RIGS)}")
    cfg = RIG_CONFIGS[rig_name]
    preset = str(cfg.get("scene_preset", "window_study"))
    scene_code = _SCENE_PRESETS[preset]
    n_frames = ((max(5, int(num_frames)) - 1) // 4) * 4 + 1
    w, h = (int(width) // 16) * 16, (int(height) // 16) * 16
    lens0 = float(cfg["lens"])
    lens1 = float(cfg.get("lens_end", lens0))
    vertigo_lock = bool(cfg.get("vertigo_lock", False))
    return f'''import math, os
from pathlib import Path
import bpy
from mathutils import Matrix, Vector

OUT_DIR = Path(os.environ["OUT_DIR"])
OUT_DIR.mkdir(parents=True, exist_ok=True)
N_FRAMES, W, H = {n_frames}, {w}, {h}
PTS = [Vector(p) for p in {cfg["pts"]!r}]
TGT_START, TGT_END = Vector({cfg["tgt_start"]!r}), Vector({cfg["tgt_end"]!r})
LENS_START, LENS_END, VERTIGO_LOCK = {lens0!r}, {lens1!r}, {vertigo_lock!r}
MIST_START, MIST_DEPTH, BANK_DEG = {cfg["mist_start"]!r}, {cfg["mist_depth"]!r}, {cfg["bank_deg"]!r}
CLAY_FRAMES = {tuple(int(f) for f in clay_frames)!r}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def mat(name, col, rough=0.75, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1.0); b.inputs["Roughness"].default_value = rough
    if emit > 0: b.inputs["Emission Color"].default_value = (*col, 1.0); b.inputs["Emission Strength"].default_value = emit
    return m

def box(n, loc, sz, m, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = n; o.scale = (sz[0]/2, sz[1]/2, sz[2]/2); o.data.materials.append(m); return o

def cyl(n, loc, r, d, m, rot=(0,0,0), v=20):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = n; o.data.materials.append(m); return o

def cone(n, loc, r1, r2, d, m, v=24):
    bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r1, radius2=r2, depth=d, location=loc)
    o = bpy.context.active_object; o.name = n; o.data.materials.append(m); return o

m_brick, m_stone = mat("Brick", (0.28,0.24,0.23), 0.85), mat("Stone", (0.52,0.50,0.46), 0.78)
m_wood, m_plaster = mat("Wood", (0.26,0.16,0.10), 0.55), mat("Plaster", (0.68,0.62,0.54), 0.82)
m_iron, m_brass = mat("Iron", (0.12,0.13,0.14), 0.45), mat("Brass", (0.72,0.54,0.24), 0.28)
{scene_code}
world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.08,0.14,0.24,1.0)
for nm, loc, en, col in [("Key",(0,3.05,1.88),200,(1,0.74,0.4)), ("Ext",(-1.2,-3.2,3.6),220,(0.45,0.62,0.95))]:
    ld = bpy.data.lights.new(nm, "POINT"); ld.energy = en; ld.color = col
    lo = bpy.data.objects.new(nm, ld); scene.collection.objects.link(lo); lo.location = loc

cd = bpy.data.cameras.new("Cam"); cd.lens = LENS_START; cd.clip_start = 0.06; cd.clip_end = 60.0
cam = bpy.data.objects.new("Cam", cd); scene.collection.objects.link(cam); scene.camera = cam
scene.frame_start, scene.frame_end, scene.render.fps = 1, N_FRAMES, 16

d0 = max(1e-6, (TGT_START - PTS[0]).length)
for f in range(1, N_FRAMES + 1):
    t = (f - 1) / max(1, N_FRAMES - 1)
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

scene.cycles.samples = 6; scene.cycles.max_bounces = 2; scene.use_nodes = False
for cf in CLAY_FRAMES:
    if 1 <= cf <= N_FRAMES:
        scene.frame_set(cf); scene.render.filepath = str(OUT_DIR / f"clay_f{{cf:02d}}.png")
        bpy.ops.render.render(write_still=True)

scene.cycles.samples = 1; scene.cycles.max_bounces = 0; scene.cycles.diffuse_bounces = 0; scene.cycles.glossy_bounces = 0
scene.view_layers[0].use_pass_mist = True; scene.world.mist_settings.use_mist = True
scene.world.mist_settings.falloff = "LINEAR"; scene.world.mist_settings.start = MIST_START; scene.world.mist_settings.depth = MIST_DEPTH
scene.use_nodes = True; nt = scene.node_tree; nt.nodes.clear()
rl, inv, comp = nt.nodes.new("CompositorNodeRLayers"), nt.nodes.new("CompositorNodeInvert"), nt.nodes.new("CompositorNodeComposite")
nt.links.new(rl.outputs["Mist"], inv.inputs["Color"]); nt.links.new(inv.outputs["Color"], comp.inputs["Image"])
scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "BW"; scene.render.image_settings.color_depth = "16"
scene.view_settings.view_transform = "Raw"; scene.view_settings.look = "None"
scene.render.filepath = str(OUT_DIR / "depth_")
bpy.ops.render.render(animation=True)
'''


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
    """Convert raw Blender Mist depth (16-bit linear or legacy 8-bit sRGB) to clip-global MiDaS-range contrast (zero breathing)."""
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


def render_blender_rig_depth(
    rig_name: str,
    out_dir: Path,
    *,
    num_frames: int = 65,
    width: int = 480,
    height: int = 832,
) -> Path:
    """Run headless Blender locally ($0.00) and return the normalized MiDaS-contrast depth MP4."""
    out_dir.mkdir(parents=True, exist_ok=True)
    clear_stale_pngs(out_dir, ("depth_*.png",))
    script_path = out_dir / f"rig_{rig_name}.py"
    script_path.write_text(
        build_blender_rig_script(rig_name, num_frames=num_frames, width=width, height=height),
        encoding="utf-8",
    )
    env = {**os.environ, "OUT_DIR": str(out_dir)}
    subprocess.run(["blender", "--background", "--python-exit-code", "1", "--python", str(script_path)], env=env, check=True)
    return normalize_depth_sequence(out_dir, out_dir / f"{rig_name}_depth_norm.mp4")
