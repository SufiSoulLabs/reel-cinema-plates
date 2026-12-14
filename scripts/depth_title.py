#!/usr/bin/env python3
"""Render TRUE 3D Depth-Occluded + Optical-Bokeh Title Fly-Through ($0.00 local CPU).

Projects high-resolution typography physically inside any Blender camera rig using the exact
analytical camera matrix from scripts/blender_rigs.py, occludes it pixel-for-pixel behind
foreground geometry via Blender's linear Mist Z-depth pass, and applies shallow-DOF bokeh
softening as the lens flies past the title plane.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.blender_rigs import RIG_CONFIGS, _read_depth_png_linear, eval_rig_camera, eval_rig_lens

W, H, FPS = 1080, 1920, 30


def find_perspective_coeffs(src_pts: list[tuple[float, float]], dst_pts: list[tuple[float, float]]) -> list[float]:
    """Solve 8-DOF homography mapping dst (output screen) -> src (title texture) for PIL Image.transform."""
    matrix = []
    for (sx, sy), (dx, dy) in zip(src_pts, dst_pts):
        matrix.append([dx, dy, 1.0, 0.0, 0.0, 0.0, -sx * dx, -sx * dy])
        matrix.append([0.0, 0.0, 0.0, dx, dy, 1.0, -sy * dx, -sy * dy])
    a = np.array(matrix, dtype=np.float64)
    b = np.array([v for pt in src_pts for v in pt], dtype=np.float64)
    return np.linalg.solve(a, b).tolist()


def read_mp4_rgb_frames(mp4_path: Path, w: int = W, h: int = H) -> list[np.ndarray]:
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(mp4_path), "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    )
    fb = w * h * 3
    return [np.frombuffer(raw[i * fb : (i + 1) * fb], dtype=np.uint8).reshape(h, w, 3) for i in range(len(raw) // fb)]


def _load_font(path: Path | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if path and path.is_file():
        return ImageFont.truetype(str(path), size)
    for fallback in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if Path(fallback).is_file():
            return ImageFont.truetype(fallback, size)
    return ImageFont.load_default()


def make_title_texture(
    *,
    eyebrow: str,
    line1: str,
    line2: str,
    mono_font: Path | None = None,
    serif_font: Path | None = None,
    italic_font: Path | None = None,
    accent_rgb: tuple[int, int, int] = (242, 197, 107),
    primary_rgb: tuple[int, int, int] = (252, 248, 240),
) -> Image.Image:
    """Create a 1600x760 transparent editorial 3D title card with soft shadow backing."""
    tw, th = 1600, 760
    tex = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    f_mono = _load_font(mono_font, 52)
    f_serif = _load_font(serif_font, 248)
    f_italic = _load_font(italic_font or serif_font, 238)

    shadow = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    if eyebrow:
        sd.text((tw // 2, 118), eyebrow, font=f_mono, fill=(10, 8, 6, 210), anchor="mm")
    sd.text((tw // 2, 316), line1, font=f_serif, fill=(10, 8, 6, 225), anchor="mm")
    if line2:
        sd.text((tw // 2, 540), line2, font=f_italic, fill=(10, 8, 6, 225), anchor="mm")
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))
    tex = Image.alpha_composite(tex, shadow)

    draw = ImageDraw.Draw(tex)
    if eyebrow:
        draw.text((tw // 2, 114), eyebrow, font=f_mono, fill=(*accent_rgb, 255), anchor="mm")
        draw.rectangle([tw // 2 - 220, 168, tw // 2 + 220, 174], fill=(*accent_rgb, 235))
    draw.text((tw // 2, 312), line1, font=f_serif, fill=(*primary_rgb, 255), anchor="mm")
    if line2:
        draw.text((tw // 2, 536), line2, font=f_italic, fill=(*accent_rgb, 255), anchor="mm")
    return tex


def render_3d_occluded_title(
    plate_mp4: Path,
    depth_dir: Path,
    out_mp4: Path,
    *,
    rig_name: str = "window_dive",
    eyebrow: str = "",
    line1: str = "TITLE",
    line2: str = "",
    plane_pos: tuple[float, float, float] = (0.0, 0.58, 1.56),
    plane_half_size: tuple[float, float] = (1.06, 0.50),
    mono_font: Path | None = None,
    serif_font: Path | None = None,
    italic_font: Path | None = None,
    out_strip: Path | None = None,
) -> Path:
    """Composite a 3D depth-occluded + optical-bokeh title onto a 1080x1920@30fps cinema plate."""
    cfg = RIG_CONFIGS[rig_name]
    f_px = (float(cfg["lens"]) / 36.0) * H
    cx, cy = W * 0.5, H * 0.5
    mist_start, mist_depth = float(cfg["mist_start"]), float(cfg["mist_depth"])

    title_tex = make_title_texture(
        eyebrow=eyebrow, line1=line1, line2=line2,
        mono_font=mono_font, serif_font=serif_font, italic_font=italic_font,
    )
    tw, th = title_tex.size

    depth_files = sorted(depth_dir.glob("depth_*.png"))
    if not depth_files:
        raise FileNotFoundError(f"No depth_*.png frames in {depth_dir}")
    depth_m_frames = [
        mist_start + mist_depth * (1.0 - np.asarray(Image.fromarray(_read_depth_png_linear(p), mode="F").resize((W, H), Image.Resampling.BILINEAR), dtype=np.float32))
        for p in depth_files
    ]
    n_depth = len(depth_m_frames)

    px, py, pz = plane_pos
    hw, hh = plane_half_size
    corners_3d = [
        np.array([px - hw, py, pz + hh]),
        np.array([px + hw, py, pz + hh]),
        np.array([px + hw, py, pz - hh]),
        np.array([px - hw, py, pz - hh]),
    ]
    src_pts = [(0.0, 0.0), (float(tw), 0.0), (float(tw), float(th)), (0.0, float(th))]
    vid_frames = read_mp4_rgb_frames(plate_mp4, W, H)
    n_out = len(vid_frames)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "15", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None
    strip_targets = {int(round(i * min(n_out - 1, 56) / 5.0)) for i in range(6)}
    strip_imgs: list[Image.Image] = []

    for fi, rgb in enumerate(vid_frames):
        t = fi / max(1, n_out - 1)
        f_px = (eval_rig_lens(rig_name, t) / 36.0) * H
        pos, right, up, fwd = eval_rig_camera(rig_name, t)
        cam_dists = [float(np.dot(c - pos, fwd)) for c in corners_3d]
        min_z = min(cam_dists)
        out_rgb = rgb

        if min_z > 0.25:
            dst_pts = [
                (cx + (float(np.dot(c - pos, right)) / cz) * f_px, cy - (float(np.dot(c - pos, up)) / cz) * f_px)
                for c, cz in zip(corners_3d, cam_dists)
            ]
            coeffs = find_perspective_coeffs(src_pts, dst_pts)
            proj = title_tex.transform((W, H), Image.Transform.PERSPECTIVE, coeffs, resample=Image.Resampling.BICUBIC)
            if min_z < 1.25:
                dof_r = ((1.25 - min_z) / 1.00) ** 1.6 * 12.0
                if dof_r > 0.4:
                    proj = proj.filter(ImageFilter.GaussianBlur(radius=dof_r))
            proj_arr = np.asarray(proj, dtype=np.float32)

            df = t * (n_depth - 1)
            d0, d1 = min(n_depth - 1, int(df)), min(n_depth - 1, int(df) + 1)
            dw = df - d0
            scene_d = depth_m_frames[d0] * (1.0 - dw) + depth_m_frames[d1] * dw

            title_d = float(np.linalg.norm(np.array([px, py, pz]) - pos))
            vis = np.clip((scene_d - (title_d - 0.14)) / 0.18, 0.0, 1.0)
            pf = min(1.0, max(0.0, (min_z - 0.25) / 0.70))
            pf = pf * pf * (3.0 - 2.0 * pf)
            a3 = ((proj_arr[:, :, 3] / 255.0) * vis * pf)[:, :, None]
            out_rgb = np.clip(rgb.astype(np.float32) * (1.0 - a3) + proj_arr[:, :, :3] * a3, 0, 255).astype(np.uint8)

        proc.stdin.write(out_rgb.tobytes())
        if out_strip and fi in strip_targets:
            strip_imgs.append(Image.fromarray(out_rgb).resize((360, 640), Image.Resampling.LANCZOS))

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg encode failed for 3D occluded title")
    if out_strip and strip_imgs:
        strip = Image.new("RGB", (360 * len(strip_imgs), 640), (10, 12, 16))
        for k, im in enumerate(strip_imgs):
            strip.paste(im, (k * 360, 0))
        strip.save(str(out_strip))
    return out_mp4


def render_video_depth_title(
    plate_mp4: Path,
    out_mp4: Path,
    *,
    depth_dir: Path | None = None,
    eyebrow: str = "",
    line1: str = "TITLE",
    line2: str = "",
    depth_cutoff: float = 0.52,
    softness: float = 0.08,
    y_frac: float = 0.36,
    scale_frac: float = 0.78,
    parallax_px: float = 16.0,
    bokeh_radius: float = 0.0,
    fade_in_s: float = 0.45,
    fade_out_s: float = 0.45,
    accent_rgb: tuple[int, int, int] = (242, 197, 107),
    primary_rgb: tuple[int, int, int] = (252, 248, 240),
    mono_font: Path | None = None,
    serif_font: Path | None = None,
    italic_font: Path | None = None,
    out_strip: Path | None = None,
    infer_size: int = 392,
    sample_stride: int = 2,
) -> Path:
    """Composite a 3D depth-occluded title behind foreground subjects on ANY video ($0.00 local CPU).

    Uses Apache-2.0 Depth-Anything-V2-Small ONNX normalized depth maps (1=near foreground, 0=far background):
    pixels with depth > depth_cutoff physically occlude the typography; pixels behind depth_cutoff reveal it.
    """
    if depth_dir is None:
        depth_dir = out_mp4.parent / f"_vdepth_{plate_mp4.stem}"

    depth_files = sorted(depth_dir.glob("vdepth_*.png")) or sorted(depth_dir.glob("depth_*.png"))
    if not depth_files:
        from scripts.video_depth import extract_video_depth_maps
        depth_files = extract_video_depth_maps(
            plate_mp4, depth_dir, infer_size=infer_size, sample_stride=sample_stride,
        )

    title_tex = make_title_texture(
        eyebrow=eyebrow, line1=line1, line2=line2,
        mono_font=mono_font, serif_font=serif_font, italic_font=italic_font,
        accent_rgb=accent_rgb, primary_rgb=primary_rgb,
    )
    if bokeh_radius > 0.1:
        title_tex = title_tex.filter(ImageFilter.GaussianBlur(radius=float(bokeh_radius)))

    depth_frames = [
        np.asarray(
            Image.fromarray(
                _read_depth_png_linear(p) if p.name.startswith("depth_")
                else np.asarray(Image.open(p).convert("L"), dtype=np.float32) / 255.0,
                mode="F",
            ).resize((W, H), Image.Resampling.BILINEAR),
            dtype=np.float32,
        )
        for p in depth_files
    ]
    n_depth = len(depth_frames)
    vid_frames = read_mp4_rgb_frames(plate_mp4, W, H)
    n_out = len(vid_frames)
    if n_out == 0:
        raise RuntimeError(f"No frames decoded from {plate_mp4}")

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "15", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None

    strip_targets = {int(round(i * max(0, n_out - 1) / 5.0)) for i in range(6)}
    strip_imgs: list[Image.Image] = []
    soft = max(1e-3, float(softness))
    tw0, th0 = title_tex.size
    fade_in_f = max(1.0, fade_in_s * FPS)
    fade_out_f = max(1.0, fade_out_s * FPS)

    for fi, rgb in enumerate(vid_frames):
        u = fi / max(1, n_out - 1)
        # Subtle breathing scale + parallax drift locked to the background plane
        s = float(scale_frac) * (1.0 + 0.032 * u)
        rw = max(64, int(round(W * s)))
        rh = max(32, int(round(rw * (th0 / float(tw0)))))
        scaled = title_tex.resize((rw, rh), Image.Resampling.BICUBIC)

        canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dx = int(round((u - 0.5) * float(parallax_px)))
        x0 = (W - rw) // 2 + dx
        y0 = int(round(H * float(y_frac))) - rh // 2
        canvas.paste(scaled, (x0, y0), scaled)
        proj_arr = np.asarray(canvas, dtype=np.float32)

        df = u * (n_depth - 1)
        d0, d1 = min(n_depth - 1, int(df)), min(n_depth - 1, int(df) + 1)
        dw = df - d0
        scene_d = depth_frames[d0] * (1.0 - dw) + depth_frames[d1] * dw

        # Depth-Anything-V2 convention: 1.0 = near foreground, 0.0 = far background.
        # Foreground (scene_d > depth_cutoff) occludes the title -> vis approaches 0.
        vis = np.clip((float(depth_cutoff) - scene_d) / soft + 0.5, 0.0, 1.0)

        env_in = min(1.0, fi / fade_in_f) if fade_in_s > 0 else 1.0
        env_out = min(1.0, max(0, n_out - 1 - fi) / fade_out_f) if fade_out_s > 0 else 1.0
        env = env_in * env_out
        env = env * env * (3.0 - 2.0 * env)

        a3 = ((proj_arr[:, :, 3] / 255.0) * vis * env)[:, :, None]
        out_rgb = np.clip(rgb.astype(np.float32) * (1.0 - a3) + proj_arr[:, :, :3] * a3, 0, 255).astype(np.uint8)
        proc.stdin.write(out_rgb.tobytes())

        if out_strip and fi in strip_targets:
            strip_imgs.append(Image.fromarray(out_rgb).resize((360, 640), Image.Resampling.LANCZOS))

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg encode failed for video_depth occluded title")
    if out_strip and strip_imgs:
        strip = Image.new("RGB", (360 * len(strip_imgs), 640), (10, 12, 16))
        for k, im in enumerate(strip_imgs):
            strip.paste(im, (k * 360, 0))
        strip.save(str(out_strip))
    return out_mp4


def main() -> int:
    ap = argparse.ArgumentParser(description="Render $0.00 3D depth-occluded optical-bokeh title onto a cinema plate.")
    ap.add_argument("--mode", choices=("blender_rig", "video_depth"), default="blender_rig")
    ap.add_argument("--plate", type=Path, required=True)
    ap.add_argument("--depth-dir", type=Path, default=None)
    ap.add_argument("--out-mp4", type=Path, required=True)
    ap.add_argument("--out-strip", type=Path, default=None)
    ap.add_argument("--rig", default="window_dive")
    ap.add_argument("--depth-cutoff", type=float, default=0.52)
    ap.add_argument("--softness", type=float, default=0.08)
    ap.add_argument("--y-frac", type=float, default=0.36)
    ap.add_argument("--scale-frac", type=float, default=0.78)
    ap.add_argument("--eyebrow", default="")
    ap.add_argument("--line1", required=True)
    ap.add_argument("--line2", default="")
    ap.add_argument("--mono-font", type=Path, default=None)
    ap.add_argument("--serif-font", type=Path, default=None)
    ap.add_argument("--italic-font", type=Path, default=None)
    args = ap.parse_args()
    if args.mode == "video_depth":
        render_video_depth_title(
            args.plate, args.out_mp4, depth_dir=args.depth_dir,
            eyebrow=args.eyebrow, line1=args.line1, line2=args.line2,
            depth_cutoff=args.depth_cutoff, softness=args.softness,
            y_frac=args.y_frac, scale_frac=args.scale_frac,
            mono_font=args.mono_font, serif_font=args.serif_font, italic_font=args.italic_font,
            out_strip=args.out_strip,
        )
    else:
        if args.depth_dir is None:
            ap.error("--depth-dir is required when --mode=blender_rig")
        render_3d_occluded_title(
            args.plate, args.depth_dir, args.out_mp4,
            rig_name=args.rig, eyebrow=args.eyebrow, line1=args.line1, line2=args.line2,
            mono_font=args.mono_font, serif_font=args.serif_font, italic_font=args.italic_font,
            out_strip=args.out_strip,
        )
    print(f"DEPTH_TITLE_OK ({args.mode}): {args.out_mp4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
