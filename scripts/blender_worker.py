#!/usr/bin/env python3
"""Host-Agnostic Blender 4.5 GPU Render Studio (v6.4 — Modal L4 or Google Colab T4/L4 Cycles + Gouache/Ink NPR + 5-Rig Impossible Cameras).

Follows Blender Studio production settings (`bpy==4.5.0`):
  - `scene.render.use_persistent_data = True` (keeps BVH + textures in GPU VRAM across chunked frames)
  - `use_adaptive_sampling = True` (`adaptive_threshold = 0.015`, `0.04` for fast 35% draft playblasts)
  - GPU `OPENIMAGEDENOISE` with `RGB_ALBEDO_NORMAL` passes (crisp detail at 32-64 spp, zero waxy blur)
  - `sample_clamp_indirect = 10.0` + OpenColorIO `AgX` (`AgX - Medium High Contrast`)
  - Hand-Painted Gouache & Ink NPR (`make_gouache_material`, `make_translucent_liquid_material`, Cycles `Freestyle` calligraphic ink + GPU Anisotropic Kuwahara + `optical_caustics` MNEE)
  - 5 Composable Impossible-Camera Rigs (`rig_keyhole_portal`, `rig_pano_360_pan`, `rig_bullet_time_orbit`, `rig_dolly_zoom`, `rig_fpv_spline`)
  - Dual-backend: runs on Modal L4 (`backend="modal"`) OR locally / Google Colab GPU (`backend="local"` / `--local`, zero Modal dependency!)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

try:
    import modal  # type: ignore
except ImportError:
    modal = None  # Allows running blender_worker.py directly on Google Colab GPU or local bpy without Modal installed

APP_NAME = "reel-cinema-blender"
ALLOWED_BLENDER_MODES = frozenset({"beauty", "depth_canny", "ttm_guide"})
ALLOWED_STYLIZE = frozenset({"none", "painterly", "graphic_ink", "optical_caustics"})

if modal is not None:
    app = modal.App(APP_NAME)
    blender_gpu_image = (
        modal.Image.debian_slim(python_version="3.11")
        .apt_install(
            "xorg", "libxkbcommon0", "libgl1", "libxi6", "libxxf86vm1",
            "libxfixes3", "libxrender1", "libsm6", "libxext6", "ffmpeg",
        )
        .uv_pip_install("bpy==4.5.0", "Pillow>=10.4.0")
    )
else:
    app = None
    blender_gpu_image = None


def build_cycles_gpu_config(
    *,
    width: int = 1080,
    height: int = 1920,
    samples: int = 48,
    draft: bool = False,
    look: str = "graphic_twilight",
    mode: str = "beauty",
    stylize: str = "none",
    enable_motion_blur: bool = True,
) -> dict[str, Any]:
    """Return deterministic Blender 4.5 Cycles GPU production settings (unit-testable offline)."""
    if mode not in ALLOWED_BLENDER_MODES:
        raise ValueError(f"Invalid blender mode {mode!r}; allowed={sorted(ALLOWED_BLENDER_MODES)}")
    sty = str(stylize or "none").strip()
    if sty not in ALLOWED_STYLIZE:
        raise ValueError(f"Invalid stylize {sty!r}; allowed={sorted(ALLOWED_STYLIZE)}")
    if mode != "beauty":
        sty = "none"

    res_pct = 35 if draft else 100
    spp = max(8, int(samples // 3)) if draft else (min(16, max(8, int(samples))) if mode == "ttm_guide" else max(1, int(samples)))
    adaptive_thr = 0.04 if (draft or mode == "ttm_guide") else 0.015
    use_compositor = mode == "beauty" and not draft
    glare_mix = -0.86 if look == "graphic_twilight" else (-0.72 if look == "optical_nocturne" else -0.90)
    return {
        "engine": "CYCLES",
        "device_preference": ["OPTIX", "CUDA", "CPU"],
        "resolution_x": int(width),
        "resolution_y": int(height),
        "resolution_percentage": res_pct,
        "samples": spp,
        "use_persistent_data": True,
        "use_adaptive_sampling": True,
        "adaptive_threshold": adaptive_thr,
        "use_denoising": mode != "depth_canny",
        "denoiser": "OPENIMAGEDENOISE",
        "denoising_input_passes": "RGB_ALBEDO_NORMAL",
        "denoising_use_gpu": True,
        "sample_clamp_indirect": 10.0,
        "max_bounces": 8,
        "diffuse_bounces": 4,
        "glossy_bounces": 4,
        "transmission_bounces": 8,
        "enable_caustics": sty == "optical_caustics",
        "use_motion_blur": bool(enable_motion_blur and mode == "beauty"),
        "motion_blur_shutter": 0.45,
        "view_transform": "AgX" if mode in ("beauty", "ttm_guide") else "Raw",
        "agx_look": "AgX - Medium High Contrast" if mode in ("beauty", "ttm_guide") else "None",
        "use_compositor": use_compositor,
        "stylize": sty,
        "glare_mix": glare_mix,
        "mode": mode,
        "look": look,
    }


def _make_rcp_blender_helpers(bpy_mod: Any) -> dict[str, Any]:
    """Build scene-script helper functions for Cycles Light Linking, MNEE Shadow Caustics, and TTM object masking."""

    def link_light(light_obj: Any, target_objs: list[Any], *, include: bool = True, name: str | None = None) -> Any:
        col = bpy_mod.data.collections.new(name or f"LL_{getattr(light_obj, 'name', 'light')}")
        for obj in target_objs:
            if obj is not None:
                col.objects.link(obj)
        try:
            light_obj.light_linking.receiver_collection = col
            if not include:
                for item in getattr(col, "children", []):
                    pass
                for obj in target_objs:
                    if hasattr(obj, "light_linking"):
                        obj.light_linking.link_state = "EXCLUDE"
        except Exception:
            pass
        return col

    def enable_caustics(light_obj: Any, caster_objs: list[Any], receiver_objs: list[Any]) -> None:
        sc = bpy_mod.context.scene
        try:
            sc.cycles.caustics_reflective = True
            sc.cycles.caustics_refractive = True
            sc.cycles.blur_glossy = 0.25
        except Exception:
            pass
        try:
            if getattr(light_obj, "data", None) is not None and hasattr(light_obj.data, "cycles"):
                light_obj.data.cycles.is_caustics_light = True
        except Exception:
            pass
        for c in caster_objs:
            try:
                c.cycles.is_caustics_caster = True
            except Exception:
                pass
        for r in receiver_objs:
            try:
                r.cycles.is_caustics_receiver = True
            except Exception:
                pass

    def mark_ttm_mask(objs: list[Any], index: int = 1) -> None:
        for obj in objs:
            if obj is not None:
                obj.pass_index = int(index)

    def _apply_rig_keyframes(cam_obj: Any, kfs: list[dict[str, Any]]) -> None:
        import math
        from mathutils import Matrix, Vector

        sc = bpy_mod.context.scene
        if kfs:
            sc.frame_start = int(kfs[0]["frame"])
            sc.frame_end = int(kfs[-1]["frame"])
        for kf in kfs:
            f = int(kf["frame"])
            loc = Vector(kf["loc"])
            cam_obj.location = loc
            cam_obj.keyframe_insert(data_path="location", frame=f)
            if kf.get("euler_xyz") is not None:
                cam_obj.rotation_euler = kf["euler_xyz"]
            else:
                tgt = Vector(kf["target"])
                direction = tgt - loc
                if direction.length < 1e-6:
                    direction = Vector((0.0, 1.0, 0.0))
                rot_q = direction.to_track_quat("-Z", "Y")
                roll_r = float(kf.get("roll_rad", 0.0))
                if abs(roll_r) > 1e-6:
                    rot_q = rot_q @ Matrix.Rotation(roll_r, 3, "Z").to_quaternion()
                cam_obj.rotation_euler = rot_q.to_euler("XYZ")
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f)
            if kf.get("lens_mm") is not None and getattr(cam_obj, "data", None) is not None:
                cam_obj.data.lens = float(kf["lens_mm"])
                cam_obj.data.keyframe_insert(data_path="lens", frame=f)

    def rig_keyhole_portal(
        cam_obj: Any,
        *,
        num_frames: int | None = None,
        start_y: float = -4.5,
        portal_y: float = 0.0,
        end_y: float = 3.6,
        aperture_center: tuple[float, float] = (0.0, 0.0),
        lens_start_mm: float = 42.0,
        lens_end_mm: float = 26.0,
    ) -> list[dict[str, Any]]:
        nf = int(num_frames or bpy_mod.context.scene.frame_end or 49)
        kfs = compute_camera_rig_keyframes(
            "keyhole_portal", nf,
            start_y=start_y, portal_y=portal_y, end_y=end_y,
            aperture_center=aperture_center, lens_start_mm=lens_start_mm, lens_end_mm=lens_end_mm,
        )
        _apply_rig_keyframes(cam_obj, kfs)
        return kfs

    def rig_pano_360_pan(
        cam_obj: Any,
        pano_path: str | None = None,
        *,
        num_frames: int | None = None,
        yaw_deg: float = 360.0,
        pitch_deg: float = 0.0,
        roll_deg: float = 0.0,
        lens_mm: float = 28.0,
        whip_ease: bool = True,
    ) -> list[dict[str, Any]]:
        if pano_path and Path(pano_path).is_file():
            sc = bpy_mod.context.scene
            wld = sc.world or bpy_mod.data.worlds.new("Pano360World")
            sc.world = wld
            wld.use_nodes = True
            nt = wld.node_tree
            nt.nodes.clear()
            env = nt.nodes.new("ShaderNodeTexEnvironment")
            env.image = bpy_mod.data.images.load(str(pano_path))
            bg = nt.nodes.new("ShaderNodeBackground")
            bg.inputs["Strength"].default_value = 1.0
            out = nt.nodes.new("ShaderNodeOutputWorld")
            nt.links.new(env.outputs["Color"], bg.inputs["Color"])
            nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
        nf = int(num_frames or bpy_mod.context.scene.frame_end or 49)
        kfs = compute_camera_rig_keyframes(
            "pano_360_pan", nf,
            yaw_deg=yaw_deg, pitch_deg=pitch_deg, roll_deg=roll_deg,
            lens_mm=lens_mm, whip_ease=whip_ease,
        )
        _apply_rig_keyframes(cam_obj, kfs)
        return kfs

    def rig_bullet_time_orbit(
        cam_obj: Any,
        *,
        num_frames: int | None = None,
        target: tuple[float, float, float] = (0.0, 0.0, 0.0),
        radius: float = 4.0,
        start_deg: float = 0.0,
        end_deg: float = 360.0,
        elev_start: float = 0.2,
        elev_end: float = 0.6,
        lens_mm: float = 35.0,
    ) -> list[dict[str, Any]]:
        nf = int(num_frames or bpy_mod.context.scene.frame_end or 49)
        kfs = compute_camera_rig_keyframes(
            "bullet_time_orbit", nf,
            target=target, radius=radius, start_deg=start_deg, end_deg=end_deg,
            elev_start=elev_start, elev_end=elev_end, lens_mm=lens_mm,
        )
        _apply_rig_keyframes(cam_obj, kfs)
        return kfs

    def rig_dolly_zoom(
        cam_obj: Any,
        *,
        num_frames: int | None = None,
        target: tuple[float, float, float] = (0.0, 0.0, 0.0),
        dist_start: float = 6.0,
        dist_end: float = 2.6,
        lens_start_mm: float = 85.0,
    ) -> list[dict[str, Any]]:
        nf = int(num_frames or bpy_mod.context.scene.frame_end or 49)
        kfs = compute_camera_rig_keyframes(
            "dolly_zoom", nf,
            target=target, dist_start=dist_start, dist_end=dist_end, lens_start_mm=lens_start_mm,
        )
        _apply_rig_keyframes(cam_obj, kfs)
        return kfs

    def rig_fpv_spline(
        cam_obj: Any,
        waypoints: list[tuple[float, float, float]],
        *,
        num_frames: int | None = None,
        look_ahead: float = 0.08,
        bank_strength: float = 0.45,
        lens_mm: float = 24.0,
    ) -> list[dict[str, Any]]:
        nf = int(num_frames or bpy_mod.context.scene.frame_end or 49)
        kfs = compute_camera_rig_keyframes(
            "fpv_spline", nf,
            waypoints=waypoints, look_ahead=look_ahead, bank_strength=bank_strength, lens_mm=lens_mm,
        )
        _apply_rig_keyframes(cam_obj, kfs)
        return kfs

    def make_gouache_material(
        name: str,
        base_color: tuple[float, float, float],
        *,
        accent_color: tuple[float, float, float] | None = None,
        roughness: float = 0.90,
        metallic: float = 0.0,
        specular: float = 0.08,
        brush_scale: float = 14.0,
        brush_aniso: tuple[float, float, float] = (1.0, 3.8, 1.0),
        bump_strength: float = 0.14,
        emission_strength: float = 0.0,
    ) -> Any:
        """Build a matte hand-painted gouache & dry-oil Cycles shader that reads painted from all 360 deg angles."""
        mat = bpy_mod.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = float(roughness)
        bsdf.inputs["Metallic"].default_value = float(metallic)
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = float(specular)

        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = tuple(float(v) for v in brush_aniso)
        nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

        # Broad flat-bristle gouache wash variation + fine dry-brush pigment tooth
        noise_broad = nt.nodes.new("ShaderNodeTexNoise")
        noise_broad.inputs["Scale"].default_value = float(brush_scale)
        noise_broad.inputs["Detail"].default_value = 6.0
        noise_broad.inputs["Roughness"].default_value = 0.62
        noise_broad.inputs["Distortion"].default_value = 0.35
        nt.links.new(mapping.outputs["Vector"], noise_broad.inputs["Vector"])

        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = "SMOOTH_F1"
        vor.inputs["Scale"].default_value = float(brush_scale) * 1.65
        nt.links.new(mapping.outputs["Vector"], vor.inputs["Vector"])

        # Blend broad wash & voronoi brush patches -> base/accent pigment mix
        r0, g0, b0 = (float(c) for c in base_color[:3])
        if accent_color is None:
            accent_color = (max(0.0, r0 * 0.72), max(0.0, g0 * 0.74), max(0.0, b0 * 0.78))
        r1, g1, b1 = (float(c) for c in accent_color[:3])

        mix_fac = nt.nodes.new("ShaderNodeMath")
        mix_fac.operation = "MULTIPLY_ADD"
        mix_fac.inputs[1].default_value = 0.65
        nt.links.new(noise_broad.outputs["Fac"], mix_fac.inputs[0])
        nt.links.new(vor.outputs["Distance"], mix_fac.inputs[2])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.25
        ramp.color_ramp.elements[0].color = (r1, g1, b1, 1.0)
        ramp.color_ramp.elements[1].position = 0.82
        ramp.color_ramp.elements[1].color = (r0, g0, b0, 1.0)
        nt.links.new(mix_fac.outputs["Value"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

        # Subtle matte brush-ridge roughness variation & tactile paint bump
        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["From Min"].default_value = 0.2
        r_map.inputs["From Max"].default_value = 0.8
        r_map.inputs["To Min"].default_value = max(0.08, float(roughness) - 0.08)
        r_map.inputs["To Max"].default_value = min(0.99, float(roughness) + 0.06)
        nt.links.new(noise_broad.outputs["Fac"], r_map.inputs["Value"])
        nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

        if bump_strength > 1e-4:
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = float(bump_strength)
            bump.inputs["Distance"].default_value = 0.008
            nt.links.new(noise_broad.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        if emission_strength > 1e-4 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (r0, g0, b0, 1.0)
            bsdf.inputs["Emission Strength"].default_value = float(emission_strength)

        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return mat

    def make_translucent_liquid_material(
        name: str,
        color: tuple[float, float, float] = (0.88, 0.42, 0.06),
        *,
        ior: float = 1.33,
        roughness: float = 0.14,
        transmission: float = 0.86,
        warm_glow: float = 0.18,
    ) -> Any:
        """Build a luminous stylized translucent amber/tea/glass Cycles material with zero sterile chrome glare."""
        mat = bpy_mod.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        r, g, b = (float(c) for c in color[:3])
        bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
        bsdf.inputs["Roughness"].default_value = float(roughness)
        bsdf.inputs["IOR"].default_value = float(ior)
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = float(transmission)
        if warm_glow > 1e-4 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (r, g * 0.9, b * 0.6, 1.0)
            bsdf.inputs["Emission Strength"].default_value = float(warm_glow)
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return mat

    def configure_freestyle_ink(
        *,
        thickness: float = 1.4,
        color: tuple[float, float, float] = (0.004, 0.005, 0.008),
        crease_angle_deg: float = 135.0,
        alpha: float = 0.78,
    ) -> bool:
        """Enable Cycles Freestyle hand-drawn calligraphic charcoal ink outlines on true 3D geometry."""
        import math

        sc = bpy_mod.context.scene
        try:
            sc.render.use_freestyle = True
            sc.render.line_thickness_mode = "ABSOLUTE"
            sc.render.line_thickness = float(thickness)
            vl = sc.view_layers[0]
            vl.use_freestyle = True
            fs = vl.freestyle_settings
            fs.crease_angle = math.radians(float(crease_angle_deg))
            while len(fs.linesets):
                fs.linesets.remove(fs.linesets[0])
            lset = fs.linesets.new("GraphicInk")
            if getattr(lset, "linestyle", None) is None:
                lset.linestyle = bpy_mod.data.linestyles.new("GraphicInkStyle")
            lset.select_silhouette = True
            lset.select_contour = True
            lset.select_border = False
            lset.select_crease = False
            lset.select_material_boundary = False
            lset.select_edge_mark = True
            ls = lset.linestyle
            ls.use_chaining = True
            ls.color = tuple(float(c) for c in color[:3])
            ls.alpha = float(alpha)
            ls.thickness = float(thickness)
            ls.caps = "ROUND"
            if not any(m.type == "CALLIGRAPHY" for m in ls.thickness_modifiers):
                cm = ls.thickness_modifiers.new(name="InkCalligraphy", type="CALLIGRAPHY")
                cm.orientation = math.radians(45.0)
                cm.min_thickness = max(0.4, float(thickness) * 0.45)
                cm.max_thickness = float(thickness) * 1.35
                cm.influence = 0.45
            if not any(m.type == "NOISE" for m in ls.thickness_modifiers):
                nm = ls.thickness_modifiers.new(name="HandJitter", type="NOISE")
                nm.amplitude = max(0.20, float(thickness) * 0.28)
                nm.period = 24.0
                nm.influence = 0.35
            return True
        except Exception as exc:
            print(f"[blender-npr] Freestyle ink unavailable ({exc}); using Sobel depth+normal fallback", flush=True)
            return False

    return {
        "link_light": link_light,
        "enable_caustics": enable_caustics,
        "mark_ttm_mask": mark_ttm_mask,
        "make_gouache_material": make_gouache_material,
        "make_translucent_liquid_material": make_translucent_liquid_material,
        "configure_freestyle_ink": configure_freestyle_ink,
        "rig_keyhole_portal": rig_keyhole_portal,
        "rig_pano_360_pan": rig_pano_360_pan,
        "rig_bullet_time_orbit": rig_bullet_time_orbit,
        "rig_dolly_zoom": rig_dolly_zoom,
        "rig_fpv_spline": rig_fpv_spline,
    }


ALLOWED_CAMERA_RIGS = frozenset({
    "keyhole_portal", "pano_360_pan", "bullet_time_orbit", "dolly_zoom", "fpv_spline",
})


def compute_camera_rig_keyframes(rig_type: str, num_frames: int, **params: Any) -> list[dict[str, Any]]:
    """Pure-Python exact cinema camera-rig trajectory solver (offline-testable, zero bpy dependency)."""
    import math

    if rig_type not in ALLOWED_CAMERA_RIGS:
        raise ValueError(f"Unknown rig_type {rig_type!r}; allowed={sorted(ALLOWED_CAMERA_RIGS)}")
    nf = max(2, int(num_frames))
    denom = float(nf - 1)
    kfs: list[dict[str, Any]] = []

    if rig_type == "keyhole_portal":
        y0 = float(params.get("start_y", -4.5))
        yp = float(params.get("portal_y", 0.0))
        y1 = float(params.get("end_y", 3.6))
        ax, az = params.get("aperture_center", (0.0, 0.0))
        f0 = float(params.get("lens_start_mm", 42.0))
        f1 = float(params.get("lens_end_mm", 26.0))
        for i in range(nf):
            u = i / denom
            # Exponential surge approaching & passing through the aperture, smooth deceleration inside World B
            p = 0.5 * ((2.0 * u) ** 2.1) if u < 0.5 else (1.0 - 0.5 * ((2.0 * (1.0 - u)) ** 1.6))
            y = y0 + (y1 - y0) * p
            lens = f0 + (f1 - f0) * (u * u * (3.0 - 2.0 * u))
            kfs.append({
                "frame": i + 1,
                "loc": (float(ax), float(y), float(az)),
                "target": (float(ax), float(max(yp + 4.0, y + 3.0)), float(az)),
                "roll_rad": 0.0,
                "lens_mm": round(lens, 4),
            })
        return kfs

    if rig_type == "pano_360_pan":
        yaw_tot = float(params.get("yaw_deg", 360.0))
        pitch_d = float(params.get("pitch_deg", 0.0))
        roll_d = float(params.get("roll_deg", 0.0))
        lens = float(params.get("lens_mm", 28.0))
        whip = bool(params.get("whip_ease", True))
        for i in range(nf):
            u = i / denom
            s = (0.5 - 0.5 * math.cos(math.pi * u)) if not whip else (u * u * (3.0 - 2.0 * u))
            if whip:
                s = 0.5 * s + 0.5 * (u ** 1.8 if u < 0.5 else 1.0 - ((1.0 - u) ** 1.8))
            yaw_r = math.radians(yaw_tot * s)
            pitch_r = math.radians(90.0 + pitch_d)
            roll_r = math.radians(roll_d * math.sin(math.pi * u))
            kfs.append({
                "frame": i + 1,
                "loc": (0.0, 0.0, 0.0),
                "euler_xyz": (pitch_r, roll_r, yaw_r),
                "target": (math.sin(yaw_r), math.cos(yaw_r), 0.0),
                "roll_rad": roll_r,
                "lens_mm": round(lens, 4),
            })
        return kfs

    if rig_type == "bullet_time_orbit":
        tx, ty, tz = (float(v) for v in params.get("target", (0.0, 0.0, 0.0)))
        rad = max(0.1, float(params.get("radius", 4.0)))
        a0 = float(params.get("start_deg", 0.0))
        a1 = float(params.get("end_deg", 360.0))
        e0 = float(params.get("elev_start", 0.2))
        e1 = float(params.get("elev_end", 0.6))
        lens = float(params.get("lens_mm", 35.0))
        for i in range(nf):
            u = i / denom
            s = u * u * (3.0 - 2.0 * u)
            ang = math.radians(a0 + (a1 - a0) * s)
            lx = tx + rad * math.sin(ang)
            ly = ty - rad * math.cos(ang)
            lz = tz + e0 + (e1 - e0) * s
            kfs.append({
                "frame": i + 1,
                "loc": (round(lx, 5), round(ly, 5), round(lz, 5)),
                "target": (tx, ty, tz),
                "roll_rad": 0.0,
                "lens_mm": round(lens, 4),
            })
        return kfs

    if rig_type == "dolly_zoom":
        tx, ty, tz = (float(v) for v in params.get("target", (0.0, 0.0, 0.0)))
        d0 = max(0.2, float(params.get("dist_start", 6.0)))
        d1 = max(0.2, float(params.get("dist_end", 2.6)))
        f0 = float(params.get("lens_start_mm", 85.0))
        for i in range(nf):
            u = i / denom
            s = u * u * (3.0 - 2.0 * u)
            dist = d0 + (d1 - d0) * s
            lens = f0 * (dist / d0)  # Exact Hitchcock Vertigo invariant: lens / dist == f0 / d0
            kfs.append({
                "frame": i + 1,
                "loc": (tx, round(ty - dist, 5), tz),
                "target": (tx, ty, tz),
                "roll_rad": 0.0,
                "lens_mm": round(lens, 5),
            })
        return kfs

    # fpv_spline: Catmull-Rom interpolation across 3D waypoints with banking roll into lateral turns
    pts = [tuple(float(c) for c in p) for p in (params.get("waypoints") or [(0.0, -6.0, 2.0), (1.5, -2.0, 1.2), (-0.8, 2.5, 0.8), (0.0, 6.0, 1.0)])]
    if len(pts) < 2:
        raise ValueError("fpv_spline requires at least 2 waypoints")
    look_ahead = max(0.01, float(params.get("look_ahead", 0.08)))
    bank_s = float(params.get("bank_strength", 0.45))
    lens = float(params.get("lens_mm", 24.0))

    def _catmull(u_val: float) -> tuple[float, float, float]:
        u_c = max(0.0, min(1.0, u_val))
        n_seg = len(pts) - 1
        seg_f = u_c * n_seg
        idx = min(n_seg - 1, int(seg_f))
        t = seg_f - idx
        p0 = pts[max(0, idx - 1)]
        p1 = pts[idx]
        p2 = pts[min(n_seg, idx + 1)]
        p3 = pts[min(n_seg, idx + 2)]
        t2, t3 = t * t, t * t * t
        out_c = []
        for k in range(3):
            v = 0.5 * (
                (2.0 * p1[k])
                + (-p0[k] + p2[k]) * t
                + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
            )
            out_c.append(v)
        return (out_c[0], out_c[1], out_c[2])

    for i in range(nf):
        u = i / denom
        pos = _catmull(u)
        tgt = _catmull(min(1.0, u + look_ahead))
        if u >= 1.0 - 1e-4:
            prev = _catmull(max(0.0, 1.0 - look_ahead))
            tgt = (pos[0] + (pos[0] - prev[0]), pos[1] + (pos[1] - prev[1]), pos[2] + (pos[2] - prev[2]))
        # Estimate signed horizontal curvature for physically banked FPV roll
        du = 0.03
        p_prev = _catmull(max(0.0, u - du))
        p_next = _catmull(min(1.0, u + du))
        v1 = (pos[0] - p_prev[0], pos[1] - p_prev[1])
        v2 = (p_next[0] - pos[0], p_next[1] - pos[1])
        cross_z = v1[0] * v2[1] - v1[1] * v2[0]
        mag = max(1e-6, math.hypot(*v1) * math.hypot(*v2))
        roll_r = max(-0.65, min(0.65, -bank_s * (cross_z / mag) * 2.5))
        kfs.append({
            "frame": i + 1,
            "loc": tuple(round(c, 5) for c in pos),
            "target": tuple(round(c, 5) for c in tgt),
            "roll_rad": round(roll_r, 5),
            "lens_mm": round(lens, 4),
        })
    return kfs


def _configure_kuwahara_node(kuw: Any, *, size: float, uniformity: int = 4, sharpness: float = 0.7, eccentricity: float = 1.5) -> None:
    """Safely configure Blender 4.5 CompositorNodeKuwahara across socket/attribute variants."""
    try:
        kuw.variation = "ANISOTROPIC"
    except Exception:
        pass
    for attr, val in (("uniformity", uniformity), ("sharpness", sharpness), ("eccentricity", eccentricity), ("size", size)):
        try:
            if attr == "size" and "Size" in kuw.inputs:
                kuw.inputs["Size"].default_value = float(val)
            elif hasattr(kuw, attr):
                setattr(kuw, attr, val)
        except Exception:
            pass


def _apply_cycles_config_in_bpy(bpy_mod: Any, cfg: dict[str, Any]) -> str:
    """Apply production Cycles GPU settings inside a live bpy runtime; returns active device backend."""
    scene = bpy_mod.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = int(cfg["resolution_x"])
    scene.render.resolution_y = int(cfg["resolution_y"])
    scene.render.resolution_percentage = int(cfg["resolution_percentage"])
    scene.render.use_persistent_data = bool(cfg["use_persistent_data"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"

    scene.cycles.samples = int(cfg["samples"])
    scene.cycles.use_adaptive_sampling = bool(cfg["use_adaptive_sampling"])
    scene.cycles.adaptive_threshold = float(cfg["adaptive_threshold"])
    scene.cycles.use_denoising = bool(cfg["use_denoising"])
    scene.cycles.sample_clamp_indirect = float(cfg["sample_clamp_indirect"])
    scene.cycles.max_bounces = int(cfg["max_bounces"])
    scene.cycles.diffuse_bounces = int(cfg["diffuse_bounces"])
    scene.cycles.glossy_bounces = int(cfg["glossy_bounces"])
    scene.cycles.transmission_bounces = int(cfg["transmission_bounces"])
    if cfg.get("enable_caustics"):
        try:
            scene.cycles.caustics_reflective = True
            scene.cycles.caustics_refractive = True
            scene.cycles.blur_glossy = 0.25
        except Exception:
            pass
    if cfg["use_denoising"]:
        try:
            scene.cycles.denoiser = str(cfg["denoiser"])
            scene.cycles.denoising_input_passes = str(cfg["denoising_input_passes"])
        except Exception:
            pass
        try:
            scene.cycles.denoising_use_gpu = bool(cfg["denoising_use_gpu"])
        except Exception:
            pass

    scene.render.use_motion_blur = bool(cfg["use_motion_blur"])
    if cfg["use_motion_blur"]:
        scene.render.motion_blur_shutter = float(cfg["motion_blur_shutter"])

    try:
        scene.view_settings.view_transform = str(cfg["view_transform"])
        scene.view_settings.look = str(cfg["agx_look"])
    except Exception:
        pass

    # Select fastest available GPU backend (OPTIX -> CUDA -> CPU)
    prefs = bpy_mod.context.preferences.addons["cycles"].preferences
    active_backend = "CPU"
    for backend in cfg["device_preference"]:
        if backend == "CPU":
            scene.cycles.device = "CPU"
            active_backend = "CPU"
            break
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_devs = [d for d in prefs.devices if d.type == backend]
            if gpu_devs:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                active_backend = backend
                break
        except Exception:
            continue

    # Optional Blender 4.5 GPU Compositor (NPR Anisotropic Kuwahara / Graphic-Ink Freestyle+Sobel / Optical Glow)
    if cfg.get("use_compositor") and not scene.use_nodes:
        sty = str(cfg.get("stylize") or "none")
        freestyle_ok = False
        if sty == "graphic_ink" and str(cfg.get("mode", "beauty")) == "beauty":
            # Prefer real Cycles Freestyle calligraphic ink outlines on 3D silhouettes & creases (zero blurry halo)
            helpers = _make_rcp_blender_helpers(bpy_mod)
            res_scale = float(cfg.get("resolution_percentage", 100)) / 100.0
            freestyle_ok = bool(
                helpers["configure_freestyle_ink"](
                    thickness=max(0.8, 1.5 * res_scale),
                    alpha=0.78,
                )
            )

        scene.use_nodes = True
        try:
            scene.render.compositor_device = "GPU"
        except Exception:
            pass
        nt = scene.node_tree
        nt.nodes.clear()
        rl = nt.nodes.new("CompositorNodeRLayers")
        cur_out = rl.outputs["Image"]

        if sty in ("painterly", "graphic_ink"):
            try:
                res_scale = float(cfg.get("resolution_percentage", 100)) / 100.0
                kuw = nt.nodes.new("CompositorNodeKuwahara")
                _configure_kuwahara_node(
                    kuw,
                    size=max(2.2, (5.8 if sty == "painterly" else 4.8) * res_scale),
                    uniformity=5,
                    sharpness=0.84,
                    eccentricity=1.8,
                )
                nt.links.new(cur_out, kuw.inputs["Image"])
                cur_out = kuw.outputs["Image"]
            except Exception as exc:
                print(f"[blender-npr] Kuwahara skipped gracefully ({exc})", flush=True)

        if sty == "graphic_ink" and not freestyle_ok:
            try:
                vl = scene.view_layers[0]
                vl.use_pass_normal = True
                flt = nt.nodes.new("CompositorNodeFilter")
                flt.filter_type = "SOBEL"
                bw = nt.nodes.new("CompositorNodeRGBToBW")
                ramp = nt.nodes.new("CompositorNodeValToRGB")
                ramp.color_ramp.elements[0].position = 0.18
                ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
                ramp.color_ramp.elements[1].position = 0.60
                ramp.color_ramp.elements[1].color = (0.10, 0.12, 0.17, 1.0)  # Crisp Prussian-charcoal ink contour
                mix = nt.nodes.new("CompositorNodeMixRGB")
                mix.blend_type = "MULTIPLY"
                mix.inputs["Fac"].default_value = 0.50
                nt.links.new(rl.outputs["Normal"], flt.inputs["Image"])
                nt.links.new(flt.outputs["Image"], bw.inputs["Image"])
                nt.links.new(bw.outputs["Val"], ramp.inputs["Fac"])
                nt.links.new(cur_out, mix.inputs[1])
                nt.links.new(ramp.outputs["Image"], mix.inputs[2])
                cur_out = mix.outputs["Image"]
            except Exception as exc:
                print(f"[blender-npr] graphic_ink Sobel skipped gracefully ({exc})", flush=True)

        gl = nt.nodes.new("CompositorNodeGlare")
        gl.glare_type = "FOG_GLOW"
        gl.quality = "MEDIUM"
        gl.threshold = 1.05
        gl.size = 7
        gl.mix = float(cfg.get("glare_mix", -0.84))
        comp = nt.nodes.new("CompositorNodeComposite")
        nt.links.new(cur_out, gl.inputs["Image"])
        nt.links.new(gl.outputs["Image"], comp.inputs["Image"])

    return active_backend


def _render_blender_chunk_impl(
    script_src: str,
    frames: list[int],
    assets: dict[str, bytes] | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Host-agnostic Blender 4.5 Cycles GPU chunk renderer (works identically on Modal L4 OR Google Colab T4/L4)."""
    import bpy

    t0 = time.perf_counter()
    cfg = config or build_cycles_gpu_config()
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        assets_dir = work / "assets"
        assets_dir.mkdir(parents=True, exist_ok=True)
        for rel_name, blob in (assets or {}).items():
            dst = assets_dir / rel_name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(blob)

        # Fresh factory scene + execute user's scene builder script with RCP_BLENDER helpers
        bpy.ops.wm.read_factory_settings(use_empty=True)
        ns: dict[str, Any] = {
            "__name__": "__main__",
            "ASSETS_DIR": str(assets_dir),
            "WORK_DIR": str(work),
            "RENDER_CONFIG": cfg,
            "RCP_BLENDER": _make_rcp_blender_helpers(bpy),
        }
        exec(compile(script_src, "<blender_scene_script>", "exec"), ns, ns)

        backend = _apply_cycles_config_in_bpy(bpy, cfg)
        scene = bpy.context.scene
        mode = str(cfg.get("mode", "beauty"))

        # Optional 3D Mist depth pass for `vace_depth_style` (Blender 3D geometry -> Wan2.1-VACE control)
        depth_out_node = None
        mask_dir: Path | None = None
        if mode == "depth_canny":
            vl = scene.view_layers[0]
            vl.use_pass_mist = True
            scene.use_nodes = True
            nt = scene.node_tree
            nt.nodes.clear()
            rl = nt.nodes.new("CompositorNodeRLayers")
            inv = nt.nodes.new("CompositorNodeInvert")
            comp = nt.nodes.new("CompositorNodeComposite")
            nt.links.new(rl.outputs["Mist"], inv.inputs["Color"])
            nt.links.new(inv.outputs["Color"], comp.inputs["Image"])
            depth_out_node = comp
        elif mode == "ttm_guide":
            # Single-pass dual export: RGB guide (Composite) + binary Object-Index=1 motion mask (OutputFile)
            vl = scene.view_layers[0]
            vl.use_pass_object_index = True
            scene.use_nodes = True
            try:
                scene.render.compositor_device = "GPU"
            except Exception:
                pass
            nt = scene.node_tree
            nt.nodes.clear()
            rl = nt.nodes.new("CompositorNodeRLayers")
            comp = nt.nodes.new("CompositorNodeComposite")
            nt.links.new(rl.outputs["Image"], comp.inputs["Image"])
            id_m = nt.nodes.new("CompositorNodeIDMask")
            id_m.index = 1
            id_m.use_antialiasing = True
            mask_dir = work / "ttm_masks"
            mask_dir.mkdir(parents=True, exist_ok=True)
            fout = nt.nodes.new("CompositorNodeOutputFile")
            fout.base_path = str(mask_dir)
            fout.format.file_format = "PNG"
            fout.format.color_mode = "BW"
            fout.format.color_depth = "8"
            fout.file_slots[0].path = "mask_"
            nt.links.new(rl.outputs["IndexOB"], id_m.inputs["ID value"])
            nt.links.new(id_m.outputs["Alpha"], fout.inputs[0])

        out_frames: dict[int, bytes] = {}
        out_masks: dict[int, bytes] = {}
        for f_idx in frames:
            scene.frame_set(int(f_idx))
            out_png = work / f"frame_{int(f_idx):04d}.png"
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            out_frames[int(f_idx)] = out_png.read_bytes()
            if mask_dir is not None:
                m_png = mask_dir / f"mask_{int(f_idx):04d}.png"
                if m_png.is_file():
                    out_masks[int(f_idx)] = m_png.read_bytes()

        elapsed = round(time.perf_counter() - t0, 2)
        print(
            f"[blender-gpu] rendered {len(frames)}f ({frames[0]}..{frames[-1]}) via {backend} "
            f"mode={mode} sty={cfg.get('stylize')} spp={cfg['samples']} res={cfg['resolution_x']}x{cfg['resolution_y']}@{cfg['resolution_percentage']}% in {elapsed}s",
            flush=True,
        )
        return {
            "frames": out_frames,
            "mask_frames": out_masks,
            "backend": backend,
            "elapsed_s": elapsed,
            "mode": mode,
            "depth_enabled": depth_out_node is not None,
        }


