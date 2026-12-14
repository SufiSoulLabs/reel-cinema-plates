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
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def load_rig_depth_meters(
    rig_dir: Path,
    mist_start: float,
    mist_depth: float,
    target_n: int,
    target_size: tuple[int, int],
) -> list[np.ndarray]:
    """Load Blender raw `depth_*.png` (inverted linear Mist) into exact meter Z-maps for `target_n` frames."""
    files = sorted(glob.glob(str(rig_dir / "depth_*.png")))
    if not files:
        raise FileNotFoundError(f"No depth_*.png found in {rig_dir}")
    w, h = int(target_size[0]), int(target_size[1])
    raw_z: list[np.ndarray] = []
    for f in files:
        arr = np.asarray(Image.open(f).convert("L"), dtype=np.float32) / 255.0
        inv_lin = np.power(np.clip(arr, 0.0, 1.0), 2.2)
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
    """Load Blender analytical `normal_*.png` ([0,255] -> [-1,1] unit normals) interpolated to `target_n` frames."""
    files = sorted(glob.glob(str(rig_dir / "normal_*.png")))
    if not files:
        raise FileNotFoundError(f"No normal_*.png found in {rig_dir}")
    w, h = int(target_size[0]), int(target_size[1])
    raw_n: list[np.ndarray] = []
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

