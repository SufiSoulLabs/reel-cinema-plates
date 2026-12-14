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
        ["ffmpeg", "-v", "error", "-i", str(src_mp4), "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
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
        ["ffmpeg", "-v", "error", "-i", str(plate_mp4), "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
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

    from scripts.blender_rigs import _read_depth_png_linear

    mask_frames = [
        _read_depth_png_linear(p) if p.name.startswith("depth_")
        else np.asarray(Image.open(p).convert("L"), dtype=np.float32) / 255.0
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
        ["ffmpeg", "-v", "error", "-i", str(in_mp4), "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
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


def _load_editorial_font(size: int, *, serif: bool = True):
    """Load crisp system TTF font (DejaVu / Liberation / FreeSerif) with safe fallback."""
    from PIL import ImageFont

    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if serif
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        ]
    )
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()


def render_frame0_hook_overlay(
    src_mp4: Path,
    out_mp4: Path,
    *,
    headline: str,
    kicker: str = "",
    y_ratio: float = 0.21,
    hold_frames: int = 36,
    fade_frames: int = 10,
    text_rgb: tuple[int, int, int] = (247, 243, 234),
    accent_rgb: tuple[int, int, int] = (224, 178, 104),
    max_width_px: int = 860,
) -> Path:
    """Stamp an unclipped, high-contrast Frame-0 muted scroll-stop editorial hook onto a 1080x1920 30fps MP4.

    Visible at t=0.00s (frame 0) inside IG/Reels safe margins (never clipped, auto-wrapped & auto-fitted),
    then smoothly dissolves after `hold_frames` so the cinema plate breathes unobstructed.
    """
    info = probe_reel_mp4(src_mp4)
    w, h = int(info["width"]), int(info["height"])

    # Auto-wrap and auto-fit headline so it NEVER clips horizontally
    hl_clean = " ".join(str(headline).strip().split())
    kc_clean = " ".join(str(kicker).strip().upper().split())
    font_size = 64 if len(hl_clean) <= 28 else 54
    lines: list[str] = []
    f_head = _load_editorial_font(font_size, serif=True)
    probe_draw = ImageDraw.Draw(Image.new("RGBA", (w, h), (0, 0, 0, 0)))

    def _wrap(txt: str, font, max_w: int) -> list[str]:
        words = txt.split()
        out_l: list[str] = []
        cur = ""
        for wd in words:
            cand = f"{cur} {wd}".strip()
            bb = probe_draw.textbbox((0, 0), cand, font=font)
            if (bb[2] - bb[0]) <= max_w or not cur:
                cur = cand
            else:
                out_l.append(cur)
                cur = wd
        if cur:
            out_l.append(cur)
        return out_l

    while font_size >= 34:
        f_head = _load_editorial_font(font_size, serif=True)
        lines = _wrap(hl_clean, f_head, max_width_px)
        widest = max((probe_draw.textbbox((0, 0), ln, font=f_head)[2] for ln in lines), default=0)
        if len(lines) <= 3 and widest <= max_width_px:
            break
        font_size -= 4
    f_kick = _load_editorial_font(24, serif=False)

    # Pre-render crisp RGBA typography badge once ($0.00 per-frame overhead)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    y_top = max(180, min(int(h * 0.72), int(h * y_ratio)))
    line_gap = int(font_size * 1.24)
    block_h = len(lines) * line_gap + (44 if kc_clean else 0) + 34

    # Soft cinema vignette ribbon behind typography (improves <0.4s muted legibility without a blocky box)
    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    sd.rounded_rectangle(
        [max(48, (w - max_width_px) // 2 - 44), y_top - 26, min(w - 48, (w + max_width_px) // 2 + 44), y_top + block_h],
        radius=18,
        fill=(10, 12, 16, 118),
    )
    scrim = scrim.filter(ImageFilter.GaussianBlur(radius=22))
    overlay = Image.alpha_composite(overlay, scrim)
    od = ImageDraw.Draw(overlay)

    cur_y = y_top
    if kc_clean:
        kbb = od.textbbox((0, 0), kc_clean, font=f_kick)
        kw = kbb[2] - kbb[0]
        kx = (w - kw) // 2
        od.text((kx + 1, cur_y + 2), kc_clean, font=f_kick, fill=(0, 0, 0, 170))
        od.text((kx, cur_y), kc_clean, font=f_kick, fill=(*accent_rgb, 245))
        # Subtle thin editorial hair-rule under kicker
        rule_w = min(kw + 24, 220)
        od.rectangle([(w - rule_w) // 2, cur_y + 32, (w + rule_w) // 2, cur_y + 34], fill=(*accent_rgb, 185))
        cur_y += 46

    for ln in lines:
        lbb = od.textbbox((0, 0), ln, font=f_head)
        lw = lbb[2] - lbb[0]
        lx = max(60, (w - lw) // 2)
        od.text((lx + 2, cur_y + 4), ln, font=f_head, fill=(0, 0, 0, 195))
        od.text((lx, cur_y), ln, font=f_head, fill=(*text_rgb, 255))
        cur_y += line_gap

    ov_arr = np.asarray(overlay, dtype=np.float32)
    ov_rgb = ov_arr[..., :3]
    ov_a = ov_arr[..., 3:4] / 255.0

    raw_bytes = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(src_mp4), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    )
    f_sz = w * h * 3
    n_f = len(raw_bytes) // f_sz
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "15", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None
    for i in range(n_f):
        fr = np.frombuffer(raw_bytes, dtype=np.uint8, count=f_sz, offset=i * f_sz).reshape(h, w, 3)
        if i < hold_frames:
            vis = 1.0
        elif i < hold_frames + max(1, fade_frames):
            u = (i - hold_frames) / max(1, fade_frames)
            vis = 1.0 - ease_in_out_cubic(u)
        else:
            vis = 0.0
        if vis > 1e-4:
            a = ov_a * vis
            blended = np.clip(fr.astype(np.float32) * (1.0 - a) + ov_rgb * a, 0.0, 255.0).astype(np.uint8)
            proc.stdin.write(blended.tobytes())
        else:
            proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"FFmpeg encode failed for Frame-0 hook overlay: {out_mp4}")
    return out_mp4


def _read_rgb_frames(mp4_path: Path) -> tuple[list[np.ndarray], int, int]:
    info = probe_reel_mp4(mp4_path)
    w, h = int(info["width"]), int(info["height"])
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(mp4_path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    )
    f_sz = w * h * 3
    n = len(raw) // f_sz
    frames = [
        np.frombuffer(raw, dtype=np.uint8, count=f_sz, offset=i * f_sz).reshape(h, w, 3).copy()
        for i in range(n)
    ]
    return frames, w, h


def _write_rgb_frames(frames: list[np.ndarray], out_mp4: Path, w: int, h: int) -> Path:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "15", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart", str(out_mp4),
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


def apply_film_gate_flash(
    clip_a_mp4: Path,
    clip_b_mp4: Path,
    out_mp4: Path,
    *,
    flash_frames: int = 6,
    peak_intensity: float = 0.88,
) -> Path:
    """Join two 1080x1920 @ 30fps plates with a tactile 35mm celluloid light-leak gate flash ($0.00 CPU)."""
    fa, w, h = _read_rgb_frames(clip_a_mp4)
    fb, wb, hb = _read_rgb_frames(clip_b_mp4)
    if (wb, hb) != (w, h):
        fb = [np.asarray(Image.fromarray(f).resize((w, h), Image.Resampling.LANCZOS), dtype=np.uint8) for f in fb]
    n_ov = max(2, min(int(flash_frames), len(fa) - 1, len(fb) - 1))

    # Organic warm amber/crimson edge-burn spatial field
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    edge_glow = np.exp(-((xx - 0.55) ** 2 / 0.55 + (yy + 0.15) ** 2 / 1.15)) + 0.65 * np.exp(-((xx + 0.72) ** 2 / 0.38))
    edge_glow = np.clip(edge_glow / max(1e-5, float(edge_glow.max())), 0.0, 1.0)[..., None]
    amber = np.array([255.0, 178.0, 74.0], dtype=np.float32)
    crimson = np.array([245.0, 78.0, 38.0], dtype=np.float32)

    out_frames: list[np.ndarray] = list(fa[:-n_ov])
    for i in range(n_ov):
        u = (i + 0.5) / n_ov
        bell = float(np.sin(np.pi * u) ** 1.35) * float(peak_intensity)
        base = fa[-n_ov + i].astype(np.float32) * (1.0 - u) + fb[i].astype(np.float32) * u
        tint = amber * (1.0 - 0.45 * u) + crimson * (0.45 * u)
        # Screen-blend halation flare + slight warm exposure bump
        flare = np.clip(bell * (0.42 + 0.78 * edge_glow), 0.0, 0.96)
        lit = 255.0 - (255.0 - base) * (1.0 - flare * (tint / 255.0))
        lit = np.clip(lit + bell * 26.0 * (tint / 255.0), 0.0, 255.0).astype(np.uint8)
        out_frames.append(lit)
    out_frames.extend(fb[n_ov:])
    return _write_rgb_frames(out_frames, out_mp4, w, h)


def apply_optical_whip_cut(
    clip_a_mp4: Path,
    clip_b_mp4: Path,
    out_mp4: Path,
    *,
    whip_frames: int = 6,
    direction: str = "right",
) -> Path:
    """Join two 1080x1920 @ 30fps plates with a directional optical motion-blur whip cut ($0.00 CPU)."""
    fa, w, h = _read_rgb_frames(clip_a_mp4)
    fb, wb, hb = _read_rgb_frames(clip_b_mp4)
    if (wb, hb) != (w, h):
        fb = [np.asarray(Image.fromarray(f).resize((w, h), Image.Resampling.LANCZOS), dtype=np.uint8) for f in fb]
    n_ov = max(2, min(int(whip_frames), len(fa) - 1, len(fb) - 1))
    d = str(direction).strip().lower()
    dx, dy = {"right": (1, 0), "left": (-1, 0), "down": (0, 1), "up": (0, -1)}.get(d, (1, 0))

    def _dir_blur(arr: np.ndarray, strength_px: int) -> np.ndarray:
        if strength_px <= 1:
            return arr
        acc = arr.astype(np.float32)
        taps = 7
        for k in range(1, taps + 1):
            sh = int(round((k / taps) * strength_px))
            if dx != 0:
                acc += np.roll(arr, sh * dx, axis=1).astype(np.float32)
            else:
                acc += np.roll(arr, sh * dy, axis=0).astype(np.float32)
        return np.clip(acc / (taps + 1), 0.0, 255.0).astype(np.uint8)

    out_frames: list[np.ndarray] = list(fa[:-n_ov])
    for i in range(n_ov):
        u = (i + 0.5) / n_ov
        bell = float(np.sin(np.pi * u))
        blur_px = int(round(bell * (w * 0.11 if dx != 0 else h * 0.08)))
        a_sh = int(round(u * (w if dx != 0 else h) * 0.48))
        b_sh = int(round((1.0 - u) * (w if dx != 0 else h) * 0.48))
        if dx != 0:
            a_s = np.roll(fa[-n_ov + i], a_sh * dx, axis=1)
            b_s = np.roll(fb[i], -b_sh * dx, axis=1)
        else:
            a_s = np.roll(fa[-n_ov + i], a_sh * dy, axis=0)
            b_s = np.roll(fb[i], -b_sh * dy, axis=0)
        mix = np.clip(a_s.astype(np.float32) * (1.0 - u) + b_s.astype(np.float32) * u, 0.0, 255.0).astype(np.uint8)
        out_frames.append(_dir_blur(mix, blur_px))
    out_frames.extend(fb[n_ov:])
    return _write_rgb_frames(out_frames, out_mp4, w, h)


def apply_charcoal_wash_transition(
    clip_a_mp4: Path,
    clip_b_mp4: Path,
    out_mp4: Path,
    *,
    wash_frames: int = 10,
    seed: int = 40,
) -> Path:
    """Join two 1080x1920 @ 30fps living-painting plates with a matte charcoal-ink brush wash ($0.00 CPU).

    Replaces photographic 35mm light-leak gate flashes with an organic hand-painted dry-brush ink dissolve
    that sweeps softly from left-to-right across woven canvas grain without blowing highlights.
    """
    from PIL import ImageFilter

    fa, w, h = _read_rgb_frames(clip_a_mp4)
    fb, wb, hb = _read_rgb_frames(clip_b_mp4)
    if (wb, hb) != (w, h):
        fb = [np.asarray(Image.fromarray(f).resize((w, h), Image.Resampling.LANCZOS), dtype=np.uint8) for f in fb]
    n_ov = max(2, min(int(wash_frames), len(fa) - 1, len(fb) - 1))

    # Deterministic painterly diagonal wash threshold field (smooth dry-brush sweep + organic ragged edge)
    rng = np.random.default_rng(int(seed))
    noise_u8 = rng.integers(0, 256, size=(max(32, h // 8), max(32, w // 8)), dtype=np.uint8)
    rough = np.asarray(
        Image.fromarray(noise_u8, mode="L").filter(ImageFilter.GaussianBlur(radius=2.2)).resize((w, h), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sweep = (xx / max(1.0, float(w - 1))) * 0.68 + (yy / max(1.0, float(h - 1))) * 0.14 + (rough - 0.5) * 0.36
    sweep = (sweep - float(sweep.min())) / max(1e-5, float(sweep.max() - sweep.min()))
    charcoal = np.array([22.0, 24.0, 28.0], dtype=np.float32)

    out_frames: list[np.ndarray] = list(fa[:-n_ov])
    for i in range(n_ov):
        u = (i + 0.5) / n_ov
        # Smooth matte wash front revealing clip B with a subtle damp charcoal pigment leading edge
        alpha = np.clip((u * 1.32 - sweep) / 0.32, 0.0, 1.0)
        alpha = alpha * alpha * (3.0 - 2.0 * alpha)
        edge = (4.0 * alpha * (1.0 - alpha) * 0.42)[..., None]
        a3 = alpha[..., None]
        blended = fa[-n_ov + i].astype(np.float32) * (1.0 - a3) + fb[i].astype(np.float32) * a3
        washed = blended * (1.0 - edge) + charcoal * edge
        out_frames.append(np.clip(washed, 0.0, 255.0).round().astype(np.uint8))
    out_frames.extend(fb[n_ov:])
    return _write_rgb_frames(out_frames, out_mp4, w, h)