if app is not None:
    @app.function(
        image=blender_gpu_image,
        gpu="L4",
        timeout=900,
        retries=0,
        scaledown_window=2,
        max_containers=10,
    )
    def render_blender_chunk(
        script_src: str,
        frames: list[int],
        assets: dict[str, bytes] | None = None,
        config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Build a procedural Blender 4.5 scene once on Modal L4 GPU and render a chunk of frames."""
        return _render_blender_chunk_impl(script_src, frames, assets, config)
else:
    render_blender_chunk = _render_blender_chunk_impl


def _dispatch_chunks(
    script_src: str,
    frame_chunks: list[list[int]],
    assets: dict[str, bytes],
    cfg: dict[str, Any],
    *,
    backend: str = "modal",
) -> list[dict[str, Any]]:
    """Render chunks via deployed Modal L4 farm (`backend='modal'`) or local/Colab GPU (`backend='local'`)."""
    if str(backend).strip().lower() == "local" or modal is None:
        return [_render_blender_chunk_impl(script_src, ch, assets, cfg) for ch in frame_chunks]
    args = [(script_src, ch, assets, cfg) for ch in frame_chunks]
    try:
        fn = modal.Function.from_name(APP_NAME, "render_blender_chunk")
        return list(fn.starmap(args))
    except Exception as exc:
        print(f"[blender-modal] deployed fallback ({exc}); running ephemeral app...", flush=True)
        with modal.enable_output(), app.run():
            return list(render_blender_chunk.starmap(args))


def _blender_beat_sha256(
    script_src: str,
    all_frames: list[int],
    assets: dict[str, bytes],
    cfg: dict[str, Any],
    fps: int,
) -> str:
    import hashlib

    payload = {
        "script_sha": hashlib.sha256(script_src.encode("utf-8")).hexdigest(),
        "frames": all_frames,
        "fps": int(fps),
        "cfg": cfg,
        "assets": {k: hashlib.sha256(v).hexdigest()[:16] for k, v in sorted(assets.items())},
        "worker_ver": "v6.4",
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _encode_png_seq_to_mp4(frames_dir: Path, pattern: str, out_mp4: Path, fps: int) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-framerate", str(int(fps)),
            "-i", str(frames_dir / pattern),
            "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
            "-pix_fmt", "yuv420p", "-r", str(int(fps)), "-vsync", "cfr",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", str(out_mp4),
        ],
        check=True,
    )


def render_blender_beat(
    script_path: Path,
    out_dir: Path,
    *,
    num_frames: int = 75,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
    samples: int = 48,
    chunk_size: int = 24,
    look: str = "graphic_twilight",
    mode: str = "beauty",
    stylize: str = "none",
    draft: bool = False,
    frame_list: list[int] | None = None,
    assets_paths: dict[str, Path] | None = None,
    out_mp4: Path | None = None,
    out_mask_mp4: Path | None = None,
    backend: str = "modal",
) -> dict[str, Any]:
    """Render an animated Blender 4.5 beat on Modal L4 or local/Colab GPU into PNGs + optional CFR BT.709 MP4 (SHA-256 cached)."""
    t0 = time.perf_counter()
    script_src = Path(script_path).read_text(encoding="utf-8")
    assets = {k: Path(v).read_bytes() for k, v in (assets_paths or {}).items() if Path(v).is_file()}
    cfg = build_cycles_gpu_config(
        width=width, height=height, samples=samples, draft=draft, look=look, mode=mode, stylize=stylize,
    )

    all_frames = list(frame_list) if frame_list else list(range(1, int(num_frames) + 1))
    out_dir = Path(out_dir)
    frames_dir = out_dir / ("draft_frames" if draft else "frames")
    frames_dir.mkdir(parents=True, exist_ok=True)
    masks_dir = out_dir / "mask_frames"
    if mode == "ttm_guide":
        masks_dir.mkdir(parents=True, exist_ok=True)
        if out_mask_mp4 is None and out_mp4 is not None:
            out_mask_mp4 = out_dir / "mask.mp4"

    beat_hash = _blender_beat_sha256(script_src, all_frames, assets, cfg, fps)
    mf_path = out_dir / "blender_manifest.json"
    cache = json.loads(mf_path.read_text(encoding="utf-8")) if mf_path.is_file() else {}
    cache_key = "draft" if draft else mode
    expected_pngs = [frames_dir / f"frame_{int(f_idx):04d}.png" for f_idx in all_frames]
    mp4_ready = (out_mp4 is None) or bool(frame_list) or Path(out_mp4).is_file()
    mask_ready = (mode != "ttm_guide") or (out_mask_mp4 is None) or bool(frame_list) or Path(out_mask_mp4).is_file()
    if cache.get(cache_key) == beat_hash and all(p.is_file() for p in expected_pngs) and mp4_ready and mask_ready:
        return {
            "status": "CACHE_HIT",
            "frames_dir": str(frames_dir),
            "num_frames": len(expected_pngs),
            "chunks": 0,
            "backends": ["CACHE"],
            "draft": bool(draft),
            "mode": mode,
            "stylize": cfg["stylize"],
            "out_mp4": str(out_mp4) if (out_mp4 is not None and not frame_list) else None,
            "out_mask_mp4": str(out_mask_mp4) if (mode == "ttm_guide" and out_mask_mp4 is not None and not frame_list) else None,
            "elapsed_s": round(time.perf_counter() - t0, 2),
        }

    cs = max(1, int(chunk_size))
    chunks = [all_frames[i : i + cs] for i in range(0, len(all_frames), cs)]

    if str(backend).strip().lower() == "local":
        results = _dispatch_chunks(script_src, chunks, assets, cfg, backend="local")
    else:
        results = _dispatch_chunks(script_src, chunks, assets, cfg)

    saved: list[Path] = []
    saved_masks: list[Path] = []
    backends: set[str] = set()
    for res in results:
        backends.add(str(res.get("backend", "unknown")))
        for f_idx, png_bytes in sorted(res["frames"].items()):
            p = frames_dir / f"frame_{int(f_idx):04d}.png"
            p.write_bytes(png_bytes)
            saved.append(p)
        for f_idx, m_bytes in sorted((res.get("mask_frames") or {}).items()):
            mp = masks_dir / f"mask_{int(f_idx):04d}.png"
            mp.write_bytes(m_bytes)
            saved_masks.append(mp)
    saved.sort()
    saved_masks.sort()

    mp4_str: str | None = None
    mask_mp4_str: str | None = None
    if out_mp4 is not None and not frame_list:
        _encode_png_seq_to_mp4(frames_dir, "frame_%04d.png", Path(out_mp4), fps)
        mp4_str = str(out_mp4)
    if mode == "ttm_guide" and out_mask_mp4 is not None and not frame_list and saved_masks:
        _encode_png_seq_to_mp4(masks_dir, "mask_%04d.png", Path(out_mask_mp4), fps)
        mask_mp4_str = str(out_mask_mp4)

    cache[cache_key] = beat_hash
    mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    return {
        "status": "OK",
        "frames_dir": str(frames_dir),
        "num_frames": len(saved),
        "num_masks": len(saved_masks),
        "chunks": len(chunks),
        "backends": sorted(backends),
        "draft": bool(draft),
        "mode": mode,
        "stylize": cfg["stylize"],
        "out_mp4": mp4_str,
        "out_mask_mp4": mask_mp4_str,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Render a Blender 4.5 beat on Modal L4 or local/Colab GPU (v6.4).")
    ap.add_argument("script", type=Path)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--out-mp4", type=Path, default=None)
    ap.add_argument("--out-mask-mp4", type=Path, default=None)
    ap.add_argument("--frames", type=int, default=75)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--frame-list", type=str, default=None, help="Comma-separated 1-based frames (e.g. '1,24,48')")
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--chunk-size", type=int, default=24)
    ap.add_argument("--look", type=str, default="graphic_twilight")
    ap.add_argument("--mode", choices=["beauty", "depth_canny", "ttm_guide"], default="beauty")
    ap.add_argument("--stylize", choices=["none", "painterly", "graphic_ink", "optical_caustics"], default="graphic_ink")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--local", action="store_true", help="Render directly on local/Colab GPU without Modal")
    args = ap.parse_args()
    fl = [int(x.strip()) for x in args.frame_list.split(",") if x.strip()] if args.frame_list else None
    res = render_blender_beat(
        args.script,
        args.out_dir,
        num_frames=args.frames,
        fps=args.fps,
        samples=args.samples,
        chunk_size=args.chunk_size,
        look=args.look,
        mode=args.mode,
        stylize=args.stylize,
        draft=args.draft,
        frame_list=fl,
        out_mp4=args.out_mp4,
        out_mask_mp4=args.out_mask_mp4,
        backend="local" if args.local else "modal",
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
