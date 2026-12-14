#!/usr/bin/env python3
"""Blender 4.0.2 True 3D Multi-Camera Painting Projection Engine ($0.00 CPU, 0.00 GB new weights).

Projects 1-3 hand-painted matte gouache & dry oil keyframes (e.g. wide `f01` + close-up `f48`) directly onto
the exact Blender 3D meshes from `scripts/scene_composer.py` using Cycles world-position NDC projection,
float32 OpenEXR visibility/occlusion depth checks (zero bleed-through onto back walls!), and grazing-angle
stretch detection.

Outputs in ONE fast CPU pass:
  1. `projected_rgb.mp4`: Literal hand-painted museum brushwork moving in true 3D Blender parallax
     (with neutral gray 128 on disoccluded pixels for Wan2.1-VACE inpainting).
  2. `disocclusion_mask.mp4`: Black (0) where painting pixels are preserved verbatim; White (255) ONLY on
     newly revealed back-faces, steep grazing stretches, and optional `living_mask_boxes` (e.g. lantern flame).
  3. `depth_*.png` + `normal_*.png`: Exact synchronized Mist Z and camera-space Normals for matte 3D finish.
  4. Optional `pure_blender_out` ($0.00 Modal GPU!): Smoothly fills tiny micro-seams locally + applies
     `apply_painted_canvas_finish()` and encodes broadcast 1080x1920 @ 30fps CFR BT.709 directly on CPU!
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageFilter

from scripts.blender_rigs import clear_stale_pngs
from scripts.cinema_optics import apply_painted_canvas_finish, load_rig_depth_meters, load_rig_normals
from scripts.polyhaven_cache import ensure_cc0_gltf
from scripts.scene_composer import (
    build_composed_blender_script,
    eval_spec_mist_bounds,
    validate_scene_spec,
)


def _inpaint_small_holes_multiscale(rgb: np.ndarray, mask_bool: np.ndarray) -> np.ndarray:
    """Fast pure-NumPy/PIL multi-scale push-pull hole filler for pure-Blender $0.00-GPU mode."""
    if not bool(mask_bool.any()):
        return rgb
    h, w = rgb.shape[:2]
    valid = (~mask_bool).astype(np.float32)
    cur_rgb = rgb.astype(np.float32) * valid[..., None]
    cur_w = valid

    # Build pyramid down to coarse level where holes close, then pull back up
    pyr: list[tuple[np.ndarray, np.ndarray]] = [(cur_rgb, cur_w)]
    ch, cw = h, w
    while min(ch, cw) > 24 and float((cur_w < 0.05).mean()) > 1e-4:
        nh, nw = max(8, ch // 2), max(8, cw // 2)
        im_r = Image.fromarray(np.clip(cur_rgb, 0, 255).astype(np.uint8)).resize((nw, nh), Image.Resampling.BILINEAR)
        im_w = Image.fromarray(np.clip(cur_w * 255.0, 0, 255).astype(np.uint8), mode="L").resize((nw, nh), Image.Resampling.BILINEAR)
        cur_rgb = np.asarray(im_r, dtype=np.float32)
        cur_w = np.asarray(im_w, dtype=np.float32) / 255.0
        pyr.append((cur_rgb, cur_w))
        ch, cw = nh, nw

    # Normalize coarsest level
    c_rgb, c_w = pyr[-1]
    filled = np.where(c_w[..., None] > 1e-3, c_rgb / np.maximum(c_w[..., None], 1e-3), 36.0)
    for lvl_rgb, lvl_w in reversed(pyr[:-1]):
        lh, lw = lvl_rgb.shape[:2]
        up = np.asarray(
            Image.fromarray(np.clip(filled, 0, 255).astype(np.uint8)).resize((lw, lh), Image.Resampling.BILINEAR),
            dtype=np.float32,
        )
        # Blend valid pixels cleanly over upsampled fill
        w_cl = np.clip(lvl_w, 0.0, 1.0)[..., None]
        valid_col = np.where(w_cl > 1e-3, lvl_rgb / np.maximum(w_cl, 1e-3), up)
        filled = valid_col * w_cl + up * (1.0 - w_cl)

    out = rgb.copy()
    out[mask_bool] = np.clip(filled[mask_bool], 0, 255).round().astype(np.uint8)
    return out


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
    painterly_geometry: bool = False,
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
    kf_sorted = [(int(k), str(Path(v).resolve())) for k, v in sorted(keyframes.items())]
    proj_suffix = f'''

# --- 5) MULTI-CAMERA 3D PAINTING PROJECTION + EXACT FLOAT32 EXR OCCLUSION MASK ---
KEYFRAMES = {kf_sorted!r}
DISOCC_TOL = {float(disocc_tol_m)!r}
MIN_GRAZING = {float(min_grazing)!r}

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

# Collect all mesh objects in the composed scene
mesh_objs = [o for o in scene.objects if o.type == "MESH"]
scene.cycles.samples = 1
scene.cycles.max_bounces = 0
scene.cycles.diffuse_bounces = 0
scene.cycles.glossy_bounces = 0
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.use_nodes = False

# Step 5A: Render float32 linear Euclidean distance EXR + exact camera basis at each projection keyframe
cam_metas = []
for kf, img_path in KEYFRAMES:
    kf_cl = max(1, min(N_FRAMES, int(kf)))
    scene.frame_set(kf_cl)
    bpy.context.view_layer.update()
    mw = cam.matrix_world.copy()
    c_pos = mw.translation.copy()
    r3 = mw.to_3x3()
    c_right = (r3 @ Vector((1.0, 0.0, 0.0))).normalized()
    c_up = (r3 @ Vector((0.0, 1.0, 0.0))).normalized()
    c_fwd = (r3 @ Vector((0.0, 0.0, -1.0))).normalized()
    lens_mm = float(cam.data.lens)
    sw_mm = float(cam.data.sensor_width)
    if H >= W:
        sy = lens_mm / sw_mm
        sx = sy * (float(H) / float(W))
    else:
        sx = lens_mm / sw_mm
        sy = sx * (float(W) / float(H))

    dmat = _build_dist_mat(c_pos)
    for o in mesh_objs:
        o.data.materials.clear()
        o.data.materials.append(dmat)

    dist_exr = OUT_DIR / f"proj_dist_{{kf_cl:04d}}.exr"
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "32"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(dist_exr)
    bpy.ops.render.render(write_still=True)
    cam_metas.append((kf_cl, img_path, str(dist_exr), c_pos, c_right, c_up, c_fwd, sx, sy, lens_mm))

# Step 5B: Build Universal Multi-Camera 3D Projection Shader (RGB -> Surface Emission, DisoccMask -> AOV!)
aov = scene.view_layers[0].aovs.add()
aov.name = "DisoccMask"
aov.type = "VALUE"

proj_mat = bpy.data.materials.new("MultiCamPaintedProj")
proj_mat.use_nodes = True
nt = proj_mat.node_tree
nt.nodes.clear()
geom = nt.nodes.new("ShaderNodeNewGeometry")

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

# Accumulate weighted RGB and total weight across all painted keyframes (proximity^6 picks crispest painting!)
acc_r = None
acc_g = None
acc_b = None
acc_w = None
any_valid = None

for kf_cl, img_path, dist_path, c_pos, c_right, c_up, c_fwd, sx, sy, lens_mm in cam_metas:
    # rel = P - C
    rel = _v_math("SUBTRACT", geom.outputs["Position"], (c_pos.x, c_pos.y, c_pos.z)).outputs["Vector"]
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

    # Sample painted RGB image
    im_rgb = bpy.data.images.load(img_path, check_existing=True)
    im_rgb.colorspace_settings.name = "sRGB"
    tex_rgb = nt.nodes.new("ShaderNodeTexImage")
    tex_rgb.image = im_rgb
    tex_rgb.extension = "CLIP"
    tex_rgb.interpolation = "Cubic"
    nt.links.new(uv_node.outputs["Vector"], tex_rgb.inputs["Vector"])

    # Sample float32 EXR distance map & verify surface is NOT occluded behind foreground geometry!
    im_dist = bpy.data.images.load(dist_path, check_existing=True)
    im_dist.colorspace_settings.name = "Non-Color"
    tex_dist = nt.nodes.new("ShaderNodeTexImage")
    tex_dist.image = im_dist
    tex_dist.extension = "CLIP"
    tex_dist.interpolation = "Closest"
    nt.links.new(uv_node.outputs["Vector"], tex_dist.inputs["Vector"])
    sep_d = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_dist.outputs["Color"], sep_d.inputs["Color"])

    actual_dist = _v_math("LENGTH", rel).outputs["Value"]
    dist_err = _s_math("ABSOLUTE", _s_math("SUBTRACT", actual_dist, sep_d.outputs["Red"]))
    # Tolerance scales gently with distance (DISOCC_TOL + 0.02 * dist) to handle subtle polygon slope
    tol_eff = _s_math("ADD", DISOCC_TOL, _s_math("MULTIPLY", actual_dist, 0.020))
    not_occ = _s_math("LESS_THAN", dist_err, tol_eff)

    # Grazing-angle check (dot(N, view_to_cam) > MIN_GRAZING avoids stretched backfaces while keeping eye-level tables!)
    to_cam = _v_math("NORMALIZE", _v_math("SUBTRACT", (c_pos.x, c_pos.y, c_pos.z), geom.outputs["Position"]).outputs["Vector"]).outputs["Vector"]
    ndotv = _v_math("DOT_PRODUCT", geom.outputs["Normal"], to_cam).outputs["Value"]
    not_grazing = _s_math("GREATER_THAN", ndotv, MIN_GRAZING)
    graz_soft = _s_math("ADD", _s_math("DIVIDE", _s_math("SUBTRACT", ndotv, MIN_GRAZING), 0.14, clamp=True), 1e-4)

    valid_k = _s_math("MULTIPLY", in_frustum, _s_math("MULTIPLY", not_occ, not_grazing))

    # Resolution-density weight feathered quadratically by frustum edge & facing angle -> zero seam!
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

# Blend neutral gray (Standard sRGB 128/255 = 0.2158 linear) on disoccluded pixels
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

for o in mesh_objs:
    o.data.materials.clear()
    o.data.materials.append(proj_mat)

# Dark neutral world so unhit sky/void regions are flagged disoccluded (AOV=0 on world -> we invert via Mist/Alpha!)
world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.2158, 0.2158, 0.2158, 1.0)
world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 1.0

# Render proj_rgb + DisoccMask + Mist Depth + Normal all in ONE fast 1-sample animation pass!
scene.view_layers[0].use_pass_mist = True
scene.view_layers[0].use_pass_normal = True
scene.world.mist_settings.use_mist = True
scene.world.mist_settings.falloff = "LINEAR"
scene.world.mist_settings.start = MIST_START
scene.world.mist_settings.depth = MIST_DEPTH
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_depth = "8"
scene.render.image_settings.color_mode = "RGB"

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
fout.file_slots[0].path = "proj_mask_"
fout.file_slots[0].use_node_format = False
fout.file_slots[0].format.file_format = "PNG"
fout.file_slots[0].format.color_mode = "BW"
fout.file_slots[0].format.color_depth = "8"
fout.file_slots[0].format.color_management = "OVERRIDE"
fout.file_slots[0].format.view_settings.view_transform = "Raw"
fout.file_slots[0].format.view_settings.look = "None"

fout.file_slots.new("depth_")
fout.file_slots[1].use_node_format = False
fout.file_slots[1].format.file_format = "PNG"
fout.file_slots[1].format.color_mode = "BW"
fout.file_slots[1].format.color_depth = "16"
fout.file_slots[1].format.color_management = "OVERRIDE"
fout.file_slots[1].format.view_settings.view_transform = "Raw"
fout.file_slots[1].format.view_settings.look = "None"

fout.file_slots.new("normal_")
fout.file_slots[2].use_node_format = False
fout.file_slots[2].format.file_format = "PNG"
fout.file_slots[2].format.color_mode = "RGB"
fout.file_slots[2].format.color_depth = "16"
fout.file_slots[2].format.color_management = "OVERRIDE"
fout.file_slots[2].format.view_settings.view_transform = "Raw"
fout.file_slots[2].format.view_settings.look = "None"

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

scene.render.filepath = str(OUT_DIR / "proj_rgb_")
bpy.ops.render.render(animation=True)
'''
    return base_script + proj_suffix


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
    living_mask_boxes: list[tuple[float, float, float, float]] | None = None,
    painterly_geometry: bool = False,
    pure_blender_out: Path | None = None,
    light_pos_xy: tuple[float, float] = (0.50, 0.56),
) -> dict[str, Any]:
    """Project 1-3 painted keyframes onto Blender 3D geometry ($0.00 CPU) and emit VACE-ready RGB + Mask videos.

    Args:
      spec: SceneSpec dict (same spec used to render clay_f01/clay_f48).
      keyframes: Mapping `{frame_1idx: painted_image_path}`, e.g. `{1: f01_png, 48: f48_png}`.
      living_mask_boxes: Optional list of normalized `(x0, y0, x1, y1)` regions (e.g. lantern flame) marked white
        so VACE animates subtle living motion inside those zones while preserving painted brushwork elsewhere.
      pure_blender_out: Optional path to also render a `$0.00`-GPU broadcast `1080x1920 @ 30fps CFR BT.709` MP4
        directly from Blender's projected paintings + local hole-fill + `apply_painted_canvas_finish()`.
    """
    errs = validate_scene_spec(spec)
    if errs:
        raise ValueError("Invalid SceneSpec:\n  - " + "\n  - ".join(errs))
    if not keyframes:
        raise ValueError("keyframes must contain at least one {frame_1idx: image_path} entry")

    out_dir.mkdir(parents=True, exist_ok=True)
    clear_stale_pngs(out_dir, ("proj_rgb_*.png", "proj_mask_*.png", "depth_*.png", "normal_*.png"))
    resolved_gltfs: dict[int, str] = {}
    for idx, pr in enumerate(spec.get("props") or []):
        if pr.get("polyhaven_id"):
            gltf_p = ensure_cc0_gltf(str(pr["polyhaven_id"]), resolution=str(pr.get("resolution", "1k")))
            resolved_gltfs[idx] = str(gltf_p)
        elif pr.get("glb_path"):
            resolved_gltfs[idx] = str(Path(pr["glb_path"]).resolve())

    kf_str = {int(k): str(Path(v).resolve()) for k, v in keyframes.items()}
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
            painterly_geometry=painterly_geometry,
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

    # Dilate mask slightly so VACE blends cleanly across newly revealed seams; lock keyframe indices cleanly!
    kf_set = {max(1, min(n, int(k))) for k in keyframes.keys()}
    kf_imgs = {
        max(1, min(n, int(k))): np.asarray(
            Image.open(Path(v)).convert("RGB").resize((w, h), Image.Resampling.LANCZOS), dtype=np.uint8
        )
        for k, v in keyframes.items()
    }

    clean_rgb_dir = out_dir / "vace_rgb"
    clean_mask_dir = out_dir / "vace_mask"
    clean_rgb_dir.mkdir(parents=True, exist_ok=True)
    clean_mask_dir.mkdir(parents=True, exist_ok=True)
    clear_stale_pngs(clean_rgb_dir, ("f_*.png",))
    clear_stale_pngs(clean_mask_dir, ("m_*.png",))

    mask_fracs: list[float] = []
    pure_frames: list[np.ndarray] = []
    max_filt_sz = max(3, int(dilate_mask_px) | 1) if dilate_mask_px >= 3 else 0

    for i, (rf, mf) in enumerate(zip(rgb_files, mask_files), start=1):
        rgb = np.asarray(Image.open(rf).convert("RGB"), dtype=np.uint8)
        m_im = Image.open(mf).convert("L")
        # Despeckle isolated 1px grazing flecks along thin mullions before dilating true disocclusion zones
        m_im = m_im.filter(ImageFilter.MedianFilter(size=3))
        if max_filt_sz >= 3:
            m_im = m_im.filter(ImageFilter.MaxFilter(size=max_filt_sz))
        m_arr = (np.asarray(m_im, dtype=np.uint8) > 127).astype(np.uint8) * 255

        # Exact keyframe anchors have 0 disocclusion (preserve custom painting pixel-for-pixel!)
        if i in kf_set:
            rgb = kf_imgs[i].copy()
            m_arr[:, :] = 0
        else:
            # Mark optional living-motion boxes (e.g. lantern flame) white so VACE adds subtle organic motion
            for bx0, by0, bx1, by1 in (living_mask_boxes or []):
                x0, x1 = max(0, int(round(bx0 * w))), min(w, int(round(bx1 * w)))
                y0, y1 = max(0, int(round(by0 * h))), min(h, int(round(by1 * h)))
                if x1 > x0 and y1 > y0:
                    m_arr[y0:y1, x0:x1] = 255

        m_bool = m_arr > 127
        mask_fracs.append(float(m_bool.mean()))

        # VACE convention: neutral gray (128, 128, 128) on white-masked pixels
        vace_rgb = rgb.copy()
        vace_rgb[m_bool] = (128, 128, 128)
        Image.fromarray(vace_rgb).save(clean_rgb_dir / f"f_{i:04d}.png")
        Image.fromarray(m_arr, mode="L").save(clean_mask_dir / f"m_{i:04d}.png")

        if pure_blender_out is not None:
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

    res: dict[str, Any] = {
        "projected_rgb_mp4": projected_rgb_mp4,
        "disocclusion_mask_mp4": disocclusion_mask_mp4,
        "rig_dir": out_dir,
        "frames": n,
        "mean_mask_frac": round(float(np.mean(mask_fracs)), 4),
        "max_mask_frac": round(float(np.max(mask_fracs)), 4),
    }

    # Optional $0.00-GPU Pure-Blender Living Painting Master (1080x1920 @ 30fps CFR BT.709)
    if pure_blender_out is not None and pure_frames:
        target_n = max(12, int(round((n / 16.0) * 30.0)))
        # Temporal linear blend to 30fps + Lanczos scale to 1080x1920
        out_w, out_h = 1080, 1920
        interp_frames: list[np.ndarray] = []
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
        finished = apply_painted_canvas_finish(
            interp_frames,
            z_maps,
            normal_maps=n_maps,
            light_pos_xy=light_pos_xy,
            breathe_strength=0.12,
            brush_strength=0.0,
            impasto_strength=0.14,
            linen_strength=0.012,
            mist_strength=0.10,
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
