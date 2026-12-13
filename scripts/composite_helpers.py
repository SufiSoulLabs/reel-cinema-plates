#!/usr/bin/env python3
"""Reusable Reel compositing helpers: full-bleed-to-framed-plate morphs, contact shadows,
frame-accurate FFmpeg BT.709 30fps stream checks, and visual contact-strip extraction."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = 1080, 1920, 30


def ease_in_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 4.0 * x * x * x if x < 0.5 else 1.0 - ((-2.0 * x + 2.0) ** 3) / 2.0


def make_paper_aperture_overlay(
    bg_rgba: Image.Image,
    aperture: tuple[int, int, int, int],
    *,
    shadow_alpha: int = 72,
    border_width: int = 3,
    border_color: tuple[int, int, int, int] = (24, 26, 30, 255),
) -> Image.Image:
    """Punch an alpha window for a framed moving cinema plate and paint a soft tactile contact shadow + ink frame."""
    x, y, w, h = aperture
    sh = Image.new("RGBA", bg_rgba.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([x + 6, y + 10, x + w + 10, y + h + 14], fill=(20, 18, 15, shadow_alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=14))
    out = Image.alpha_composite(bg_rgba.convert("RGBA"), sh)
    arr = np.asarray(out).copy()
    arr[y : y + h, x : x + w, 3] = 0
    res = Image.fromarray(arr, mode="RGBA")
    if border_width > 0:
        ImageDraw.Draw(res).rectangle(
            [x - border_width, y - border_width, x + w + border_width, y + h + border_width],
            outline=border_color,
            width=border_width,
        )
    return res


def render_fullbleed_to_frame_morph(
    src_mp4: Path,
    out_mp4: Path,
    *,
    target_box: tuple[int, int, int, int],
    hold_full_frames: int = 5,
    morph_frames: int = 10,
    total_out_frames: int = 60,
    slow_factor: float = 1.5,
    bg_rgb: tuple[int, int, int] = (247, 243, 234),
) -> Path:
    """Smoothly shrink a live full-bleed 1080x1920 clip into a framed safe-zone aperture with zero hard cut."""
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(src_mp4), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    )
    fb = W * H * 3
    frames = [np.frombuffer(raw[i * fb : (i + 1) * fb], dtype=np.uint8).reshape(H, W, 3) for i in range(len(raw) // fb)]
    if not frames:
        raise RuntimeError(f"Empty video: {src_mp4}")

    tx, ty, tw, th = target_box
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
    for k in range(total_out_frames):
        im = Image.fromarray(frames[min(len(frames) - 1, int(round(k / max(0.25, slow_factor))))])
        if k < hold_full_frames:
            out_im = im
        elif k < hold_full_frames + morph_frames:
            u = ease_in_out_cubic((k - hold_full_frames + 1) / float(max(1, morph_frames)))
            cx, cy = int(round(tx * u)), int(round(ty * u))
            cw, ch = max(16, int(round(W + (tw - W) * u))), max(16, int(round(H + (th - H) * u)))
            sc = max(cw / W, ch / H)
            rw, rh = int(round(W * sc)), int(round(H * sc))
            rs = im.resize((rw, rh), Image.Resampling.LANCZOS)
            crop = rs.crop(((rw - cw) // 2, int(round((rh - ch) * 0.48)), (rw - cw) // 2 + cw, int(round((rh - ch) * 0.48)) + ch))
            canvas = Image.new("RGB", (W, H), bg_rgb)
            canvas.paste(crop, (cx, cy))
            out_im = canvas
        else:
            u_z = (k - hold_full_frames - morph_frames) / max(1.0, float(total_out_frames - hold_full_frames - morph_frames))
            sc = max(tw / W, th / H) * (1.0 + 0.035 * u_z)
            rw, rh = int(round(W * sc)), int(round(H * sc))
            rs = im.resize((rw, rh), Image.Resampling.LANCZOS)
            x0, y0 = (rw - tw) // 2, int(round((rh - th) * 0.48))
            canvas = Image.new("RGB", (W, H), bg_rgb)
            canvas.paste(rs.crop((x0, y0, x0 + tw, y0 + th)), (tx, ty))
            out_im = canvas
        proc.stdin.write(out_im.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"FFmpeg morph encode failed: {out_mp4}")
    return out_mp4


def extract_contact_strip(mp4_path: Path, out_png: Path, *, count: int = 6, cols: int | None = None) -> Path:
    """Extract an evenly spaced visual inspection strip from any MP4."""
    info = probe_reel_mp4(mp4_path)
    dur = max(0.1, float(info["duration"]))
    n_cols = cols or count
    n_rows = (count + n_cols - 1) // n_cols
    strip = Image.new("RGB", (360 * n_cols, 640 * n_rows), (10, 12, 16))
    with tempfile.TemporaryDirectory() as td:
        for idx in range(count):
            t = (idx / max(1, count - 1)) * max(0.0, dur - 0.15)
            png = Path(td) / f"f_{idx}.png"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(mp4_path), "-vframes", "1", str(png)], check=True)
            if not png.is_file():
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-sseof", "-0.12", "-i", str(mp4_path), "-vframes", "1", str(png)], check=True)
            r, c = divmod(idx, n_cols)
            strip.paste(Image.open(png).resize((360, 640), Image.Resampling.LANCZOS), (c * 360, r * 640))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    strip.save(str(out_png))
    return out_png


def probe_reel_mp4(mp4_path: Path) -> dict[str, Any]:
    """Verify Reel stream integrity (width, height, CFR fps, color_space, duration)."""
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,color_space",
            "-show_entries", "format=duration",
            "-of", "json", str(mp4_path),
        ],
        text=True,
    )
    data = json.loads(out)
    st = data["streams"][0]
    return {
        "codec": st.get("codec_name"),
        "width": int(st["width"]),
        "height": int(st["height"]),
        "r_frame_rate": st.get("r_frame_rate"),
        "avg_frame_rate": st.get("avg_frame_rate"),
        "color_space": st.get("color_space"),
        "duration": float(data["format"]["duration"]),
    }
