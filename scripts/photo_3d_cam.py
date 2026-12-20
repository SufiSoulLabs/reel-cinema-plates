#!/usr/bin/env python3
"""Universal Single-Photo-to-3D Impossible Camera Engine ($0.00 CPU, 0.00 GB new weights).

Lifts ANY single 10/10 photorealistic still into metric 3D via cached Apache-2.0 Depth-Anything-V2-Small,
flags depth-discontinuity silhouettes (preventing foreground rubber-smearing), re-projects via vectorized
NumPy Z-buffer splatting along 5 impossible cinema camera curves, and emits VACE-ready
(warped_rgb.mp4, disocclusion_mask.mp4) + exact per-frame meter Z-maps for cinema_optics.py.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageFilter, ImageOps

ALLOWED_PHOTO_RIGS = frozenset({
    "dolly_push_3d",
    "parallax_orbit_35",
    "vertigo_warp_3d",
    "crane_plunge_3d",
    "whip_surge_3d",
})


def _estimate_depth_and_sky_meters(
    rgb_u8: np.ndarray,
    *,
    depth_range_m: tuple[float, float] = (1.3, 8.5),
    depth_override: np.ndarray | None = None,
    sky_mask_override: np.ndarray | None = None,
    depth_backend: str = "da3",
) -> tuple[np.ndarray, np.ndarray]:
    """Estimate smooth metric depth Z (meters) + boolean sky mask from a single painting ($0.00 CPU).

    Uses Apache-2.0 `Depth-Anything-3 Mono Large` (with baked sky segmentation) by default,
    falling back to `Depth-Anything-V2-Small` cleanly if offline. Clamps detected sky pixels to `z_far`
    so painted skies never tear or warp against foreground rooflines or masts during 3D dollies.
    """
    h, w = rgb_u8.shape[:2]
    if depth_override is not None:
        d = np.asarray(depth_override, dtype=np.float32)
        if d.shape != (h, w):
            d = np.asarray(Image.fromarray(d, mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
        sky_mask = (
            np.asarray(sky_mask_override, dtype=bool)
            if sky_mask_override is not None
            else np.zeros((h, w), dtype=bool)
        )
        if sky_mask.shape != (h, w):
            sky_mask = np.asarray(
                Image.fromarray(sky_mask.astype(np.uint8) * 255, mode="L").resize((w, h), Image.Resampling.NEAREST),
                dtype=np.uint8,
            ) > 127
        fg = ~sky_mask
        vals = d[fg] if bool(fg.any()) else d.ravel()
        lo, hi = float(np.percentile(vals, 2.0)), float(np.percentile(vals, 98.0))
        norm = np.clip((d - lo) / max(1e-5, hi - lo), 0.0, 1.0)
    else:
        from scripts.video_depth import predict_depth_and_sky

        inv_d, sky_mask = predict_depth_and_sky(rgb_u8, backend=depth_backend)
        fg = ~sky_mask
        vals = inv_d[fg] if bool(fg.any()) else inv_d.ravel()
        lo, hi = float(np.percentile(vals, 2.0)), float(np.percentile(vals, 98.0))
        norm = np.clip((inv_d - lo) / max(1e-5, hi - lo), 0.0, 1.0)
    if bool(sky_mask.any()):
        norm = np.where(sky_mask, 0.0, norm)
    # Map normalized nearness [0=far/sky, 1=near] to inverse-linear metric depth in meters
    z_near, z_far = float(depth_range_m[0]), float(depth_range_m[1])
    inv_z = (1.0 / z_far) + norm * ((1.0 / z_near) - (1.0 / z_far))
    z_m = (1.0 / np.maximum(inv_z, 1e-4)).astype(np.float32)
    if bool(sky_mask.any()):
        z_m[sky_mask] = z_far
    return z_m, sky_mask


def _estimate_depth_meters(
    rgb_u8: np.ndarray,
    *,
    depth_range_m: tuple[float, float] = (1.3, 8.5),
    depth_override: np.ndarray | None = None,
    depth_backend: str = "v2_small",
) -> np.ndarray:
    """Estimate smooth metric depth Z (meters) from a single RGB image (backwards-compatible wrapper)."""
    z_m, _ = _estimate_depth_and_sky_meters(
        rgb_u8,
        depth_range_m=depth_range_m,
        depth_override=depth_override,
        depth_backend=depth_backend,
    )
    return z_m


def eval_photo_rig_pose(
    preset: str,
    t: float,
    *,
    pivot_z: float = 3.0,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Return (cam_translation_m, cam_euler_rad [pitch, yaw, roll], focal_scale) at t in [0, 1].

    Camera coordinates: +X right, +Y down, +Z forward into the scene.
    """
    if preset not in ALLOWED_PHOTO_RIGS:
        raise ValueError(f"Unknown photo_rig {preset!r}; allowed={sorted(ALLOWED_PHOTO_RIGS)}")
    tc = max(0.0, min(1.0, float(t)))
    s = tc * tc * (3.0 - 2.0 * tc)

    if preset == "dolly_push_3d":
        pos = np.array([0.08 * math.sin(math.pi * s), -0.05 * s, 0.34 * pivot_z * s], dtype=np.float64)
        rot = np.array([math.radians(1.5 * s), math.radians(-2.5 * math.sin(math.pi * s)), math.radians(2.8 * math.sin(math.pi * s))], dtype=np.float64)
        return pos, rot, 1.0 + 0.14 * s

    if preset == "parallax_orbit_35":
        ang = math.radians(22.0) * s
        tx = pivot_z * math.sin(ang)
        tz = pivot_z * (1.0 - math.cos(ang)) + 0.12 * pivot_z * s
        pos = np.array([tx, -0.06 * math.sin(math.pi * s), tz], dtype=np.float64)
        rot = np.array([0.0, -ang, math.radians(1.8 * math.sin(math.pi * s))], dtype=np.float64)
        return pos, rot, 1.0 + 0.05 * s

    if preset == "vertigo_warp_3d":
        # Mathematical Hitchcock Dolly-Zoom: camera pulls back while focal length scales by (pivot_z - tz) / pivot_z!
        tz = -0.58 * pivot_z * s
        dist_ratio = (pivot_z - tz) / max(0.25, pivot_z)
        return np.array([0.0, 0.0, tz], dtype=np.float64), np.zeros(3, dtype=np.float64), float(dist_ratio)

    if preset == "crane_plunge_3d":
        pos = np.array([0.14 * s, -0.30 * pivot_z * s, 0.26 * pivot_z * s], dtype=np.float64)
        pitch = math.atan2(-pos[1], max(0.5, pivot_z - pos[2]))
        rot = np.array([-pitch * 0.65, math.radians(-3.5 * s), math.radians(3.5 * math.sin(math.pi * s))], dtype=np.float64)
        return pos, rot, 1.0 + 0.12 * s

    # whip_surge_3d
    surge = tc ** 1.4
    pos = np.array([0.24 * pivot_z * s, 0.0, 0.38 * pivot_z * surge], dtype=np.float64)
    rot = np.array([0.0, math.radians(-7.5 * s), math.radians(4.5 * math.sin(math.pi * s))], dtype=np.float64)
    return pos, rot, 1.0 + 0.18 * surge


