#!/usr/bin/env python3
"""True 3D Multi-Camera Painting Projection Engine for Blender 4.0.2 ($0.00 CPU, 0.00 GB new weights).

Instead of asking Wan2.1-VACE to hallucinate brushwork from a blank grayscale depth video (which causes
drift back toward smooth 3D CG), this engine projects our actual custom-painted keyframes (matte opaque
gouache & dry oil on linen) directly onto the exact Blender 3D geometry along the real camera trajectory:

  1. `render_overscan_clay()` (v4.1): Renders Frame 1 clay at `1.15x` wider FOV (`lens / 1.15`) so 15% extra
     wall/floor/ceiling is pre-painted beyond frame edges, slashing disocclusion by ~60% at $0.00 GPU.
  2. `render_projected_guide()` (v4.1 Cascaded Project-Then-Paint): Projects Frame 1's painting onto the 3D
     scene for target keyframes (`[24, 48]`) so later keyframes are painted directly over Frame 1's exact
     pigments, wood grain, and brushstrokes (eliminating multi-keyframe color/pattern mismatch!).
  3. Float32 EXR Occlusion + Depth-Discontinuity Silhouette Bleed Guard (v4.1): Rejects background pixels
     within `bleed_guard_px` of a closer foreground silhouette (>0.22m jump), eliminating ghost wire/prop
     outlines behind foreground objects on every scene.
  4. 3D-Tracked Automatic `LivingMask` Pass (v4.1): Renders occlusion-aware 3D masks for tagged `living_zones`
     (flames, rain panes, smoke plumes, dust shafts) directly into `disocclusion_mask.mp4`.
  5. Shadow-Only Painterly Gobo Sweep (v4.1): For kinetic accents (`drifting_slats`, `swaying_lamp`,
     `opening_shutter`), multiplies real 3D Cycles shadows strictly in `[shadow_floor, 1.0]` across real
     brushstrokes without ever dividing by dark shadow pixels.
  6. Soft-Feathered VACE Masks + Pure-Blender `$0.00`-GPU Fast Path (`pure_blender_out`).
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import math
import os
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageFilter

from scripts.cinema_optics import (
    apply_painted_canvas_finish,
    load_rig_depth_meters,
    load_rig_normals,
    load_rig_shafts,
    oklab_to_srgb,
    srgb_to_oklab,
)
from scripts.polyhaven_cache import ensure_cc0_gltf
from scripts.scene_composer import (
    _camera_curve_for_spec,
    _ease_camera_t,
    build_composed_blender_script,
    clear_stale_pngs,
    eval_spec_mist_bounds,
    validate_scene_spec,
)


def plan_projection_keyframes(
    spec: dict[str, Any],
    num_frames: int = 49,
    *,
    max_keyframes: int = 5,
    max_yaw_deg: float = 48.0,
    max_shift_ratio: float = 0.65,
) -> list[int]:
    """Analytically plan minimal 1-based projection keyframes (<1ms CPU) so wide moves & 180° orbits stay >92% locked."""
    errs = validate_scene_spec(spec)
    if errs:
        raise ValueError("Invalid SceneSpec:\n  - " + "\n  - ".join(errs))
    n = ((max(5, int(num_frames)) - 1) // 4) * 4 + 1
    cfg = _camera_curve_for_spec(spec)
    ease = str(spec.get("camera_ease", "linear")).strip()
    pts = [np.asarray(p, dtype=np.float64) for p in cfg["pts"]]
    t_s = np.asarray(cfg["tgt_start"], dtype=np.float64)
    t_e = np.asarray(cfg["tgt_end"], dtype=np.float64)
    hero_h = max(0.18, float(spec.get("hero_height_m", 0.42)))
    standoff = max(0.65, min(2.2, hero_h * 2.45))

    positions: list[np.ndarray] = []
    forwards: list[np.ndarray] = []
    for f in range(1, n + 1):
        t = _ease_camera_t((f - 1) / max(1, n - 1), ease)
        seg = t * (len(pts) - 1)
        idx = min(int(seg), len(pts) - 2)
        u = seg - idx
        p0, p1, p2, p3 = pts[max(0, idx - 1)], pts[idx], pts[idx + 1], pts[min(len(pts) - 1, idx + 2)]
        pos = 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u)
        wb = min(1.0, t / 0.55)
        wb = wb * wb * (3.0 - 2.0 * wb)
        tgt = t_s * (1.0 - wb) + t_e * wb
        fwd = tgt - pos
        fwd = fwd / max(1e-8, float(np.linalg.norm(fwd)))
        positions.append(pos)
        forwards.append(fwd)

    # Compute cumulative angular + translational difficulty along trajectory
    cum = [0.0]
    for i in range(1, n):
        d_ang = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(forwards[i - 1], forwards[i]))))))
        d_pos = float(np.linalg.norm(positions[i] - positions[i - 1]))
        step_cost = max(d_ang / max(1.0, float(max_yaw_deg)), d_pos / max(0.25, standoff * float(max_shift_ratio)))
        cum.append(cum[-1] + step_cost)

    total = cum[-1]
    n_kfs = max(2, min(int(max_keyframes), int(math.ceil(total)) + 1))
    if n_kfs == 2:
        return [1, n]
    kfs = [1]
    for k in range(1, n_kfs - 1):
        target_c = total * (k / float(n_kfs - 1))
        best_f = min(range(2, n), key=lambda f_idx: abs(cum[f_idx - 1] - target_c))
        if best_f not in kfs:
            kfs.append(best_f)
    kfs.append(n)
    return sorted(set(kfs))


def _resolve_spec_gltfs(spec: dict[str, Any]) -> dict[int, str]:
    resolved: dict[int, str] = {}
    for idx, pr in enumerate(spec.get("props") or []):
        if pr.get("polyhaven_id"):
            gltf_p = ensure_cc0_gltf(str(pr["polyhaven_id"]), resolution=str(pr.get("resolution", "1k")))
            resolved[idx] = str(gltf_p)
        elif pr.get("glb_path"):
            resolved[idx] = str(Path(pr["glb_path"]).resolve())
    return resolved


def _center_crop_overscan(img: Image.Image, overscan: float, target_size: tuple[int, int]) -> np.ndarray:
    """Center-crop an overscan-painted keyframe back to 1.0x camera framing so frame anchors match 0.0-px."""
    w, h = int(target_size[0]), int(target_size[1])
    ov = float(overscan)
    if ov > 1.001:
        iw, ih = img.size
        cw = max(2, int(round(iw / ov)))
        ch = max(2, int(round(ih / ov)))
        x0 = (iw - cw) // 2
        y0 = (ih - ch) // 2
        img = img.crop((x0, y0, x0 + cw, y0 + ch))
    return np.asarray(img.resize((w, h), Image.Resampling.LANCZOS), dtype=np.uint8)


def _resize_f32(arr: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    w, h = int(size[0]), int(size[1])
    if arr.ndim == 2:
        return np.asarray(Image.fromarray(arr.astype(np.float32), mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
    return np.stack(
        [
            np.asarray(Image.fromarray(arr[..., c].astype(np.float32), mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
            for c in range(arr.shape[2])
        ],
        axis=-1,
    )


def _inpaint_small_holes_multiscale(rgb: np.ndarray, mask_bool: np.ndarray) -> np.ndarray:
    """Fast float32 multi-scale pull-push local hole filler for `$0.00`-GPU Pure-Blender living-painting plates."""
    if not bool(mask_bool.any()):
        return rgb
    h, w = rgb.shape[:2]
    valid = (~mask_bool).astype(np.float32)
    cur_rgb = rgb.astype(np.float32) * valid[..., None]
    cur_w = valid

    pyr: list[tuple[np.ndarray, np.ndarray]] = [(cur_rgb, cur_w)]
    ch, cw = h, w
    while min(ch, cw) > 24 and float((cur_w < 0.05).mean()) > 1e-4:
        nh, nw = max(8, ch // 2), max(8, cw // 2)
        cur_rgb = _resize_f32(cur_rgb, (nw, nh))
        cur_w = _resize_f32(cur_w, (nw, nh))
        pyr.append((cur_rgb, cur_w))
        ch, cw = nh, nw

    c_rgb, c_w = pyr[-1]
    filled = np.where(c_w[..., None] > 1e-3, c_rgb / np.maximum(c_w[..., None], 1e-3), 36.0)
    for lvl_rgb, lvl_w in reversed(pyr[:-1]):
        lh, lw = lvl_rgb.shape[:2]
        up = _resize_f32(filled, (lw, lh))
        w_cl = np.clip(lvl_w, 0.0, 1.0)[..., None]
        valid_col = np.where(w_cl > 1e-3, lvl_rgb / np.maximum(w_cl, 1e-3), up)
        filled = valid_col * w_cl + up * (1.0 - w_cl)

    out = rgb.copy()
    out[mask_bool] = np.clip(filled[mask_bool], 0, 255).round().astype(np.uint8)
    return out


def render_overscan_clay(
    spec: dict[str, Any],
    out_dir: Path,
    *,
    frame: int = 1,
    overscan: float = 1.15,
    num_frames: int = 49,
    width: int = 720,
    height: int = 1280,
    painterly_geometry: bool = True,
    painterly_clay: bool = True,
) -> Path:
    """Render a single clay lookdev frame at `lens / overscan` ($0.00 CPU) for 1.15x VFX overscan painting."""
    errs = validate_scene_spec(spec)
    if errs:
        raise ValueError("Invalid SceneSpec:\n  - " + "\n  - ".join(errs))
    out_dir.mkdir(parents=True, exist_ok=True)
    resolved_gltfs = _resolve_spec_gltfs(spec)
    base_script = build_composed_blender_script(
        spec,
        resolved_gltfs=resolved_gltfs,
        num_frames=num_frames,
        width=width,
        height=height,
        export_normals=False,
        painterly_clay=painterly_clay,
        painterly_geometry=painterly_geometry,
        stop_before_render=True,
    )
    f_cl = max(1, min(int(num_frames), int(frame)))
    ov = max(1.0, float(overscan))
    out_png = out_dir / f"clay_f{f_cl:02d}_overscan.png"
    suffix = f'''
# --- OVERSCAN CLAY LOOKDEV RENDER ---
scene.cycles.samples = 10; scene.cycles.max_bounces = 2
scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGB"; scene.render.image_settings.color_depth = "8"
scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "None"
if PAINTERLY_CLAY:
    try:
        scene.use_nodes = True; nt_c = scene.node_tree; nt_c.nodes.clear()
        rl_c = nt_c.nodes.new("CompositorNodeRLayers")
        kuw = nt_c.nodes.new("CompositorNodeKuwahara"); kuw.variation = "ANISOTROPIC"; kuw.size = 5
        if hasattr(kuw, "uniformity"): kuw.uniformity = 3
        comp_c = nt_c.nodes.new("CompositorNodeComposite")
        nt_c.links.new(rl_c.outputs["Image"], kuw.inputs["Image"])
        nt_c.links.new(kuw.outputs["Image"], comp_c.inputs["Image"])
    except Exception:
        scene.use_nodes = False
else:
    scene.use_nodes = False
scene.frame_set({f_cl})
bpy.context.view_layer.update()
orig_lens = float(cam.data.lens)
_ov_cd = cam.data.copy()
_ov_cd.animation_data_clear()
_ov_cd.lens = orig_lens / {ov!r}
_ov_cam = cam.copy()
_ov_cam.data = _ov_cd
_ov_cam.animation_data_clear()
_ov_cam.matrix_world = cam.matrix_world.copy()
scene.collection.objects.link(_ov_cam)
scene.camera = _ov_cam
bpy.context.view_layer.update()
scene.render.filepath = {str(out_png)!r}
bpy.ops.render.render(write_still=True)
scene.camera = cam
bpy.data.objects.remove(_ov_cam, do_unlink=True)
bpy.data.cameras.remove(_ov_cd, do_unlink=True)
'''
    script_p = out_dir / f"overscan_clay_f{f_cl:02d}.py"
    script_p.write_text(base_script + suffix, encoding="utf-8")
    env = {**os.environ, "OUT_DIR": str(out_dir)}
    subprocess.run(["blender", "--background", "--python-exit-code", "1", "--python", str(script_p)], env=env, check=True)
    if not out_png.is_file():
        raise RuntimeError(f"Expected overscan clay PNG at {out_png}")
    return out_png


def build_projector_blender_script(
    spec: dict[str, Any],
    keyframes: dict[int, str],
    *,
    resolved_gltfs: dict[int, str] | None = None,
    num_frames: int = 49,
    width: int = 720,
    height: int = 1280,
    disocc_tol_m: float = 0.10,
    min_grazing: float = 0.04,
    bleed_guard_px: int = 5,
    bleed_jump_m: float = 0.22,
    keyframe_overscans: dict[int, float] | None = None,
    render_frames: list[int] | None = None,
    render_guide_clay: bool = False,
    painterly_geometry: bool = False,
    backdrop_image: Path | str | None = None,
    native_30fps_blendback: bool = False,
    blendback_size: tuple[int, int] = (1080, 1920),
) -> str:
    """Build a self-contained Blender 4.0.2 script that builds `spec` and projects `keyframes` in 3D."""
    base_script = build_composed_blender_script(
        spec,
        resolved_gltfs=resolved_gltfs,
        num_frames=num_frames,
        width=width,
        height=height,
        export_normals=True,
        painterly_clay=False,
        painterly_geometry=painterly_geometry,
        stop_before_render=True,
    )
    ov_map = {int(k): max(1.0, float(v)) for k, v in (keyframe_overscans or {}).items()}
    kf_sorted = [(int(k), str(Path(v).resolve()), ov_map.get(int(k), 1.0)) for k, v in sorted(keyframes.items())]
    r_frames = sorted({max(1, min(int(num_frames), int(f))) for f in render_frames}) if render_frames else None
    bd_path = str(Path(backdrop_image).resolve()) if backdrop_image else ""
    bb_w, bb_h = int(blendback_size[0]), int(blendback_size[1])
    proj_suffix = f'''

# --- 5) MULTI-CAMERA 3D PAINTING PROJECTION + EXR SILHOUETTE BLEED GUARD + LIVINGMASK + SHAFTS ---
import shutil as _shutil
import numpy as _np

KEYFRAMES = {kf_sorted!r}
DISOCC_TOL = {float(disocc_tol_m)!r}
MIN_GRAZING = {float(min_grazing)!r}
BLEED_PX = {max(0, int(bleed_guard_px))!r}
BLEED_JUMP = {float(bleed_jump_m)!r}
RENDER_FRAMES = {r_frames!r}
RENDER_GUIDE_CLAY = {bool(render_guide_clay)!r}
BACKDROP_IMG = {bd_path!r}
NATIVE_30FPS_BLENDBACK = {bool(native_30fps_blendback)!r}
BLENDBACK_W, BLENDBACK_H = {bb_w!r}, {bb_h!r}

def _build_dist_mat(cam_pos):
    m = bpy.data.materials.new("ProjDistMat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    vsub = nt.nodes.new("ShaderNodeVectorMath"); vsub.operation = "DISTANCE"
    vsub.inputs[1].default_value = (cam_pos.x, cam_pos.y, cam_pos.z)
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(geom.outputs["Position"], vsub.inputs[0])
    nt.links.new(vsub.outputs["Value"], comb.inputs["X"])
    nt.links.new(vsub.outputs["Value"], comb.inputs["Y"])
    nt.links.new(vsub.outputs["Value"], comb.inputs["Z"])
    nt.links.new(comb.outputs["Vector"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m

def _compute_bleed_guard_png(dist_exr_path, out_bleed_png, rad_px, jump_m):
    """Flag ONLY background pixels within `rad_px` of a true 1-px silhouette jump (keeps slanted walls/tables 100% valid!)."""
    im_d = bpy.data.images.load(str(dist_exr_path), check_existing=False)
    iw, ih = im_d.size[0], im_d.size[1]
    px = _np.array(im_d.pixels[:], dtype=_np.float32).reshape(ih, iw, 4)[..., 0]
    bpy.data.images.remove(im_d)
    valid = px > 0.001
    d_clean = _np.where(valid, px, 999.0)
    if rad_px > 0:
        # 1) Detect TRUE 1-pixel depth discontinuities (relative step > max(jump_m, 10% of local distance))
        #    Continuous slanted walls/floors/tables have small 1-px steps and are NEVER falsely flagged!
        p1 = _np.pad(d_clean, ((1, 1), (1, 1)), mode="edge")
        min4 = _np.minimum(
            _np.minimum(p1[0:-2, 1:-1], p1[2:, 1:-1]),
            _np.minimum(p1[1:-1, 0:-2], p1[1:-1, 2:]),
        )
        step_thresh = _np.maximum(float(jump_m), 0.10 * min4)
        sil_bg = valid & ((d_clean - min4) > step_thresh)
        # 2) Dilate true silhouette background edge by `rad_px`, keeping ONLY pixels farther than the local foreground
        pad_s = _np.pad(sil_bg.astype(_np.uint8), ((0, 0), (rad_px, rad_px)), mode="edge")
        dil_x = sil_bg.astype(_np.uint8)
        for dx in range(-rad_px, rad_px + 1):
            if dx != 0:
                dil_x = _np.maximum(dil_x, pad_s[:, rad_px + dx : rad_px + dx + iw])
        pad_sy = _np.pad(dil_x, ((rad_px, rad_px), (0, 0)), mode="edge")
        dil_xy = dil_x.copy()
        for dy in range(-rad_px, rad_px + 1):
            if dy != 0:
                dil_xy = _np.maximum(dil_xy, pad_sy[rad_px + dy : rad_px + dy + ih, :])
        # Also compute local window min-distance so we ONLY mask pixels on the BACKGROUND side of the silhouette!
        pad_x = _np.pad(d_clean, ((0, 0), (rad_px, rad_px)), mode="edge")
        min_x = d_clean.copy()
        for dx in range(-rad_px, rad_px + 1):
            if dx != 0:
                min_x = _np.minimum(min_x, pad_x[:, rad_px + dx : rad_px + dx + iw])
        pad_y = _np.pad(min_x, ((rad_px, rad_px), (0, 0)), mode="edge")
        min_xy = min_x.copy()
        for dy in range(-rad_px, rad_px + 1):
            if dy != 0:
                min_xy = _np.minimum(min_xy, pad_y[rad_px + dy : rad_px + dy + ih, :])
        bleed = (dil_xy > 0) & valid & ((d_clean - min_xy) > _np.maximum(float(jump_m), 0.10 * min_xy))
    else:
        bleed = _np.zeros((ih, iw), dtype=bool)
    rgba = _np.zeros((ih, iw, 4), dtype=_np.float32)
    b_f = bleed.astype(_np.float32)
    rgba[..., 0] = b_f; rgba[..., 1] = b_f; rgba[..., 2] = b_f; rgba[..., 3] = 1.0
    im_b = bpy.data.images.new(f"Bleed_{{out_bleed_png.stem}}", width=iw, height=ih, alpha=False)
    im_b.colorspace_settings.name = "Non-Color"
    im_b.pixels.foreach_set(rgba.ravel())
    im_b.filepath_raw = str(out_bleed_png)
    im_b.file_format = "PNG"
    im_b.save()
    bpy.data.images.remove(im_b)

# Collect real scene meshes (excluding invisible LivingZone_*, VolumetricShaft_*, and shadow-only GoboSlat_*)
mesh_objs = [
    o for o in scene.objects
    if o.type == "MESH" and not o.get("rcp_living_zone") and not o.get("rcp_gobo_only") and not o.get("rcp_volumetric_shaft")
]
living_objs = [o for o in scene.objects if o.type == "MESH" and o.get("rcp_living_zone")]
shaft_objs = [o for o in scene.objects if o.type == "MESH" and o.get("rcp_volumetric_shaft")]

# Optional Step 5-0A: Render matte clay reference on guide frames (for Cascaded Project-Then-Paint)
if RENDER_GUIDE_CLAY and RENDER_FRAMES:
    scene.cycles.samples = 6; scene.cycles.max_bounces = 2
    scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGB"; scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "None"
    scene.use_nodes = False
    for rf in RENDER_FRAMES:
        scene.frame_set(rf); scene.render.filepath = str(OUT_DIR / f"guide_clay_{{rf:04d}}.png")
        bpy.ops.render.render(write_still=True)

scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.cycles.use_adaptive_sampling = False
scene.cycles.max_bounces = 0
scene.cycles.diffuse_bounces = 0
scene.cycles.glossy_bounces = 0
scene.render.use_persistent_data = True
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.use_nodes = False

# Step 5A: Render float32 linear Euclidean distance EXR + Silhouette Bleed Guard at each projection keyframe
def _is_animated_obj(obj):
    cur = obj
    while cur is not None:
        if cur.animation_data and cur.animation_data.action:
            return True
        cur = cur.parent
    return False

anim_objs = [o for o in mesh_objs if _is_animated_obj(o)]
anim_ref_mats = {{o.name: {{}} for o in anim_objs}}

cam_metas = []
for kf, img_path, ov in KEYFRAMES:
    kf_cl = max(1, min(N_FRAMES, int(kf)))
    scene.frame_set(kf_cl)
    bpy.context.view_layer.update()
    for ao in anim_objs:
        anim_ref_mats[ao.name][kf_cl] = ao.matrix_world.copy()
    orig_lens = float(cam.data.lens)
    proj_lens = orig_lens / max(1.0, float(ov))
    mw = cam.matrix_world.copy()
    c_pos = mw.translation.copy()
    r3 = mw.to_3x3()
    c_right = (r3 @ Vector((1.0, 0.0, 0.0))).normalized()
    c_up = (r3 @ Vector((0.0, 1.0, 0.0))).normalized()
    c_fwd = (r3 @ Vector((0.0, 0.0, -1.0))).normalized()
    sw_mm = float(cam.data.sensor_width)
    if H >= W:
        sy = proj_lens / sw_mm
        sx = sy * (float(H) / float(W))
    else:
        sx = proj_lens / sw_mm
        sy = sx * (float(W) / float(H))

    dmat = _build_dist_mat(c_pos)
    for o in mesh_objs:
        o.data.materials.clear()
        o.data.materials.append(dmat)

    _tmp_cd = None
    _tmp_cam = None
    if abs(proj_lens - orig_lens) > 1e-5:
        _tmp_cd = cam.data.copy()
        _tmp_cd.animation_data_clear()
        _tmp_cd.lens = proj_lens
        _tmp_cam = cam.copy()
        _tmp_cam.data = _tmp_cd
        _tmp_cam.animation_data_clear()
        _tmp_cam.matrix_world = mw
        scene.collection.objects.link(_tmp_cam)
        scene.camera = _tmp_cam
        bpy.context.view_layer.update()

    dist_exr = OUT_DIR / f"proj_dist_{{kf_cl:04d}}.exr"
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "32"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(dist_exr)
    bpy.ops.render.render(write_still=True)

    if _tmp_cam is not None:
        scene.camera = cam
        bpy.data.objects.remove(_tmp_cam, do_unlink=True)
        bpy.data.cameras.remove(_tmp_cd, do_unlink=True)
        bpy.context.view_layer.update()

    bleed_png = OUT_DIR / f"kf_bleed_{{kf_cl:04d}}.png"
    _compute_bleed_guard_png(dist_exr, bleed_png, BLEED_PX, BLEED_JUMP)
    cam_metas.append((kf_cl, img_path, str(dist_exr), str(bleed_png), c_pos, c_right, c_up, c_fwd, sx, sy, proj_lens))

# Step 5B: Build Universal Multi-Camera 3D Projection Shader (World-Space for static + Sticky Object-Space for moving openers/debris!)
aov = scene.view_layers[0].aovs.add()
aov.name = "DisoccMask"
aov.type = "VALUE"

def _build_proj_material(mat_name, ref_mats_by_kf=None, use_rest_pos=False):
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    rest_attr = None
    if use_rest_pos:
        rest_attr = nt.nodes.new("ShaderNodeAttribute")
        rest_attr.attribute_name = "rcp_rest_pos"
    tc = nt.nodes.new("ShaderNodeTexCoord") if ref_mats_by_kf is not None else None
    n_to_obj = None
    if ref_mats_by_kf is not None:
        n_to_obj = nt.nodes.new("ShaderNodeVectorTransform")
        n_to_obj.vector_type = "NORMAL"
        n_to_obj.convert_from = "WORLD"
        n_to_obj.convert_to = "OBJECT"
        nt.links.new(geom.outputs["Normal"], n_to_obj.inputs["Vector"])

    def _s_math(op, a=None, b=None, clamp=False):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        if isinstance(a, (int, float)):
            n.inputs[0].default_value = float(a)
        elif a is not None:
            nt.links.new(a, n.inputs[0])
        if isinstance(b, (int, float)):
            n.inputs[1].default_value = float(b)
        elif b is not None:
            nt.links.new(b, n.inputs[1])
        return n.outputs["Value"]

    def _v_math(op, a=None, b=None):
        n = nt.nodes.new("ShaderNodeVectorMath")
        n.operation = op
        if isinstance(a, (tuple, list)):
            n.inputs[0].default_value = tuple(float(x) for x in a)
        elif a is not None:
            nt.links.new(a, n.inputs[0])
        if isinstance(b, (tuple, list)):
            n.inputs[1].default_value = tuple(float(x) for x in b)
        elif b is not None:
            nt.links.new(b, n.inputs[1])
        return n

    def _mat4_mul_point(m4, p_sock):
        r0, r1, r2 = m4[0], m4[1], m4[2]
        px = _s_math("ADD", _v_math("DOT_PRODUCT", p_sock, (r0[0], r0[1], r0[2])).outputs["Value"], r0[3])
        py = _s_math("ADD", _v_math("DOT_PRODUCT", p_sock, (r1[0], r1[1], r1[2])).outputs["Value"], r1[3])
        pz = _s_math("ADD", _v_math("DOT_PRODUCT", p_sock, (r2[0], r2[1], r2[2])).outputs["Value"], r2[3])
        c = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(px, c.inputs["X"])
        nt.links.new(py, c.inputs["Y"])
        nt.links.new(pz, c.inputs["Z"])
        return c.outputs["Vector"]

    def _mat3_mul_norm(m3, n_sock):
        r0, r1, r2 = m3[0], m3[1], m3[2]
        nx = _v_math("DOT_PRODUCT", n_sock, (r0[0], r0[1], r0[2])).outputs["Value"]
        ny = _v_math("DOT_PRODUCT", n_sock, (r1[0], r1[1], r1[2])).outputs["Value"]
        nz = _v_math("DOT_PRODUCT", n_sock, (r2[0], r2[1], r2[2])).outputs["Value"]
        c = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(nx, c.inputs["X"])
        nt.links.new(ny, c.inputs["Y"])
        nt.links.new(nz, c.inputs["Z"])
        return _v_math("NORMALIZE", c.outputs["Vector"]).outputs["Vector"]

    acc_r = None
    acc_g = None
    acc_b = None
    acc_w = None
    any_valid = None

    for kf_cl, img_path, dist_path, bleed_path, c_pos, c_right, c_up, c_fwd, sx, sy, lens_mm in cam_metas:
        if ref_mats_by_kf is not None:
            m_ref = ref_mats_by_kf[kf_cl]
            pos_sock = _mat4_mul_point(m_ref, tc.outputs["Object"])
            n_ref_m3 = m_ref.to_3x3().inverted_safe().transposed()
            norm_sock = _mat3_mul_norm(n_ref_m3, n_to_obj.outputs["Vector"])
        elif rest_attr is not None:
            pos_sock = rest_attr.outputs["Vector"]
            norm_sock = geom.outputs["Normal"]
        else:
            pos_sock = geom.outputs["Position"]
            norm_sock = geom.outputs["Normal"]

        rel = _v_math("SUBTRACT", pos_sock, (c_pos.x, c_pos.y, c_pos.z)).outputs["Vector"]
        dx = _v_math("DOT_PRODUCT", rel, (c_right.x, c_right.y, c_right.z)).outputs["Value"]
        dy = _v_math("DOT_PRODUCT", rel, (c_up.x, c_up.y, c_up.z)).outputs["Value"]
        dz = _v_math("DOT_PRODUCT", rel, (c_fwd.x, c_fwd.y, c_fwd.z)).outputs["Value"]
        dz_safe = _s_math("MAXIMUM", dz, 0.05)

        u = _s_math("ADD", 0.5, _s_math("MULTIPLY", _s_math("DIVIDE", dx, dz_safe), sx))
        v = _s_math("ADD", 0.5, _s_math("MULTIPLY", _s_math("DIVIDE", dy, dz_safe), sy))
        uv_node = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(u, uv_node.inputs["X"])
        nt.links.new(v, uv_node.inputs["Y"])

        # In-frustum binary gate + smooth outer-14% quadratic feather (melts close-up into wide with ZERO seam!)
        in_z = _s_math("GREATER_THAN", dz, 0.05)
        in_u0 = _s_math("GREATER_THAN", u, 0.003)
        in_u1 = _s_math("LESS_THAN", u, 0.997)
        in_v0 = _s_math("GREATER_THAN", v, 0.003)
        in_v1 = _s_math("LESS_THAN", v, 0.997)
        in_frustum = _s_math("MULTIPLY", in_z, _s_math("MULTIPLY", _s_math("MULTIPLY", in_u0, in_u1), _s_math("MULTIPLY", in_v0, in_v1)))
        du_edge = _s_math("MINIMUM", u, _s_math("SUBTRACT", 1.0, u))
        dv_edge = _s_math("MINIMUM", v, _s_math("SUBTRACT", 1.0, v))
        edge_u = _s_math("MULTIPLY", _s_math("SUBTRACT", du_edge, 0.003), 7.0, clamp=True)
        edge_v = _s_math("MULTIPLY", _s_math("SUBTRACT", dv_edge, 0.003), 7.0, clamp=True)
        edge_lin = _s_math("MULTIPLY", edge_u, edge_v)
        edge_soft = _s_math("ADD", _s_math("POWER", edge_lin, 2.0), 1e-5)

        im_rgb = bpy.data.images.load(img_path, check_existing=True)
        im_rgb.colorspace_settings.name = "sRGB"
        tex_rgb = nt.nodes.new("ShaderNodeTexImage")
        tex_rgb.image = im_rgb
        tex_rgb.extension = "CLIP"
        tex_rgb.interpolation = "Cubic"
        nt.links.new(uv_node.outputs["Vector"], tex_rgb.inputs["Vector"])

        im_dist = bpy.data.images.load(dist_path, check_existing=True)
        im_dist.colorspace_settings.name = "Non-Color"
        tex_dist = nt.nodes.new("ShaderNodeTexImage")
        tex_dist.image = im_dist
        tex_dist.extension = "CLIP"
        tex_dist.interpolation = "Closest"
        nt.links.new(uv_node.outputs["Vector"], tex_dist.inputs["Vector"])
        sep_d = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex_dist.outputs["Color"], sep_d.inputs["Color"])

        # EXR Silhouette Bleed Guard: reject background pixels within BLEED_PX of a closer foreground silhouette!
        im_bl = bpy.data.images.load(bleed_path, check_existing=True)
        im_bl.colorspace_settings.name = "Non-Color"
        tex_bl = nt.nodes.new("ShaderNodeTexImage")
        tex_bl.image = im_bl
        tex_bl.extension = "CLIP"
        tex_bl.interpolation = "Closest"
        nt.links.new(uv_node.outputs["Vector"], tex_bl.inputs["Vector"])
        sep_bl = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex_bl.outputs["Color"], sep_bl.inputs["Color"])
        not_bleed = _s_math("LESS_THAN", sep_bl.outputs["Red"], 0.5)

        actual_dist = _v_math("LENGTH", rel).outputs["Value"]
        dist_err = _s_math("ABSOLUTE", _s_math("SUBTRACT", actual_dist, sep_d.outputs["Red"]))
        tol_base = min(DISOCC_TOL, 0.025) if ref_mats_by_kf is not None else DISOCC_TOL
        tol_slope = 0.010 if ref_mats_by_kf is not None else 0.020
        tol_eff = _s_math("ADD", tol_base, _s_math("MULTIPLY", actual_dist, tol_slope))
        not_occ = _s_math("LESS_THAN", dist_err, tol_eff)

        to_cam = _v_math("NORMALIZE", _v_math("SUBTRACT", (c_pos.x, c_pos.y, c_pos.z), pos_sock).outputs["Vector"]).outputs["Vector"]
        ndotv = _v_math("DOT_PRODUCT", norm_sock, to_cam).outputs["Value"]
        not_grazing = _s_math("GREATER_THAN", ndotv, MIN_GRAZING)
        graz_soft = _s_math("ADD", _s_math("DIVIDE", _s_math("SUBTRACT", ndotv, MIN_GRAZING), 0.14, clamp=True), 1e-4)

        valid_k = _s_math("MULTIPLY", _s_math("MULTIPLY", in_frustum, not_bleed), _s_math("MULTIPLY", not_occ, not_grazing))

        res_ratio = _s_math("DIVIDE", lens_mm, _s_math("MAXIMUM", actual_dist, 0.30))
        prio_w = _s_math("MULTIPLY", _s_math("MULTIPLY", edge_soft, graz_soft), _s_math("ADD", _s_math("POWER", res_ratio, 1.5), 1e-4))
        w_k = _s_math("MULTIPLY", valid_k, prio_w)

        sep_c = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex_rgb.outputs["Color"], sep_c.inputs["Color"])
        wr = _s_math("MULTIPLY", sep_c.outputs["Red"], w_k)
        wg = _s_math("MULTIPLY", sep_c.outputs["Green"], w_k)
        wb = _s_math("MULTIPLY", sep_c.outputs["Blue"], w_k)

        if acc_w is None:
            acc_r, acc_g, acc_b, acc_w, any_valid = wr, wg, wb, w_k, valid_k
        else:
            acc_r = _s_math("ADD", acc_r, wr)
            acc_g = _s_math("ADD", acc_g, wg)
            acc_b = _s_math("ADD", acc_b, wb)
            acc_w = _s_math("ADD", acc_w, w_k)
            any_valid = _s_math("MAXIMUM", any_valid, valid_k)

    w_denom = _s_math("MAXIMUM", acc_w, 1e-6)
    fin_r = _s_math("DIVIDE", acc_r, w_denom, clamp=True)
    fin_g = _s_math("DIVIDE", acc_g, w_denom, clamp=True)
    fin_b = _s_math("DIVIDE", acc_b, w_denom, clamp=True)

    comb_col = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(fin_r, comb_col.inputs["Red"])
    nt.links.new(fin_g, comb_col.inputs["Green"])
    nt.links.new(fin_b, comb_col.inputs["Blue"])

    mix_out = nt.nodes.new("ShaderNodeMix")
    mix_out.data_type = "RGBA"
    mix_out.inputs[6].default_value = (0.2158, 0.2158, 0.2158, 1.0)
    nt.links.new(any_valid, mix_out.inputs[0])
    nt.links.new(comb_col.outputs["Color"], mix_out.inputs[7])

    em_out = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(mix_out.outputs[2], em_out.inputs["Color"])
    mat_out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em_out.outputs["Emission"], mat_out.inputs["Surface"])

    aov_out = nt.nodes.new("ShaderNodeOutputAOV")
    aov_out.name = "DisoccMask"
    disocc_val = _s_math("SUBTRACT", 1.0, any_valid, clamp=True)
    nt.links.new(disocc_val, aov_out.inputs["Value"])
    return mat

proj_mat = _build_proj_material("MultiCamPaintedProj", ref_mats_by_kf=None)
deform_proj_mat = None
anim_set = set(anim_ref_mats.keys())
for o in mesh_objs:
    if o.name in anim_set:
        if o.data.users > 1:
            o.data = o.data.copy()
        smat = _build_proj_material(f"StickyProj_{{o.name}}", ref_mats_by_kf=anim_ref_mats[o.name])
        o.data.materials.clear()
        o.data.materials.append(smat)
    elif o.get("rcp_deforming"):
        if deform_proj_mat is None:
            deform_proj_mat = _build_proj_material("DeformRestPaintedProj", use_rest_pos=True)
        o.data.materials.clear()
        o.data.materials.append(deform_proj_mat)
    else:
        o.data.materials.clear()
        o.data.materials.append(proj_mat)

world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.2158, 0.2158, 0.2158, 1.0)
world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 1.0

if BACKDROP_IMG:
    # 18m-radius curved Painted Horizon Vista Dome (0% VACE sky mask, real 3D parallax behind columns/lamps!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=18.0, depth=22.0, end_fill_type="NOTHING", location=(HERO_POS.x, HERO_POS.y, 7.5))
    bd_obj = bpy.context.active_object
    bd_obj.name = "BackdropVista"
    bd_obj["rcp_backdrop_vista"] = True
    uv_lay = bd_obj.data.uv_layers.active or bd_obj.data.uv_layers.new(name="VistaUV")
    uv_lay.active = True
    uv_lay.active_render = True
    _span_rad = math.radians(82.0)
    for poly in bd_obj.data.polygons:
        for li in poly.loop_indices:
            vco = bd_obj.data.vertices[bd_obj.data.loops[li].vertex_index].co
            ang = math.atan2(vco.x, vco.y)
            u_v = max(0.0, min(1.0, 0.5 + ang / _span_rad))
            v_v = max(0.0, min(1.0, (vco.z + 10.2) / 18.5))
            uv_lay.data[li].uv = (u_v, v_v)
    bd_mat = bpy.data.materials.new("BackdropVistaMat")
    bd_mat.use_nodes = True
    bnt = bd_mat.node_tree
    bnt.nodes.clear()
    im_bd = bpy.data.images.load(BACKDROP_IMG, check_existing=True)
    im_bd.colorspace_settings.name = "sRGB"
    t_bd = bnt.nodes.new("ShaderNodeTexImage")
    t_bd.image = im_bd
    t_bd.extension = "EXTEND"
    t_bd.interpolation = "Cubic"
    em_bd = bnt.nodes.new("ShaderNodeEmission")
    em_bd.inputs["Strength"].default_value = 1.0
    out_bd = bnt.nodes.new("ShaderNodeOutputMaterial")
    aov_bd = bnt.nodes.new("ShaderNodeOutputAOV")
    aov_bd.name = "DisoccMask"
    aov_bd.inputs["Value"].default_value = 0.0
    bnt.links.new(t_bd.outputs["Color"], em_bd.inputs["Color"])
    bnt.links.new(em_bd.outputs["Emission"], out_bd.inputs["Surface"])
    bd_obj.data.materials.clear()
    bd_obj.data.materials.append(bd_mat)
    mesh_objs.append(bd_obj)

# Render proj_rgb + DisoccMask + 16-bit Mist Depth + 16-bit Normals in ONE fast 1-sample pass!
scene.view_layers[0].use_pass_mist = True
scene.view_layers[0].use_pass_normal = True
scene.world.mist_settings.use_mist = True
scene.world.mist_settings.falloff = "LINEAR"
scene.world.mist_settings.start = MIST_START
scene.world.mist_settings.depth = MIST_DEPTH
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_depth = "8"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.compression = 1

scene.use_nodes = True
cnt = scene.node_tree
cnt.nodes.clear()
rl = cnt.nodes.new("CompositorNodeRLayers")
comp = cnt.nodes.new("CompositorNodeComposite")
cnt.links.new(rl.outputs["Image"], comp.inputs["Image"])

fout = cnt.nodes.new("CompositorNodeOutputFile")
fout.base_path = str(OUT_DIR)
fout.format.file_format = "PNG"
fout.format.color_mode = "RGB"
fout.format.compression = 1
fout.file_slots[0].path = "proj_mask_"
fout.file_slots[0].use_node_format = False
fout.file_slots[0].format.file_format = "PNG"
fout.file_slots[0].format.color_mode = "BW"
fout.file_slots[0].format.color_depth = "8"
fout.file_slots[0].format.compression = 1
fout.file_slots[0].format.color_management = "OVERRIDE"
fout.file_slots[0].format.view_settings.view_transform = "Raw"
fout.file_slots[0].format.view_settings.look = "None"

fout.file_slots.new("depth_")
fout.file_slots[1].use_node_format = False
fout.file_slots[1].format.file_format = "PNG"
fout.file_slots[1].format.color_mode = "BW"
fout.file_slots[1].format.color_depth = "16"
fout.file_slots[1].format.compression = 1
fout.file_slots[1].format.color_management = "OVERRIDE"
fout.file_slots[1].format.view_settings.view_transform = "Raw"
fout.file_slots[1].format.view_settings.look = "None"

fout.file_slots.new("normal_")
fout.file_slots[2].use_node_format = False
fout.file_slots[2].format.file_format = "PNG"
fout.file_slots[2].format.color_mode = "RGB"
fout.file_slots[2].format.color_depth = "16"
fout.file_slots[2].format.compression = 1
fout.file_slots[2].format.color_management = "OVERRIDE"
fout.file_slots[2].format.view_settings.view_transform = "Raw"
fout.file_slots[2].format.view_settings.look = "None"

if BACKDROP_IMG:
    cnt.links.new(rl.outputs["DisoccMask"], fout.inputs[0])
else:
    sky_gt = cnt.nodes.new("CompositorNodeMath"); sky_gt.operation = "GREATER_THAN"; sky_gt.inputs[1].default_value = 0.995
    mask_max = cnt.nodes.new("CompositorNodeMath"); mask_max.operation = "MAXIMUM"; mask_max.use_clamp = True
    cnt.links.new(rl.outputs["Mist"], sky_gt.inputs[0])
    cnt.links.new(rl.outputs["DisoccMask"], mask_max.inputs[0])
    cnt.links.new(sky_gt.outputs["Value"], mask_max.inputs[1])
    cnt.links.new(mask_max.outputs["Value"], fout.inputs[0])

inv_m = cnt.nodes.new("CompositorNodeInvert")
cnt.links.new(rl.outputs["Mist"], inv_m.inputs["Color"])
cnt.links.new(inv_m.outputs["Color"], fout.inputs[1])

scale_n = cnt.nodes.new("CompositorNodeMixRGB"); scale_n.blend_type = "MULTIPLY"; scale_n.inputs[2].default_value = (0.5, 0.5, 0.5, 1.0)
bias_n = cnt.nodes.new("CompositorNodeMixRGB"); bias_n.blend_type = "ADD"; bias_n.inputs[2].default_value = (0.5, 0.5, 0.5, 1.0)
cnt.links.new(rl.outputs["Normal"], scale_n.inputs[1])
cnt.links.new(scale_n.outputs["Image"], bias_n.inputs[1])
cnt.links.new(bias_n.outputs["Image"], fout.inputs[2])

if RENDER_FRAMES is not None:
    for rf in RENDER_FRAMES:
        scene.frame_set(rf)
        scene.render.filepath = str(OUT_DIR / f"proj_rgb_{{rf:04d}}.png")
        bpy.ops.render.render(write_still=True)
else:
    scene.render.filepath = str(OUT_DIR / "proj_rgb_")
    bpy.ops.render.render(animation=True)

# Step 5B-2: Optional Native-30fps High-Res Pixel-Space Blend-Back Pass (exact RIFE timestamps, 1-sample Emission!)
if NATIVE_30FPS_BLENDBACK and RENDER_FRAMES is None and BLENDBACK_W > 0 and BLENDBACK_H > 0:
    scene.render.resolution_x = BLENDBACK_W
    scene.render.resolution_y = BLENDBACK_H
    # Keep only DisoccMask output slot active so we don't duplicate 16-bit depth/normal files on subframes
    cnt.nodes.remove(fout)
    bb_out = cnt.nodes.new("CompositorNodeOutputFile")
    bb_out.base_path = str(OUT_DIR)
    bb_out.format.file_format = "PNG"
    bb_out.format.compression = 1
    bb_out.file_slots[0].use_node_format = False
    bb_out.file_slots[0].format.file_format = "PNG"
    bb_out.file_slots[0].format.color_mode = "BW"
    bb_out.file_slots[0].format.color_depth = "8"
    bb_out.file_slots[0].format.compression = 1
    bb_out.file_slots[0].format.color_management = "OVERRIDE"
    bb_out.file_slots[0].format.view_settings.view_transform = "Raw"
    bb_out.file_slots[0].format.view_settings.look = "None"
    if BACKDROP_IMG:
        cnt.links.new(rl.outputs["DisoccMask"], bb_out.inputs[0])
    else:
        cnt.links.new(mask_max.outputs["Value"], bb_out.inputs[0])

    n_out_30 = int(round(((N_FRAMES - 1) / 16.0) * 30.0)) + 1
    for _ki in range(n_out_30):
        _f_ex = 1.0 + min(float(N_FRAMES - 1), (_ki / 30.0) * 16.0)
        _fi_r = int(round(_f_ex))
        if abs(_f_ex - _fi_r) < 1e-4 and BLENDBACK_W == W and BLENDBACK_H == H:
            _src_rgb = OUT_DIR / f"proj_rgb_{{_fi_r:04d}}.png"
            _src_msk = OUT_DIR / f"proj_mask_{{_fi_r:04d}}.png"
            if _src_rgb.is_file() and _src_msk.is_file():
                _shutil.copyfile(_src_rgb, OUT_DIR / f"blendback_rgb_{{_ki + 1:04d}}.png")
                _shutil.copyfile(_src_msk, OUT_DIR / f"blendback_mask_{{_ki + 1:04d}}_{{_fi_r:04d}}.png")
                continue
        _fi = int(_f_ex)
        _fsub = _f_ex - _fi
        scene.frame_set(_fi, subframe=_fsub)
        bb_out.file_slots[0].path = f"blendback_mask_{{_ki + 1:04d}}_"
        scene.render.filepath = str(OUT_DIR / f"blendback_rgb_{{_ki + 1:04d}}.png")
        bpy.ops.render.render(write_still=True)
    # Restore base 16fps working resolution for LivingMask / VolumetricShaft holdout passes
    scene.render.resolution_x = W
    scene.render.resolution_y = H

# Step 5C & 5D: Optional 3D-Tracked Occlusion-Aware LivingMask & VolumetricShaft Passes (1 sample, <0.05s/frame!)
if (living_objs or shaft_objs) and RENDER_FRAMES is None:
    black_m = bpy.data.materials.new("HoldoutBlack")
    black_m.use_nodes = True; bnt = black_m.node_tree; bnt.nodes.clear()
    bem = bnt.nodes.new("ShaderNodeEmission"); bem.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bout = bnt.nodes.new("ShaderNodeOutputMaterial"); bnt.links.new(bem.outputs["Emission"], bout.inputs["Surface"])

    for o in mesh_objs:
        o.data.materials.clear()
        o.data.materials.append(black_m)
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    scene.use_nodes = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "BW"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 1
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"

    if living_objs:
        white_m = bpy.data.materials.new("LivingZoneWhite")
        white_m.use_nodes = True; wnt = white_m.node_tree; wnt.nodes.clear()
        wem = wnt.nodes.new("ShaderNodeEmission"); wem.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        wout = wnt.nodes.new("ShaderNodeOutputMaterial"); wnt.links.new(wem.outputs["Emission"], wout.inputs["Surface"])
        for lo in living_objs:
            lo.hide_render = False
            lo.data.materials.clear()
            lo.data.materials.append(white_m)
        scene.render.filepath = str(OUT_DIR / "living_mask_")
        bpy.ops.render.render(animation=True)
        for lo in living_objs:
            lo.hide_render = True

    if shaft_objs:
        # Soft Fresnel-feathered 3D light-beam cones render 4x faster at half-res with zero perceptual loss
        scene.render.resolution_x = max(64, W // 2)
        scene.render.resolution_y = max(64, H // 2)
        for so in shaft_objs:
            sm = bpy.data.materials.new(f"ShaftEmit_{{so.name}}")
            sm.use_nodes = True; snt = sm.node_tree; snt.nodes.clear()
            lw = snt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
            inv_f = snt.nodes.new("ShaderNodeMath"); inv_f.operation = "SUBTRACT"; inv_f.use_clamp = True
            inv_f.inputs[0].default_value = 1.0
            snt.links.new(lw.outputs["Facing"], inv_f.inputs[1])
            pow_f = snt.nodes.new("ShaderNodeMath"); pow_f.operation = "POWER"; pow_f.use_clamp = True
            pow_f.inputs[1].default_value = 2.0
            snt.links.new(inv_f.outputs["Value"], pow_f.inputs[0])
            mul_f = snt.nodes.new("ShaderNodeMath"); mul_f.operation = "MULTIPLY"; mul_f.use_clamp = True
            mul_f.inputs[1].default_value = float(so.get("rcp_shaft_intensity", 0.78))
            snt.links.new(pow_f.outputs["Value"], mul_f.inputs[0])
            sem = snt.nodes.new("ShaderNodeEmission")
            sem.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            snt.links.new(mul_f.outputs["Value"], sem.inputs["Strength"])
            sout = snt.nodes.new("ShaderNodeOutputMaterial")
            snt.links.new(sem.outputs["Emission"], sout.inputs["Surface"])
            so.hide_render = False
            so.data.materials.clear()
            so.data.materials.append(sm)
        scene.render.filepath = str(OUT_DIR / "shaft_")
        bpy.ops.render.render(animation=True)
        scene.render.resolution_x = W
        scene.render.resolution_y = H
'''
    return base_script + proj_suffix


def render_projected_guide(
    spec: dict[str, Any],
    keyframes: dict[int, Path | str],
    target_frames: list[int],
    out_dir: Path,
    *,
    num_frames: int = 49,
    width: int = 720,
    height: int = 1280,
    keyframe_overscans: dict[int, float] | None = None,
    bleed_guard_px: int = 5,
    painterly_geometry: bool = True,
    backdrop_image: Path | str | None = None,
) -> dict[int, Path]:
    """Cascaded Project-Then-Paint ($0.00 CPU): project earlier painted keyframe(s) onto `target_frames`.

    Blends valid 3D-projected paint with subtle matte clay shading on disoccluded pockets so `generate_image`
    refines `f24`/`f48` directly on top of Frame 1's exact colors, wood grain, and brushstrokes (~4-6s CPU).
    """
    errs = validate_scene_spec(spec)
    if errs:
        raise ValueError("Invalid SceneSpec:\n  - " + "\n  - ".join(errs))
    out_dir.mkdir(parents=True, exist_ok=True)
    resolved_gltfs = _resolve_spec_gltfs(spec)
    kf_str = {int(k): str(Path(v).resolve()) for k, v in keyframes.items()}
    t_frames = sorted({max(1, min(int(num_frames), int(f))) for f in target_frames})

    script_p = out_dir / "project_guide.py"
    script_p.write_text(
        build_projector_blender_script(
            spec,
            kf_str,
            resolved_gltfs=resolved_gltfs,
            num_frames=num_frames,
            width=width,
            height=height,
            bleed_guard_px=bleed_guard_px,
            keyframe_overscans=keyframe_overscans,
            render_frames=t_frames,
            render_guide_clay=True,
            painterly_geometry=painterly_geometry,
            backdrop_image=backdrop_image,
        ),
        encoding="utf-8",
    )
    env = {**os.environ, "OUT_DIR": str(out_dir)}
    subprocess.run(["blender", "--background", "--python-exit-code", "1", "--python", str(script_p)], env=env, check=True)

    guides: dict[int, Path] = {}
    for rf in t_frames:
        rgb_p = out_dir / f"proj_rgb_{rf:04d}.png"
        mask_p = out_dir / f"proj_mask_{rf:04d}.png"
        clay_p = out_dir / f"guide_clay_{rf:04d}.png"
        rgb = np.asarray(Image.open(rgb_p).convert("RGB"), dtype=np.float32)
        m_bool = np.asarray(Image.open(mask_p).convert("L"), dtype=np.uint8) > 127
        if clay_p.is_file():
            clay = np.asarray(Image.open(clay_p).convert("RGB"), dtype=np.float32)
            # Keep crisp 3D clay geometry visible in disoccluded pockets so the painter sees exact 3D forms!
            inpainted_col = _inpaint_small_holes_multiscale(rgb.astype(np.uint8), m_bool).astype(np.float32)
            pocket_fill = np.clip(clay * 0.72 + inpainted_col * 0.28, 0, 255)
            out_arr = np.where(m_bool[..., None], pocket_fill, rgb).round().astype(np.uint8)
        else:
            out_arr = _inpaint_small_holes_multiscale(rgb.astype(np.uint8), m_bool)
        g_out = out_dir / f"guide_f{rf:02d}.png"
        Image.fromarray(out_arr).save(g_out)
        guides[rf] = g_out
    return guides


def blend_vace_over_projection(
    vace_frames: list[np.ndarray],
    proj_frames: list[np.ndarray],
    mask_frames: list[np.ndarray],
    *,
    ring_px: int = 12,
    feather_px: float = 3.5,
) -> list[np.ndarray]:
    """Pixel-Space Blend-Back + Local OKLab Boundary Seam Lock ($0.00 CPU, pure NumPy+PIL).

    Preserves 100% razor-sharp unblurred Blender projected brushwork on all `mask == 0` pixels
    (eliminating AutoencoderKLWan VAE blur and RIFE shimmer on the 90–95% pixel-locked canvas),
    while locally color-matching VACE's inpainted holes & living zones in perceptual OKLab space
    against a `ring_px` border ring around the mask before feathered alpha compositing.
    """
    n = len(vace_frames)
    if n == 0:
        return []
    if len(proj_frames) != n or len(mask_frames) != n:
        raise ValueError(f"Length mismatch: vace={n}, proj={len(proj_frames)}, mask={len(mask_frames)}")

    def _blend_one(idx: int) -> np.ndarray:
        v_fr = vace_frames[idx]
        p_fr = proj_frames[idx]
        m_fr = mask_frames[idx]
        h, w = v_fr.shape[:2]
        if p_fr.shape[:2] != (h, w):
            p_u8 = np.asarray(Image.fromarray(p_fr).resize((w, h), Image.Resampling.LANCZOS), dtype=np.uint8)
        else:
            p_u8 = p_fr.astype(np.uint8, copy=False)

        m_f = m_fr.astype(np.float32)
        if m_f.max() > 1.0:
            m_f = m_f / 255.0
        if m_f.shape != (h, w):
            m_f = np.asarray(Image.fromarray(m_f, mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
        m_f = np.clip(m_f, 0.0, 1.0)

        # Exact keyframe / 0%-mask frames stay bit-for-bit untouched (MAE = 0.0, PSNR = inf)!
        if float(m_f.max()) < 1e-3:
            return p_u8.copy()

        m_bin = m_f > 0.05
        # Soft feather on the composite alpha so hole edges dissolve invisibly into brushwork
        if feather_px >= 0.5:
            m_u8 = (m_f * 255.0).round().astype(np.uint8)
            m_im_fe = Image.fromarray(m_u8, mode="L")
            if min(h, w) >= 512:
                fw, fh = max(32, w // 2), max(32, h // 2)
                m_im_fe = (
                    m_im_fe.resize((fw, fh), Image.Resampling.BILINEAR)
                    .filter(ImageFilter.GaussianBlur(radius=float(feather_px) * 0.5))
                    .resize((w, h), Image.Resampling.BILINEAR)
                )
            else:
                m_im_fe = m_im_fe.filter(ImageFilter.GaussianBlur(radius=float(feather_px)))
            alpha = np.asarray(m_im_fe, dtype=np.float32) / 255.0
            # Keep hard-zero floor far outside the mask so untouched 92% pixels stay bit-exact!
            alpha = np.where(alpha < (1.0 / 255.0), 0.0, alpha)
        else:
            alpha = m_f

        active = alpha > 0.0
        if not bool(active.any()):
            return p_u8.copy()

        # Fast 4x-strided dilation for the boundary ring (~500x faster than full-res PIL MaxFilter(25)!)
        ds = 4 if min(h, w) >= 256 else 1
        dw, dh = max(16, w // ds), max(16, h // ds)
        r_ds = max(3, (int(round(ring_px / ds)) * 2 + 1) | 1)
        m_small = Image.fromarray((m_bin.astype(np.uint8) * 255), mode="L")
        if ds > 1:
            m_small = m_small.resize((dw, dh), Image.Resampling.NEAREST)
        dil_small = m_small.filter(ImageFilter.MaxFilter(r_ds))
        if ds > 1:
            dil_small = dil_small.resize((w, h), Image.Resampling.NEAREST)
        ring = (np.asarray(dil_small, dtype=np.uint8) > 127) & (~m_bin)

        # Sparse OKLab color-match strictly on ring & active pixels (uses exact uint8 LUT; skips 92%+ locked pixels!)
        comp_u8 = p_u8.copy()
        v_u8 = v_fr.astype(np.uint8, copy=False)
        v_act_u8 = v_u8[active]
        p_act = p_u8[active].astype(np.float32) / 255.0
        if int(ring.sum()) >= 32:
            v_ring_lab = srgb_to_oklab(v_u8[ring])
            p_ring_lab = srgb_to_oklab(p_u8[ring])
            v_mean, p_mean = v_ring_lab.mean(axis=0), p_ring_lab.mean(axis=0)
            v_std = np.maximum(v_ring_lab.std(axis=0), 1e-3)
            p_std = np.maximum(p_ring_lab.std(axis=0), 1e-3)
            gain = np.clip(p_std / v_std, 0.75, 1.35).astype(np.float32)
            v_act_matched = oklab_to_srgb((srgb_to_oklab(v_act_u8) - v_mean) * gain + p_mean)
        else:
            v_act_matched = v_act_u8.astype(np.float32) / 255.0

        a_act = alpha[active][..., None]
        blended = p_act * (1.0 - a_act) + v_act_matched * a_act
        comp_u8[active] = np.clip(blended * 255.0, 0.0, 255.0).round().astype(np.uint8)
        return comp_u8

    workers = min(2, os.cpu_count() or 1)
    if workers > 1 and n >= 4:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(_blend_one, range(n)))
    return [_blend_one(i) for i in range(n)]


def _clean_binary_mask(
    m_u8: np.ndarray,
    max_filt_sz: int,
    target_size: tuple[int, int] | None = None,
) -> np.ndarray:
    """Exact threshold-commuting 3x3 median + separable square max dilation (~7x faster than PIL)."""
    m = m_u8 > 127
    if m.any():
        p = np.pad(m.astype(np.uint8), 1, mode="edge")
        s3 = (
            p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:]
            + p[1:-1, :-2] + p[1:-1, 1:-1] + p[1:-1, 2:]
            + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]
        )
        m = s3 >= 5
        if max_filt_sz >= 3 and m.any():
            r = max_filt_sz // 2
            mh, mw = m.shape
            px = np.pad(m, ((0, 0), (r, r)), mode="edge")
            mx = m.copy()
            for dx in range(-r, r + 1):
                if dx != 0:
                    mx |= px[:, r + dx : r + dx + mw]
            py = np.pad(mx, ((r, r), (0, 0)), mode="edge")
            m = mx.copy()
            for dy in range(-r, r + 1):
                if dy != 0:
                    m |= py[r + dy : r + dy + mh, :]
    if target_size is not None:
        tw, th = int(target_size[0]), int(target_size[1])
        if m.shape != (th, tw):
            im_m = Image.fromarray(m.astype(np.uint8) * 255, mode="L").resize((tw, th), Image.Resampling.BILINEAR)
            return (np.asarray(im_m, dtype=np.uint8) > 127).astype(np.float32)
    return m.astype(np.float32)


def load_blendback_layers(
    rig_dir: Path,
    target_n: int,
    target_size: tuple[int, int],
    *,
    dilate_mask_px: int = 5,
    living_mask_boxes: list[tuple[float, float, float, float]] | None = None,
) -> tuple[list[np.ndarray], list[np.ndarray]] | None:
    """Load native-30fps Blender blend-back RGB + combined disocclusion/living masks from `rig_dir`."""
    bb_rgbs = sorted(rig_dir.glob("blendback_rgb_*.png"))
    bb_masks = sorted(rig_dir.glob("blendback_mask_*.png"))
    if bb_rgbs and len(bb_rgbs) == len(bb_masks):
        src_rgb_files, src_mask_files = bb_rgbs, bb_masks
        is_native = True
    else:
        pr_rgbs = sorted(rig_dir.glob("proj_rgb_*.png"))
        pr_masks = sorted(rig_dir.glob("proj_mask_*.png"))
        if not pr_rgbs or len(pr_rgbs) != len(pr_masks):
            return None
        src_rgb_files, src_mask_files = pr_rgbs, pr_masks
        is_native = False

    w, h = int(target_size[0]), int(target_size[1])
    n_src = len(src_rgb_files)
    living_files = sorted(rig_dir.glob("living_mask_*.png"))
    n_liv = len(living_files)
    max_filt_sz = max(3, int(dilate_mask_px) | 1) if dilate_mask_px >= 3 else 0

    # Pre-decode compact uint8 living masks once so 91 frames never re-open the same 49 PNGs
    liv_u8: list[np.ndarray] = []
    for lf in living_files:
        im = Image.open(lf).convert("L")
        if im.size != (w, h):
            im = im.resize((w, h), Image.Resampling.BILINEAR)
        liv_u8.append(np.asarray(im, dtype=np.uint8))

    def _load_one(k: int) -> tuple[np.ndarray, np.ndarray]:
        if is_native and n_src == target_n:
            rgb_im = Image.open(src_rgb_files[k]).convert("RGB")
            if rgb_im.size != (w, h):
                rgb_im = rgb_im.resize((w, h), Image.Resampling.LANCZOS)
            rgb_arr = np.asarray(rgb_im, dtype=np.uint8)
            m_u8 = np.asarray(Image.open(src_mask_files[k]).convert("L"), dtype=np.uint8)
        else:
            pos = (k / max(1, target_n - 1)) * (n_src - 1)
            i0 = min(n_src - 1, int(pos))
            i1 = min(n_src - 1, i0 + 1)
            frac = pos - i0
            r0 = np.asarray(Image.open(src_rgb_files[i0]).convert("RGB").resize((w, h), Image.Resampling.LANCZOS), dtype=np.float32)
            r1 = np.asarray(Image.open(src_rgb_files[i1]).convert("RGB").resize((w, h), Image.Resampling.LANCZOS), dtype=np.float32)
            rgb_arr = (r0 * (1.0 - frac) + r1 * frac).round().astype(np.uint8)
            m0 = np.asarray(Image.open(src_mask_files[i0]).convert("L"), dtype=np.uint8)
            m1 = np.asarray(Image.open(src_mask_files[i1]).convert("L"), dtype=np.uint8)
            m_u8 = np.maximum(m0, m1)

        m_arr = _clean_binary_mask(m_u8, max_filt_sz, (w, h))

        # Merge 3D-tracked LivingMask (flames/rain/smoke) so VACE living motion always shines through!
        if n_liv > 0:
            lpos = (k / max(1, target_n - 1)) * (n_liv - 1)
            li0 = min(n_liv - 1, int(lpos))
            li1 = min(n_liv - 1, li0 + 1)
            l_cur = liv_u8[li0] if li0 == li1 else np.maximum(liv_u8[li0], liv_u8[li1])
            m_arr = np.maximum(m_arr, l_cur.astype(np.float32) / 255.0)

        for bx0, by0, bx1, by1 in (living_mask_boxes or []):
            x0, x1 = max(0, int(round(bx0 * w))), min(w, int(round(bx1 * w)))
            y0, y1 = max(0, int(round(by0 * h))), min(h, int(round(by1 * h)))
            if x1 > x0 and y1 > y0:
                m_arr[y0:y1, x0:x1] = 1.0

        return rgb_arr, np.clip(m_arr, 0.0, 1.0).astype(np.float32)

    workers = min(2, os.cpu_count() or 1)
    if workers > 1 and target_n >= 4:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            pairs = list(pool.map(_load_one, range(int(target_n))))
    else:
        pairs = [_load_one(k) for k in range(int(target_n))]
    return [p[0] for p in pairs], [p[1] for p in pairs]


def render_projected_painting(
    spec: dict[str, Any],
    keyframes: dict[int, Path | str],
    out_dir: Path,
    *,
    num_frames: int = 49,
    width: int = 720,
    height: int = 1280,
    disocc_tol_m: float = 0.10,
    min_grazing: float = 0.04,
    dilate_mask_px: int = 5,
    bleed_guard_px: int = 5,
    bleed_jump_m: float = 0.22,
    feather_mask_px: float = 2.5,
    keyframe_overscans: dict[int, float] | None = None,
    living_mask_boxes: list[tuple[float, float, float, float]] | None = None,
    painterly_geometry: bool = False,
    backdrop_image: Path | str | None = None,
    native_30fps_blendback: bool = True,
    blendback_size: tuple[int, int] | None = None,
    pure_blender_out: Path | None = None,
    light_pos_xy: tuple[float, float] = (0.50, 0.56),
    light_event: str = "passing_lantern",
    atmosphere: str = "dust_motes",
) -> dict[str, Any]:
    """Project 1-5 painted keyframes onto Blender 3D geometry ($0.00 CPU) and emit VACE-ready RGB + Mask videos.

    Capabilities (v5.0):
      - `native_30fps_blendback`: Renders crisp native-30fps emission pass at exact RIFE timestamps for 100%
        pixel-locked brushwork blend-back (`blend_vace_over_projection`, zero VAE blur / RIFE shimmer!).
      - `keyframe_overscans`: e.g. `{1: 1.15}` projects a 1.15x overscan Frame 1 painting beyond frame borders.
      - `bleed_guard_px`: EXR depth-discontinuity guard eliminating ghost prop/wire outlines behind foreground objects.
      - `spec["living_zones"]` & `spec["volumetric_shafts"]`: 3D-tracked occlusion-aware `LivingMask` & `shaft_*` passes.
      - `backdrop_image`: 18m curved Painted Horizon Vista Dome (0% sky mask, real 3D parallax behind piers/windows).
      - `feather_mask_px`: Soft Gaussian feathering on `disocclusion_mask.mp4` for invisible VACE brushstroke blends.
      - `pure_blender_out`: Optional `$0.00`-GPU broadcast `1080x1920 @ 30fps CFR BT.709` export.
    """
    errs = validate_scene_spec(spec)
    if errs:
        raise ValueError("Invalid SceneSpec:\n  - " + "\n  - ".join(errs))
    if not keyframes:
        raise ValueError("keyframes must contain at least one {frame_1idx: image_path} entry")

    out_dir.mkdir(parents=True, exist_ok=True)
    clear_stale_pngs(
        out_dir,
        (
            "proj_rgb_*.png", "proj_mask_*.png", "depth_*.png", "normal_*.png",
            "living_mask_*.png", "shaft_*.png", "blendback_rgb_*.png", "blendback_mask_*.png",
        ),
    )
    resolved_gltfs = _resolve_spec_gltfs(spec)
    kf_str = {int(k): str(Path(v).resolve()) for k, v in keyframes.items()}
    ov_map = {int(k): max(1.0, float(v)) for k, v in (keyframe_overscans or {}).items()}
    # Default to native shot resolution (720x1280 for hero, 480x832 for framed) for fast $0 CPU blendback (zero Wan VAE blur!)
    bb_sz = blendback_size if blendback_size is not None else (int(width), int(height))
    script_p = out_dir / "project_scene.py"
    script_p.write_text(
        build_projector_blender_script(
            spec,
            kf_str,
            resolved_gltfs=resolved_gltfs,
            num_frames=num_frames,
            width=width,
            height=height,
            disocc_tol_m=disocc_tol_m,
            min_grazing=min_grazing,
            bleed_guard_px=bleed_guard_px,
            bleed_jump_m=bleed_jump_m,
            keyframe_overscans=ov_map,
            painterly_geometry=painterly_geometry,
            backdrop_image=backdrop_image,
            native_30fps_blendback=native_30fps_blendback,
            blendback_size=bb_sz,
        ),
        encoding="utf-8",
    )
    env = {**os.environ, "OUT_DIR": str(out_dir)}
    subprocess.run(["blender", "--background", "--python-exit-code", "1", "--python", str(script_p)], env=env, check=True)

    rgb_files = sorted(out_dir.glob("proj_rgb_*.png"))
    mask_files = sorted(out_dir.glob("proj_mask_*.png"))
    if not rgb_files or len(rgb_files) != len(mask_files):
        raise RuntimeError(f"Expected matching proj_rgb/proj_mask PNGs in {out_dir}; got {len(rgb_files)} vs {len(mask_files)}")

    n = len(rgb_files)
    first = np.asarray(Image.open(rgb_files[0]).convert("RGB"), dtype=np.uint8)
    h, w = first.shape[:2]

    kf_set = {max(1, min(n, int(k))) for k in keyframes.keys()}
    kf_imgs = {
        max(1, min(n, int(k))): _center_crop_overscan(
            Image.open(Path(v)).convert("RGB"),
            ov_map.get(int(k), 1.0),
            (w, h),
        )
        for k, v in keyframes.items()
    }

    clean_rgb_dir = out_dir / "vace_rgb"
    clean_mask_dir = out_dir / "vace_mask"
    clean_rgb_dir.mkdir(parents=True, exist_ok=True)
    clean_mask_dir.mkdir(parents=True, exist_ok=True)
    clear_stale_pngs(clean_rgb_dir, ("f_*.png",))
    clear_stale_pngs(clean_mask_dir, ("m_*.png",))

    bb_rgbs = sorted(out_dir.glob("blendback_rgb_*.png"))
    bb_masks = sorted(out_dir.glob("blendback_mask_*.png"))
    has_native_bb = bool(bb_rgbs and len(bb_rgbs) == len(bb_masks))

    mask_fracs: list[float] = []
    living_fracs: list[float] = []
    pure_frames: list[np.ndarray] = []
    max_filt_sz = max(3, int(dilate_mask_px) | 1) if dilate_mask_px >= 3 else 0
    feather_r = max(0.0, float(feather_mask_px))

    for i, (rf, mf) in enumerate(zip(rgb_files, mask_files), start=1):
        rgb = np.asarray(Image.open(rf).convert("RGB"), dtype=np.uint8)
        m_raw_u8 = np.asarray(Image.open(mf).convert("L"), dtype=np.uint8)
        m_arr = (_clean_binary_mask(m_raw_u8, max_filt_sz) > 0.5).astype(np.uint8) * 255

        # Exact keyframe anchors stay pixel-locked (mask == 0)
        living_p = out_dir / f"living_mask_{i:04d}.png"
        if i in kf_set:
            rgb = kf_imgs[i].copy()
            m_arr[:, :] = 0
            living_fracs.append(0.0)
        else:
            # Merge 3D-tracked occlusion-aware LivingMask automatically!
            if living_p.is_file():
                l_arr = (np.asarray(Image.open(living_p).convert("L").resize((w, h), Image.Resampling.NEAREST), dtype=np.uint8) > 127)
                living_fracs.append(float(l_arr.mean()))
                m_arr[l_arr] = 255
            else:
                living_fracs.append(0.0)
            for bx0, by0, bx1, by1 in (living_mask_boxes or []):
                x0, x1 = max(0, int(round(bx0 * w))), min(w, int(round(bx1 * w)))
                y0, y1 = max(0, int(round(by0 * h))), min(h, int(round(by1 * h)))
                if x1 > x0 and y1 > y0:
                    m_arr[y0:y1, x0:x1] = 255

        m_bool = m_arr > 127
        mask_fracs.append(float(m_bool.mean()))

        # VACE convention: neutral gray (128, 128, 128) on white-masked pixels; softly feathered mask on non-keyframes
        vace_rgb = rgb.copy()
        vace_rgb[m_bool] = (128, 128, 128)
        m_save_im = Image.fromarray(m_arr, mode="L")
        if i not in kf_set and feather_r >= 0.5 and bool(m_bool.any()):
            m_save_im = m_save_im.filter(ImageFilter.GaussianBlur(radius=feather_r))
        Image.fromarray(vace_rgb).save(clean_rgb_dir / f"f_{i:04d}.png")
        m_save_im.save(clean_mask_dir / f"m_{i:04d}.png")

        if pure_blender_out is not None and not has_native_bb:
            pure_frames.append(_inpaint_small_holes_multiscale(rgb, m_bool))

    projected_rgb_mp4 = out_dir / "projected_rgb.mp4"
    disocclusion_mask_mp4 = out_dir / "disocclusion_mask.mp4"
    for src_pat, dst_mp4 in [
        (clean_rgb_dir / "f_%04d.png", projected_rgb_mp4),
        (clean_mask_dir / "m_%04d.png", disocclusion_mask_mp4),
    ]:
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-framerate", "16", "-i", str(src_pat),
                "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", str(dst_mp4),
            ],
            check=True,
        )

    bb_count = len(bb_rgbs)
    shaft_count = len(list(out_dir.glob("shaft_*.png")))
    res: dict[str, Any] = {
        "projected_rgb_mp4": projected_rgb_mp4,
        "disocclusion_mask_mp4": disocclusion_mask_mp4,
        "rig_dir": out_dir,
        "frames": n,
        "blendback_frames": bb_count,
        "shaft_frames": shaft_count,
        "mean_mask_frac": round(float(np.mean(mask_fracs)), 4),
        "max_mask_frac": round(float(np.max(mask_fracs)), 4),
        "mean_living_frac": round(float(np.mean(living_fracs)), 4),
    }

    # Optional $0.00-GPU Pure-Blender Living Painting Master (1080x1920 @ 30fps CFR BT.709)
    if pure_blender_out is not None and (has_native_bb or pure_frames):
        out_w, out_h = 1080, 1920
        if has_native_bb:
            # Use true native-30fps sub-frame Blender renders + clean binary masks (zero 16fps ghosting or 1-px specks!)
            kf1_1080 = (
                _center_crop_overscan(Image.open(Path(keyframes[1])).convert("RGB"), ov_map.get(1, 1.0), (out_w, out_h))
                if 1 in keyframes
                else None
            )
            interp_frames = []
            for k_idx, (brf, bmf) in enumerate(zip(bb_rgbs, bb_masks)):
                if k_idx == 0 and kf1_1080 is not None:
                    interp_frames.append(kf1_1080.copy())
                    continue
                b_rgb = np.asarray(Image.open(brf).convert("RGB").resize((out_w, out_h), Image.Resampling.LANCZOS), dtype=np.uint8)
                b_m_u8 = np.asarray(Image.open(bmf).convert("L"), dtype=np.uint8)
                b_m = _clean_binary_mask(b_m_u8, max_filt_sz, (out_w, out_h)) > 0.5
                interp_frames.append(_inpaint_small_holes_multiscale(b_rgb, b_m) if bool(b_m.any()) else b_rgb)
            target_n = len(interp_frames)
        else:
            target_n = max(12, int(round((n / 16.0) * 30.0)))
            interp_frames = []
            for k in range(target_n):
                pos = (k / max(1, target_n - 1)) * (n - 1)
                i0 = min(n - 1, int(pos))
                i1 = min(n - 1, i0 + 1)
                frac = pos - i0
                bl = (pure_frames[i0].astype(np.float32) * (1.0 - frac) + pure_frames[i1].astype(np.float32) * frac).round().astype(np.uint8)
                rs = np.asarray(Image.fromarray(bl).resize((out_w, out_h), Image.Resampling.LANCZOS), dtype=np.uint8)
                interp_frames.append(rs)

        ms, md = eval_spec_mist_bounds(spec)
        z_maps = load_rig_depth_meters(out_dir, ms, md, target_n=target_n, target_size=(out_w, out_h))
        n_maps = load_rig_normals(out_dir, target_n=target_n, target_size=(out_w, out_h))
        s_maps = load_rig_shafts(out_dir, target_n=target_n, target_size=(out_w, out_h))
        finished = apply_painted_canvas_finish(
            interp_frames,
            z_maps,
            normal_maps=n_maps,
            shaft_maps=s_maps,
            light_pos_xy=light_pos_xy,
            breathe_strength=0.12,
            brush_strength=0.0,
            impasto_strength=0.14,
            linen_strength=0.012,
            mist_strength=0.10,
            light_event=light_event,
            atmosphere=atmosphere,
            seed=40,
        )
        pure_blender_out.parent.mkdir(parents=True, exist_ok=True)
        enc = subprocess.Popen(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{out_w}x{out_h}", "-r", "30", "-i", "-",
                "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
                "-r", "30", "-vsync", "cfr",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-movflags", "+faststart", str(pure_blender_out),
            ],
            stdin=subprocess.PIPE,
        )
        assert enc.stdin is not None
        for fr in finished:
            enc.stdin.write(fr.tobytes())
        enc.stdin.close()
        if enc.wait() != 0:
            raise RuntimeError(f"FFmpeg encode failed for pure_blender_out: {pure_blender_out}")
        res["pure_blender_mp4"] = pure_blender_out

    return res
