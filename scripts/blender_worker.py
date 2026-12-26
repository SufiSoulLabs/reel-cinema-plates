#!/usr/bin/env python3
"""Host-Agnostic Blender 4.5 GPU Render Studio (v7.0 — Modal L4 or Google Colab T4/L4 Cycles + Optical/NPR + CC0 Ecosystem + 5-Rig Impossible Cameras).

Follows Blender Studio production settings (`bpy==4.5.0`):
  - `scene.render.use_persistent_data = True` (keeps BVH + textures in GPU VRAM across chunked frames)
  - `use_adaptive_sampling = True` (`adaptive_threshold = 0.015`, `0.04` for fast 35% draft playblasts)
  - GPU `OPENIMAGEDENOISE` with `RGB_ALBEDO_NORMAL` passes (crisp detail at 32-64 spp, zero waxy blur)
  - `sample_clamp_indirect = 10.0` + OpenColorIO `AgX` (`AgX - Medium High Contrast`)
  - Frontier Optical & NPR Helpers (`make_thin_film_glass_material`, `make_gobo_light`, `add_living_bokeh_particles`,
    `add_dynamic_paint_water`, `make_gouache_material`, `make_translucent_liquid_material`, `Freestyle` ink + GPU Lens/Glare)
  - Zero-Key 100% CC0-1.0 Asset Ecosystem (Poly Haven models/HDRIs, AmbientCG 4K/2K PBRs, Smithsonian 3D museum GLBs)
  - 5 Composable Impossible-Camera Rigs (`rig_keyhole_portal`, `rig_pano_360_pan`, `rig_bullet_time_orbit`, `rig_dolly_zoom`, `rig_fpv_spline`)
  - Dual-backend: runs on Modal L4 (`backend="modal"`) OR locally / Google Colab GPU (`backend="local"` / `--local`, zero Modal dependency, `--fast-exit` deadlock guard!)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

try:
    import modal  # type: ignore
except ImportError:
    modal = None  # Allows running blender_worker.py directly on Google Colab GPU or local bpy without Modal installed

APP_NAME = "reel-cinema-blender"
ALLOWED_BLENDER_MODES = frozenset({"beauty", "depth_canny", "ttm_guide", "clay_layout"})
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


def compute_mist_range_from_distances(
    min_dist: float,
    max_dist: float,
    *,
    near_pad: float = 0.15,
    far_pad: float = 1.25,
) -> tuple[float, float]:
    """Return calibrated Blender Mist `(start, depth)` spanning scene bounds without clipping close-ups."""
    d_near = max(0.05, float(min_dist) - float(near_pad))
    d_far = max(d_near + 0.5, float(max_dist) + float(far_pad))
    return round(d_near, 4), round(d_far - d_near, 4)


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
    optical_finish: bool | None = None,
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
    if draft:
        spp = max(8, int(samples // 3))
    elif mode == "ttm_guide":
        spp = min(16, max(8, int(samples)))
    elif mode in ("clay_layout", "depth_canny"):
        spp = min(16 if mode == "clay_layout" else 8, max(4, int(samples)))
    else:
        spp = max(1, int(samples))
    adaptive_thr = 0.04 if (draft or mode in ("ttm_guide", "clay_layout", "depth_canny")) else 0.015
    use_compositor = mode == "beauty" and not draft
    glare_mix = -0.86 if look == "graphic_twilight" else (-0.72 if look == "optical_nocturne" else -0.90)
    opt_fin = (look == "optical_nocturne") if optical_finish is None else bool(optical_finish)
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
        "max_bounces": 4 if mode == "clay_layout" else 8,
        "diffuse_bounces": 2 if mode == "clay_layout" else 4,
        "glossy_bounces": 1 if mode == "clay_layout" else 4,
        "transmission_bounces": 2 if mode == "clay_layout" else 8,
        "enable_caustics": sty == "optical_caustics",
        "use_motion_blur": bool(enable_motion_blur and mode == "beauty"),
        "motion_blur_shutter": 0.45,
        "view_transform": "AgX" if mode in ("beauty", "ttm_guide", "clay_layout") else "Raw",
        "agx_look": "AgX - Medium High Contrast" if mode in ("beauty", "ttm_guide", "clay_layout") else "None",
        "use_compositor": use_compositor,
        "optical_finish": bool(opt_fin and use_compositor),
        "stylize": sty,
        "glare_mix": glare_mix,
        "mode": mode,
        "look": look,
    }


def generate_brushstroke_maps(
    out_dir: Path | str,
    *,
    size: int = 512,
    seed: int = 42,
) -> tuple[Path, Path]:
    """Synthesize a seamless tileable flat-bristle gouache height & tangent-space normal map ($0 offline, <0.25s).

    Used by `make_gouache_material()` (Box/Triplanar mapped) so Cycles light physically breaks across flat-bristle
    paint planes at the shadow terminator instead of shading smooth plastic CG or Voronoi leopard spots.
    """
    import numpy as np
    from PIL import Image

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    h_path = out / f"rcp_brush_height_{size}_{seed}.png"
    n_path = out / f"rcp_brush_normal_{size}_{seed}.png"
    if h_path.is_file() and n_path.is_file():
        return h_path, n_path

    rng = np.random.default_rng(seed)
    n = int(max(128, size))
    height = np.full((n, n), 0.5, dtype=np.float32)

    # Layer oriented flat-bristle rectangular-elliptical gouache dabs with subtle bristle-hair striations
    n_dabs = 260
    for _ in range(n_dabs):
        cx = int(rng.integers(0, n))
        cy = int(rng.integers(0, n))
        rx = int(rng.integers(max(10, n // 18), max(16, n // 7)))   # broad flat-brush length
        ry = int(rng.integers(max(4, n // 48), max(8, n // 22)))    # flat-brush width
        ang = float(rng.uniform(-0.38, 0.38))  # cohesive directional brushwork with natural wrist variance
        val = float(rng.uniform(0.18, 0.88))
        alpha = float(rng.uniform(0.28, 0.58))
        half = max(rx, ry) + 2
        yy, xx = np.mgrid[-half:half + 1, -half:half + 1].astype(np.float32)
        ca, sa = float(np.cos(ang)), float(np.sin(ang))
        u = (xx * ca + yy * sa) / float(rx)
        v = (-xx * sa + yy * ca) / float(ry)
        # Super-ellipse gives flat-chisel bristle ends instead of round polka-dots
        dist = (np.abs(u) ** 3.2) + (np.abs(v) ** 2.6)
        mask = np.clip(1.0 - dist, 0.0, 1.0)
        if not np.any(mask > 0.01):
            continue
        # Subtle parallel bristle hairs along stroke direction u
        bristle = 0.88 + 0.24 * np.sin(v * float(rng.uniform(14.0, 26.0)) + float(rng.uniform(0.0, 6.28)))
        # Slight raised impasto ridge at dab rim
        rim = 1.0 + 0.14 * np.exp(-((dist - 0.72) ** 2) / 0.04)
        dab_h = np.clip(val * bristle * rim, 0.0, 1.0)
        w = mask * alpha
        iy = (cy + np.arange(-half, half + 1)) % n
        ix = (cx + np.arange(-half, half + 1)) % n
        patch = height[np.ix_(iy, ix)]
        height[np.ix_(iy, ix)] = patch * (1.0 - w) + dab_h * w

    # Gentle 3x3 smoothing + normalize to [0, 1]
    height = (
        0.40 * height
        + 0.15 * (np.roll(height, 1, 0) + np.roll(height, -1, 0) + np.roll(height, 1, 1) + np.roll(height, -1, 1))
    )
    h_min, h_max = float(height.min()), float(height.max())
    height = (height - h_min) / max(1e-5, h_max - h_min)

    # Derive crisp tangent-space normal map from wrapped Sobel gradients
    gx = 0.5 * (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1))
    gy = 0.5 * (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0))
    slope = 3.2
    nx, ny, nz = -gx * slope, -gy * slope, np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([(nx * inv_len) * 0.5 + 0.5, (ny * inv_len) * 0.5 + 0.5, (nz * inv_len) * 0.5 + 0.5], axis=-1)

    Image.fromarray(np.clip(height * 255.0, 0, 255).astype(np.uint8), mode="L").save(h_path)
    Image.fromarray(np.clip(nrm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(n_path)
    return h_path, n_path


def generate_painted_sky_canvas(
    out_path: Path | str,
    zenith_rgb: tuple[float, float, float],
    horizon_rgb: tuple[float, float, float],
    *,
    accent_cloud_rgb: tuple[float, float, float] | None = None,
    width: int = 1024,
    height: int = 512,
    seed: int = 42,
) -> Path:
    """Synthesize a seamless equirectangular hand-brushed gouache cloud sky canvas (zero smooth RGB banding)."""
    import numpy as np
    from PIL import Image

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    # Vertical sky wash with stepped painterly bands (like Eyvind Earle / Shin-Hanga)
    v = np.linspace(1.0, 0.0, height, dtype=np.float32)[:, None]  # 1 at zenith -> 0 at nadir
    elev = np.clip((v - 0.45) / 0.55, 0.0, 1.0)
    # Softly posterized horizon-to-zenith gradient + subtle brush streaks
    t = np.power(elev, 0.68)
    z_col = np.array(zenith_rgb[:3], dtype=np.float32).reshape(1, 1, 3)
    h_col = np.array(horizon_rgb[:3], dtype=np.float32).reshape(1, 1, 3)
    sky = h_col * (1.0 - t[..., None]) + z_col * t[..., None]

    # Add broad horizontal hand-painted gouache cloud strata in the upper horizon belt
    c_col = np.array(
        accent_cloud_rgb[:3] if accent_cloud_rgb else (
            min(1.0, horizon_rgb[0] * 0.92 + 0.08),
            min(1.0, horizon_rgb[1] * 0.88 + 0.06),
            min(1.0, horizon_rgb[2] * 0.90 + 0.08),
        ),
        dtype=np.float32,
    ).reshape(1, 1, 3)
    yy_all, xx_all = np.mgrid[0:height, 0:width].astype(np.float32)
    for _ in range(38):
        cy = float(rng.uniform(height * 0.14, height * 0.48))
        cx = float(rng.uniform(0, width))
        rx = float(rng.uniform(width * 0.07, width * 0.24))
        ry = float(rng.uniform(height * 0.012, height * 0.036))
        dx = np.minimum(np.abs(xx_all - cx), width - np.abs(xx_all - cx)) / rx
        dy = np.abs(yy_all - cy) / ry
        d = (dx ** 2.6) + (dy ** 2.2)
        m = np.clip(1.0 - d, 0.0, 1.0)
        # Crisp flat-edge gouache cloud shape (not blurry fog!)
        m = np.clip((m - 0.15) * 2.2, 0.0, 1.0)[..., None] * float(rng.uniform(0.32, 0.68))
        tint_shift = float(rng.uniform(0.86, 1.08))
        sky = sky * (1.0 - m) + np.clip(c_col * tint_shift, 0.0, 1.0) * m

    # Subtle dry-brush horizontal wash grain
    grain = rng.standard_normal((height, max(8, width // 8))).astype(np.float32)
    grain = np.repeat(grain, 8, axis=1)[:, :width][..., None]
    sky = np.clip(sky * (1.0 + 0.025 * grain), 0.0, 1.0)
    # Encode sRGB PNG
    srgb = np.where(sky <= 0.0031308, sky * 12.92, 1.055 * np.power(sky, 1.0 / 2.4) - 0.055)
    Image.fromarray(np.clip(srgb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(out)
    return out


_CC0_HEADERS = {"User-Agent": "reel-cinema-plates/7.0 (https://github.com/SufiSoulLabs/reel-cinema-plates)"}


def _safe_slug(val: str, extra: str = "") -> str:
    allowed = "_-" + extra
    return "".join(c for c in str(val or "").strip() if c.isalnum() or c in allowed)


def _safe_join(base: Path, rel: str) -> Path:
    """Resolve `base / rel` and reject any `..` or absolute path escaping `base`."""
    root = base.resolve()
    dst = (root / str(rel)).resolve()
    if not dst.is_relative_to(root):
        raise ValueError(f"Unsafe relative path escaping base directory: {rel!r}")
    return dst


def _http_fetch_bytes(url: str, *, timeout_s: float = 15.0) -> bytes:
    import urllib.request

    req = urllib.request.Request(url, headers=_CC0_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout_s) as fh:
        return fh.read()


def fetch_polyhaven_cc0_asset(
    slug: str,
    *,
    asset_type: str = "models",
    res: str = "1k",
    cache_dir: Path | str = "/tmp/rcp_cc0_cache",
    timeout_s: float = 15.0,
) -> Path | None:
    """Download a 100% CC0-1.0 model (.gltf + companion files) or diffuse texture from Poly Haven's public API.

    Zero API key required; gracefully returns `None` when offline.
    """
    safe_slug = _safe_slug(slug)
    if not safe_slug:
        return None
    base = Path(cache_dir) / asset_type / f"{safe_slug}_{res}"
    exts = ("*.gltf", "*.glb") if asset_type == "models" else ("*.jpg", "*.png")
    for pat in exts:
        cached = list(base.glob(pat))
        if cached:
            return cached[0]

    try:
        meta = json.loads(_http_fetch_bytes(f"https://api.polyhaven.com/files/{safe_slug}", timeout_s=timeout_s).decode("utf-8"))
        base.mkdir(parents=True, exist_ok=True)

        def _dl(url: str, dst: Path) -> Path:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(_http_fetch_bytes(url, timeout_s=timeout_s))
            return dst

        if asset_type == "models":
            gltf_blk = (meta.get("gltf") or {}).get(res) or (meta.get("gltf") or {}).get("1k")
            entry = (gltf_blk.get("gltf") or gltf_blk.get("glb")) if isinstance(gltf_blk, dict) else None
            if not isinstance(entry, dict) or not entry.get("url"):
                return None
            main_url = str(entry["url"])
            main_dst = _safe_join(base, Path(main_url.split("?")[0]).name)
            for rel_p, inc in (entry.get("include") or {}).items():
                if isinstance(inc, dict) and inc.get("url"):
                    _dl(str(inc["url"]), _safe_join(base, rel_p))
            # Main file last: the cache lookup above treats its presence as "download complete"
            return _dl(main_url, main_dst)

        diff_blk = (meta.get("Diffuse") or {}).get(res) or (meta.get("Diffuse") or {}).get("1k")
        entry = (diff_blk.get("jpg") or diff_blk.get("png")) if isinstance(diff_blk, dict) else None
        if not isinstance(entry, dict) or not entry.get("url"):
            return None
        url = str(entry["url"])
        return _dl(url, _safe_join(base, Path(url.split("?")[0]).name))
    except Exception as exc:
        print(f"[polyhaven-cc0] Skipping '{safe_slug}' (offline/unavailable: {exc})", flush=True)
        return None


def fetch_polyhaven_hdri_cc0_asset(
    slug: str,
    *,
    res: str = "2k",
    cache_dir: Path | str = "/tmp/rcp_cc0_cache",
    timeout_s: float = 15.0,
) -> Path | None:
    """Download a 100% CC0-1.0 Poly Haven .exr/.hdr HDRI (zero API key; returns None offline)."""
    safe_slug = _safe_slug(slug)
    if not safe_slug:
        return None
    base = Path(cache_dir) / "hdris" / f"{safe_slug}_{res}"
    cached = list(base.glob("*.exr")) + list(base.glob("*.hdr"))
    if cached:
        return cached[0]

    try:
        meta = json.loads(_http_fetch_bytes(f"https://api.polyhaven.com/files/{safe_slug}", timeout_s=timeout_s).decode("utf-8"))
        hdri_blk = (meta.get("hdri") or {}).get(res) or (meta.get("hdri") or {}).get("2k") or (meta.get("hdri") or {}).get("1k")
        entry = (hdri_blk.get("exr") or hdri_blk.get("hdr")) if isinstance(hdri_blk, dict) else None
        if not isinstance(entry, dict) or not entry.get("url"):
            return None
        url = str(entry["url"])
        base.mkdir(parents=True, exist_ok=True)
        dst = _safe_join(base, Path(url.split("?")[0]).name)
        dst.write_bytes(_http_fetch_bytes(url, timeout_s=timeout_s))
        return dst
    except Exception as exc:
        print(f"[polyhaven-hdri-cc0] Skipping '{safe_slug}' (offline/unavailable: {exc})", flush=True)
        return None


def fetch_ambientcg_cc0_asset(
    asset_id: str,
    *,
    resolution: str = "2K-PNG",
    cache_dir: Path | str = "/tmp/rcp_cc0_cache",
    timeout_s: float = 20.0,
) -> dict[str, Path] | None:
    """Download a 100% CC0-1.0 AmbientCG 2K/4K PBR material ZIP and return map paths (`Color`, `Roughness`, `NormalGL`, `Displacement`)."""
    import urllib.parse
    import zipfile

    safe_id = _safe_slug(asset_id)
    if not safe_id:
        return None
    safe_res = _safe_slug(resolution) or "2K-PNG"
    base = Path(cache_dir) / "ambientcg" / f"{safe_id}_{safe_res}"

    def _collect_maps(folder: Path) -> dict[str, Path]:
        found: dict[str, Path] = {}
        for img in sorted(list(folder.glob("*.png")) + list(folder.glob("*.jpg"))):
            stem = img.stem.lower()
            for suffix, map_key in (("_color", "Color"), ("_roughness", "Roughness"), ("_normalgl", "NormalGL"), ("_displacement", "Displacement"), ("_metalness", "Metalness")):
                if suffix in stem:
                    found.setdefault(map_key, img)
                    break
        return found

    if base.is_dir():
        cached = _collect_maps(base)
        if cached:
            return cached

    try:
        q = urllib.parse.urlencode({"id": safe_id, "include": "downloadData"})
        meta = json.loads(_http_fetch_bytes(f"https://ambientcg.com/api/v2/full_json?{q}", timeout_s=timeout_s).decode("utf-8"))
        assets = meta.get("foundAssets") or []
        if not assets:
            return None
        dls = (((assets[0].get("downloadFolders") or {}).get("default") or {}).get("downloadFiletypeCategories") or {}).get("zip", {}).get("downloads") or []
        dl_url = next((str(d["fullDownloadPath"]) for d in dls if str(d.get("attribute") or "").upper() == safe_res.upper() and d.get("fullDownloadPath")), None)
        dl_url = dl_url or next((str(d["fullDownloadPath"]) for d in dls if d.get("fullDownloadPath")), None)
        if not dl_url:
            return None
        base.mkdir(parents=True, exist_ok=True)
        zp = base / f"{safe_id}_{safe_res}.zip"
        zp.write_bytes(_http_fetch_bytes(dl_url, timeout_s=timeout_s))
        with zipfile.ZipFile(zp) as zf:
            for name in zf.namelist():
                fname = Path(name).name
                if fname.lower().endswith((".png", ".jpg")) and not fname.startswith("."):
                    _safe_join(base, fname).write_bytes(zf.read(name))
        zp.unlink(missing_ok=True)
        return _collect_maps(base) or None
    except Exception as exc:
        print(f"[ambientcg-cc0] Skipping '{safe_id}' (offline/unavailable: {exc})", flush=True)
        return None


def fetch_smithsonian_cc0_asset(
    glb_url_or_id: str,
    *,
    cache_dir: Path | str = "/tmp/rcp_cc0_cache",
    timeout_s: float = 25.0,
) -> Path | None:
    """Download a 100% CC0-1.0 Smithsonian 3D Open Access `.glb` museum photogrammetry scan (returns None offline)."""
    import hashlib

    raw = str(glb_url_or_id or "").strip()
    if not raw:
        return None
    if raw.startswith(("http://", "https://")):
        url = raw
        slug = _safe_slug(Path(raw.split("?")[0]).stem) or hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    else:
        safe_id = _safe_slug(raw, extra=":")
        if not safe_id:
            return None
        url = f"https://3d-api.si.edu/content/document/3d_package:{safe_id}/resources/{safe_id}-150k-2048_std.glb"
        slug = safe_id.replace(":", "_")

    base = Path(cache_dir) / "smithsonian"
    dst = _safe_join(base, f"{slug}.glb")
    if dst.is_file() and dst.stat().st_size > 256:
        return dst

    try:
        data = _http_fetch_bytes(url, timeout_s=timeout_s)
        if len(data) < 256:
            return None
        base.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        return dst
    except Exception as exc:
        print(f"[smithsonian-cc0] Skipping '{raw}' (offline/unavailable: {exc})", flush=True)
        return None


def _make_rcp_blender_helpers(bpy_mod: Any, *, work_dir: Path | None = None) -> dict[str, Any]:
    """Build scene-script helper functions for Graphic Toon-Gouache NPR, Light Linking, Caustics, CC0 Assets & 5-Rig Cameras."""

    def link_light(light_obj: Any, target_objs: list[Any], *, include: bool = True, name: str | None = None) -> Any:
        col = bpy_mod.data.collections.new(name or f"LL_{getattr(light_obj, 'name', 'light')}")
        for obj in target_objs:
            if obj is not None:
                col.objects.link(obj)
        try:
            light_obj.light_linking.receiver_collection = col
            if not include:
                for item in getattr(col, "collection_objects", ()):
                    if hasattr(item, "light_linking"):
                        item.light_linking.link_state = "EXCLUDE"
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

    def _drift_linearly(anim_owner: Any) -> None:
        """Constant-speed ambient motion that never eases to a stop or freezes past its last key."""
        for fc in anim_owner.animation_data.action.fcurves:
            fc.extrapolation = "LINEAR"
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    def _apply_rig_keyframes(cam_obj: Any, kfs: list[dict[str, Any]]) -> None:
        from mathutils import Matrix, Vector

        sc = bpy_mod.context.scene
        prev_euler = None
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
                # Stay on the previous frame's euler branch: a -180/+180 wrap spins the camera inside the motion-blur shutter
                prev_euler = rot_q.to_euler("XYZ", prev_euler) if prev_euler is not None else rot_q.to_euler("XYZ")
                cam_obj.rotation_euler = prev_euler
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
        focus_target: tuple[float, float, float] | None = None,
    ) -> list[dict[str, Any]]:
        nf = int(num_frames or bpy_mod.context.scene.frame_end or 49)
        kfs = compute_camera_rig_keyframes(
            "fpv_spline", nf,
            waypoints=waypoints, look_ahead=look_ahead, bank_strength=bank_strength,
            lens_mm=lens_mm, focus_target=focus_target,
        )
        _apply_rig_keyframes(cam_obj, kfs)
        return kfs

    def rig_chase_follow(
        cam_obj: Any,
        subject_positions: list[tuple[float, float, float]],
        *,
        num_frames: int | None = None,
        offset_local: tuple[float, float, float] = (0.45, -1.8, 0.28),
        lead_frames: float = 2.0,
        bank_strength: float = 0.35,
        lens_mm: float = 35.0,
        shake_amp: float = 0.0,
        shake_seed: int = 42,
    ) -> list[dict[str, Any]]:
        """Track a moving 3D hero with local trailing/side offset, turn-driven banking, and lead look-ahead."""
        nf = int(num_frames or len(subject_positions) or bpy_mod.context.scene.frame_end or 49)
        kfs = compute_camera_rig_keyframes(
            "chase_follow", nf,
            subject_positions=subject_positions, offset_local=offset_local,
            lead_frames=lead_frames, bank_strength=bank_strength,
            lens_mm=lens_mm, shake_amp=shake_amp, shake_seed=shake_seed,
        )
        _apply_rig_keyframes(cam_obj, kfs)
        return kfs

    _brush_cache: dict[str, Any] = {}

    def _get_brush_images() -> tuple[Any, Any]:
        if "height" not in _brush_cache:
            bdir = Path(work_dir) if work_dir is not None else Path(tempfile.gettempdir()) / "rcp_brushes"
            hp, np_ = generate_brushstroke_maps(bdir, size=512, seed=42)
            ih = bpy_mod.data.images.load(str(hp), check_existing=True)
            ih.colorspace_settings.name = "Non-Color"
            inrm = bpy_mod.data.images.load(str(np_), check_existing=True)
            inrm.colorspace_settings.name = "Non-Color"
            _brush_cache["height"] = ih
            _brush_cache["normal"] = inrm
        return _brush_cache["height"], _brush_cache["normal"]

    def make_gouache_material(
        name: str,
        base_color: tuple[float, float, float],
        *,
        accent_color: tuple[float, float, float] | None = None,
        style: str = "graphic_toon",
        toon_size: float = 0.68,
        toon_smooth: float = 0.08,
        roughness: float = 0.90,
        metallic: float = 0.0,
        specular: float = 0.06,
        brush_scale: float = 3.2,
        brush_aniso: tuple[float, float, float] = (1.0, 1.0, 1.0),
        bump_strength: float = 0.28,
        emission_strength: float = 0.0,
    ) -> Any:
        """Build a crisp Graphic Toon-Gouache (default) or Soft Gouache Cycles shader using real flat-bristle normal maps.

        `style="graphic_toon"` uses Cycles `ShaderNodeBsdfToon` + Box/Triplanar flat-bristle normal maps so light breaks
        into crisp Eyvind Earle / Graphic Twilight painted planes instead of smooth CG shading or Voronoi polka-dots.
        """
        mat = bpy_mod.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        r0, g0, b0 = (float(c) for c in base_color[:3])
        if accent_color is None:
            accent_color = (max(0.0, r0 * 0.78), max(0.0, g0 * 0.80), max(0.0, b0 * 0.84))
        r1, g1, b1 = (float(c) for c in accent_color[:3])

        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        sc_vec = tuple(float(v) * float(brush_scale) for v in brush_aniso[:3])
        mapping.inputs["Scale"].default_value = sc_vec
        nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

        img_h, img_n = _get_brush_images()
        tex_h = nt.nodes.new("ShaderNodeTexImage")
        tex_h.image = img_h
        tex_h.projection = "BOX"
        tex_h.projection_blend = 0.25
        nt.links.new(mapping.outputs["Vector"], tex_h.inputs["Vector"])

        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img_n
        tex_n.projection = "BOX"
        tex_n.projection_blend = 0.25
        nt.links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])

        # Crisp flat-bristle pigment variation between accent_color and base_color (zero Voronoi leopard spots!)
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.22
        ramp.color_ramp.elements[0].color = (r1, g1, b1, 1.0)
        ramp.color_ramp.elements[1].position = 0.78
        ramp.color_ramp.elements[1].color = (r0, g0, b0, 1.0)
        nt.links.new(tex_h.outputs["Color"], ramp.inputs["Fac"])

        nrm_node = nt.nodes.new("ShaderNodeNormalMap")
        nrm_node.inputs["Strength"].default_value = float(max(0.0, bump_strength))
        nt.links.new(tex_n.outputs["Color"], nrm_node.inputs["Color"])

        if str(style) == "graphic_toon" and float(metallic) < 0.25:
            toon = nt.nodes.new("ShaderNodeBsdfToon")
            toon.component = "DIFFUSE"
            toon.inputs["Size"].default_value = float(toon_size)
            toon.inputs["Smooth"].default_value = float(toon_smooth)
            nt.links.new(ramp.outputs["Color"], toon.inputs["Color"])
            if bump_strength > 1e-4:
                nt.links.new(nrm_node.outputs["Normal"], toon.inputs["Normal"])
            surf_out = toon.outputs["BSDF"]
            if emission_strength > 1e-4:
                em = nt.nodes.new("ShaderNodeEmission")
                em.inputs["Color"].default_value = (r0, g0, b0, 1.0)
                em.inputs["Strength"].default_value = float(emission_strength)
                add_s = nt.nodes.new("ShaderNodeAddShader")
                nt.links.new(surf_out, add_s.inputs[0])
                nt.links.new(em.outputs["Emission"], add_s.inputs[1])
                surf_out = add_s.outputs["Shader"]
            nt.links.new(surf_out, out.inputs["Surface"])
        else:
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Roughness"].default_value = float(max(0.45, roughness) if metallic < 0.25 else roughness)
            bsdf.inputs["Metallic"].default_value = float(metallic)
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = float(specular)
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
            if bump_strength > 1e-4:
                nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
            if emission_strength > 1e-4 and "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (r0, g0, b0, 1.0)
                bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return mat

    def make_translucent_liquid_material(
        name: str,
        color: tuple[float, float, float] = (0.86, 0.28, 0.07),
        *,
        rim_color: tuple[float, float, float] = (1.0, 0.86, 0.50),
        ior: float = 1.33,
        roughness: float = 0.22,
        transmission: float = 0.55,
        warm_glow: float = 0.22,
    ) -> Any:
        """Build a stylized matte-luminous hand-painted graphic liquid Cycles material (zero shiny epoxy/caramel CG glare!)."""
        mat = bpy_mod.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")

        r, g, b = (float(c) for c in color[:3])
        rr, rg, rb = (float(c) for c in rim_color[:3])
        deep_col = (max(0.0, r * 0.52), max(0.0, g * 0.44), max(0.0, b * 0.40), 1.0)

        # Crisp LayerWeight stepped graphic highlight band (like Ghibli / Shin-Hanga painted liquid!)
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.34
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "LINEAR"
        ramp.color_ramp.elements[0].position = 0.16
        ramp.color_ramp.elements[0].color = deep_col
        e_mid = ramp.color_ramp.elements.new(0.42)
        e_mid.color = (r, g, b, 1.0)
        e_hi = ramp.color_ramp.elements.new(0.76)
        e_hi.color = (rr, rg, rb, 1.0)
        ramp.color_ramp.elements[-1].position = 0.92
        ramp.color_ramp.elements[-1].color = (rr, rg, rb, 1.0)
        nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])

        toon = nt.nodes.new("ShaderNodeBsdfToon")
        toon.component = "DIFFUSE"
        toon.inputs["Size"].default_value = 0.72
        toon.inputs["Smooth"].default_value = 0.08
        nt.links.new(ramp.outputs["Color"], toon.inputs["Color"])

        transl = nt.nodes.new("ShaderNodeBsdfTranslucent")
        transl.inputs["Color"].default_value = (min(1.0, r * 1.15), min(1.0, g * 1.10), min(1.0, b * 1.05), 1.0)

        mix_s = nt.nodes.new("ShaderNodeMixShader")
        mix_s.inputs["Fac"].default_value = float(min(0.60, max(0.15, transmission * 0.48)))
        nt.links.new(toon.outputs["BSDF"], mix_s.inputs[1])
        nt.links.new(transl.outputs["BSDF"], mix_s.inputs[2])

        surf_out = mix_s.outputs["Shader"]
        if warm_glow > 1e-4:
            em = nt.nodes.new("ShaderNodeEmission")
            nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
            em.inputs["Strength"].default_value = float(warm_glow)
            add_s = nt.nodes.new("ShaderNodeAddShader")
            nt.links.new(surf_out, add_s.inputs[0])
            nt.links.new(em.outputs["Emission"], add_s.inputs[1])
            surf_out = add_s.outputs["Shader"]

        nt.links.new(surf_out, out.inputs["Surface"])
        return mat

    def make_painted_sky_world(
        zenith_rgb: tuple[float, float, float],
        horizon_rgb: tuple[float, float, float],
        *,
        accent_cloud_rgb: tuple[float, float, float] | None = None,
        strength: float = 1.0,
        shadow_tint: tuple[float, float, float] | None = None,
        shadow_strength: float = 0.28,
        seed: int = 42,
    ) -> Any:
        """Create a Cycles world with a hand-brushed gouache sky for camera rays and rich jewel shadow_tint for ambient rays."""
        sc = bpy_mod.context.scene
        bdir = Path(work_dir) if work_dir is not None else Path(tempfile.gettempdir()) / "rcp_brushes"
        sky_p = generate_painted_sky_canvas(
            bdir / f"rcp_sky_{seed}.png",
            zenith_rgb,
            horizon_rgb,
            accent_cloud_rgb=accent_cloud_rgb,
            seed=seed,
        )
        world = bpy_mod.data.worlds.new("PaintedSkyWorld")
        sc.world = world
        world.use_nodes = True
        nt = world.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputWorld")
        bg_cam = nt.nodes.new("ShaderNodeBackground")
        bg_cam.inputs["Strength"].default_value = float(strength)
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy_mod.data.images.load(str(sky_p), check_existing=True)
        nt.links.new(env.outputs["Color"], bg_cam.inputs["Color"])
        if shadow_tint is not None:
            # Separate camera backdrop from room bounce so bright sky never washes out jewel shadow planes!
            lp = nt.nodes.new("ShaderNodeLightPath")
            bg_amb = nt.nodes.new("ShaderNodeBackground")
            bg_amb.inputs["Color"].default_value = (
                float(shadow_tint[0]), float(shadow_tint[1]), float(shadow_tint[2]), 1.0
            )
            bg_amb.inputs["Strength"].default_value = float(shadow_strength)
            mix_w = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(lp.outputs["Is Camera Ray"], mix_w.inputs["Fac"])
            nt.links.new(bg_amb.outputs["Background"], mix_w.inputs[1])
            nt.links.new(bg_cam.outputs["Background"], mix_w.inputs[2])
            nt.links.new(mix_w.outputs["Shader"], out.inputs["Surface"])
        else:
            nt.links.new(bg_cam.outputs["Background"], out.inputs["Surface"])
        return world

    def setup_graphic_light_rig(
        key_color: tuple[float, float, float] = (1.0, 0.90, 0.68),
        shadow_tint: tuple[float, float, float] = (0.14, 0.24, 0.34),
        *,
        key_loc: tuple[float, float, float] = (-1.6, -1.2, 1.8),
        key_rot_deg: tuple[float, float, float] = (52.0, 0.0, -48.0),
        key_energy: float = 190.0,
        key_size: float = 0.28,
        ambient_strength: float = 0.34,
        gobo_bars: bool = True,
    ) -> dict[str, Any]:
        """Set up crisp one-key graphic light shaft + colored jewel shadow bounce (no flat showroom fill, no muddy black)."""
        import math

        sc = bpy_mod.context.scene
        # Colored jewel shadow floor via World Background (so shadows read rich emerald/indigo/plum, never dead gray!)
        world = sc.world or bpy_mod.data.worlds.new("GraphicShadowWorld")
        sc.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (float(shadow_tint[0]), float(shadow_tint[1]), float(shadow_tint[2]), 1.0)
            bg.inputs[1].default_value = float(ambient_strength)

        # Crisp tight-spread directional key light creating bold Graphic Twilight sunlit planes
        l_key = bpy_mod.data.lights.new("GraphicKeyShaft", type="AREA")
        l_key.shape = "RECTANGLE"
        l_key.size = float(key_size)
        l_key.size_y = float(key_size) * 1.4
        l_key.energy = float(key_energy)
        l_key.color = tuple(float(c) for c in key_color[:3])
        if hasattr(l_key, "spread"):
            l_key.spread = math.radians(48.0)
        lo_key = bpy_mod.data.objects.new("GraphicKeyShaft", l_key)
        sc.collection.objects.link(lo_key)
        lo_key.location = tuple(float(v) for v in key_loc[:3])
        lo_key.rotation_euler = tuple(math.radians(float(d)) for d in key_rot_deg[:3])

        created: dict[str, Any] = {"key": lo_key, "gobo": []}
        if gobo_bars:
            # Architectural window-mullion light blocker mounted just in front of the key light -> graphic shadowbeam!
            for bi, offset in enumerate((-0.14, 0.14)):
                bpy_mod.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
                bar = bpy_mod.context.active_object
                bar.name = f"GraphicGoboBar_{bi}"
                bar.scale = (0.04, 0.90, 0.02) if bi == 0 else (0.90, 0.04, 0.02)
                bar.parent = lo_key
                bar.location = (offset if bi == 0 else 0.0, 0.0 if bi == 0 else offset * 0.5, -0.45)
                try:
                    bar.visible_camera = False
                    bar.visible_diffuse = False
                    bar.visible_glossy = False
                    bar.visible_shadow = True
                except Exception:
                    pass
                created["gobo"].append(bar)
        return created

    def _import_gltf_normalized(
        path: Path,
        root_name: str,
        *,
        location: tuple[float, float, float] = (0.0, 0.0, 0.0),
        target_height: float | None = None,
        rotation_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
        log_tag: str = "cc0",
    ) -> list[Any]:
        import math
        from mathutils import Vector

        before = set(bpy_mod.data.objects)
        try:
            bpy_mod.ops.import_scene.gltf(filepath=str(path))
        except Exception as exc:
            print(f"[{log_tag}] glTF import failed for '{path.name}': {exc}", flush=True)
            return []
        imported = [o for o in bpy_mod.data.objects if o not in before]
        meshes = [o for o in imported if o.type == "MESH"]
        if not meshes:
            return imported
        root = bpy_mod.data.objects.new(root_name, None)
        bpy_mod.context.scene.collection.objects.link(root)
        xs, ys, zs = [], [], []
        for m in meshes:
            for corner in m.bound_box:
                wc = m.matrix_world @ Vector(corner)
                xs.append(wc.x)
                ys.append(wc.y)
                zs.append(wc.z)
        cx, cy, min_z = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), min(zs)
        h_cur = max(1e-4, max(zs) - min_z)
        scale_f = (float(target_height) / h_cur) if target_height else 1.0
        for o in imported:
            if o.parent is None:
                o.parent = root
                o.location = (o.location.x - cx, o.location.y - cy, o.location.z - min_z)
        root.scale = (scale_f, scale_f, scale_f)
        root.location = tuple(float(v) for v in location[:3])
        root.rotation_euler = tuple(math.radians(float(d)) for d in rotation_deg[:3])
        return [root] + meshes

    def fetch_polyhaven_cc0(
        slug: str,
        *,
        asset_type: str = "models",
        res: str = "1k",
        location: tuple[float, float, float] = (0.0, 0.0, 0.0),
        target_height: float | None = None,
        rotation_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> list[Any]:
        """Fetch & import a 100% CC0 Poly Haven glTF model normalized to `target_height` (graceful empty list offline)."""
        p = fetch_polyhaven_cc0_asset(slug, asset_type=asset_type, res=res)
        if p is None or asset_type != "models":
            return []
        return _import_gltf_normalized(
            p, f"CC0_{slug}", location=location, target_height=target_height, rotation_deg=rotation_deg, log_tag="polyhaven-cc0"
        )

    def apply_painterly_reskin(
        objs: Any,
        base_color: tuple[float, float, float],
        *,
        accent_color: tuple[float, float, float] | None = None,
        style: str = "graphic_toon",
        brush_scale: float = 3.5,
        name: str = "ReskinGouache",
    ) -> Any:
        """Replace every material slot on one or more meshes (e.g. Poly Haven CC0 props) with our Graphic Toon-Gouache shader."""
        mat = make_gouache_material(
            name,
            base_color,
            accent_color=accent_color,
            style=style,
            brush_scale=brush_scale,
        )
        seq = objs if isinstance(objs, (list, tuple)) else [objs]
        for o in seq:
            if getattr(o, "type", None) == "MESH" and getattr(o, "data", None) is not None:
                o.data.materials.clear()
                o.data.materials.append(mat)
        return mat

    def configure_freestyle_ink(
        *,
        thickness: float = 1.35,
        color: tuple[float, float, float] = (0.006, 0.012, 0.018),
        crease_angle_deg: float = 135.0,
        alpha: float = 0.72,
    ) -> bool:
        """Enable Cycles Freestyle selective calligraphic ink outlines on true 3D geometry (Blender 4.5 API safe)."""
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
                t_min = max(0.35, float(thickness) * 0.45)
                t_max = float(thickness) * 1.35
                # Blender 4.5 uses thickness_min / thickness_max (older versions used min_thickness / max_thickness)
                if hasattr(cm, "thickness_min"):
                    cm.thickness_min = t_min
                    cm.thickness_max = t_max
                elif hasattr(cm, "min_thickness"):
                    cm.min_thickness = t_min
                    cm.max_thickness = t_max
                cm.influence = 0.45
            if not any(m.type == "NOISE" for m in ls.thickness_modifiers):
                nm = ls.thickness_modifiers.new(name="HandJitter", type="NOISE")
                nm.amplitude = max(0.18, float(thickness) * 0.25)
                nm.period = 24.0
                nm.influence = 0.30
            return True
        except Exception as exc:
            print(f"[blender-npr] Freestyle ink unavailable ({exc}); using Sobel depth+normal fallback", flush=True)
            return False

    def fetch_polyhaven_hdri_cc0(
        slug: str,
        *,
        res: str = "2k",
        strength: float = 1.0,
        shadow_tint: tuple[float, float, float] | None = None,
        shadow_strength: float = 0.25,
        rotation_z_deg: float = 0.0,
    ) -> Any:
        """Load a 100% CC0 Poly Haven HDRI into the Cycles World with optional Is Camera Ray backdrop split."""
        import math

        hp = fetch_polyhaven_hdri_cc0_asset(slug, res=res)
        if hp is None:
            return None
        sc = bpy_mod.context.scene
        wld = sc.world or bpy_mod.data.worlds.new(f"HDRI_{slug}")
        sc.world = wld
        wld.use_nodes = True
        nt = wld.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputWorld")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(float(rotation_z_deg)))
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy_mod.data.images.load(str(hp), check_existing=True)
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Strength"].default_value = float(strength)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        if shadow_tint is not None:
            lp = nt.nodes.new("ShaderNodeLightPath")
            bg_cam = nt.nodes.new("ShaderNodeBackground")
            bg_cam.inputs["Color"].default_value = (float(shadow_tint[0]), float(shadow_tint[1]), float(shadow_tint[2]), 1.0)
            bg_cam.inputs["Strength"].default_value = float(shadow_strength)
            mix_w = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(lp.outputs["Is Camera Ray"], mix_w.inputs["Fac"])
            nt.links.new(bg.outputs["Background"], mix_w.inputs[1])
            nt.links.new(bg_cam.outputs["Background"], mix_w.inputs[2])
            nt.links.new(mix_w.outputs["Shader"], out.inputs["Surface"])
        else:
            nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
        return wld

    def fetch_ambientcg_cc0(
        asset_id: str,
        *,
        resolution: str = "2K-PNG",
        name: str | None = None,
        scale: float = 2.0,
        normal_strength: float = 0.65,
        displacement_scale: float = 0.03,
    ) -> Any:
        """Download a 100% CC0 AmbientCG PBR material and wire a Cycles Principled BSDF (Box/Triplanar mapped)."""
        maps = fetch_ambientcg_cc0_asset(asset_id, resolution=resolution)
        if not maps:
            return None
        mat = bpy_mod.data.materials.new(name or f"ACG_{asset_id}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (float(scale), float(scale), float(scale))
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        def _img_node(path: Path, non_color: bool = False) -> Any:
            tn = nt.nodes.new("ShaderNodeTexImage")
            im = bpy_mod.data.images.load(str(path), check_existing=True)
            if non_color:
                im.colorspace_settings.name = "Non-Color"
            tn.image = im
            tn.projection = "BOX"
            tn.projection_blend = 0.25
            nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
            return tn

        if "Color" in maps:
            nt.links.new(_img_node(maps["Color"], False).outputs["Color"], bsdf.inputs["Base Color"])
        if "Roughness" in maps:
            nt.links.new(_img_node(maps["Roughness"], True).outputs["Color"], bsdf.inputs["Roughness"])
        if "Metalness" in maps:
            nt.links.new(_img_node(maps["Metalness"], True).outputs["Color"], bsdf.inputs["Metallic"])
        if "NormalGL" in maps:
            nrm = nt.nodes.new("ShaderNodeNormalMap")
            nrm.inputs["Strength"].default_value = float(normal_strength)
            nt.links.new(_img_node(maps["NormalGL"], True).outputs["Color"], nrm.inputs["Color"])
            nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
        if "Displacement" in maps and displacement_scale > 1e-4:
            disp = nt.nodes.new("ShaderNodeDisplacement")
            disp.inputs["Scale"].default_value = float(displacement_scale)
            nt.links.new(_img_node(maps["Displacement"], True).outputs["Color"], disp.inputs["Height"])
            nt.links.new(disp.outputs["Displacement"], out.inputs["Displacement"])
        return mat

    def fetch_smithsonian_cc0(
        glb_url_or_id: str,
        *,
        location: tuple[float, float, float] = (0.0, 0.0, 0.0),
        target_height: float | None = 1.0,
        rotation_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> list[Any]:
        """Download & import a 100% CC0-1.0 Smithsonian 3D museum photogrammetry `.glb` normalized to `target_height`."""
        p = fetch_smithsonian_cc0_asset(glb_url_or_id)
        if p is None:
            return []
        return _import_gltf_normalized(
            p, f"SI_{p.stem[:24]}", location=location, target_height=target_height, rotation_deg=rotation_deg, log_tag="smithsonian-cc0"
        )

    def make_thin_film_glass_material(
        name: str,
        base_tint: tuple[float, float, float] = (0.82, 0.96, 1.0),
        *,
        film_thickness_nm: float = 420.0,
        film_ior: float = 1.45,
        ior: float = 1.48,
        roughness: float = 0.05,
        dispersion: float = 0.025,
        emission_tint: tuple[float, float, float] | None = None,
        emission_strength: float = 0.0,
    ) -> Any:
        """Build a Blender 4.5 Thin-Film Iridescent + optional 3-channel RGB Spectral Dispersion glass shader."""
        mat = bpy_mod.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")

        r, g, b = (float(c) for c in base_tint[:3])
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
        bsdf.inputs["Roughness"].default_value = float(max(0.0, roughness))
        bsdf.inputs["IOR"].default_value = float(ior)
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.94
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.35
        if "Thin Film Thickness" in bsdf.inputs:
            bsdf.inputs["Thin Film Thickness"].default_value = float(max(0.0, film_thickness_nm))
        if "Thin Film IOR" in bsdf.inputs:
            bsdf.inputs["Thin Film IOR"].default_value = float(film_ior)

        surf_out = bsdf.outputs["BSDF"]
        if dispersion > 1e-4:
            # 3-channel RGB Spectral Dispersion prism glass blended gently with Thin-Film Principled BSDF
            g_r = nt.nodes.new("ShaderNodeBsdfGlass")
            g_r.inputs["Color"].default_value = (r, 0.0, 0.0, 1.0)
            g_r.inputs["Roughness"].default_value = float(roughness)
            g_r.inputs["IOR"].default_value = float(ior - dispersion)

            g_g = nt.nodes.new("ShaderNodeBsdfGlass")
            g_g.inputs["Color"].default_value = (0.0, g, 0.0, 1.0)
            g_g.inputs["Roughness"].default_value = float(roughness)
            g_g.inputs["IOR"].default_value = float(ior)

            g_b = nt.nodes.new("ShaderNodeBsdfGlass")
            g_b.inputs["Color"].default_value = (0.0, 0.0, b, 1.0)
            g_b.inputs["Roughness"].default_value = float(roughness)
            g_b.inputs["IOR"].default_value = float(ior + dispersion)

            add_rg = nt.nodes.new("ShaderNodeAddShader")
            nt.links.new(g_r.outputs["BSDF"], add_rg.inputs[0])
            nt.links.new(g_g.outputs["BSDF"], add_rg.inputs[1])
            add_rgb = nt.nodes.new("ShaderNodeAddShader")
            nt.links.new(add_rg.outputs["Shader"], add_rgb.inputs[0])
            nt.links.new(g_b.outputs["BSDF"], add_rgb.inputs[1])

            mix_d = nt.nodes.new("ShaderNodeMixShader")
            mix_d.inputs["Fac"].default_value = 0.42
            nt.links.new(surf_out, mix_d.inputs[1])
            nt.links.new(add_rgb.outputs["Shader"], mix_d.inputs[2])
            surf_out = mix_d.outputs["Shader"]

        if emission_strength > 1e-4:
            er, eg, eb = (float(c) for c in (emission_tint or base_tint)[:3])
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (er, eg, eb, 1.0)
            em.inputs["Strength"].default_value = float(emission_strength)
            add_e = nt.nodes.new("ShaderNodeAddShader")
            nt.links.new(surf_out, add_e.inputs[0])
            nt.links.new(em.outputs["Emission"], add_e.inputs[1])
            surf_out = add_e.outputs["Shader"]

        nt.links.new(surf_out, out.inputs["Surface"])
        return mat

    def make_gobo_light(
        name: str,
        *,
        pattern: str = "water_caustics",
        location: tuple[float, float, float] = (0.0, -2.2, 3.2),
        target: tuple[float, float, float] = (0.0, 0.0, 0.0),
        energy: float = 650.0,
        color: tuple[float, float, float] = (0.55, 0.94, 1.0),
        spot_size_deg: float = 48.0,
        spot_blend: float = 0.35,
        scale: float = 4.5,
        animate_speed: float = 0.4,
        num_frames: int | None = None,
    ) -> Any:
        """Create a Cycles SPOT lamp projecting animated optical gobos (`water_caustics`, `rose_window`, `lattice_lace`)."""
        import math
        from mathutils import Vector

        sc = bpy_mod.context.scene
        nf = max(2, int(num_frames or sc.frame_end))
        ldata = bpy_mod.data.lights.new(name, type="SPOT")
        ldata.energy = float(energy)
        ldata.color = tuple(float(c) for c in color[:3])
        ldata.spot_size = math.radians(float(spot_size_deg))
        ldata.spot_blend = float(spot_blend)
        ldata.shadow_soft_size = 0.04  # crisp optical projection!
        ldata.use_nodes = True

        nt = ldata.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputLight")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 1.0
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

        geom = nt.nodes.new("ShaderNodeNewGeometry")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (float(scale), float(scale), float(scale))
        nt.links.new(geom.outputs["Normal"], mp.inputs["Vector"])

        pat = str(pattern or "water_caustics").strip().lower()
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        r, g, b = (float(c) for c in color[:3])
        ramp.color_ramp.elements[0].position = 0.08
        ramp.color_ramp.elements[0].color = (r * 0.04, g * 0.04, b * 0.05, 1.0)
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = (r, g, b, 1.0)

        if pat == "lattice_lace":
            tex = nt.nodes.new("ShaderNodeTexWave")
            tex.wave_type = "RINGS"
            tex.rings_direction = "SPHERICAL"
            tex.inputs["Scale"].default_value = float(scale) * 1.4
            tex.inputs["Distortion"].default_value = 1.6
            nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
            nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        elif pat == "rose_window":
            vor = nt.nodes.new("ShaderNodeTexVoronoi")
            vor.feature = "DISTANCE_TO_EDGE"
            vor.inputs["Scale"].default_value = float(scale) * 1.6
            nt.links.new(mp.outputs["Vector"], vor.inputs["Vector"])
            nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
        else:  # water_caustics
            vor = nt.nodes.new("ShaderNodeTexVoronoi")
            vor.voronoi_dimensions = "4D"
            vor.feature = "DISTANCE_TO_EDGE"
            vor.inputs["Scale"].default_value = float(scale)
            vor.inputs["W"].default_value = 0.0
            nt.links.new(mp.outputs["Vector"], vor.inputs["Vector"])
            # Invert so crisp bright caustic filaments shine on dark water backdrop
            inv = nt.nodes.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            nt.links.new(vor.outputs["Distance"], inv.inputs[1])
            pw = nt.nodes.new("ShaderNodeMath")
            pw.operation = "POWER"
            pw.inputs[1].default_value = 3.2
            nt.links.new(inv.outputs["Value"], pw.inputs[0])
            nt.links.new(pw.outputs["Value"], ramp.inputs["Fac"])
            if animate_speed > 1e-4:
                vor.inputs["W"].default_value = 0.0
                vor.inputs["W"].keyframe_insert(data_path="default_value", frame=1)
                vor.inputs["W"].default_value = float(animate_speed) * nf / max(1.0, float(sc.render.fps))
                vor.inputs["W"].keyframe_insert(data_path="default_value", frame=nf)

        nt.links.new(ramp.outputs["Color"], em.inputs["Color"])

        if animate_speed > 1e-4 and pat != "water_caustics":
            mp.inputs["Location"].default_value = (0.0, 0.0, 0.0)
            mp.inputs["Location"].keyframe_insert(data_path="default_value", frame=1)
            mp.inputs["Location"].default_value = (float(animate_speed), float(animate_speed) * 0.5, 0.0)
            mp.inputs["Location"].keyframe_insert(data_path="default_value", frame=nf)

        if animate_speed > 1e-4:
            _drift_linearly(nt)

        lobj = bpy_mod.data.objects.new(name, ldata)
        sc.collection.objects.link(lobj)
        loc = Vector(location)
        tgt = Vector(target)
        lobj.location = loc
        direction = tgt - loc
        if direction.length > 1e-6:
            lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler("XYZ")
        return lobj

    def add_living_bokeh_particles(
        count: int = 180,
        *,
        bounds: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = ((-3.0, 3.0), (-2.5, 4.0), (-1.5, 3.5)),
        tint: tuple[float, float, float] = (0.65, 0.96, 1.0),
        drift_velocity: tuple[float, float, float] = (0.0, 0.0, 0.35),
        size_range: tuple[float, float] = (0.008, 0.032),
        emission_strength: float = 2.5,
        num_frames: int | None = None,
        seed: int = 42,
    ) -> list[Any]:
        """Scatter lightweight instanced luminous/translucent foreground & midground motes for 4-Layer Living Depth."""
        import random

        rng = random.Random(int(seed))
        sc = bpy_mod.context.scene
        mat = bpy_mod.data.materials.new(f"LivingBokeh_{seed}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (float(tint[0]), float(tint[1]), float(tint[2]), 1.0)
        em.inputs["Strength"].default_value = float(emission_strength)
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.45
        mix_s = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lw.outputs["Facing"], mix_s.inputs["Fac"])
        nt.links.new(em.outputs["Emission"], mix_s.inputs[1])
        nt.links.new(tr.outputs["BSDF"], mix_s.inputs[2])
        nt.links.new(mix_s.outputs["Shader"], out.inputs["Surface"])

        bpy_mod.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=(0.0, 0.0, 0.0))
        proto = bpy_mod.context.active_object
        proto_mesh = proto.data
        proto_mesh.materials.append(mat)
        sc.collection.objects.unlink(proto)

        col = bpy_mod.data.collections.new(f"LivingBokehCol_{seed}")
        sc.collection.children.link(col)
        created: list[Any] = []
        nf = max(2, int(num_frames or sc.frame_end))
        dur_s = nf / max(1.0, float(sc.render.fps))
        for i in range(max(1, int(count))):
            obj = bpy_mod.data.objects.new(f"BokehMote_{i:03d}", proto_mesh)
            col.objects.link(obj)
            x0 = rng.uniform(bounds[0][0], bounds[0][1])
            y0 = rng.uniform(bounds[1][0], bounds[1][1])
            z0 = rng.uniform(bounds[2][0], bounds[2][1])
            sz = rng.uniform(size_range[0], size_range[1])
            obj.scale = (sz, sz, sz)
            obj.location = (x0, y0, z0)
            obj.keyframe_insert(data_path="location", frame=1)
            jx = rng.uniform(-0.18, 0.18)
            jy = rng.uniform(-0.12, 0.12)
            jz = rng.uniform(0.65, 1.35)
            obj.location = (
                x0 + drift_velocity[0] * dur_s + jx,
                y0 + drift_velocity[1] * dur_s + jy,
                z0 + drift_velocity[2] * dur_s * jz,
            )
            obj.keyframe_insert(data_path="location", frame=nf)
            _drift_linearly(obj)
            created.append(obj)
        return created

    def add_dynamic_paint_water(
        plane_obj: Any,
        brush_objs: list[Any],
        *,
        substeps: int = 2,
        damping: float = 0.04,
        speed: float = 1.0,
        timescale: float = 1.0,
    ) -> dict[str, Any]:
        """Configure physical Dynamic Paint WAVES water ripples on `plane_obj` driven by `brush_objs`."""
        dp_c = plane_obj.modifiers.new(name="DynamicPaintWater", type="DYNAMIC_PAINT")
        dp_c.ui_type = "CANVAS"
        try:
            bpy_mod.context.view_layer.objects.active = plane_obj
            bpy_mod.ops.dpaint.type_toggle(type="CANVAS")
        except Exception:
            pass
        surf = None
        if getattr(dp_c, "canvas_settings", None) and dp_c.canvas_settings.canvas_surfaces:
            surf = dp_c.canvas_settings.canvas_surfaces[0]
            surf.surface_type = "WAVE"
            surf.wave_damping = float(damping)
            surf.wave_speed = float(speed)
            surf.wave_timescale = float(timescale)
            surf.frame_substeps = int(substeps)

        brushes: list[Any] = []
        for bi, bobj in enumerate(brush_objs):
            if bobj is None:
                continue
            dp_b = bobj.modifiers.new(name=f"DynamicPaintBrush_{bi}", type="DYNAMIC_PAINT")
            dp_b.ui_type = "BRUSH"
            try:
                bpy_mod.context.view_layer.objects.active = bobj
                bpy_mod.ops.dpaint.type_toggle(type="BRUSH")
            except Exception:
                pass
            brushes.append(dp_b)
        return {"canvas": dp_c, "surface": surf, "brushes": brushes}

    _CLAY_ROLE_INDEX = {"default": 0, "hero": 1, "mid": 2, "bg": 3}

    def tag_clay_role(obj: Any, role: str = "hero") -> int:
        """Assign neutral clay value tier via pass_index (hero=1 bright, mid=2 medium, bg=3 dark) for LTX-2.5 silhouette clarity."""
        r = str(role or "default").strip().lower()
        if r not in _CLAY_ROLE_INDEX:
            raise ValueError(f"Invalid clay role {role!r}; allowed={sorted(_CLAY_ROLE_INDEX)}")
        idx = _CLAY_ROLE_INDEX[r]
        if obj is not None:
            obj.pass_index = idx
        return idx

    def check_scene_obb_overlaps(objs: list[Any], *, tol: float = 1e-4) -> list[dict[str, Any]]:
        """Run exact 15-axis SAT OBB overlap checks on Blender mesh objects (catches aligned overlaps BVHTree misses)."""
        from mathutils import Vector

        bpy_mod.context.view_layer.update()
        boxes: list[dict[str, Any]] = []
        for o in objs:
            if o is None or getattr(o, "type", None) != "MESH":
                continue
            mw = o.matrix_world
            # Local OBB axes from world matrix columns, extents from local bound_box half-sizes * column lengths
            loc_xs = [c[0] for c in o.bound_box]
            loc_ys = [c[1] for c in o.bound_box]
            loc_zs = [c[2] for c in o.bound_box]
            half_l = (
                0.5 * (max(loc_xs) - min(loc_xs)),
                0.5 * (max(loc_ys) - min(loc_ys)),
                0.5 * (max(loc_zs) - min(loc_zs)),
            )
            center_local = Vector((
                0.5 * (min(loc_xs) + max(loc_xs)),
                0.5 * (min(loc_ys) + max(loc_ys)),
                0.5 * (min(loc_zs) + max(loc_zs)),
            ))
            wc = mw @ center_local
            axes = []
            extents = []
            for ci in range(3):
                col = Vector((mw[0][ci], mw[1][ci], mw[2][ci]))
                clen = max(1e-9, col.length)
                axes.append((col.x / clen, col.y / clen, col.z / clen))
                extents.append(half_l[ci] * clen)
            boxes.append({
                "name": o.name,
                "center": (float(wc.x), float(wc.y), float(wc.z)),
                "axes": tuple(axes),
                "extents": tuple(extents),
            })
        return check_obb_overlaps(boxes, tol=tol)

    def validate_baked_rigidbodies(
        objs: list[Any],
        *,
        frame_start: int | None = None,
        frame_end: int | None = None,
        impact_frame: int = 1,
        impactor_speed: float = 0.0,
        restitution: float = 0.3,
        drop_height: float = 0.0,
        ground_z: float | None = None,
        pre_impact_speed_tol: float = 0.5,
        bake: bool = True,
    ) -> dict[str, Any]:
        """Bake rigid bodies headless and step sequentially to verify zero frame-1 explosions or popcorn speeds."""
        sc = bpy_mod.context.scene
        f0 = int(frame_start if frame_start is not None else sc.frame_start)
        f1 = int(frame_end if frame_end is not None else sc.frame_end)
        if bake:
            bpy_mod.ops.ptcache.bake_all(bake=True)
        fps = float(getattr(sc.render, "fps", 24) or 24.0)
        traces: dict[str, list[tuple[int, tuple[float, float, float]]]] = {
            o.name: [] for o in objs if o is not None
        }
        for f in range(f0, f1 + 1):
            sc.frame_set(f)
            bpy_mod.context.view_layer.update()
            for o in objs:
                if o is None:
                    continue
                loc = o.matrix_world.translation
                traces[o.name].append((f, (float(loc.x), float(loc.y), float(loc.z))))
        return validate_rigidbody_trajectory(
            traces,
            impact_frame=impact_frame,
            impactor_speed=impactor_speed,
            restitution=restitution,
            drop_height=drop_height,
            ground_z=ground_z,
            pre_impact_speed_tol=pre_impact_speed_tol,
            fps=fps,
        )

    def export_motion_telemetry(
        cam_obj: Any,
        subject_obj: Any,
        out_json: str | Path | None = None,
        *,
        frame_start: int | None = None,
        frame_end: int | None = None,
    ) -> dict[str, Any]:
        """Sample per-frame camera-to-subject distance, Doppler radial speed, pan, and closest-approach time for audio sync."""
        sc = bpy_mod.context.scene
        f0 = int(frame_start if frame_start is not None else sc.frame_start)
        f1 = int(frame_end if frame_end is not None else sc.frame_end)
        fps = float(getattr(sc.render, "fps", 24) or 24.0)
        cam_kfs: list[dict[str, Any]] = []
        subj_pts: list[tuple[float, float, float]] = []
        for f in range(f0, f1 + 1):
            sc.frame_set(f)
            bpy_mod.context.view_layer.update()
            cl = cam_obj.matrix_world.translation
            sl = subject_obj.matrix_world.translation
            # Camera forward (-Z in Blender camera space)
            fwd = cam_obj.matrix_world.to_3x3() @ bpy_mod.mathutils.Vector((0.0, 0.0, -1.0)) if hasattr(bpy_mod, "mathutils") else None
            if fwd is None:
                from mathutils import Vector
                fwd = cam_obj.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))
            tgt = (float(cl.x + fwd.x), float(cl.y + fwd.y), float(cl.z + fwd.z))
            cam_kfs.append({"frame": f, "loc": (float(cl.x), float(cl.y), float(cl.z)), "target": tgt})
            subj_pts.append((float(sl.x), float(sl.y), float(sl.z)))
        res = compute_motion_telemetry(cam_kfs, subj_pts, fps=fps)
        if out_json is not None:
            p = Path(out_json)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(res, indent=2), encoding="utf-8")
        return res

    def check_screen_motion(objs: list[Any], *, max_step: float = 0.04, min_pieces: int = 5) -> dict[str, Any]:
        """Measure how fast `objs` cross the picture over the whole take, before paying for a render."""
        from bpy_extras.object_utils import world_to_camera_view

        sc = bpy_mod.context.scene
        aspect = float(sc.render.resolution_y) / float(sc.render.resolution_x)
        tracks: dict[str, list[tuple[int, float, float]]] = {o.name: [] for o in objs}
        for f in range(int(sc.frame_start), int(sc.frame_end) + 1):
            sc.frame_set(f)
            for o in objs:
                if o.hide_render:
                    continue
                p = world_to_camera_view(sc, sc.camera, o.matrix_world.translation)
                if p.z > 0 and -0.1 < p.x < 1.1 and -0.1 < p.y < 1.1:
                    tracks[o.name].append((f, float(p.x), float(p.y) * aspect))
        return find_fast_screen_motion(tracks, max_step=max_step, min_pieces=min_pieces)

    return {
        "link_light": link_light,
        "enable_caustics": enable_caustics,
        "mark_ttm_mask": mark_ttm_mask,
        "tag_clay_role": tag_clay_role,
        "check_scene_obb_overlaps": check_scene_obb_overlaps,
        "validate_baked_rigidbodies": validate_baked_rigidbodies,
        "export_motion_telemetry": export_motion_telemetry,
        "check_screen_motion": check_screen_motion,
        "make_gouache_material": make_gouache_material,
        "make_translucent_liquid_material": make_translucent_liquid_material,
        "make_thin_film_glass_material": make_thin_film_glass_material,
        "make_gobo_light": make_gobo_light,
        "add_living_bokeh_particles": add_living_bokeh_particles,
        "add_dynamic_paint_water": add_dynamic_paint_water,
        "make_painted_sky_world": make_painted_sky_world,
        "setup_graphic_light_rig": setup_graphic_light_rig,
        "fetch_polyhaven_cc0": fetch_polyhaven_cc0,
        "fetch_polyhaven_hdri_cc0": fetch_polyhaven_hdri_cc0,
        "fetch_ambientcg_cc0": fetch_ambientcg_cc0,
        "fetch_smithsonian_cc0": fetch_smithsonian_cc0,
        "apply_painterly_reskin": apply_painterly_reskin,
        "configure_freestyle_ink": configure_freestyle_ink,
        "rig_keyhole_portal": rig_keyhole_portal,
        "rig_pano_360_pan": rig_pano_360_pan,
        "rig_bullet_time_orbit": rig_bullet_time_orbit,
        "rig_dolly_zoom": rig_dolly_zoom,
        "rig_fpv_spline": rig_fpv_spline,
        "rig_chase_follow": rig_chase_follow,
    }


ALLOWED_CAMERA_RIGS = frozenset({
    "keyhole_portal", "pano_360_pan", "bullet_time_orbit", "dolly_zoom", "fpv_spline", "chase_follow",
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
            # Exponential surge approaching the aperture, smooth deceleration inside World B. The halves meet at
            # `mid` so speed matches on both sides (2.1 * mid == 1.6 * (1 - mid)) and the camera never brakes in the portal
            mid = 1.6 / (2.1 + 1.6)
            p = mid * ((2.0 * u) ** 2.1) if u < 0.5 else (1.0 - (1.0 - mid) * ((2.0 * (1.0 - u)) ** 1.6))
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
                s = 0.5 * s + 0.25 * ((2.0 * u) ** 1.8 if u < 0.5 else 2.0 - (2.0 * (1.0 - u)) ** 1.8)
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

    if rig_type == "chase_follow":
        raw_pts = params.get("subject_positions") or [(0.0, 0.0, 1.0), (0.0, 10.0, 1.0)]
        s_pts = [tuple(float(c) for c in p[:3]) for p in raw_pts]
        if len(s_pts) < 2:
            raise ValueError("chase_follow requires at least 2 subject_positions")
        off_r, off_f, off_u = (float(v) for v in params.get("offset_local", (0.45, -1.8, 0.28))[:3])
        lead_f = max(0.0, float(params.get("lead_frames", 2.0)))
        bank_s = float(params.get("bank_strength", 0.35))
        lens = float(params.get("lens_mm", 35.0))
        shake_amp = max(0.0, float(params.get("shake_amp", 0.0)))
        shake_seed = float(params.get("shake_seed", 42))

        def _sample_subj(idx_f: float) -> tuple[float, float, float]:
            n_s = len(s_pts)
            over = idx_f - (n_s - 1)
            if over > 0.0:  # Keep leading a moving subject past the last sample instead of stalling the aim
                a, b = s_pts[-2], s_pts[-1]
                return (b[0] + (b[0] - a[0]) * over, b[1] + (b[1] - a[1]) * over, b[2] + (b[2] - a[2]) * over)
            cl = max(0.0, idx_f)
            i0 = int(math.floor(cl))
            i1 = min(n_s - 1, i0 + 1)
            w = cl - i0
            a, b = s_pts[i0], s_pts[i1]
            return (a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w, a[2] + (b[2] - a[2]) * w)

        n_s = len(s_pts)
        sampled = [_sample_subj((i / denom) * (n_s - 1)) for i in range(nf)]
        raw_rolls: list[float] = []
        tangents: list[tuple[float, float, float]] = []

        def _beyond(p0: Any, p1: Any, p2: Any) -> tuple[float, ...]:
            # Quadratic extrapolation one step before p0, so first/last-frame heading follows the curve (no end kick)
            return tuple(3.0 * a - 3.0 * b + c for a, b, c in zip(p0, p1, p2))

        ext_s = [sampled[0], *sampled, sampled[-1]] if nf < 3 else [
            _beyond(*sampled[:3]), *sampled, _beyond(*sampled[:-4:-1])
        ]
        for i in range(nf):
            p_prev, p_cur, p_next = ext_s[i], ext_s[i + 1], ext_s[i + 2]
            tx, ty, tz = p_next[0] - p_prev[0], p_next[1] - p_prev[1], p_next[2] - p_prev[2]
            tlen = math.sqrt(tx * tx + ty * ty + tz * tz)
            fwd = (tx / tlen, ty / tlen, tz / tlen) if tlen > 1e-6 else (0.0, 1.0, 0.0)
            tangents.append(fwd)
            v1 = (p_cur[0] - p_prev[0], p_cur[1] - p_prev[1])
            v2 = (p_next[0] - p_cur[0], p_next[1] - p_cur[1])
            cross_z = v1[0] * v2[1] - v1[1] * v2[0]
            mag = max(1e-6, math.hypot(*v1) * math.hypot(*v2))
            raw_rolls.append(max(-0.55, min(0.55, -bank_s * (cross_z / mag) * 2.5)))

        weights = (0.1, 0.2, 0.4, 0.2, 0.1)
        rolls = [
            sum(w * raw_rolls[max(0, min(nf - 1, i + off))] for off, w in zip((-2, -1, 0, 1, 2), weights))
            for i in range(nf)
        ]

        for i in range(nf):
            pos = sampled[i]
            fx, fy, fz = tangents[i]
            # Right vector = normalize(fwd x world_up)
            rx, ry = fy, -fx
            rlen = math.hypot(rx, ry)
            if rlen > 1e-6:
                rx, ry, rz = rx / rlen, ry / rlen, 0.0
            else:
                rx, ry, rz = 1.0, 0.0, 0.0
            # Local up = right x fwd
            ux = ry * fz - rz * fy
            uy = rz * fx - rx * fz
            uz = rx * fy - ry * fx
            cx = pos[0] + rx * off_r + fx * off_f + ux * off_u
            cy = pos[1] + ry * off_r + fy * off_f + uy * off_u
            cz = pos[2] + rz * off_r + fz * off_f + uz * off_u
            if shake_amp > 1e-6:
                t = i * 0.23 + shake_seed * 0.37
                cx += shake_amp * (0.65 * math.sin(t * 1.7) + 0.35 * math.cos(t * 3.1))
                cz += shake_amp * (0.65 * math.cos(t * 1.3) + 0.35 * math.sin(t * 2.9))
            lead_idx = (i / denom) * (n_s - 1) + lead_f * ((n_s - 1) / max(1.0, denom))
            tgt = _sample_subj(lead_idx)
            kfs.append({
                "frame": i + 1,
                "loc": (round(cx, 5), round(cy, 5), round(cz, 5)),
                "target": (round(tgt[0], 5), round(tgt[1], 5), round(tgt[2], 5)),
                "roll_rad": round(rolls[i], 5),
                "lens_mm": round(lens, 4),
            })
        return kfs

    # fpv_spline: Centripetal Catmull-Rom + arc-length constant-speed sampling + smoothed banking roll
    pts = [tuple(float(c) for c in p) for p in (params.get("waypoints") or [(0.0, -6.0, 2.0), (1.5, -2.0, 1.2), (-0.8, 2.5, 0.8), (0.0, 6.0, 1.0)])]
    if len(pts) < 2:
        raise ValueError("fpv_spline requires at least 2 waypoints")
    look_ahead = max(0.01, float(params.get("look_ahead", 0.08)))
    bank_s = float(params.get("bank_strength", 0.45))
    lens = float(params.get("lens_mm", 24.0))
    raw_ft = params.get("focus_target")
    focus_target = tuple(float(c) for c in raw_ft[:3]) if raw_ft is not None else None

    def _dist(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
        return math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (b[2] - a[2]) ** 2)

    def _lerp3(a: tuple[float, float, float], b: tuple[float, float, float], w: float) -> tuple[float, float, float]:
        return (a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w, a[2] + (b[2] - a[2]) * w)

    # Pad phantom endpoints linearly so start/end tangents never kink or overshoot
    p_start = (2.0 * pts[0][0] - pts[1][0], 2.0 * pts[0][1] - pts[1][1], 2.0 * pts[0][2] - pts[1][2])
    p_end = (2.0 * pts[-1][0] - pts[-2][0], 2.0 * pts[-1][1] - pts[-2][1], 2.0 * pts[-1][2] - pts[-2][2])
    ext = [p_start, *pts, p_end]

    def _centripetal_seg(p0, p1, p2, p3, u_seg: float) -> tuple[float, float, float]:
        # Barry-Goldman centripetal Catmull-Rom (alpha=0.5): zero cusps or overshoot on uneven spacing
        t0 = 0.0
        t1 = t0 + max(1e-4, _dist(p0, p1) ** 0.5)
        t2 = t1 + max(1e-4, _dist(p1, p2) ** 0.5)
        t3 = t2 + max(1e-4, _dist(p2, p3) ** 0.5)
        t = t1 + max(0.0, min(1.0, u_seg)) * (t2 - t1)
        a1 = _lerp3(p0, p1, (t - t0) / (t1 - t0))
        a2 = _lerp3(p1, p2, (t - t1) / (t2 - t1))
        a3 = _lerp3(p2, p3, (t - t2) / (t3 - t2))
        b1 = _lerp3(a1, a2, (t - t0) / (t2 - t0))
        b2 = _lerp3(a2, a3, (t - t1) / (t3 - t1))
        return _lerp3(b1, b2, (t - t1) / (t2 - t1))

    # Build arc-length lookup table across all segments for constant real travel speed
    n_seg = len(pts) - 1
    lut_n = max(128, n_seg * 64)
    lut_pts: list[tuple[float, float, float]] = []
    lut_s: list[float] = [0.0]
    for j in range(lut_n + 1):
        sf = (j / lut_n) * n_seg
        idx = min(n_seg - 1, int(sf))
        pt = _centripetal_seg(ext[idx], ext[idx + 1], ext[idx + 2], ext[idx + 3], sf - idx)
        if j > 0:
            lut_s.append(lut_s[-1] + _dist(lut_pts[-1], pt))
        lut_pts.append(pt)
    total_len = max(1e-6, lut_s[-1])

    def _at_arclen(u_val: float) -> tuple[float, float, float]:
        target_s = max(0.0, min(1.0, u_val)) * total_len
        lo, hi = 0, lut_n
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if lut_s[mid] <= target_s:
                lo = mid
            else:
                hi = mid
        span = max(1e-9, lut_s[hi] - lut_s[lo])
        return _lerp3(lut_pts[lo], lut_pts[hi], (target_s - lut_s[lo]) / span)

    positions = [_at_arclen(i / denom) for i in range(nf)]
    raw_rolls: list[float] = []
    du = max(0.025, 1.0 / max(12, nf))
    for i in range(nf):
        u = i / denom
        pos = positions[i]
        p_prev = _at_arclen(max(0.0, u - du))
        p_next = _at_arclen(min(1.0, u + du))
        v1 = (pos[0] - p_prev[0], pos[1] - p_prev[1])
        v2 = (p_next[0] - pos[0], p_next[1] - pos[1])
        cross_z = v1[0] * v2[1] - v1[1] * v2[0]
        mag = max(1e-6, math.hypot(*v1) * math.hypot(*v2))
        raw_rolls.append(max(-0.65, min(0.65, -bank_s * (cross_z / mag) * 2.5)))

    # 5-tap binomial filter on roll eliminates end-of-curve bank jitter while keeping strong mid-turn bank
    rolls: list[float] = []
    weights = (0.1, 0.2, 0.4, 0.2, 0.1)
    for i in range(nf):
        acc = 0.0
        for off, w in zip((-2, -1, 0, 1, 2), weights):
            acc += w * raw_rolls[max(0, min(nf - 1, i + off))]
        rolls.append(acc)

    p_last, p_near = _at_arclen(1.0), _at_arclen(1.0 - 0.002)
    for i in range(nf):
        u = i / denom
        pos = positions[i]
        if focus_target is not None:
            tgt = focus_target
        else:
            # Past the end of the path, keep aiming down its final tangent so the last frame never snaps to a new heading
            over = max(0.0, u + look_ahead - 1.0) / 0.002
            tgt = _lerp3(p_near, p_last, 1.0 + over) if over > 0.0 else _at_arclen(u + look_ahead)
        kfs.append({
            "frame": i + 1,
            "loc": tuple(round(c, 5) for c in pos),
            "target": tuple(round(c, 5) for c in tgt),
            "roll_rad": round(rolls[i], 5),
            "lens_mm": round(lens, 4),
        })
    return kfs


def _vdot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vcross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def obb_penetration_depth(box_a: dict[str, Any], box_b: dict[str, Any]) -> float:
    """Exact 15-axis SAT penetration depth between two oriented bounding boxes (>0 overlap, <=0 separated).

    Each box dict holds `center=(x,y,z)`, `axes=(u0,u1,u2)` unit 3-tuples, and `extents=(e0,e1,e2)` half-sizes.
    Catches aligned/coplanar overlaps in stacked or pre-fractured geometry that BVHTree.overlap misses.
    """
    import math

    ca = tuple(float(v) for v in box_a["center"][:3])
    cb = tuple(float(v) for v in box_b["center"][:3])
    ua = [tuple(float(v) for v in ax[:3]) for ax in box_a["axes"][:3]]
    ub = [tuple(float(v) for v in ax[:3]) for ax in box_b["axes"][:3]]
    ea = [abs(float(v)) for v in box_a["extents"][:3]]
    eb = [abs(float(v)) for v in box_b["extents"][:3]]
    delta = (cb[0] - ca[0], cb[1] - ca[1], cb[2] - ca[2])

    axes: list[tuple[float, float, float]] = list(ua) + list(ub)
    for ax in ua:
        for bx in ub:
            axes.append(_vcross(ax, bx))

    best = math.inf
    for axis in axes:
        alen = math.sqrt(_vdot(axis, axis))
        if alen < 1e-9:
            continue
        L = (axis[0] / alen, axis[1] / alen, axis[2] / alen)
        proj_a = sum(e * abs(_vdot(u, L)) for u, e in zip(ua, ea))
        proj_b = sum(e * abs(_vdot(u, L)) for u, e in zip(ub, eb))
        depth = proj_a + proj_b - abs(_vdot(delta, L))
        if depth < best:
            best = depth
            if best <= 0.0:
                return float(best)
    return float(best)


def check_obb_overlaps(boxes: list[dict[str, Any]], *, tol: float = 1e-4) -> list[dict[str, Any]]:
    """Return all box pairs with SAT penetration depth > `tol` (fast bounding-sphere broadphase + exact SAT)."""
    import math

    out: list[dict[str, Any]] = []
    radii = [math.sqrt(sum(float(e) ** 2 for e in b["extents"][:3])) for b in boxes]
    n = len(boxes)
    for i in range(n):
        ci = boxes[i]["center"]
        ri = radii[i]
        for j in range(i + 1, n):
            cj = boxes[j]["center"]
            d2 = (cj[0] - ci[0]) ** 2 + (cj[1] - ci[1]) ** 2 + (cj[2] - ci[2]) ** 2
            if d2 > (ri + radii[j] + tol) ** 2:
                continue
            depth = obb_penetration_depth(boxes[i], boxes[j])
            if depth > tol:
                out.append({
                    "a": str(boxes[i].get("name", f"box_{i}")),
                    "b": str(boxes[j].get("name", f"box_{j}")),
                    "depth_m": round(depth, 6),
                })
    return out


def validate_rigidbody_trajectory(
    frames_pos: dict[str, list[tuple[int, tuple[float, float, float]]]],
    *,
    impact_frame: int = 1,
    impactor_speed: float = 0.0,
    restitution: float = 0.3,
    drop_height: float = 0.0,
    ground_z: float | None = None,
    pre_impact_speed_tol: float = 0.5,
    fps: float = 24.0,
    ground_tol: float = 0.05,
    speed_margin: float = 0.5,
) -> dict[str, Any]:
    """Verify baked rigid-body trajectories look natural (not popcorn): zero pre-impact motion, bounded speed, no floor drop."""
    import math

    dt = 1.0 / max(1.0, float(fps))
    g = 9.81
    speed_bound = (1.0 + max(0.0, float(restitution))) * max(0.0, float(impactor_speed)) + math.sqrt(
        2.0 * g * max(0.0, float(drop_height))
    ) + max(0.0, float(speed_margin))

    errors: list[str] = []
    first_motion_frame: int | None = None
    max_speed = 0.0
    max_speed_body = ""
    min_z_seen = math.inf

    for name, trace in frames_pos.items():
        if len(trace) < 2:
            continue
        ordered = sorted(trace, key=lambda item: int(item[0]))
        for idx, (f, pos) in enumerate(ordered):
            if pos[2] < min_z_seen:
                min_z_seen = float(pos[2])
            if ground_z is not None and pos[2] < float(ground_z) - float(ground_tol):
                errors.append(f"{name} fell below ground_z ({pos[2]:.3f} < {ground_z - ground_tol:.3f}) at frame {f}")
                break
            if idx == 0:
                continue
            f_prev, p_prev = ordered[idx - 1]
            df = max(1, int(f) - int(f_prev))
            dist = math.sqrt(
                (pos[0] - p_prev[0]) ** 2 + (pos[1] - p_prev[1]) ** 2 + (pos[2] - p_prev[2]) ** 2
            )
            spd = dist / (df * dt)
            if spd > max_speed:
                max_speed = spd
                max_speed_body = name
            if int(f) < int(impact_frame) and spd > float(pre_impact_speed_tol):
                if first_motion_frame is None or int(f) < first_motion_frame:
                    first_motion_frame = int(f)
                errors.append(
                    f"{name} moved before impact_frame {impact_frame} (frame {f}, speed={spd:.2f} m/s > {pre_impact_speed_tol})"
                )
                break
            if spd > float(pre_impact_speed_tol) and (first_motion_frame is None or int(f) < first_motion_frame):
                first_motion_frame = int(f)

    if max_speed > speed_bound:
        errors.append(
            f"Popcorn speed violation on {max_speed_body}: max_speed={max_speed:.2f} m/s exceeds physics bound {speed_bound:.2f} m/s"
        )

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "first_motion_frame": first_motion_frame,
        "max_speed_mps": round(max_speed, 4),
        "speed_bound_mps": round(speed_bound, 4),
        "min_z_m": round(min_z_seen, 4) if math.isfinite(min_z_seen) else None,
    }


def compute_motion_telemetry(
    cam_kfs: list[dict[str, Any]],
    subject_positions: list[tuple[float, float, float]],
    *,
    fps: float = 24.0,
) -> dict[str, Any]:
    """Compute per-frame distance, Doppler radial velocity (<0 approaching, >0 receding), lateral pan [-1,1], and closest-approach time."""
    import math

    n = min(len(cam_kfs), len(subject_positions))
    if n == 0:
        return {"fps": float(fps), "closest_frame": None, "closest_time_s": None, "closest_distance_m": None, "frames": []}

    dt = 1.0 / max(1.0, float(fps))
    rows: list[dict[str, Any]] = []
    dists: list[float] = []
    for i in range(n):
        kf = cam_kfs[i]
        cl = tuple(float(v) for v in kf["loc"][:3])
        ct = tuple(float(v) for v in kf["target"][:3])
        sl = tuple(float(v) for v in subject_positions[i][:3])
        rel = (sl[0] - cl[0], sl[1] - cl[1], sl[2] - cl[2])
        dist = math.sqrt(_vdot(rel, rel))
        dists.append(dist)
        fwd = (ct[0] - cl[0], ct[1] - cl[1], ct[2] - cl[2])
        flen = math.sqrt(_vdot(fwd, fwd))
        if flen > 1e-6:
            fwd = (fwd[0] / flen, fwd[1] / flen, fwd[2] / flen)
        else:
            fwd = (0.0, 1.0, 0.0)
        # Camera right = normalize(fwd x world_up)
        rx, ry = fwd[1], -fwd[0]
        rlen = math.hypot(rx, ry)
        right = (rx / rlen, ry / rlen, 0.0) if rlen > 1e-6 else (1.0, 0.0, 0.0)
        pan = max(-1.0, min(1.0, _vdot(rel, right) / max(1e-6, dist)))
        rows.append({
            "frame": int(kf.get("frame", i + 1)),
            "time_s": round(i * dt, 4),
            "distance_m": round(dist, 5),
            "radial_speed_mps": 0.0,
            "pan": round(pan, 4),
        })

    for i in range(n):
        if n == 1:
            vr = 0.0
        elif i == 0:
            vr = (dists[1] - dists[0]) / dt
        elif i == n - 1:
            vr = (dists[-1] - dists[-2]) / dt
        else:
            vr = (dists[i + 1] - dists[i - 1]) / (2.0 * dt)
        rows[i]["radial_speed_mps"] = round(vr, 4)

    best_idx = min(range(n), key=lambda k: dists[k])
    return {
        "fps": float(fps),
        "closest_frame": rows[best_idx]["frame"],
        "closest_time_s": rows[best_idx]["time_s"],
        "closest_distance_m": rows[best_idx]["distance_m"],
        "frames": rows,
    }


def find_fast_screen_motion(
    tracks: dict[str, list[tuple[int, float, float]]],
    *,
    max_step: float = 0.04,
    min_pieces: int = 5,
) -> dict[str, Any]:
    """Find frames where pieces cross the picture too fast for a video model to redraw them cleanly.

    `tracks` maps a name to (frame, x, y) while it is on screen, with x and y both in frame widths. The fastest tenth of the
    pieces is compared with `max_step` (widths per frame): in our shattering-vase film, detail dropped sharply above about 0.04.
    """
    steps: dict[int, list[float]] = {}
    for pts in tracks.values():
        for (f0, x0, y0), (f1, x1, y1) in zip(pts, pts[1:]):
            if f1 == f0 + 1:
                steps.setdefault(f1, []).append(((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5)
    rows = []
    for f in sorted(steps):
        v = sorted(steps[f])
        if len(v) >= min_pieces:
            rows.append((f, v[min(len(v) - 1, int(0.9 * len(v)))]))
    ranges: list[list[int]] = []
    for f, step in rows:
        if step > max_step:
            if ranges and f == ranges[-1][1] + 1:
                ranges[-1][1] = f
            else:
                ranges.append([f, f])
    worst = max(rows, key=lambda r: r[1], default=(None, 0.0))
    return {
        "ok": not ranges, "max_step": max_step, "frames_measured": len(rows),
        "worst_frame": worst[0], "worst_step": round(worst[1], 4), "fast_ranges": ranges,
    }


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
            # Prefer real Cycles Freestyle calligraphic ink outlines on 3D silhouettes (zero blurry halo)
            helpers = _make_rcp_blender_helpers(bpy_mod)
            res_scale = float(cfg.get("resolution_percentage", 100)) / 100.0
            ink_col = tuple(float(c) for c in cfg.get("ink_color", (0.006, 0.012, 0.018))[:3])
            freestyle_ok = bool(
                helpers["configure_freestyle_ink"](
                    thickness=max(0.8, 1.35 * res_scale),
                    color=ink_col,
                    alpha=0.72,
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
                # Crisp flat-brush polish (size=3.2/4.2 @ 1080p, uniformity=3) preserves Toon-Gouache edges & renders ~2x faster!
                _configure_kuwahara_node(
                    kuw,
                    size=max(2.0, (4.2 if sty == "painterly" else 3.2) * res_scale),
                    uniformity=3,
                    sharpness=0.88,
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
                ramp.color_ramp.elements[1].color = (0.10, 0.12, 0.17, 1.0)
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

        if cfg.get("optical_finish"):
            try:
                ld = nt.nodes.new("CompositorNodeLensdist")
                ld.use_fit = True
                ld.inputs["Distort"].default_value = 0.0
                ld.inputs["Dispersion"].default_value = 0.004
                nt.links.new(cur_out, ld.inputs["Image"])
                cur_out = ld.outputs["Image"]
            except Exception as exc:
                print(f"[blender-opt] LensDist skipped gracefully ({exc})", flush=True)

        gl = nt.nodes.new("CompositorNodeGlare")
        gl.glare_type = "FOG_GLOW"
        gl.quality = "MEDIUM"
        gl.threshold = 1.15
        gl.size = 6
        gl.mix = float(cfg.get("glare_mix", -0.86))
        nt.links.new(cur_out, gl.inputs["Image"])
        cur_out = gl.outputs["Image"]

        if cfg.get("optical_finish"):
            try:
                st_gl = nt.nodes.new("CompositorNodeGlare")
                st_gl.glare_type = "STREAKS"
                st_gl.quality = "MEDIUM"
                st_gl.streaks = 4
                st_gl.threshold = 1.85
                st_gl.fade = 0.88
                st_gl.mix = -0.92
                nt.links.new(cur_out, st_gl.inputs["Image"])
                cur_out = st_gl.outputs["Image"]
            except Exception as exc:
                print(f"[blender-opt] Highlight streaks skipped gracefully ({exc})", flush=True)

        comp = nt.nodes.new("CompositorNodeComposite")
        nt.links.new(cur_out, comp.inputs["Image"])

    return active_backend


def _scene_has_simulation(bpy_mod: Any) -> bool:
    """True when any object state depends on stepping the timeline (physics, dynamic paint, simulation nodes)."""
    sim_mods = {"CLOTH", "SOFT_BODY", "DYNAMIC_PAINT", "FLUID", "PARTICLE_SYSTEM"}
    if bpy_mod.context.scene.rigidbody_world is not None:
        return True
    if any(m.type in sim_mods for o in bpy_mod.context.scene.objects for m in o.modifiers):
        return True
    return any(n.bl_idname == "GeometryNodeSimulationOutput" for g in bpy_mod.data.node_groups for n in g.nodes)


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
            dst = _safe_join(assets_dir, rel_name)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(blob)

        # Fresh factory scene + pre-seed true frame count before running scene script (never default 250!)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        total_frames = int(cfg.get("num_frames") or (max(frames) if frames else 73))
        bpy.context.scene.frame_start = 1
        bpy.context.scene.frame_end = total_frames
        bpy.context.scene.render.fps = int(cfg.get("fps") or 24)  # Physics and drift speeds are per second
        ns: dict[str, Any] = {
            "__name__": "__main__",
            "ASSETS_DIR": str(assets_dir),
            "WORK_DIR": str(work),
            "NUM_FRAMES": total_frames,
            "RENDER_CONFIG": cfg,
            "RCP_BLENDER": _make_rcp_blender_helpers(bpy, work_dir=work),
        }
        exec(compile(script_src, "<blender_scene_script>", "exec"), ns, ns)

        backend = _apply_cycles_config_in_bpy(bpy, cfg)
        scene = bpy.context.scene
        mode = str(cfg.get("mode", "beauty"))

        # Optional 3D Mist depth pass for `vace_depth_style` (auto-calibrated to actual camera-to-scene distances!)
        depth_out_node = None
        mask_dir: Path | None = None
        # Every chunk/slice rebuilds the scene, so simulate from frame 1 or physics is frozen at its rest pose
        if _scene_has_simulation(bpy):
            rbw = scene.rigidbody_world
            if rbw is not None and rbw.point_cache is not None and not rbw.point_cache.is_baked:
                rbw.point_cache.frame_end = max(int(rbw.point_cache.frame_end), total_frames)
            for sf in range(1, (total_frames if mode == "depth_canny" else max(frames)) + 1):
                scene.frame_set(sf)
        if mode in ("depth_canny", "clay_layout") and scene.camera is not None and getattr(scene.camera, "data", None) is not None:
            try:
                scene.camera.data.dof.use_dof = False
            except Exception:
                pass
        if mode == "depth_canny":
            from mathutils import Vector

            vl = scene.view_layers[0]
            vl.use_pass_mist = True
            # Auto-calibrate Mist across the WHOLE take (never this chunk only: a per-chunk range pops at chunk boundaries)
            sample_idxs = sorted({1 + round(k * (total_frames - 1) / 8) for k in range(9)})
            dists: list[float] = []
            cam = scene.camera
            if cam is not None:
                for sf in sample_idxs:
                    scene.frame_set(int(sf))
                    cam_pos = cam.matrix_world.translation
                    cam_fwd = (cam.matrix_world.to_quaternion() @ Vector((0.0, 0.0, -1.0))).normalized()
                    for obj in scene.objects:
                        if obj.type != "MESH" or obj.hide_render:
                            continue
                        if not getattr(obj, "visible_camera", True):
                            continue
                        for corner in obj.bound_box:
                            wc = obj.matrix_world @ Vector(corner)
                            rel = wc - cam_pos
                            proj = float(rel.dot(cam_fwd))
                            if 0.05 < proj < 80.0:
                                dists.append(proj)
            if dists:
                dists.sort()
                d_lo = dists[max(0, int(len(dists) * 0.02))]
                d_hi = dists[min(len(dists) - 1, int(len(dists) * 0.96))]
                m_start, m_depth = compute_mist_range_from_distances(d_lo, d_hi)
            else:
                m_start, m_depth = 0.5, 18.0
            if scene.world is None:
                scene.world = bpy.data.worlds.new("DepthMistWorld")
            scene.world.mist_settings.use_mist = True
            scene.world.mist_settings.falloff = "LINEAR"
            scene.world.mist_settings.start = float(m_start)
            scene.world.mist_settings.depth = float(m_depth)
            print(f"[blender-depth] auto-calibrated Mist start={m_start:.2f}m depth={m_depth:.2f}m ({len(dists)} samples)", flush=True)
            scene.use_nodes = True
            nt = scene.node_tree
            nt.nodes.clear()
            rl = nt.nodes.new("CompositorNodeRLayers")
            inv = nt.nodes.new("CompositorNodeInvert")
            comp = nt.nodes.new("CompositorNodeComposite")
            nt.links.new(rl.outputs["Mist"], inv.inputs["Color"])
            nt.links.new(inv.outputs["Color"], comp.inputs["Image"])
            depth_out_node = comp
        elif mode == "clay_layout":
            # Fast matte neutral-grey clay material override with optional 4-tier Object Index value separation (0=0.56, 1=0.76 hero, 2=0.48 mid, 3=0.28 bg)
            clay_mat = bpy.data.materials.new("RCP_ClayLayout")
            clay_mat.use_nodes = True
            cnt = clay_mat.node_tree
            cnt.nodes.clear()
            c_out = cnt.nodes.new("ShaderNodeOutputMaterial")
            c_bsdf = cnt.nodes.new("ShaderNodeBsdfPrincipled")
            c_info = cnt.nodes.new("ShaderNodeObjectInfo")
            c_div = cnt.nodes.new("ShaderNodeMath")
            c_div.operation = "DIVIDE"
            c_div.use_clamp = True
            c_div.inputs[1].default_value = 3.0
            c_ramp = cnt.nodes.new("ShaderNodeValToRGB")
            c_ramp.color_ramp.interpolation = "CONSTANT"
            els = c_ramp.color_ramp.elements
            els[0].position, els[0].color = 0.0, (0.56, 0.56, 0.56, 1.0)
            els[1].position, els[1].color = 0.25, (0.76, 0.76, 0.76, 1.0)
            e2 = els.new(0.58)
            e2.color = (0.48, 0.48, 0.48, 1.0)
            e3 = els.new(0.88)
            e3.color = (0.28, 0.28, 0.28, 1.0)
            cnt.links.new(c_info.outputs["Object Index"], c_div.inputs[0])
            cnt.links.new(c_div.outputs["Value"], c_ramp.inputs["Fac"])
            cnt.links.new(c_ramp.outputs["Color"], c_bsdf.inputs["Base Color"])
            c_bsdf.inputs["Roughness"].default_value = 0.82
            if "Specular IOR Level" in c_bsdf.inputs:
                c_bsdf.inputs["Specular IOR Level"].default_value = 0.18
            cnt.links.new(c_bsdf.outputs["BSDF"], c_out.inputs["Surface"])
            scene.view_layers[0].material_override = clay_mat
            # Clean soft neutral studio ambient (no slow world volume scatter) so clay silhouettes & depth planes render fast and crisp
            wld = bpy.data.worlds.new("RCP_ClayStudioWorld")
            scene.world = wld
            wld.use_nodes = True
            wnt = wld.node_tree
            wnt.nodes.clear()
            w_out = wnt.nodes.new("ShaderNodeOutputWorld")
            w_bg = wnt.nodes.new("ShaderNodeBackground")
            w_bg.inputs["Color"].default_value = (0.38, 0.38, 0.40, 1.0)
            w_bg.inputs["Strength"].default_value = 0.90
            wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])
            # Ensure one clean directional clay key light so 3D form has crisp readable light/shadow sides
            if not any(o.type == "LIGHT" and not o.hide_render for o in scene.objects):
                l_sun = bpy.data.lights.new("ClayKeySun", type="SUN")
                l_sun.energy = 2.6
                l_sun.angle = 0.25
                lo_sun = bpy.data.objects.new("ClayKeySun", l_sun)
                scene.collection.objects.link(lo_sun)
                lo_sun.rotation_euler = (0.85, 0.2, 0.7)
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
        fn.hydrate()
    except Exception as exc:
        print(f"[blender-modal] deployed fallback ({exc}); running ephemeral app...", flush=True)
        with modal.enable_output(), app.run():
            return list(render_blender_chunk.starmap(args))
    return list(fn.starmap(args))  # Outside the try: a failed render must surface, not be paid for twice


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
        "worker_ver": "v8.5",
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


# Tagging a file bt709 does not convert it: without this FFmpeg encodes RGB with bt601 maths and every hue shifts
RGB_TO_BT709 = "scale=out_color_matrix=bt709:out_range=tv"


def _encode_png_seq_to_mp4(
    frames_dir: Path,
    pattern: str,
    out_mp4: Path,
    fps: int,
    *,
    start_number: int = 1,
) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-framerate", str(int(fps)),
            "-start_number", str(max(1, int(start_number))),
            "-i", str(frames_dir / pattern),
            "-an", "-vf", RGB_TO_BT709, "-c:v", "libx264", "-preset", "medium", "-crf", "16",
            "-pix_fmt", "yuv420p", "-r", str(int(fps)), "-vsync", "cfr",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", str(out_mp4),
        ],
        check=True,
    )


def _export_layout_keyframes(frames_dir: Path, all_frames: list[int], out_dir: Path, prefix: str) -> dict[str, str]:
    """Copy start, middle, and end layout frames into `out_dir/keyframes/` for pixel-aligned AI keyframe painting."""
    if not all_frames:
        return {}
    kf_dir = out_dir / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    picks = [("f0", all_frames[0]), ("fmid", all_frames[len(all_frames) // 2]), ("fend", all_frames[-1])]
    exported: dict[str, str] = {}
    for tag, f_idx in picks:
        src = frames_dir / f"frame_{int(f_idx):04d}.png"
        if src.is_file():
            dst = kf_dir / f"{prefix}_{tag}.png"
            dst.write_bytes(src.read_bytes())
            exported[tag] = str(dst)
    return exported


def render_blender_beat(
    script_path: Path,
    out_dir: Path,
    *,
    num_frames: int = 75,
    frame_start: int = 1,
    frame_end: int | None = None,
    total_frames: int | None = None,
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
    assets: dict[str, bytes] = {}
    for k, v in (assets_paths or {}).items():
        vp = Path(v)
        if not vp.is_file():
            raise FileNotFoundError(f"Missing blender asset {k!r}: {vp}")
        assets[k] = vp.read_bytes()
    cfg = build_cycles_gpu_config(
        width=width, height=height, samples=samples, draft=draft, look=look, mode=mode, stylize=stylize,
    )
    if frame_list:
        all_frames = list(frame_list)
    elif frame_end is not None:
        fs = max(1, int(frame_start))
        fe = max(fs, int(frame_end))
        all_frames = list(range(fs, fe + 1))
    else:
        fs = max(1, int(frame_start))
        all_frames = list(range(fs, fs + max(1, int(num_frames))))
    # Slices of one shared world must all see the full take length, or NUM_FRAMES-driven camera rigs differ per slice
    cfg["num_frames"] = max(int(total_frames or num_frames), max(all_frames))
    cfg["fps"] = int(fps)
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
        kfs = _export_layout_keyframes(frames_dir, all_frames, out_dir, "clay" if mode == "clay_layout" else mode) if mode in ("clay_layout", "depth_canny") else {}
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
            "keyframes": kfs,
            "elapsed_s": round(time.perf_counter() - t0, 2),
        }

    # Modes share `frames/`, so whatever was cached there stops being valid the moment we overwrite it
    cache = {k: v for k, v in cache.items() if (k == "draft") != bool(draft)}
    mf_path.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")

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
    seq_start = int(all_frames[0]) if all_frames else 1
    if out_mp4 is not None and not frame_list:
        _encode_png_seq_to_mp4(frames_dir, "frame_%04d.png", Path(out_mp4), fps, start_number=seq_start)
        mp4_str = str(out_mp4)
    if mode == "ttm_guide" and out_mask_mp4 is not None and not frame_list and saved_masks:
        _encode_png_seq_to_mp4(masks_dir, "mask_%04d.png", Path(out_mask_mp4), fps, start_number=seq_start)
        mask_mp4_str = str(out_mask_mp4)
    kfs = _export_layout_keyframes(frames_dir, all_frames, out_dir, "clay" if mode == "clay_layout" else mode) if mode in ("clay_layout", "depth_canny") else {}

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
        "keyframes": kfs,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Render a Blender 4.5 beat on Modal L4 or local/Colab GPU (v8.4).")
    ap.add_argument("script", type=Path)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--out-mp4", type=Path, default=None)
    ap.add_argument("--out-mask-mp4", type=Path, default=None)
    ap.add_argument("--frames", type=int, default=75)
    ap.add_argument("--frame-start", type=int, default=1, help="1-based start frame for shared-world slice rendering")
    ap.add_argument("--frame-end", type=int, default=None, help="1-based inclusive end frame (overrides --frames when set)")
    ap.add_argument("--total-frames", type=int, default=None, help="Full take length seen by the script as NUM_FRAMES; pass the same value for every slice")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--frame-list", type=str, default=None, help="Comma-separated 1-based frames (e.g. '1,24,48')")
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--chunk-size", type=int, default=24)
    ap.add_argument("--look", type=str, default="graphic_twilight")
    ap.add_argument("--mode", choices=["beauty", "depth_canny", "ttm_guide", "clay_layout"], default="beauty")
    ap.add_argument("--stylize", choices=["none", "painterly", "graphic_ink", "optical_caustics"], default="graphic_ink")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--local", action="store_true", help="Render directly on local/Colab GPU without Modal")
    ap.add_argument(
        "--fast-exit",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Use os._exit(0) after flushing output to avoid bpy==4.5.0 Linux wheel atexit deadlock (auto-on with --local)",
    )
    args = ap.parse_args()
    fl = [int(x.strip()) for x in args.frame_list.split(",") if x.strip()] if args.frame_list else None
    res = render_blender_beat(
        args.script,
        args.out_dir,
        num_frames=args.frames,
        frame_start=args.frame_start,
        frame_end=args.frame_end,
        total_frames=args.total_frames,
        fps=args.fps,
        width=args.width,
        height=args.height,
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
    print(json.dumps(res, indent=2), flush=True)
    use_fast_exit = args.local if args.fast_exit is None else bool(args.fast_exit)
    if use_fast_exit:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