def _rot_matrix(pitch: float, yaw: float, roll: float) -> np.ndarray:
    cx, sx = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cz, sz = math.cos(roll), math.sin(roll)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    return rz @ rx @ ry


def _warp_frame_zbuffer(
    rgb_u8: np.ndarray,
    z_m: np.ndarray,
    valid_edge: np.ndarray,
    cam_pos: np.ndarray,
    cam_rot: np.ndarray,
    f_base: float,
    f_cur: float,
    *,
    hole_dilate_px: int = 6,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized 2x2 splat Z-buffer re-projection returning (warped_rgb_u8, hole_mask_u8, new_z_m)."""
    h, w = rgb_u8.shape[:2]
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)

    # Unproject pixels into 3D world points
    x3 = (xx - cx) * z_m / f_base
    y3 = (yy - cy) * z_m / f_base
    pts = np.stack([x3, y3, z_m.astype(np.float64)], axis=-1).reshape(-1, 3)

    # Transform into moving camera frame
    r_inv = _rot_matrix(*cam_rot).T
    rel = (pts - cam_pos[None, :]) @ r_inv.T
    zc = rel[:, 2]
    keep = (zc > 0.15) & valid_edge.reshape(-1)
    rel = rel[keep]
    zc = zc[keep]
    cols = rgb_u8.reshape(-1, 3)[keep]

    u = np.rint(rel[:, 0] * (f_cur / zc) + cx).astype(np.int32)
    v = np.rint(rel[:, 1] * (f_cur / zc) + cy).astype(np.int32)

    # Painter's sort far -> near so foreground cleanly occludes background without race conditions!
    order = np.argsort(-zc)
    u, v, zc, cols = u[order], v[order], zc[order], cols[order]

    out_rgb = np.full((h, w, 3), 128, dtype=np.uint8)
    out_z = np.full((h, w), float(z_m.max()), dtype=np.float32)
    filled = np.zeros((h, w), dtype=bool)

    # 2x2 splat eliminates single-pixel pinhole cracks when zooming forward
    for dv, du in ((0, 0), (0, 1), (1, 0), (1, 1)):
        uu = u + du
        vv = v + dv
        inb = (uu >= 0) & (uu < w) & (vv >= 0) & (vv < h)
        uu, vv = uu[inb], vv[inb]
        out_rgb[vv, uu] = cols[inb]
        out_z[vv, uu] = zc[inb].astype(np.float32)
        filled[vv, uu] = True

    hole = (~filled).astype(np.uint8) * 255
    if hole_dilate_px > 0 and hole.max() > 0:
        ksz = int(hole_dilate_px) * 2 + 1
        hole = np.asarray(Image.fromarray(hole, mode="L").filter(ImageFilter.MaxFilter(ksz)), dtype=np.uint8)
        out_rgb[hole > 127] = 128
    return out_rgb, hole, out_z


def _write_mp4(frames: list[np.ndarray], out_mp4: Path, fps: int = 16) -> Path:
    h, w = frames[0].shape[:2]
    is_gray = frames[0].ndim == 2
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
            "-pix_fmt", "gray" if is_gray else "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None
    for fr in frames:
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"FFmpeg encode failed for {out_mp4}")
    return out_mp4


def render_photo_3d_trajectory(
    hero_image: Path,
    out_dir: Path,
    *,
    preset: str = "dolly_push_3d",
    num_frames: int = 65,
    width: int = 480,
    height: int = 832,
    depth_range_m: tuple[float, float] = (1.3, 8.5),
    hole_dilate_px: int = 6,
    depth_override: np.ndarray | None = None,
    sky_mask_override: np.ndarray | None = None,
    depth_backend: str = "da3",
) -> dict[str, Any]:
    """Lift a single painted hero image into 3D and emit VACE-ready (warped_mp4, mask_mp4, z_maps)."""
    if preset not in ALLOWED_PHOTO_RIGS:
        raise ValueError(f"Unknown photo_rig {preset!r}; allowed={sorted(ALLOWED_PHOTO_RIGS)}")
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h = (int(width) // 16) * 16, (int(height) // 16) * 16
    n_f = ((max(5, int(num_frames)) - 1) // 4) * 4 + 1

    img = ImageOps.fit(Image.open(hero_image).convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
    rgb_u8 = np.asarray(img, dtype=np.uint8)
    z_m, sky_mask = _estimate_depth_and_sky_meters(
        rgb_u8,
        depth_range_m=depth_range_m,
        depth_override=depth_override,
        sky_mask_override=sky_mask_override,
        depth_backend=depth_backend,
    )

    # Anti-smear depth-discontinuity detector: drop stretched foreground boundary pixels while keeping sky solid
    gx = np.abs(np.diff(z_m, axis=1, prepend=z_m[:, :1]))
    gy = np.abs(np.diff(z_m, axis=0, prepend=z_m[:1, :]))
    valid_edge = ((np.maximum(gx, gy) / np.maximum(z_m, 0.25)) < 0.085) | sky_mask

    mid_z = z_m[h // 3 : (2 * h) // 3, w // 3 : (2 * w) // 3]
    mid_fg = ~sky_mask[h // 3 : (2 * h) // 3, w // 3 : (2 * w) // 3]
    pivot_z = float(np.median(mid_z[mid_fg])) if bool(mid_fg.any()) else float(np.median(mid_z))
    f_base = (28.0 / 36.0) * float(h)

    warped_frames: list[np.ndarray] = []
    mask_frames: list[np.ndarray] = []
    z_maps: list[np.ndarray] = []
    focus_dists: list[float] = []

    for i in range(n_f):
        t = i / max(1, n_f - 1)
        if i == 0:
            warped_frames.append(rgb_u8.copy())
            mask_frames.append(np.zeros((h, w), dtype=np.uint8))
            z_maps.append(z_m.copy())
            focus_dists.append(pivot_z)
            continue
        pos, rot, f_scale = eval_photo_rig_pose(preset, t, pivot_z=pivot_z)
        w_rgb, h_mask, nz = _warp_frame_zbuffer(
            rgb_u8, z_m, valid_edge, pos, rot, f_base, f_base * f_scale,
            hole_dilate_px=hole_dilate_px,
        )
        warped_frames.append(w_rgb)
        mask_frames.append(h_mask)
        z_maps.append(nz)
        focus_dists.append(max(0.4, pivot_z - float(pos[2])))

    warped_mp4 = _write_mp4(warped_frames, out_dir / f"{preset}_warped.mp4", fps=16)
    mask_mp4 = _write_mp4(mask_frames, out_dir / f"{preset}_mask.mp4", fps=16)
    np.save(out_dir / f"{preset}_z_maps.npy", np.stack(z_maps, axis=0).astype(np.float16))
    return {
        "warped_mp4": warped_mp4,
        "mask_mp4": mask_mp4,
        "z_maps_npy": out_dir / f"{preset}_z_maps.npy",
        "focus_dists_m": focus_dists,
        "pivot_z_m": pivot_z,
        "sky_frac": round(float(sky_mask.mean()), 4),
        "mean_mask_frac": float(np.mean([float((m > 127).mean()) for m in mask_frames[1:]])),
    }
