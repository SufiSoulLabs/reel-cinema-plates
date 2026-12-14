#!/usr/bin/env python3
"""True Z-Depth 35mm Cinema Optics Engine ($0.00 local CPU, commercial-clean NumPy/PIL).

Uses exact linear meter depth maps (from Blender Mist Z or Depth-Anything-V2) to deliver:
  1. Physical thin-lens f/1.8 shallow-DOF rack-focus bokeh (normalized background mask prevents subject bleed;
     near-camera foreground doors/monoliths soften naturally over the midground).
  2. Depth-occluded volumetric warm tungsten light shaft + subtle drifting dust motes.
  3. Subtle Panavision horizontal anamorphic highlight streak strictly on clipped practical lamps (>0.90 luma).
"""
from __future__ import annotations

import glob
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def _png_bit_depth(path: str | Path) -> int:
    """Inspect PNG IHDR byte 24 to distinguish 16-bit exports from legacy 8-bit PNGs in O(1)."""
    with open(path, "rb") as fh:
        hdr = fh.read(26)
    if len(hdr) >= 25 and hdr[:8] == b"\x89PNG\r\n\x1a\n" and hdr[12:16] == b"IHDR":
        return int(hdr[24])
    return 8


def load_rig_depth_meters(
    rig_dir: Path,
    mist_start: float,
    mist_depth: float,
    target_n: int,
    target_size: tuple[int, int],
) -> list[np.ndarray]:
    """Load Blender raw `depth_*.png` (16-bit linear Mist or legacy 8-bit sRGB) into exact meter Z-maps."""
    files = sorted(glob.glob(str(rig_dir / "depth_*.png")))
    if not files:
        raise FileNotFoundError(f"No depth_*.png found in {rig_dir}")
    w, h = int(target_size[0]), int(target_size[1])
    raw_z: list[np.ndarray] = []
    for f in files:
        with Image.open(f) as im:
            raw = np.asarray(im)
        if raw.dtype == np.uint16 or raw.dtype == np.int32:
            arr = raw[..., 0] if raw.ndim == 3 else raw
            inv_lin = np.clip(arr.astype(np.float32) / 65535.0, 0.0, 1.0)
        elif _png_bit_depth(f) == 16:
            sw, sh = Image.open(f).size
            buf = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(f), "-f", "rawvideo", "-pix_fmt", "gray16le", "-"])
            inv_lin = np.frombuffer(buf, dtype="<u2").reshape(sh, sw).astype(np.float32) / 65535.0
        else:
            gray = raw[..., 0] if raw.ndim == 3 else raw
            inv_lin = np.power(np.clip(gray.astype(np.float32) / 255.0, 0.0, 1.0), 2.2)
        z_m = float(mist_start) + (1.0 - inv_lin) * float(mist_depth)
        raw_z.append(z_m)

    n_src = len(raw_z)
    out: list[np.ndarray] = []
    for k in range(int(target_n)):
        pos = (k / max(1, target_n - 1)) * (n_src - 1)
        i0 = min(n_src - 1, int(pos))
        i1 = min(n_src - 1, i0 + 1)
        frac = pos - i0
        z_blend = raw_z[i0] * (1.0 - frac) + raw_z[i1] * frac
        # Fast bilinear resize via PIL float mode
        z_img = Image.fromarray(z_blend.astype(np.float32), mode="F").resize((w, h), Image.Resampling.BILINEAR)
        out.append(np.asarray(z_img, dtype=np.float32))
    return out


