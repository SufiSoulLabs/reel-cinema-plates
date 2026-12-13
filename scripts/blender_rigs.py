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
})

RIG_CONFIGS: dict[str, dict[str, Any]] = {
    "window_dive": {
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
}


def eval_rig_camera(rig_name: str, t: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return exact Catmull-Rom camera pose (pos, right, up, forward) matching Blender's rig at t in [0, 1]."""
    if rig_name not in RIG_CONFIGS:
        raise ValueError(f"Unknown Blender rig {rig_name!r}; allowed={sorted(ALLOWED_RIGS)}")
    cfg = RIG_CONFIGS[rig_name]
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
    n_frames = ((max(5, int(num_frames)) - 1) // 4) * 4 + 1
    w, h = (int(width) // 16) * 16, (int(height) // 16) * 16
    return f'''import math, os
from pathlib import Path
import bpy
from mathutils import Matrix, Vector

OUT_DIR = Path(os.environ["OUT_DIR"])
OUT_DIR.mkdir(parents=True, exist_ok=True)
N_FRAMES, W, H = {n_frames}, {w}, {h}
PTS = [Vector(p) for p in {cfg["pts"]!r}]
TGT_START, TGT_END = Vector({cfg["tgt_start"]!r}), Vector({cfg["tgt_end"]!r})
LENS_MM, MIST_START, MIST_DEPTH, BANK_DEG = {cfg["lens"]!r}, {cfg["mist_start"]!r}, {cfg["mist_depth"]!r}, {cfg["bank_deg"]!r}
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

box("FrontL", (-3.44,0.0,1.5), (5.12,0.42,6.2), m_brick); box("FrontR", (3.44,0.0,1.5), (5.12,0.42,6.2), m_brick)
box("FrontB", (0.0,0.0,-0.54), (1.84,0.42,2.12), m_brick); box("FrontT", (0.0,0.0,3.64), (1.84,0.42,1.92), m_brick)
box("Sill", (0.0,-0.08,0.48), (2.06,0.62,0.14), m_stone); box("CorniceT", (0.0,-0.35,3.15), (10.0,0.42,0.26), m_stone)
box("RailT", (0.0,-0.42,0.92), (1.96,0.05,0.05), m_iron); box("RailB", (0.0,-0.42,0.50), (1.96,0.05,0.05), m_iron)
for i in range(11): cyl(f"Bal_{{i}}", (-0.90+i*0.18,-0.42,0.71), 0.014, 0.44, m_iron, v=10)
for k in range(9):
    ang = math.radians(15.0 + k*(150.0/8.0))
    box(f"Arch_{{k}}", (math.cos(ang)*0.94,-0.05,2.02+math.sin(ang)*0.72), (0.28,0.52,0.18), m_stone, rot=(0,ang-math.pi/2,0))
for side in (-1, 1):
    az = side * math.radians(68.0)
    cx, cy = side*0.84 - side*0.39*math.cos(abs(az)), 0.16 + 0.39*math.sin(abs(az))
    for u in (-0.46, 0.46): box(f"Stile_{{side}}_{{u}}", (cx+u*0.78*(-side*math.cos(abs(az))), cy+u*0.78*math.sin(abs(az)), 1.56), (0.07,0.06,2.02), m_wood, rot=(0,0,az))
    for zh in (0.58, 1.22, 1.88, 2.54): box(f"Bar_{{side}}_{{zh}}", (cx, cy, zh), (0.78,0.055,0.06), m_wood, rot=(0,0,az))

box("Floor", (0,3.2,-0.05), (6.0,6.8,0.12), m_wood); box("Ceil", (0,3.2,3.38), (6.0,6.8,0.14), m_plaster)
box("WallL", (-2.85,3.2,1.68), (0.2,6.8,3.5), m_plaster); box("WallR", (2.85,3.2,1.68), (0.2,6.8,3.5), m_plaster); box("WallB", (0,6.45,1.68), (6.0,0.22,3.5), m_plaster)
for by in (1.1,2.3,3.5,4.7,5.8): box(f"Beam_{{by}}", (0,by,3.22), (5.7,0.18,0.22), m_wood)
for sz in (0.35,0.85,1.35,1.85,2.35,2.85): box(f"Shelf_{{sz}}", (-2.48,3.2,sz), (0.42,3.1,0.05), m_wood)
box("DeskTop", (0,2.85,0.80), (1.72,0.96,0.07), m_wood)
for lx in (-0.76,0.76):
    for ly in (2.46,3.24): box(f"Leg_{{lx}}_{{ly}}", (lx,ly,0.39), (0.08,0.08,0.78), m_wood)
cyl("Carafe", (0,2.82,0.93), 0.095, 0.18, m_plaster); cone("Dripper", (0,2.82,1.15), 0.03, 0.082, 0.14, m_brass)
cone("Kettle", (0.34,2.76,0.935), 0.085, 0.058, 0.19, m_brass)
cyl("LampStem", (-0.52,2.98,1.08), 0.015, 0.42, m_brass); box("LampShade", (-0.44,2.96,1.28), (0.24,0.14,0.09), m_brass, rot=(0,math.radians(-18),0))
cyl("Cup", (0.18,2.55,0.885), 0.042, 0.095, m_plaster); box("Journal", (0.48,3.06,0.85), (0.30,0.22,0.022), m_plaster, rot=(0,0,-0.22))
cyl("Cord", (0,2.85,2.75), 0.008, 1.35, m_iron, v=10); cone("Dome", (0,2.85,2.02), 0.28, 0.06, 0.22, m_brass)

world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.08,0.14,0.24,1.0)
for nm, loc, en, col in [("Key",(0,2.85,1.82),180,(1,0.74,0.4)), ("Ext",(-1.5,-5.0,4.2),260,(0.5,0.68,1.0))]:
    ld = bpy.data.lights.new(nm, "POINT"); ld.energy = en; ld.color = col
    lo = bpy.data.objects.new(nm, ld); scene.collection.objects.link(lo); lo.location = loc

cd = bpy.data.cameras.new("Cam"); cd.lens = LENS_MM; cd.clip_start = 0.08; cd.clip_end = 60.0
cam = bpy.data.objects.new("Cam", cd); scene.collection.objects.link(cam); scene.camera = cam
scene.frame_start, scene.frame_end, scene.render.fps = 1, N_FRAMES, 16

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
scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "None"
scene.render.filepath = str(OUT_DIR / "depth_")
bpy.ops.render.render(animation=True)
'''


def normalize_depth_sequence(raw_dir: Path, out_mp4: Path, *, fps: int = 16) -> Path:
    """Undo Blender sRGB gamma and apply temporally smoothed MiDaS-range percentile contrast."""
    files = sorted(glob.glob(str(raw_dir / "depth_*.png")))
    if not files:
        raise FileNotFoundError(f"No depth_*.png frames found in {raw_dir}")
    lin = [np.power(np.asarray(Image.open(f).convert("L"), dtype=np.float32) / 255.0, 2.2) for f in files]
    lo_raw = np.array([np.percentile(a, 1.5) for a in lin], dtype=np.float32)
    hi_raw = np.array([np.percentile(a, 99.5) for a in lin], dtype=np.float32)
    win = min(13, len(lin) if len(lin) % 2 == 1 else max(1, len(lin) - 1))
    if win >= 3:
        k = np.hanning(win).astype(np.float32)
        k /= max(float(k.sum()), 1e-6)
        pad = win // 2
        lo = np.convolve(np.pad(lo_raw, pad, mode="edge"), k, mode="valid")
        hi = np.convolve(np.pad(hi_raw, pad, mode="edge"), k, mode="valid")
    else:
        lo, hi = lo_raw, hi_raw

    norm_dir = raw_dir / "depth_norm"
    norm_dir.mkdir(parents=True, exist_ok=True)
    for idx, a in enumerate(lin, 1):
        span = max(0.05, float(hi[idx - 1] - lo[idx - 1]))
        n = np.clip((a - float(lo[idx - 1])) / span, 0.0, 1.0)
        u8 = np.clip((0.03 + 0.95 * np.power(n, 0.92)) * 255.0, 0, 255).astype(np.uint8)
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
    script_path = out_dir / f"rig_{rig_name}.py"
    script_path.write_text(
        build_blender_rig_script(rig_name, num_frames=num_frames, width=width, height=height),
        encoding="utf-8",
    )
    env = {**os.environ, "OUT_DIR": str(out_dir)}
    subprocess.run(["blender", "--background", "--python", str(script_path)], env=env, check=True)
    return normalize_depth_sequence(out_dir, out_dir / f"{rig_name}_depth_norm.mp4")
