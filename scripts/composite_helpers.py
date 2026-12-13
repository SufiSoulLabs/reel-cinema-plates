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


def apply_paper_light_spill(
    paper_rgb: np.ndarray,
    plate_rgb: np.ndarray,
    target_box: tuple[int, int, int, int],
    *,
    strength: float = 0.16,
    radius: int = 42,
) -> np.ndarray:
    """Sample perimeter colors from a live cinema plate and spill soft ambient glow onto the surrounding editorial mat."""
    if strength <= 0.0:
        return paper_rgb
    x, y, w, h = target_box
    ch, cw = paper_rgb.shape[:2]
    # Work at 1/4 resolution for blazingly fast CPU Gaussian spill
    sw, sh = max(16, cw // 4), max(16, ch // 4)
    sx, sy, sw_b, sh_b = x // 4, y // 4, max(4, w // 4), max(4, h // 4)
    plate_small = np.asarray(
        Image.fromarray(plate_rgb).resize((sw_b, sh_b), Image.Resampling.BILINEAR), dtype=np.uint8
    )
    halo_src = Image.new("RGB", (sw, sh), (0, 0, 0))
    halo_src.paste(Image.fromarray(plate_small), (sx, sy))
    blur_r = max(2.0, float(radius) / 4.0)
    halo = np.asarray(
        halo_src.filter(ImageFilter.GaussianBlur(radius=blur_r)).resize((cw, ch), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    # Build smooth external-only weight (0 inside box, fades outward)
    mask_small = np.zeros((sh, sw), dtype=np.float32)
    mask_small[sy : sy + sh_b, sx : sx + sw_b] = 1.0
    spread = np.asarray(
        Image.fromarray(np.clip(mask_small * 255.0, 0, 255).astype(np.uint8))
        .filter(ImageFilter.GaussianBlur(radius=blur_r * 1.15))
        .resize((cw, ch), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    inside = np.zeros((ch, cw), dtype=np.float32)
    inside[y : y + h, x : x + w] = 1.0
    ring = np.clip(spread * (1.0 - inside) * 2.2, 0.0, 1.0) * float(strength)
    ring3 = ring[:, :, None]
    # Blend ambient glow softly onto both Daylight paper and Noir slate mats
    base = paper_rgb.astype(np.float32)
    blended = base * (1.0 - ring3) + halo * ring3 + (halo * 0.22) * ring3
    return np.clip(blended, 0, 255).astype(np.uint8)


def render_editorial_breakout_plate(
    plate_mp4: Path,
    paper_bg: Image.Image | tuple[int, int, int],
    target_box: tuple[int, int, int, int],
    out_mp4: Path,
    *,
    depth_dir: Path | None = None,
    mask_mode: str = "depth",
    depth_cutoff: float = 0.56,
    softness: float = 0.07,
    breakout_margin_px: int = 96,
    light_spill: float = 0.16,
    cast_shadow: bool = True,
    border_width: int = 3,
    border_color: tuple[int, int, int] = (22, 31, 48),
    zoom_drift: float = 0.035,
    max_frames: int | None = None,
    out_strip: Path | None = None,
) -> Path:
    """Composite a living 35mm cinema plate inside an editorial paper/noir aperture where the foreground subject
    physically breaks OUT of the frame border + casts a soft drop shadow + spills ambient light onto the mat ($0.00 CPU).
    """
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(plate_mp4), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    )
    fb = W * H * 3
    frames = [np.frombuffer(raw[i * fb : (i + 1) * fb], dtype=np.uint8).reshape(H, W, 3) for i in range(len(raw) // fb)]
    if not frames:
        raise RuntimeError(f"Empty video: {plate_mp4}")
    if max_frames is not None:
        frames = frames[: max(1, int(max_frames))]
    n_out = len(frames)

    if isinstance(paper_bg, Image.Image):
        base_paper = np.asarray(paper_bg.convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.uint8)
    else:
        base_paper = np.full((H, W, 3), paper_bg, dtype=np.uint8)

    if depth_dir is None:
        depth_dir = out_mp4.parent / f"_{mask_mode}_{plate_mp4.stem}"

    if mask_mode == "birefnet":
        mask_files = sorted(depth_dir.glob("matte_*.png"))
        if not mask_files:
            from scripts.video_depth import extract_birefnet_mattes
            mask_files = extract_birefnet_mattes(plate_mp4, depth_dir)
    else:
        mask_files = sorted(depth_dir.glob("vdepth_*.png")) or sorted(depth_dir.glob("depth_*.png"))
        if not mask_files:
            from scripts.video_depth import extract_video_depth_maps
            mask_files = extract_video_depth_maps(plate_mp4, depth_dir)

    mask_frames = [
        np.asarray(Image.open(p).convert("L"), dtype=np.float32) / 255.0
        for p in mask_files
    ]
    n_mask = len(mask_frames)

    tx, ty, tw, th = target_box
    margin = max(0, int(breakout_margin_px))
    # Expanded breakout crop region (breaks out top + left/right; anchored cleanly at bottom frame edge)
    ex0 = max(0, tx - margin // 2)
    ey0 = max(0, ty - margin)
    ex1 = min(W, tx + tw + margin // 2)
    ey1 = min(H, ty + th)
    ew, eh = ex1 - ex0, ey1 - ey0

    # Precompute static contact shadow under the framed card on the editorial mat
    card_shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(card_shadow).rectangle([tx + 8, ty + 12, tx + tw + 12, ty + th + 16], fill=(24, 18, 12, 68))
    card_shadow = card_shadow.filter(ImageFilter.GaussianBlur(radius=16))
    paper_with_shadow = np.asarray(
        Image.alpha_composite(Image.fromarray(base_paper, mode="RGB").convert("RGBA"), card_shadow).convert("RGB"),
        dtype=np.uint8,
    )

    soft = max(1e-3, float(softness))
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

    # Aperture mask inside expanded breakout coordinates
    in_box = np.zeros((eh, ew), dtype=np.float32)
    in_box[ty - ey0 : ty - ey0 + th, tx - ex0 : tx - ex0 + tw] = 1.0

    for fi, rgb in enumerate(frames):
        u = fi / max(1, n_out - 1)
        # Scale cinema plate cleanly to cover the expanded breakout region with gentle breathing zoom
        sc = max(ew / float(W), eh / float(H)) * (1.0 + float(zoom_drift) * u)
        rw, rh = max(ew, int(round(W * sc))), max(eh, int(round(H * sc)))
        x0 = (rw - ew) // 2
        y0 = int(round((rh - eh) * 0.44))

        plate_full = Image.fromarray(rgb).resize((rw, rh), Image.Resampling.LANCZOS)
        plate_exp = np.asarray(plate_full.crop((x0, y0, x0 + ew, y0 + eh)), dtype=np.uint8)
        plate_box = plate_exp[ty - ey0 : ty - ey0 + th, tx - ex0 : tx - ex0 + tw]

        # 1) Live ambient paper light spill around the card perimeter
        canvas = apply_paper_light_spill(paper_with_shadow, plate_box, target_box, strength=light_spill)

        # 2) Paint the background cinema plate inside the crisp editorial aperture + 3px ink border
        canvas[ty : ty + th, tx : tx + tw] = plate_box
        if border_width > 0:
            im_c = Image.fromarray(canvas, mode="RGB")
            ImageDraw.Draw(im_c).rectangle(
                [tx - border_width, ty - border_width, tx + tw + border_width, ty + th + border_width],
                outline=border_color,
                width=border_width,
            )
            canvas = np.asarray(im_c, dtype=np.uint8).copy()

        # 3) Sample temporally interpolated foreground mask aligned identically to plate_exp
        mf = u * (n_mask - 1)
        m0, m1 = min(n_mask - 1, int(mf)), min(n_mask - 1, int(mf) + 1)
        mw = mf - m0
        raw_m = mask_frames[m0] * (1.0 - mw) + mask_frames[m1] * mw
        m_resized = np.asarray(
            Image.fromarray(np.clip(raw_m * 255.0, 0, 255).astype(np.uint8)).resize((rw, rh), Image.Resampling.BILINEAR),
            dtype=np.float32,
        ) / 255.0
        m_exp = m_resized[y0 : y0 + eh, x0 : x0 + ew]

        fg_alpha = np.clip((m_exp - float(depth_cutoff)) / soft + 0.5, 0.0, 1.0)
        # Only breakout pixels OUTSIDE the aperture box need over-border compositing + paper cast shadow
        breakout_alpha = fg_alpha * (1.0 - in_box)
        if breakout_margin_px > 0 and float(breakout_alpha.max()) > 0.02:
            if cast_shadow:
                sh_im = Image.fromarray(np.clip(breakout_alpha * 255.0, 0, 255).astype(np.uint8)).filter(
                    ImageFilter.GaussianBlur(radius=11)
                )
                sh_arr = (np.asarray(sh_im, dtype=np.float32) / 255.0) * 0.28
                # Offset shadow down-right onto the paper mat only (never darken inside box)
                ox, oy = 10, 14
                sh_shift = np.zeros_like(sh_arr)
                sh_shift[oy:, ox:] = sh_arr[:-oy, :-ox]
                sh_paper = (sh_shift * (1.0 - in_box))[:, :, None]
                roi = canvas[ey0:ey1, ex0:ex1].astype(np.float32)
                shadow_tint = np.array([32.0, 22.0, 14.0], dtype=np.float32)
                canvas[ey0:ey1, ex0:ex1] = np.clip(roi * (1.0 - sh_paper) + shadow_tint * sh_paper, 0, 255).astype(np.uint8)

            # Composite foreground breakout cleanly over the paper border + ink frame
            a3 = breakout_alpha[:, :, None]
            roi = canvas[ey0:ey1, ex0:ex1].astype(np.float32)
            canvas[ey0:ey1, ex0:ex1] = np.clip(roi * (1.0 - a3) + plate_exp.astype(np.float32) * a3, 0, 255).astype(np.uint8)

        proc.stdin.write(canvas.tobytes())
        if out_strip and fi in strip_targets:
            strip_imgs.append(Image.fromarray(canvas).resize((360, 640), Image.Resampling.LANCZOS))

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"FFmpeg encode failed for editorial breakout plate: {out_mp4}")
    if out_strip and strip_imgs:
        strip = Image.new("RGB", (360 * len(strip_imgs), 640), (10, 12, 16))
        for k, im in enumerate(strip_imgs):
            strip.paste(im, (k * 360, 0))
        strip.save(str(out_strip))
    return out_mp4


def apply_speed_ramp(
    in_mp4: Path,
    out_mp4: Path,
    *,
    keyframes: list[tuple[float, float]],
    out_duration_s: float | None = None,
    motion_blur: bool = True,
) -> Path:
    """Remap clip speed along smoothstep (output_time_s, speed_multiplier) keyframes with temporal shutter blur on surges ($0.00 CPU)."""
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(in_mp4), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    )
    fb = W * H * 3
    frames = [np.frombuffer(raw[i * fb : (i + 1) * fb], dtype=np.uint8).reshape(H, W, 3) for i in range(len(raw) // fb)]
    if not frames:
        raise RuntimeError(f"Empty video: {in_mp4}")
    n_src = len(frames)
    kfs = sorted((float(t), max(0.20, float(sp))) for t, sp in (keyframes or [(0.0, 1.0)]))

    def _eval_speed(t_s: float) -> float:
        if t_s <= kfs[0][0]:
            return kfs[0][1]
        if t_s >= kfs[-1][0]:
            return kfs[-1][1]
        for (t0, s0), (t1, s1) in zip(kfs[:-1], kfs[1:]):
            if t0 <= t_s <= t1:
                u = (t_s - t0) / max(1e-6, t1 - t0)
                u = u * u * (3.0 - 2.0 * u)
                return s0 * (1.0 - u) + s1 * u
        return 1.0

    # Integrate source frame index across output timeline
    src_positions: list[tuple[float, float]] = []
    pos = 0.0
    max_out_f = int(round(out_duration_s * FPS)) if out_duration_s is not None else int(n_src * 4)
    for fi in range(max(1, max_out_f)):
        sp = _eval_speed(fi / float(FPS))
        src_positions.append((min(float(n_src - 1), pos), sp))
        pos += sp
        if out_duration_s is None and pos >= n_src - 1:
            break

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
    for s_pos, sp in src_positions:
        i0 = min(n_src - 1, int(s_pos))
        i1 = min(n_src - 1, i0 + 1)
        w = s_pos - i0
        blended = frames[i0].astype(np.float32) * (1.0 - w) + frames[i1].astype(np.float32) * w
        if motion_blur and sp > 1.35:
            # 3-tap shutter-angle temporal motion blur proportional to surge velocity
            prev_i = max(0, i0 - 1)
            next_i = min(n_src - 1, i1 + 1)
            amt = min(0.45, (sp - 1.35) * 0.25)
            blended = blended * (1.0 - amt) + 0.5 * amt * (frames[prev_i].astype(np.float32) + frames[next_i].astype(np.float32))
        proc.stdin.write(np.clip(blended, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"FFmpeg encode failed for speed ramp: {out_mp4}")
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
                t_safe = max(0.0, dur - 0.35)
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp4_path), "-ss", f"{t_safe:.3f}", "-vframes", "1", str(png)], check=True)
            if not png.is_file():
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp4_path), "-vframes", "1", str(png)], check=True)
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