def _blur_rgb_half(arr_f32: np.ndarray, radius_px: float) -> np.ndarray:
    """Fast high-quality half-res Gaussian blur on float32 HxWxC in [0, 1]."""
    if radius_px <= 0.25:
        return arr_f32
    h, w = arr_f32.shape[:2]
    hw, hh = max(16, w // 2), max(16, h // 2)
    u8 = np.clip(arr_f32 * 255.0, 0.0, 255.0).astype(np.uint8)
    small = Image.fromarray(u8).resize((hw, hh), Image.Resampling.BILINEAR)
    blurred = small.filter(ImageFilter.GaussianBlur(radius=max(0.5, radius_px * 0.5)))
    up = blurred.resize((w, h), Image.Resampling.BILINEAR)
    return np.asarray(up, dtype=np.float32) / 255.0


def _blur_mask_half(mask_f32: np.ndarray, radius_px: float) -> np.ndarray:
    """Fast half-res Gaussian blur on single-channel float32 HxW in [0, 1]."""
    if radius_px <= 0.25:
        return mask_f32
    h, w = mask_f32.shape
    hw, hh = max(16, w // 2), max(16, h // 2)
    u8 = np.clip(mask_f32 * 255.0, 0.0, 255.0).astype(np.uint8)
    small = Image.fromarray(u8, mode="L").resize((hw, hh), Image.Resampling.BILINEAR)
    blurred = small.filter(ImageFilter.GaussianBlur(radius=max(0.5, radius_px * 0.5)))
    up = blurred.resize((w, h), Image.Resampling.BILINEAR)
    return np.asarray(up, dtype=np.float32) / 255.0


def _horizontal_anamorphic_streak(
    rgb_f32: np.ndarray,
    *,
    threshold: float = 0.90,
    strength: float = 0.16,
    stretch_x: int = 110,
) -> np.ndarray:
    """Subtle Panavision horizontal specular highlight streak (strictly on clipped practical lamps)."""
    if strength <= 1e-4:
        return rgb_f32
    h, w = rgb_f32.shape[:2]
    luma = 0.2126 * rgb_f32[..., 0] + 0.7152 * rgb_f32[..., 1] + 0.0722 * rgb_f32[..., 2]
    hot = np.clip((luma - threshold) / max(1e-4, 1.0 - threshold), 0.0, 1.0)
    if float(hot.max()) < 0.02:
        return rgb_f32
    # Warm-amber bias mixed with source lamp hue (keeps emerald banker lamps true to color!)
    tint = np.array([1.05, 0.92, 0.74], dtype=np.float32)
    src = rgb_f32 * (hot[..., None] ** 1.4) * tint
    # Downsample vertically slightly, heavily stretch horizontally via 1D separable box/Gaussian approximation
    sw, sh = max(64, w // 4), max(64, h // 4)
    small = np.asarray(
        Image.fromarray(np.clip(src * 255.0, 0, 255).astype(np.uint8)).resize((sw, sh), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    # 2-pass separable horizontal box blur (O(N), zero Y bleed)
    rad = max(4, int(stretch_x // 4))
    for _ in range(2):
        pad = np.pad(small, ((0, 0), (rad, rad), (0, 0)), mode="edge")
        cs = np.cumsum(pad, axis=1)
        small = (cs[:, 2 * rad :, :] - cs[:, : -2 * rad, :]) / float(2 * rad)
    # Slight vertical soften (1.5px) for organic optical glass falloff
    streak_img = Image.fromarray(np.clip(small * 255.0, 0, 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(radius=1.2)
    ).resize((w, h), Image.Resampling.BILINEAR)
    streak = (np.asarray(streak_img, dtype=np.float32) / 255.0) * float(strength)
    # Screen blend preserves midtones and prevents highlight clipping harshness
    return 1.0 - (1.0 - rgb_f32) * (1.0 - np.clip(streak, 0.0, 0.85))


def apply_cinema_depth_optics(
    frames: list[np.ndarray],
    depth_maps_m: list[np.ndarray],
    focus_dists_m: list[float],
    *,
    aperture_blur_px: float = 6.5,
    dof_band: float = 0.42,
    godray_strength: float = 0.16,
    dust_count: int = 48,
    anamorphic_strength: float = 0.16,
    seed: int = 42,
) -> list[np.ndarray]:
    """Apply physical Z-depth shallow-DOF bokeh, volumetric tungsten god-rays + dust, and anamorphic streaks."""
    if not frames:
        return []
    n = len(frames)
    if len(depth_maps_m) != n or len(focus_dists_m) != n:
        raise ValueError(
            f"Length mismatch: frames={n}, depth_maps_m={len(depth_maps_m)}, focus_dists_m={len(focus_dists_m)}"
        )

    h, w = frames[0].shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = xx / max(1.0, float(w - 1))
    yn = yy / max(1.0, float(h - 1))

    # Diagonal warm volumetric shaft geometry anchored at upper-center/right back window
    # Signed distance to diagonal beam passing from (0.62, 0.08) toward (0.42, 0.82)
    beam_dx, beam_dy = -0.22, 0.975
    rel_x, rel_y = xn - 0.56, yn - 0.05
    perp = np.abs(rel_x * beam_dy - rel_y * beam_dx)
    along = np.clip(rel_x * beam_dx + rel_y * beam_dy, 0.0, 1.0)
    beam_width = 0.14 + 0.24 * along
    beam_core = np.exp(-0.5 * (perp / beam_width) ** 2) * np.exp(-1.25 * along) * np.clip(yn / 0.14, 0.0, 1.0)
    # Subtle soft ray striations for natural window mullion texture
    striations = 0.78 + 0.22 * np.sin((rel_x * beam_dy - rel_y * beam_dx) * 34.0 + 0.8)
    godray_field = (beam_core * striations).astype(np.float32)
    amber_ray = np.array([1.0, 0.80, 0.48], dtype=np.float32)

    # Deterministic floating golden dust motes in 3D normalized space
    rng = np.random.default_rng(int(seed))
    mote_x0 = rng.uniform(0.08, 0.92, size=int(dust_count)).astype(np.float32)
    mote_y0 = rng.uniform(0.10, 0.88, size=int(dust_count)).astype(np.float32)
    mote_vx = rng.uniform(-0.018, 0.022, size=int(dust_count)).astype(np.float32)
    mote_vy = rng.uniform(-0.028, 0.010, size=int(dust_count)).astype(np.float32)
    mote_r = rng.uniform(1.8, 4.4, size=int(dust_count)).astype(np.float32)
    mote_z = rng.uniform(1.6, 5.2, size=int(dust_count)).astype(np.float32)
    mote_phase = rng.uniform(0.0, math.tau, size=int(dust_count)).astype(np.float32)

    out_frames: list[np.ndarray] = []
    for idx in range(n):
        t = idx / max(1, n - 1)
        rgb = frames[idx].astype(np.float32) / 255.0
        z = depth_maps_m[idx]
        if z.shape != (h, w):
            z = np.asarray(
                Image.fromarray(z.astype(np.float32), mode="F").resize((w, h), Image.Resampling.BILINEAR),
                dtype=np.float32,
            )
        z_f = max(0.25, float(focus_dists_m[idx]))

        # 1) Physical thin-lens f/1.8 shallow-DOF bokeh (separate near & far layers to eliminate subject halos)
        if aperture_blur_px > 0.25:
            denom = np.maximum(z, 0.30) * float(dof_band)
            # Deadband around focal plane (within ±12% of z_f stays 100% razor-sharp)
            rel_err = np.abs(z - z_f) / np.maximum(0.30, z_f)
            coc = np.clip((np.abs(z - z_f) / denom) * np.clip((rel_err - 0.12) / 0.18, 0.0, 1.0), 0.0, 1.0)

            bg_mask = ((z > z_f) * coc).astype(np.float32)
            fg_mask = ((z < z_f) * coc).astype(np.float32)

            # Background normalized bokeh (prevents sharp midground hero from bleeding into far background)
            bg_bin = (z > z_f * 1.10).astype(np.float32)
            blur_med = _blur_rgb_half(rgb * bg_bin[..., None], aperture_blur_px * 0.55)
            w_med = _blur_mask_half(bg_bin, aperture_blur_px * 0.55)
            bg_med = np.where(w_med[..., None] > 0.05, blur_med / np.maximum(w_med[..., None], 0.05), rgb)

            blur_far = _blur_rgb_half(rgb * bg_bin[..., None], aperture_blur_px * 1.15)
            w_far = _blur_mask_half(bg_bin, aperture_blur_px * 1.15)
            bg_far = np.where(w_far[..., None] > 0.05, blur_far / np.maximum(w_far[..., None], 0.05), bg_med)

            t_bg1 = np.clip(bg_mask * 2.0, 0.0, 1.0)[..., None]
            t_bg2 = np.clip((bg_mask - 0.5) * 2.0, 0.0, 1.0)[..., None]
            comp = rgb * (1.0 - t_bg1) + bg_med * t_bg1
            comp = comp * (1.0 - t_bg2) + bg_far * t_bg2

            # Foreground natural optical spill (softly blurs passing near-camera vault doors / monoliths)
            if float(fg_mask.max()) > 0.06:
                fg_blur = _blur_rgb_half(rgb, aperture_blur_px * 1.25)
                fg_alpha = _blur_mask_half(fg_mask, aperture_blur_px * 0.45)[..., None]
                comp = comp * (1.0 - fg_alpha * 0.85) + fg_blur * (fg_alpha * 0.85)
            rgb = comp

        # 2) Depth-occluded volumetric warm tungsten god-ray + floating dust motes
        if godray_strength > 1e-4:
            # Foreground doors closer than 1.35m physically occlude the interior light shaft!
            depth_occ = np.clip((z - 1.10) / 1.40, 0.0, 1.0)
            ray_gain = godray_field * depth_occ * float(godray_strength)
            ray_rgb = ray_gain[..., None] * amber_ray
            rgb = 1.0 - (1.0 - rgb) * (1.0 - np.clip(ray_rgb, 0.0, 0.55))

            if dust_count > 0:
                dust_layer = np.zeros((h, w), dtype=np.float32)
                for m_i in range(int(dust_count)):
                    mx = (mote_x0[m_i] + mote_vx[m_i] * t + 0.008 * math.sin(t * 5.0 + mote_phase[m_i])) % 1.0
                    my = (mote_y0[m_i] + mote_vy[m_i] * t + 0.006 * math.cos(t * 4.2 + mote_phase[m_i])) % 1.0
                    cx, cy = int(mx * (w - 1)), int(my * (h - 1))
                    # Only illuminate mote if foreground geometry isn't occluding it!
                    if z[cy, cx] + 0.25 < mote_z[m_i]:
                        continue
                    rad = int(math.ceil(mote_r[m_i] * 2.2))
                    x0, x1 = max(0, cx - rad), min(w, cx + rad + 1)
                    y0, y1 = max(0, cy - rad), min(h, cy + rad + 1)
                    if x1 <= x0 or y1 <= y0:
                        continue
                    ly, lx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
                    d2 = ((lx - cx) ** 2 + (ly - cy) ** 2) / (mote_r[m_i] ** 2)
                    shimmer = 0.65 + 0.35 * math.sin(t * 7.5 + mote_phase[m_i])
                    beam_boost = 0.25 + 1.85 * float(godray_field[cy, cx])
                    dust_layer[y0:y1, x0:x1] += np.exp(-0.5 * d2) * (0.20 * shimmer * beam_boost)
                rgb = np.clip(rgb + dust_layer[..., None] * amber_ray, 0.0, 1.0)

        # 3) Subtle Panavision horizontal anamorphic highlight streak on practical lamps
        if anamorphic_strength > 1e-4:
            rgb = _horizontal_anamorphic_streak(rgb, strength=anamorphic_strength)

        out_frames.append(np.clip(rgb * 255.0, 0.0, 255.0).round().astype(np.uint8))
    return out_frames


def load_rig_normals(
    rig_dir: Path,
    target_n: int,
    target_size: tuple[int, int],
) -> list[np.ndarray]:
    """Load Blender analytical `normal_*.png` (16-bit linear RGB or legacy 8-bit RGB -> [-1,1] unit normals)."""
    files = sorted(glob.glob(str(rig_dir / "normal_*.png")))
    if not files:
        raise FileNotFoundError(f"No normal_*.png found in {rig_dir}")
    w, h = int(target_size[0]), int(target_size[1])
    raw_n: list[np.ndarray] = []
    if _png_bit_depth(files[0]) == 16:
        sw, sh = Image.open(files[0]).size
        frame_bytes = sw * sh * 3 * 2
        buf = subprocess.check_output(
            [
                "ffmpeg", "-v", "error", "-pattern_type", "glob",
                "-i", str(rig_dir / "normal_*.png"),
                "-f", "rawvideo", "-pix_fmt", "rgb48le", "-",
            ]
        )
        if len(buf) == len(files) * frame_bytes:
            arr_all = np.frombuffer(buf, dtype="<u2").reshape(len(files), sh, sw, 3)
            for idx in range(len(files)):
                arr = (arr_all[idx].astype(np.float32) / 32767.5) - 1.0
                norm = np.linalg.norm(arr, axis=-1, keepdims=True)
                raw_n.append(arr / np.maximum(norm, 1e-4))
        else:
            for f in files:
                fsw, fsh = Image.open(f).size
                fb = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(f), "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"])
                arr = (np.frombuffer(fb, dtype="<u2").reshape(fsh, fsw, 3).astype(np.float32) / 32767.5) - 1.0
                norm = np.linalg.norm(arr, axis=-1, keepdims=True)
                raw_n.append(arr / np.maximum(norm, 1e-4))
    else:
        for f in files:
            arr = (np.asarray(Image.open(f).convert("RGB"), dtype=np.float32) / 127.5) - 1.0
            norm = np.linalg.norm(arr, axis=-1, keepdims=True)
            raw_n.append(arr / np.maximum(norm, 1e-4))
    n_src = len(raw_n)
    out: list[np.ndarray] = []
    for k in range(int(target_n)):
        pos = (k / max(1, target_n - 1)) * (n_src - 1)
        i0 = min(n_src - 1, int(pos))
        i1 = min(n_src - 1, i0 + 1)
        frac = pos - i0
        bl = raw_n[i0] * (1.0 - frac) + raw_n[i1] * frac
        # Resize per channel via PIL float images -> fast & smooth
        chans = [
            np.asarray(Image.fromarray(bl[..., c].astype(np.float32), mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
            for c in range(3)
        ]
        n_rs = np.stack(chans, axis=-1)
        n_rs /= np.maximum(np.linalg.norm(n_rs, axis=-1, keepdims=True), 1e-4)
        out.append(n_rs)
    return out


def _normals_from_depth(z_m: np.ndarray) -> np.ndarray:
    """Compute smooth 3D surface normals directly from a linear meter Z-map ($0.00 CPU fallback)."""
    h, w = z_m.shape[:2]
    hw, hh = max(32, w // 4), max(32, h // 4)
    z_sm = np.asarray(
        Image.fromarray(z_m.astype(np.float32), mode="F").resize((hw, hh), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    dz_dy, dz_dx = np.gradient(z_sm)
    # Normalize gradient scale relative to local depth so near/far geometry have consistent relief
    scale = np.maximum(0.25, z_sm) * 0.14
    nx = -dz_dx / scale
    ny = -dz_dy / scale
    nz = np.ones_like(z_sm, dtype=np.float32)
    n_sm = np.stack([nx, ny, nz], axis=-1)
    n_sm /= np.maximum(np.linalg.norm(n_sm, axis=-1, keepdims=True), 1e-4)
    chans = [
        np.asarray(Image.fromarray(n_sm[..., c], mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
        for c in range(3)
    ]
    n_full = np.stack(chans, axis=-1)
    n_full /= np.maximum(np.linalg.norm(n_full, axis=-1, keepdims=True), 1e-4)
    return n_full


def apply_dynamic_light_sweep(
    frames: list[np.ndarray],
    depth_maps_m: list[np.ndarray],
    *,
    normal_maps: list[np.ndarray] | None = None,
    mode: str = "golden_sweep",
    strength: float = 0.24,
    specular: float = 0.14,
) -> list[np.ndarray]:
    """Sweep a physical directional cinema light across 3D surface normals ($0.00 CPU, LightCtrl paradigm).

    Modes:
      - `golden_sweep`: warm amber tungsten/sunbeam sweeping left -> right across 3D reliefs
      - `storm_flash`: cool Prussian-blue distant lightning pulse + warm tungsten recovery
      - `aperture_reveal`: expanding golden center-outward beam synced to an opening iris/vault
      - `venetian_sweep`: moving diagonal architectural shadow slats drifting across the frame
    """
    if not frames or strength <= 1e-4:
        return list(frames)
    n = len(frames)
    h, w = frames[0].shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = xx / max(1.0, float(w - 1))
    yn = yy / max(1.0, float(h - 1))
    view_dir = np.array([0.0, 0.0, 1.0], dtype=np.float32)

    out: list[np.ndarray] = []
    for idx in range(n):
        t = idx / max(1, n - 1)
        rgb = frames[idx].astype(np.float32) / 255.0
        z = depth_maps_m[idx]
        if z.shape != (h, w):
            z = np.asarray(Image.fromarray(z.astype(np.float32), mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
        nrm = normal_maps[idx] if (normal_maps is not None and idx < len(normal_maps)) else _normals_from_depth(z)
        if nrm.shape[:2] != (h, w):
            chans = [np.asarray(Image.fromarray(nrm[..., c], mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32) for c in range(3)]
            nrm = np.stack(chans, axis=-1)
            nrm /= np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-4)

        if mode == "storm_flash":
            # Crisp double-peak lightning pulse at t=0.28 and t=0.36
            pulse = math.exp(-((t - 0.28) / 0.045) ** 2) + 0.65 * math.exp(-((t - 0.37) / 0.035) ** 2)
            ldir = np.array([0.35, -0.45, 0.82], dtype=np.float32)
            lcol = np.array([0.74, 0.86, 1.0], dtype=np.float32)
            spatial = np.clip((z - 1.0) / 2.2, 0.25, 1.0) * float(pulse)
        elif mode == "aperture_reveal":
            # Expanding golden key beam blooming outward as iris/doors open
            rad = np.sqrt((xn - 0.5) ** 2 + (yn - 0.48) ** 2)
            open_r = 0.10 + 0.85 * min(1.0, t / 0.55)
            spatial = np.exp(-0.5 * (rad / max(0.08, open_r)) ** 2) * (0.45 + 0.55 * math.sin(math.pi * min(1.0, t * 1.15)))
            ldir = np.array([0.25 * math.cos(t * math.pi), -0.35, 0.88], dtype=np.float32)
            lcol = np.array([1.0, 0.80, 0.48], dtype=np.float32)
        elif mode == "venetian_sweep":
            phase = (xn * 0.85 + yn * 0.52) * 14.0 - t * 3.8
            slats = 0.5 + 0.5 * np.sin(phase)
            spatial = (slats ** 1.6) * np.clip((z - 0.8) / 1.8, 0.2, 1.0)
            ldir = np.array([0.55, -0.35, 0.75], dtype=np.float32)
            lcol = np.array([1.0, 0.82, 0.54], dtype=np.float32)
        else:  # golden_sweep
            cx = 0.15 + 0.72 * t
            beam = np.exp(-0.5 * (((xn - cx) * 0.92 + (yn - 0.42) * 0.38) / 0.24) ** 2)
            spatial = beam * np.clip((z - 0.6) / 1.4, 0.25, 1.0)
            ldir = np.array([math.cos(math.pi * (1.0 - t)) * 0.65, -0.35, 0.68], dtype=np.float32)
            lcol = np.array([1.0, 0.81, 0.50], dtype=np.float32)

        ldir /= max(1e-5, float(np.linalg.norm(ldir)))
        ndotl = np.clip(nrm[..., 0] * ldir[0] + nrm[..., 1] * ldir[1] + nrm[..., 2] * ldir[2], 0.0, 1.0)
        hvec = ldir + view_dir
        hvec /= max(1e-5, float(np.linalg.norm(hvec)))
        spec = np.power(np.clip(nrm[..., 0] * hvec[0] + nrm[..., 1] * hvec[1] + nrm[..., 2] * hvec[2], 0.0, 1.0), 18.0)

        diff_gain = (0.35 + 0.65 * ndotl) * spatial * float(strength)
        spec_gain = spec * spatial * float(specular)
        # Multiplicative warm key lift + gentle additive specular rim (preserves deep rich shadows!)
        lit = rgb * (1.0 + diff_gain[..., None] * lcol) + spec_gain[..., None] * lcol * (0.35 + 0.65 * rgb)
        out.append(np.clip(lit * 255.0, 0.0, 255.0).round().astype(np.uint8))
    return out


def _build_linen_weave(h: int, w: int, seed: int = 35) -> np.ndarray:
    """Deterministic subtle Belgian-linen warp/weft canvas tooth in [-1, 1] (pure NumPy + 8-bit PIL)."""
    rng = np.random.default_rng(int(seed))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Irregular hand-loomed warp (vertical) and weft (horizontal) threads with gentle slub variation
    warp_phase = xx * (math.tau / 4.2) + 0.35 * np.sin(yy * 0.045)
    weft_phase = yy * (math.tau / 4.6) + 0.35 * np.sin(xx * 0.040)
    weave = 0.55 * np.sin(warp_phase) + 0.45 * np.sin(weft_phase)
    slub = rng.normal(0.0, 0.45, size=(h, w)).astype(np.float32)
    raw = np.clip((weave * 0.55 + slub * 0.45) * 0.5 + 0.5, 0.0, 1.0)
    # Always blur in 8-bit 'L' mode (PIL GaussianBlur rejects float32 'F' images)
    u8 = (raw * 255.0).round().astype(np.uint8)
    soft = np.asarray(Image.fromarray(u8, mode="L").filter(ImageFilter.GaussianBlur(radius=0.7)), dtype=np.float32) / 255.0
    tooth = (soft - 0.5) * 2.0
    std = float(tooth.std())
    return (tooth / max(std, 1e-4)).astype(np.float32)


def _despeckle_bright_outliers(rgb: np.ndarray, thresh: float = 0.09) -> np.ndarray:
    """Remove isolated 1-2px bright white lint/scratch specks via C-accelerated 5x5 luminance median (~100x faster)."""
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    lum_u8 = np.clip(lum * 255.0, 0.0, 255.0).astype(np.uint8)
    med_l = np.asarray(Image.fromarray(lum_u8, mode="L").filter(ImageFilter.MedianFilter(size=5)), dtype=np.float32) / 255.0
    # Only replace isolated bright spikes in dark/midtone areas (never touches bright lantern flame core!)
    mask = (lum - med_l > float(thresh)) & (med_l < 0.62)
    if not bool(mask.any()):
        return rgb
    ys, xs = np.nonzero(mask)
    pad_c = np.pad(rgb, ((2, 2), (2, 2), (0, 0)), mode="edge")
    # Sample the 8 ring neighbors ONLY at the sparse masked spike coordinates (ys, xs)
    ring = np.stack([
        pad_c[ys, xs],         pad_c[ys, xs + 2],     pad_c[ys, xs + 4],
        pad_c[ys + 2, xs],                            pad_c[ys + 2, xs + 4],
        pad_c[ys + 4, xs],     pad_c[ys + 4, xs + 2], pad_c[ys + 4, xs + 4],
    ], axis=0)  # shape (8, K, 3)
    out = rgb.copy()
    out[ys, xs] = np.partition(ring, 4, axis=0)[4]
    return out


def _box_sum_integral(arr: np.ndarray, r: int) -> np.ndarray:
    """Exact O(N) 2D box-sum over window [y:y+r+1, x:x+r+1] using padded integral image."""
    h, w = arr.shape[:2]
    # arr is padded by (r, r) on top/left or bottom/right; compute sum of (r+1)x(r+1) windows
    win = r + 1
    cs = np.cumsum(arr, axis=0, dtype=np.float64)
    cs = np.pad(cs, ((1, 0), (0, 0)) + (((0, 0),) if arr.ndim == 3 else ()), mode="constant")
    ysum = cs[win:, ...] - cs[:-win, ...]
    cs2 = np.cumsum(ysum, axis=1, dtype=np.float64)
    cs2 = np.pad(cs2, ((0, 0), (1, 0)) + (((0, 0),) if arr.ndim == 3 else ()), mode="constant")
    xsum = cs2[:, win:, ...] - cs2[:, :-win, ...]
    return (xsum / float(win * win)).astype(np.float32)


def _kuwahara_gouache_pass(rgb: np.ndarray, radius: int = 3) -> np.ndarray:
    """Fast O(N) 4-quadrant Kuwahara filter converting smooth CG gradients into flat opaque gouache brush planes."""
    r = max(1, int(radius))
    # Pad image by r on all 4 sides so 4 quadrants of size (r+1)x(r+1) align around every pixel
    pad_rgb = np.pad(rgb, ((r, r), (r, r), (0, 0)), mode="edge")
    lum = 0.2126 * pad_rgb[..., 0] + 0.7152 * pad_rgb[..., 1] + 0.0722 * pad_rgb[..., 2]
    mean_rgb = _box_sum_integral(pad_rgb, r)   # shape (H+r, W+r, 3)
    mean_l = _box_sum_integral(lum, r)         # shape (H+r, W+r)
    mean_l2 = _box_sum_integral(lum * lum, r)  # shape (H+r, W+r)
    var_l = np.maximum(mean_l2 - mean_l * mean_l, 0.0)

    h, w = rgb.shape[:2]
    # 4 overlapping quadrants around each pixel (y, x): TL, TR, BL, BR
    qs_var = np.stack([
        var_l[0:h, 0:w],
        var_l[0:h, r : r + w],
        var_l[r : r + h, 0:w],
        var_l[r : r + h, r : r + w],
    ], axis=0)
    qs_rgb = np.stack([
        mean_rgb[0:h, 0:w],
        mean_rgb[0:h, r : r + w],
        mean_rgb[r : r + h, 0:w],
        mean_rgb[r : r + h, r : r + w],
    ], axis=0)
    best = np.argmin(qs_var, axis=0)
    yy, xx = np.mgrid[0:h, 0:w]
    return qs_rgb[best, yy, xx]


ALLOWED_PAINTED_LIGHT_EVENTS = frozenset({
    "hearth_breath",
    "passing_lantern",
    "lighthouse_sweep",
    "storm_flash",
    "venetian_drift",
})
ALLOWED_PAINTED_ATMOSPHERES = frozenset({"none", "dust_motes", "rain_streaks"})


def _facet_brushstroke_normals(nrm: np.ndarray, radius: int = 3) -> np.ndarray:
    """Cody Gindy trick ($0.00 CPU): quantize smooth 16-bit CG normals into flat hog-bristle gouache facets."""
    h, w = nrm.shape[:2]
    # At 720p/1080p, 2x strided Kuwahara yields broader, cleaner hog-bristle normal facets at ~6x speed!
    if min(h, w) >= 480:
        sub = _facet_brushstroke_normals(nrm[::2, ::2], radius=max(1, int(radius) // 2))
        return np.repeat(np.repeat(sub, 2, axis=0), 2, axis=1)[:h, :w].astype(np.float32)
    r = max(1, int(radius))
    pad_n = np.pad(nrm.astype(np.float32), ((r, r), (r, r), (0, 0)), mode="edge")
    mean_n = _box_sum_integral(pad_n, r)        # (H+r, W+r, 3)
    mean_n2 = _box_sum_integral(pad_n * pad_n, r)
    var_tot = np.maximum(mean_n2 - mean_n * mean_n, 0.0).sum(axis=-1)
    qs_var = np.stack([
        var_tot[0:h, 0:w],
        var_tot[0:h, r : r + w],
        var_tot[r : r + h, 0:w],
        var_tot[r : r + h, r : r + w],
    ], axis=0)
    qs_n = np.stack([
        mean_n[0:h, 0:w],
        mean_n[0:h, r : r + w],
        mean_n[r : r + h, 0:w],
        mean_n[r : r + h, r : r + w],
    ], axis=0)
    best = np.argmin(qs_var, axis=0)
    yy_i, xx_i = np.ogrid[0:h, 0:w]
    faceted = qs_n[best, yy_i, xx_i]
    return (faceted / np.maximum(np.linalg.norm(faceted, axis=-1, keepdims=True), 1e-4)).astype(np.float32)


def _apply_depth_silhouette_breakup(
    rgb: np.ndarray,
    z_m: np.ndarray,
    *,
    strength: float = 0.28,
    step_phase: int = 0,
    seed: int = 35,
    yy: np.ndarray | None = None,
    xx: np.ndarray | None = None,
) -> np.ndarray:
    """Break up razor-sharp 3D mesh silhouettes via 16-bit relative depth jumps + whispering raw-umber dry-brush edge."""
    s = float(np.clip(strength, 0.0, 1.0))
    if s <= 1e-4:
        return rgb
    h, w = rgb.shape[:2]
    gz_y, gz_x = np.gradient(z_m.astype(np.float32))
    rel_grad = np.hypot(gz_x, gz_y) / np.maximum(z_m, 0.35)
    sil = np.clip((rel_grad - 0.045) * 14.0, 0.0, 1.0).astype(np.float32)
    if float(sil.max()) < 0.05:
        return rgb
    # Soft 1.2px brush feather on silhouette band
    sil_u8 = (sil * 255.0).round().astype(np.uint8)
    sil_soft = np.asarray(Image.fromarray(sil_u8, mode="L").filter(ImageFilter.GaussianBlur(radius=1.1)), dtype=np.float32) / 255.0
    if yy is None or xx is None:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ph = float((step_phase * 1.37 + seed * 0.19) % math.tau)
    # Bristle-scale anisotropic micro-displacement strictly on silhouette edges (±1.4px at 1080p)
    amp = max(0.6, min(1.8, min(h, w) / 720.0)) * s
    dx = np.round(np.sin(yy * 0.19 + xx * 0.07 + ph) * amp * sil_soft).astype(np.int32)
    dy = np.round(np.cos(xx * 0.17 - yy * 0.09 + ph * 0.7) * amp * sil_soft).astype(np.int32)
    sy = np.clip(np.arange(h)[:, None] + dy, 0, h - 1)
    sx = np.clip(np.arange(w)[None, :] + dx, 0, w - 1)
    warped = rgb[sy, sx]
    out = rgb * (1.0 - sil_soft[..., None] * 0.72) + warped * (sil_soft[..., None] * 0.72)
    # Whisper-soft muted raw-umber dry-brush contact tint (zero heavy cartoon black outline!)
    dry_mask = sil_soft * np.clip(0.55 + 0.45 * np.sin(xx * 0.31 + yy * 0.27 + ph), 0.0, 1.0)
    umber_darken = dry_mask * (0.11 * s)
    raw_umber = np.array([0.11, 0.085, 0.068], dtype=np.float32)
    return out * (1.0 - umber_darken[..., None]) + raw_umber * umber_darken[..., None]


def _render_3band_atmosphere(
    rgb: np.ndarray,
    z_m: np.ndarray,
    *,
    mode: str = "dust_motes",
    step_t: float = 0.0,
    beam_mask: np.ndarray | None = None,
    seed: int = 35,
) -> np.ndarray:
    """Render deterministic near/mid/far depth-occluded painted motes or slanted rain streaks stepped on twos ($0.00 CPU)."""
    if mode not in ("dust_motes", "rain_streaks"):
        return rgb
    h, w = rgb.shape[:2]
    rng = np.random.default_rng(int(seed) * 1009 + 73)
    out = rgb.copy()
    scale = max(0.35, min(h, w) / 1080.0)

    if mode == "dust_motes":
        # 3 depth bands: near (z<1.8m, larger dark/warm drifting flecks), mid (1.8-5.5m, beam-lit ochre motes), far (>5.5m, faint flecks)
        specs = [
            (8, 0.6, 1.7, max(2, int(round(3.6 * scale))), 0.13, (0.68, 0.56, 0.40), 0.16),
            (28, 1.8, 5.2, max(1, int(round(2.2 * scale))), 0.24, (0.86, 0.72, 0.48), 0.09),
            (18, 5.2, 10.5, max(1, int(round(1.4 * scale))), 0.10, (0.62, 0.66, 0.74), 0.04),
        ]
        for count, z_lo, z_hi, rad, base_op, col, spd in specs:
            x0 = rng.uniform(0.03, 0.97, size=count)
            y0 = rng.uniform(0.05, 0.95, size=count)
            zp = rng.uniform(z_lo, z_hi, size=count)
            vx = rng.uniform(-0.04, 0.06, size=count) * (1.0 + spd * 4.0)
            vy = rng.uniform(-0.08, -0.02, size=count) * (1.0 + spd * 3.0)
            ph = rng.uniform(0.0, math.tau, size=count)
            c_arr = np.array(col, dtype=np.float32)
            for i in range(count):
                px = int(round(((x0[i] + vx[i] * step_t + 0.014 * math.sin(step_t * 4.2 + ph[i])) % 1.0) * (w - 1)))
                py = int(round(((y0[i] + vy[i] * step_t) % 1.0) * (h - 1)))
                y1, y2 = max(0, py - rad), min(h, py + rad + 1)
                x1, x2 = max(0, px - rad), min(w, px + rad + 1)
                if y2 <= y1 or x2 <= x1:
                    continue
                yy_p, xx_p = np.mgrid[y1:y2, x1:x2]
                r2 = ((yy_p - py) ** 2 + (xx_p - px) ** 2) / max(1.0, float(rad * rad))
                dot = np.clip(1.0 - r2, 0.0, 1.0) ** 1.6
                # Strict 16-bit depth occlusion: mote is ONLY visible where scene surface is behind the mote!
                vis = (z_m[y1:y2, x1:x2] > zp[i]).astype(np.float32)
                if not bool(vis.any()):
                    continue
                b_boost = 1.0
                if beam_mask is not None and z_lo >= 1.7:
                    b_boost = 0.45 + 1.35 * float(beam_mask[py, px])
                alpha = np.clip(dot * vis * base_op * b_boost, 0.0, 0.48)[..., None]
                out[y1:y2, x1:x2] = out[y1:y2, x1:x2] * (1.0 - alpha) + c_arr * alpha
    else:  # rain_streaks — painterly angled gouache rain slashes across 3 depth bands!
        specs_r = [
            (12, 0.5, 1.8, max(8, int(round(36 * scale))), 0.14, (0.58, 0.64, 0.72), 1.45),
            (32, 1.8, 5.5, max(6, int(round(22 * scale))), 0.22, (0.72, 0.76, 0.80), 1.05),
            (28, 5.5, 11.0, max(4, int(round(12 * scale))), 0.13, (0.52, 0.59, 0.68), 0.70),
        ]
        for count, z_lo, z_hi, slen, base_op, col, spd in specs_r:
            x0 = rng.uniform(0.0, 1.0, size=count)
            y0 = rng.uniform(0.0, 1.0, size=count)
            zp = rng.uniform(z_lo, z_hi, size=count)
            c_arr = np.array(col, dtype=np.float32)
            for i in range(count):
                cx = ((x0[i] - 0.18 * spd * step_t) % 1.0) * (w - 1)
                cy = ((y0[i] + 1.15 * spd * step_t) % 1.0) * (h - 1)
                for s_i in range(slen):
                    u_s = s_i / max(1, slen - 1)
                    px = int(round(cx - s_i * 0.20))
                    py = int(round(cy + s_i))
                    if 0 <= px < w and 0 <= py < h and z_m[py, px] > zp[i]:
                        taper = math.sin(math.pi * u_s)
                        b_boost = (0.55 + 1.15 * float(beam_mask[py, px])) if beam_mask is not None else 1.0
                        a = min(0.45, base_op * taper * b_boost)
                        out[py, px] = out[py, px] * (1.0 - a) + c_arr * a
    return out


def apply_painted_canvas_finish(
    frames: list[np.ndarray],
    depth_maps_m: list[np.ndarray],
    *,
    normal_maps: list[np.ndarray] | None = None,
    light_pos_xy: tuple[float, float] = (0.50, 0.56),
    breathe_strength: float = 0.14,
    brush_strength: float = 0.45,
    impasto_strength: float = 0.20,
    linen_strength: float = 0.016,
    mist_strength: float = 0.15,
    light_event: str = "hearth_breath",
    event_strength: float = 0.24,
    facet_normals: bool = True,
    edge_breakup: float = 0.26,
    step_cadence: int = 2,
    atmosphere: str = "none",
    seed: int = 35,
) -> list[np.ndarray]:
    """Finish a painted noir sequence into matte opaque gouache & dry oil on rough linen ($0.00 CPU, pure NumPy+PIL).

    v4.2 Living Brushstroke Cinema passes (all strictly non-photographic, zero-specular):
      1. Bright-Lint Outlier Despeckle + optional O(N) Flat-Bristle Gouache Kuwahara Pass.
      2. Cody Gindy Faceted Brushstroke Normals: quantizes 16-bit CG normals into flat bristle planes before relighting.
      3. Signed Light-Event Sweep (MengTo/Skills): sweeps one motivated light across faceted normals (`+warm ochre` / `-cool Prussian`).
      4. 16-Bit Depth-Silhouette Edge Breakup + Dry-Brush Contact Accents: softens hard 3D mesh boundaries organically.
      5. Split-Cadence On-Twos (15fps) Impasto Boil + 3-Band Depth-Occluded Painted Atmosphere (`dust_motes` / `rain_streaks`).
      6. Muted Bohemian Pigment Curve + Prussian-Midnight Aerial Depth Veil + Whispering Belgian-Linen Tooth.
    """
    if not frames:
        return []
    n = len(frames)
    if len(depth_maps_m) != n:
        raise ValueError(f"Length mismatch: frames={n}, depth_maps_m={len(depth_maps_m)}")
    if light_event not in ALLOWED_PAINTED_LIGHT_EVENTS:
        raise ValueError(f"Unknown light_event {light_event!r}; allowed={sorted(ALLOWED_PAINTED_LIGHT_EVENTS)}")
    if atmosphere not in ALLOWED_PAINTED_ATMOSPHERES:
        raise ValueError(f"Unknown atmosphere {atmosphere!r}; allowed={sorted(ALLOWED_PAINTED_ATMOSPHERES)}")

    h, w = frames[0].shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = xx / max(1.0, float(w - 1))
    yn = yy / max(1.0, float(h - 1))

    lx0, ly0 = float(light_pos_xy[0]), float(light_pos_xy[1])
    warm_ochre = np.array([1.08, 0.90, 0.66], dtype=np.float32)
    cool_prussian = np.array([0.84, 0.90, 1.06], dtype=np.float32)
    aerial_midnight = np.array([0.062, 0.078, 0.106], dtype=np.float32)

    # Whispering woven linen tooth (shifted subtly on twos for tactile living-canvas feel!)
    linen_tooth = _build_linen_weave(h, w, seed=seed) if linen_strength > 1e-5 else None
    rad2 = ((xn - 0.50) / 0.58) ** 2 + ((yn - 0.48) / 0.62) ** 2
    vignette = (1.0 - 0.18 * np.clip(rad2, 0.0, 1.4) / 1.4).astype(np.float32)

    brush_r = max(1, min(4, int(round(min(h, w) / 340.0))))
    cadence = max(1, int(step_cadence))

    out: list[np.ndarray] = []
    for idx in range(n):
        t = idx / max(1, n - 1)
        step_idx = idx // cadence
        step_t = min(1.0, (step_idx * cadence) / max(1, n - 1))

        rgb = frames[idx].astype(np.float32) / 255.0
        z = depth_maps_m[idx]
        if z.shape != (h, w):
            z = np.asarray(
                Image.fromarray(z.astype(np.float32), mode="F").resize((w, h), Image.Resampling.BILINEAR),
                dtype=np.float32,
            )
        nrm = normal_maps[idx] if (normal_maps is not None and idx < len(normal_maps)) else _normals_from_depth(z)
        if nrm.shape[:2] != (h, w):
            chans = [
                np.asarray(Image.fromarray(nrm[..., c], mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
                for c in range(3)
            ]
            nrm = np.stack(chans, axis=-1)
            nrm /= np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-4)

        # 0) Despeckle isolated 1-2px bright white scratch/lint artifacts in dark/midtone regions
        if min(h, w) >= 32:
            rgb = _despeckle_bright_outliers(rgb, thresh=0.085)

        # 1) Optional O(N) Flat-Bristle Gouache Kuwahara Pass
        if brush_strength > 1e-4 and min(h, w) >= 32:
            kuw = _kuwahara_gouache_pass(rgb, radius=brush_r)
            bs = float(np.clip(brush_strength, 0.0, 0.85))
            rgb = rgb * (1.0 - bs) + kuw * bs

        # 2) Cody Gindy Faceted Brushstroke Normals (flat hog-bristle normal planes for painterly lighting!)
        nrm_lit = _facet_brushstroke_normals(nrm, radius=brush_r) if (facet_normals and min(h, w) >= 32) else nrm

        # 3) Signed Light-Event Sweep or Classic Breathing Matte 3D Chiaroscuro (strictly Lambertian, specular=0.0)
        beam_mask: np.ndarray | None = None
        if light_event == "hearth_breath":
            if breathe_strength > 1e-4:
                dx, dy = lx0 - xn, ly0 - yn
                dz = np.full((h, w), 0.52, dtype=np.float32)
                ln = np.maximum(np.sqrt(dx * dx + dy * dy + dz * dz), 1e-4)
                light_falloff = np.exp(-((xn - lx0) ** 2 + (yn - ly0) ** 2) / (2.0 * 0.40 * 0.40)).astype(np.float32)
                breath = 1.0 + 0.14 * math.sin(math.tau * step_t * 2.1 + 0.4) + 0.08 * math.cos(math.tau * step_t * 3.7)
                ndotl = np.clip(nrm_lit[..., 0] * (dx / ln) + nrm_lit[..., 1] * (dy / ln) + nrm_lit[..., 2] * (dz / ln), 0.0, 1.0)
                warm_gain = ndotl * light_falloff * float(breathe_strength) * float(breath)
                shadow_cool = (1.0 - ndotl) * (1.0 - 0.55 * light_falloff) * (float(breathe_strength) * 0.45)
                rgb = rgb * (1.0 + warm_gain[..., None] * warm_ochre)
                rgb = rgb * (1.0 - shadow_cool[..., None] * (1.0 - cool_prussian * 0.72))
                beam_mask = light_falloff
        else:
            ev = float(np.clip(event_strength, 0.0, 0.65))
            if ev > 1e-4:
                if light_event == "passing_lantern":
                    lx_e = -0.15 + 1.30 * t
                    ly_e = 0.42 + 0.08 * math.sin(math.pi * t)
                    lcol_p = warm_ochre
                    beam_mask = np.exp(-((xn - lx_e) ** 2 / (2.0 * 0.34 * 0.34) + (yn - ly_e) ** 2 / (2.0 * 0.46 * 0.46))).astype(np.float32)
                elif light_event == "lighthouse_sweep":
                    lx_e = -0.25 + 1.50 * t
                    ly_e = 0.28 + 0.18 * t
                    lcol_p = np.array([1.10, 0.96, 0.74], dtype=np.float32)
                    diag = (xn - lx_e) * 0.88 - (yn - ly_e) * 0.46
                    beam_mask = np.exp(-(diag * diag) / (2.0 * 0.17 * 0.17)).astype(np.float32)
                elif light_event == "storm_flash":
                    lx_e, ly_e = 0.68, 0.18
                    lcol_p = np.array([0.84, 0.92, 1.08], dtype=np.float32)
                    pulse = math.exp(-((t - 0.36) / 0.055) ** 2) + 0.60 * math.exp(-((t - 0.47) / 0.040) ** 2)
                    beam_mask = (np.clip(1.15 - 0.65 * yn, 0.15, 1.0) * float(pulse)).astype(np.float32)
                else:  # venetian_drift
                    lx_e = 0.15 + 0.70 * t
                    ly_e = 0.30
                    lcol_p = warm_ochre
                    slats = 0.5 + 0.5 * np.sin((xn * 3.8 + yn * 2.2 - t * 2.1) * math.tau)
                    beam_mask = (np.clip(slats, 0.0, 1.0) ** 1.3 * np.exp(-((yn - 0.45) ** 2) / 0.36)).astype(np.float32)
                dx, dy = lx_e - xn, ly_e - yn
                dz = np.full((h, w), 0.48, dtype=np.float32)
                ln = np.maximum(np.sqrt(dx * dx + dy * dy + dz * dz), 1e-4)
                ndotl_ev = np.clip(nrm_lit[..., 0] * (dx / ln) + nrm_lit[..., 1] * (dy / ln) + nrm_lit[..., 2] * (dz / ln), 0.0, 1.0)
                ndotl_base = np.clip(nrm_lit[..., 2], 0.0, 1.0)
                # Signed color difference (MengTo/Skills): facing facets catch warm bounce (+), turned facets deepen (-)!
                signed = (ndotl_ev - 0.52 * ndotl_base) * (0.35 + 0.65 * beam_mask)
                pos_l = np.clip(signed, 0.0, 1.0) * ev
                neg_l = np.clip(-signed, 0.0, 1.0) * (ev * 0.55)
                rgb = rgb * (1.0 + pos_l[..., None] * lcol_p)
                rgb = rgb * (1.0 - neg_l[..., None] * (1.0 - cool_prussian * 0.68))

        # 4) 16-Bit Depth-Silhouette Edge Breakup + Dry-Brush Contact Marks
        if edge_breakup > 1e-4 and min(h, w) >= 32:
            rgb = _apply_depth_silhouette_breakup(rgb, z, strength=edge_breakup, step_phase=step_idx, seed=seed, yy=yy, xx=xx)

        # 5) 3D-Surface-Locked Impasto Micro-Relief (stepped subtle boil on twos!)
        if impasto_strength > 1e-4:
            lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
            gy, gx = np.gradient(lum)
            ang_b = 0.78 + 0.10 * math.sin(step_idx * 1.13 + seed)
            ridge = np.clip(math.cos(ang_b) * gx - math.sin(ang_b) * gy, -0.16, 0.16)
            nz_weight = 0.35 + 0.65 * np.clip(nrm_lit[..., 2], 0.0, 1.0)
            mid_weight = np.clip(4.0 * lum * (1.0 - lum), 0.12, 1.0)
            rgb = rgb + (ridge * nz_weight * mid_weight * float(impasto_strength))[..., None]

        # 6) Muted Bohemian Pigment Restraint + Deep Noir Matte Gouache Curve + Aerial Depth Veil
        rgb = np.clip(rgb, 0.0, 1.0)
        excess_b = np.clip(rgb[..., 2] - np.maximum(rgb[..., 0], rgb[..., 1]), 0.0, 1.0)
        rgb[..., 2] -= excess_b * 0.54
        rgb[..., 0] += excess_b * 0.12
        rgb[..., 1] += excess_b * 0.14
        lum2 = (0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2])[..., None]
        rgb = lum2 + (rgb - lum2) * 0.80
        rgb = 0.024 + 0.820 * np.power(np.clip(rgb, 0.0, 1.0), 1.18)

        if mist_strength > 1e-4:
            far_veil = np.clip((z - 3.6) / 5.5, 0.0, 1.0) * float(mist_strength)
            rgb = rgb * (1.0 - far_veil[..., None]) + aerial_midnight * far_veil[..., None]

        # 7) 3-Band Depth-Occluded Painted Atmosphere stepped on twos (15fps inside 30fps smooth camera!)
        if atmosphere != "none" and min(h, w) >= 32:
            rgb = _render_3band_atmosphere(rgb, z, mode=atmosphere, step_t=step_t, beam_mask=beam_mask, seed=seed)

        # 8) Whispering Belgian-Linen Canvas Tooth (subtle on-twos phase micro-shift) + Hopper Vignette
        rgb = rgb * vignette[..., None]
        if linen_tooth is not None:
            lt = np.roll(linen_tooth, shift=(step_idx % 2, (step_idx // 2) % 2), axis=(0, 1)) if cadence > 1 else linen_tooth
            lum3 = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
            tooth_w = 0.35 + 0.65 * np.clip(lum3, 0.0, 1.0)
            rgb = rgb + (lt * tooth_w * float(linen_strength))[..., None]

        out.append(np.clip(rgb * 255.0, 0.0, 255.0).round().astype(np.uint8))
    return out



