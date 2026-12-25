#!/usr/bin/env python3
"""Quantitative Motion, Cut-Rhythm & Stream QA Gate ($0.00 local CPU — pure FFmpeg + NumPy + PIL, zero OpenCV).

Adapts MIT `measure_video.py` (remi-kailli/blender-procedural-animation-skill) and VBench-I2V motion diagnostics:
  - Per-frame brightness-constancy optical-flow magnitude (`flow_med`, `flow_p95` in image diagonals/sec)
  - 3D RGB histogram Bhattacharyya distance for exact shot-cut segmentation
  - Display luminance (`mean`, `p99`), black-frame check, and Laplacian sharpness
  - Stream integrity check via ffprobe (`width x height`, `fps`, `audio_dur >= video_dur - 0.06s`)
  - Auto-renders `sheet_beats.png` (Start / Mid / End frame per beat) for cut-seam inspection
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _probe_streams(mp4_path: Path) -> dict[str, Any]:
    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate,duration,color_space",
            "-of", "json", str(mp4_path),
        ],
        text=True,
    )
    data = json.loads(raw)
    v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if v_stream is None:
        raise RuntimeError(f"No video stream found in {mp4_path}")
    num, _, den = str(v_stream.get("r_frame_rate", "30/1")).partition("/")
    fps = float(num) / max(1.0, float(den or 1.0))
    fmt_dur = float(data.get("format", {}).get("duration") or 0.0)
    v_dur = float(v_stream.get("duration") or fmt_dur)
    a_dur = float(a_stream.get("duration") or fmt_dur) if a_stream is not None else 0.0
    return {
        "width": int(v_stream.get("width") or 0),
        "height": int(v_stream.get("height") or 0),
        "fps": round(fps, 3),
        "video_duration_s": round(v_dur, 3),
        "has_audio": a_stream is not None,
        "audio_duration_s": round(a_dur, 3) if a_stream is not None else None,
        "color_space": str(v_stream.get("color_space") or "unknown"),
    }


def _rgb_hist8(rgb_u8: np.ndarray) -> np.ndarray:
    """Fast 8x8x8 normalized RGB histogram (512 bins) for Bhattacharyya shot-cut detection."""
    bins = (rgb_u8.astype(np.int32) >> 5)
    idx = (bins[..., 0] << 6) | (bins[..., 1] << 3) | bins[..., 2]
    h = np.bincount(idx.ravel(), minlength=512).astype(np.float32)
    return h / max(1.0, float(h.sum()))


def _bhattacharyya_dist(h1: np.ndarray, h2: np.ndarray) -> float:
    bc = float(np.sum(np.sqrt(np.maximum(0.0, h1 * h2))))
    return math.sqrt(max(0.0, 1.0 - min(1.0, bc)))


def _normal_flow_speed(prev_g: np.ndarray, cur_g: np.ndarray, diag: float, fps: float) -> tuple[float, float]:
    """Brightness-constancy optical flow magnitude (|It| / sqrt(Ix^2 + Iy^2 + eps)) in image diagonals/sec."""
    dt = np.abs(cur_g - prev_g)
    gy = np.zeros_like(cur_g)
    gx = np.zeros_like(cur_g)
    gy[1:-1, :] = 0.5 * (cur_g[2:, :] - cur_g[:-2, :])
    gx[:, 1:-1] = 0.5 * (cur_g[:, 2:] - cur_g[:, :-2])
    grad = np.hypot(gx, gy)
    # Only estimate flow where structure exists (or fall back to scaled frame delta on moving solid patches)
    px_disp = np.minimum(12.0, dt / np.maximum(grad, 0.04))
    speed = (px_disp / max(1.0, diag)) * fps
    # 99th percentile captures localized subject action (e.g. moving signal arm or tram) cleanly
    return float(np.median(speed)), float(np.percentile(speed, 99))


def _laplacian_var(gray_f: np.ndarray) -> float:
    lap = (
        -4.0 * gray_f[1:-1, 1:-1]
        + gray_f[:-2, 1:-1]
        + gray_f[2:, 1:-1]
        + gray_f[1:-1, :-2]
        + gray_f[1:-1, 2:]
    )
    return float(np.var(lap * 255.0))


def _phase_corr_shift(prev_fft: np.ndarray, cur_fft: np.ndarray, sh: int, sw: int) -> tuple[float, float]:
    """Pure-NumPy 2D-FFT sub-pixel global translation (dx, dy) between consecutive frames."""
    cps = prev_fft * np.conj(cur_fft)
    cps /= (np.abs(cps) + 1e-8)
    corr = np.fft.irfft2(cps, s=(sh, sw))
    py, px = np.unravel_index(int(np.argmax(corr)), corr.shape)

    def _sub(line: np.ndarray, p: int, size: int) -> float:
        v0, v1, v2 = float(line[(p - 1) % size]), float(line[p]), float(line[(p + 1) % size])
        den = v0 - 2.0 * v1 + v2
        off = max(-0.5, min(0.5, 0.5 * (v0 - v2) / den)) if abs(den) > 1e-9 else 0.0
        val = p + off
        return val - size if val > size * 0.5 else val

    return _sub(corr[py, :], int(px), sw), _sub(corr[:, px], int(py), sh)


def _segment_shots(
    rows: list[dict[str, Any]],
    fps: float,
    cut_thr: float = 0.32,
    beat_boundaries_s: list[tuple[str, float, float]] | None = None,
) -> list[dict[str, Any]]:
    n = len(rows)
    if n == 0:
        return []
    d = np.array([r["hist_d"] for r in rows], dtype=np.float32)
    m = np.array([r.get("mad", 0.0) for r in rows], dtype=np.float32)
    blk = np.array([r["black"] for r in rows], dtype=bool)
    bounds = {0}
    if beat_boundaries_s:
        for _, t0, _ in beat_boundaries_s:
            fi = int(round(float(t0) * fps))
            if 0 < fi < n:
                bounds.add(fi)
    else:
        for i in range(1, n):
            if blk[i] != blk[i - 1]:
                bounds.add(i)
            elif not blk[i]:
                loc = float(np.median(d[max(1, i - 6) : i])) if i > 1 else 0.0
                loc_m = float(np.median(m[max(1, i - 6) : i])) if i > 1 else 0.0
                if (d[i] > cut_thr and d[i] > 2.5 * loc + 0.04) or (m[i] > 22.0 and m[i] > 3.5 * loc_m + 8.0 and d[i] > 0.08):
                    bounds.add(i)
    b = sorted(bounds) + [n]
    shots: list[dict[str, Any]] = []
    for k in range(len(b) - 1):
        s, e = b[k], b[k + 1]
        seg = rows[s:e]
        shots.append({
            "idx": len(shots) + 1,
            "f0": s,
            "f1": e - 1,
            "t0": round(s / fps, 3),
            "t1": round(e / fps, 3),
            "dur": round((e - s) / fps, 3),
            "flow_med_mean": round(float(np.mean([r["flow_med"] for r in seg])), 4),
            "flow_p95_max": round(float(np.max([r["flow_p95"] for r in seg])), 4),
            "luma_p99": round(float(np.mean([r["p99"] for r in seg])), 4),
        })
    return shots


def _write_beat_sheet(thumbs: list[np.ndarray], spans: list[tuple[str, int, int]], fps: float, out_png: Path) -> None:
    """Render a 6-frame-per-beat (0%..100%) contact sheet so mid-beat silhouette or edge defects are impossible to miss."""
    if not thumbs or not spans:
        return
    th, tw = thumbs[0].shape[:2]
    pad = 8
    hdr = 28
    cols = 6
    rows_n = len(spans)
    canvas = Image.new("RGB", (pad + cols * (tw + pad), pad + rows_n * (th + hdr + pad)), (18, 20, 26))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    pcts = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
    for r_i, (label, f0, f1) in enumerate(spans):
        f0 = max(0, min(len(thumbs) - 1, f0))
        f1 = max(f0, min(len(thumbs) - 1, f1))
        y_top = pad + r_i * (th + hdr + pad)
        draw.text((pad, y_top + 4), f"{label} ({f0 / fps:.2f}s -> {f1 / fps:.2f}s)", fill=(230, 232, 236), font=font)
        for c_i, p in enumerate(pcts):
            fi = int(round(f0 + (f1 - f0) * p))
            x0 = pad + c_i * (tw + pad)
            canvas.paste(Image.fromarray(thumbs[fi]), (x0, y_top + hdr))
            tag = f"{int(round(p * 100))}%"
            draw.rectangle([x0, y_top + hdr, x0 + 48, y_top + hdr + 20], fill=(16, 18, 24))
            draw.text((x0 + 4, y_top + hdr + 2), tag, fill=(242, 197, 107), font=font)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png)


def evaluate_hero_video(
    mp4_path: Path,
    *,
    out_dir: Path | None = None,
    beat_boundaries_s: list[tuple[str, float, float]] | None = None,
    require_audio: bool = False,
    require_multibeat: bool = True,
    work_w: int = 240,
    cut_thr: float = 0.32,
    dead_flow_thr: float = 0.012,
    min_p99_luma: float = 0.42,
) -> dict[str, Any]:
    """Run quantitative motion, cut, luma, and stream QA on a rendered hero MP4 ($0.00 CPU)."""
    mp4_path = Path(mp4_path)
    if not mp4_path.is_file():
        raise FileNotFoundError(f"Video not found: {mp4_path}")

    stream = _probe_streams(mp4_path)
    fps = float(stream["fps"] or 30.0)
    w = max(1, int(stream["width"]))
    h = max(1, int(stream["height"]))
    sw = max(64, int(work_w))
    sh = max(64, (int(round(sw * h / w)) // 2) * 2)
    diag = math.hypot(sw, sh)

    raw_bytes = subprocess.check_output(
        [
            "ffmpeg", "-v", "error", "-i", str(mp4_path),
            "-vf", f"scale={sw}:{sh}:flags=area",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ]
    )
    frame_sz = sw * sh * 3
    n_decoded = len(raw_bytes) // frame_sz

    rows: list[dict[str, Any]] = []
    thumbs: list[np.ndarray] = []
    prev_gray: np.ndarray | None = None
    prev_fft: np.ndarray | None = None
    prev_hist: np.ndarray | None = None
    hann_win = (np.hanning(sh)[:, None] * np.hanning(sw)[None, :]).astype(np.float32)

    for idx in range(n_decoded):
        rgb_u8 = np.frombuffer(raw_bytes[idx * frame_sz : (idx + 1) * frame_sz], dtype=np.uint8).reshape((sh, sw, 3))
        rgb = rgb_u8.astype(np.float32) / 255.0
        lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        y_lin = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
        y_disp = np.power(np.clip(y_lin, 0.0, 1.0), 1.0 / 2.2)
        gray = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
        hist = _rgb_hist8(rgb_u8)

        mean_l = float(y_disp.mean())
        p99 = float(np.percentile(y_disp, 99))
        black = p99 < 0.08 and mean_l < 0.05
        hd = _bhattacharyya_dist(prev_hist, hist) if prev_hist is not None else 0.0

        f_med = 0.0
        f_p95 = 0.0
        mad_255 = 0.0
        shift_dx = 0.0
        shift_dy = 0.0
        cur_fft = np.fft.rfft2((gray - float(gray.mean())) * hann_win) if not black else None
        if prev_gray is not None and not black:
            f_med, f_p95 = _normal_flow_speed(prev_gray, gray, diag, fps)
            mad_255 = float(np.mean(np.abs(gray - prev_gray)) * 255.0)
            if prev_fft is not None and cur_fft is not None:
                shift_dx, shift_dy = _phase_corr_shift(prev_fft, cur_fft, sh, sw)

        sharp = _laplacian_var(gray) if not black else 0.0
        half_w = sw // 2
        sym_diff = float(np.mean(np.abs(gray[:, :half_w] - gray[:, sw - half_w :][:, ::-1]))) if (not black and half_w > 4) else 0.0
        rows.append({
            "frame": idx,
            "t": round(idx / fps, 4),
            "luma": round(mean_l, 4),
            "p99": round(p99, 4),
            "black": bool(black),
            "hist_d": round(hd, 4),
            "flow_med": round(f_med, 5),
            "flow_p95": round(f_p95, 5),
            "mad": round(mad_255, 3),
            "shift_dx": round(shift_dx, 3),
            "shift_dy": round(shift_dy, 3),
            "sharp": round(sharp, 2),
            "sym_diff": round(sym_diff, 4),
        })
        if out_dir is not None:
            thumbs.append(rgb_u8.copy())
        prev_gray = gray
        prev_fft = cur_fft
        prev_hist = hist

    shots = _segment_shots(rows, fps, cut_thr=cut_thr, beat_boundaries_s=beat_boundaries_s)
    head_n = max(2, int(round(0.30 * fps)))
    lurch_win = max(4, int(round(0.20 * fps)))
    sluggish_heads: list[dict[str, Any]] = []
    jerk_events: list[dict[str, Any]] = []
    for sh in shots:
        seg = rows[sh["f0"] : sh["f1"] + 1]
        sh["sym_diff_mean"] = round(float(np.mean([r["sym_diff"] for r in seg])), 4) if seg else 0.0
        # Measure opening 0.30s motion energy (skip frame 0 of beat where cut delta occurs) to flag sluggish AI heads
        h_seg = seg[1 : min(len(seg), 1 + head_n)]
        head_p99 = round(float(np.mean([r["flow_p95"] for r in h_seg])), 4) if h_seg else 0.0
        sh["flow_head_p99"] = head_p99
        if float(sh["dur"]) >= 1.2 and head_p99 < 0.025:
            sluggish_heads.append({"shot_idx": sh["idx"], "t0": sh["t0"], "flow_head_p99": head_p99})

        # Temporal-smoothness diagnostics (skip cut-boundary frame 0 of each beat)
        inner = seg[1:]
        mads = [float(r["mad"]) for r in inner]
        # 1) Macro global lurch / recoil via 0.20s windowed 2D-FFT translation
        win_shifts: list[tuple[float, float]] = []
        if len(inner) >= lurch_win:
            for k in range(0, len(inner) - lurch_win + 1):
                sx = sum(float(r["shift_dx"]) for r in inner[k : k + lurch_win])
                sy = sum(float(r["shift_dy"]) for r in inner[k : k + lurch_win])
                win_shifts.append((float(inner[k]["t"]), math.hypot(sx, sy)))
        if win_shifts:
            med_w = float(np.median([v for _, v in win_shifts]))
            best_t, best_px = max(win_shifts, key=lambda kv: kv[1])
            lurch_ratio = best_px / max(0.0015 * sw, med_w)
            max_lurch_pct = (best_px / float(sw)) * 100.0
        else:
            best_t, lurch_ratio, max_lurch_pct = sh["t0"], 1.0, 0.0

        # 2) Single-frame freeze-snaps (interior frame stalls < 0.42x neighbors while active motion > 2.5 MAD)
        freeze_ts: list[float] = []
        for k in range(1, len(mads) - 1):
            hi_nb = max(mads[k - 1], mads[k + 1])
            lo_nb = min(mads[k - 1], mads[k + 1])
            if hi_nb > 2.5 and mads[k] < 0.42 * lo_nb:
                freeze_ts.append(round(float(inner[k]["t"]), 2))

        # 3) Periodic 5-frame pulldown cadence ratio (median-per-phase is immune to single-frame outliers)
        cadence_mod5 = 1.0
        if abs(fps - 30.0) < 1.0 and len(mads) >= 20:
            phases = [float(np.median([mads[k] for k in range(len(mads)) if k % 5 == r])) for r in range(5)]
            if max(phases) > 1.2:
                cadence_mod5 = max(phases) / max(0.15, min(phases))

        sh["global_lurch_ratio"] = round(float(lurch_ratio), 2)
        sh["max_lurch_pct"] = round(float(max_lurch_pct), 2)
        sh["max_lurch_t_s"] = round(float(best_t), 2)
        sh["freeze_snaps"] = len(freeze_ts)
        sh["freeze_snap_times_s"] = freeze_ts[:8]
        sh["cadence_mod5_ratio"] = round(float(cadence_mod5), 2)
        if (lurch_ratio >= 3.2 and max_lurch_pct >= 3.5) or len(freeze_ts) >= 2 or cadence_mod5 >= 2.2:
            jerk_events.append({
                "shot_idx": sh["idx"],
                "lurch_ratio": sh["global_lurch_ratio"],
                "max_lurch_pct": sh["max_lurch_pct"],
                "max_lurch_t_s": sh["max_lurch_t_s"],
                "freeze_snaps": len(freeze_ts),
                "cadence_mod5_ratio": sh["cadence_mod5_ratio"],
            })

    n_frames = len(rows)
    dur_s = n_frames / max(1.0, fps)
    flow_p95_arr = np.array([r["flow_p95"] for r in rows[1:]], dtype=np.float32) if n_frames > 1 else np.zeros(1, dtype=np.float32)
    flow_med_arr = np.array([r["flow_med"] for r in rows[1:]], dtype=np.float32) if n_frames > 1 else np.zeros(1, dtype=np.float32)
    p99_arr = np.array([r["p99"] for r in rows], dtype=np.float32) if n_frames > 0 else np.zeros(1, dtype=np.float32)

    win = max(1, int(round(fps)))
    dead_windows: list[float] = []
    if len(flow_p95_arr) >= win:
        for start_i in range(0, len(flow_p95_arr) - win + 1, max(1, win // 2)):
            if float(np.max(flow_p95_arr[start_i : start_i + win])) < dead_flow_thr:
                dead_windows.append(round((start_i + 1) / fps, 2))

    flow_mean = float(flow_p95_arr.mean())
    flow_cv = float(flow_p95_arr.std() / max(1e-5, flow_mean))
    num_cuts = max(0, len(shots) - 1)
    mean_p99 = float(p99_arr.mean())
    sharp_mean = float(np.mean([r["sharp"] for r in rows])) if rows else 0.0
    non_black_sym = [r["sym_diff"] for r in rows if not r["black"]]
    sym_mean = float(np.mean(non_black_sym)) if non_black_sym else 0.0
    black_frames = sum(1 for r in rows if r["black"])

    failures: list[str] = []
    warnings: list[str] = []

    if n_frames == 0:
        failures.append("Empty video (0 decoded frames)")
    if black_frames > max(2, int(0.05 * n_frames)):
        failures.append(f"Excessive black frames detected ({black_frames}/{n_frames})")
    if dead_windows:
        failures.append(f"Dead static >=1s windows at t={dead_windows}s (flow_p99 < {dead_flow_thr})")
    if require_multibeat and dur_s >= 4.5 and num_cuts == 0 and flow_cv < 0.25:
        failures.append(
            f"Single monotonous shot detected (dur={dur_s:.2f}s, cuts=0, flow_cv={flow_cv:.2f} < 0.25); "
            "expected multi-beat cuts or distinct kinetic pacing."
        )
    for sh in shots:
        if int(sh.get("freeze_snaps", 0)) >= 4:
            failures.append(
                f"Beat {sh['idx']} has {sh['freeze_snaps']} single-frame freeze-snaps at t={sh['freeze_snap_times_s']}s "
                "(likely fractional RIFE optical-flow breakdown)."
            )
        elif int(sh.get("freeze_snaps", 0)) >= 2:
            warnings.append(
                f"Beat {sh['idx']} has {sh['freeze_snaps']} single-frame freeze-snaps at t={sh['freeze_snap_times_s']}s."
            )
        if float(sh.get("global_lurch_ratio", 1.0)) >= 3.2 and float(sh.get("max_lurch_pct", 0.0)) >= 3.5:
            warnings.append(
                f"Beat {sh['idx']} sudden global lurch/recoil at t={sh['max_lurch_t_s']}s "
                f"({sh['max_lurch_pct']}% width in 0.20s, {sh['global_lurch_ratio']}x median — verify intentional whip vs AI recoil)."
            )
        if float(sh.get("cadence_mod5_ratio", 1.0)) >= 2.2:
            warnings.append(
                f"Beat {sh['idx']} periodic 5-frame pulldown stutter (mod5_ratio={sh['cadence_mod5_ratio']}x — avoid fractional 24->30 RIFE)."
            )
    if mean_p99 < min_p99_luma:
        warnings.append(f"Crushed/dark highlights (mean p99 luma={mean_p99:.3f} < {min_p99_luma})")
    if n_frames > 0 and sharp_mean < 120.0:
        warnings.append(f"Over-smoothed / soft micro-texture (sharpness_mean={sharp_mean:.1f} < 120.0)")
    if len(shots) >= 2 and all(s.get("sym_diff_mean", 1.0) < 0.085 for s in shots):
        warnings.append(
            f"All {len(shots)} beats show extreme bilateral symmetry (mean sym_diff={sym_mean:.3f} < 0.085); "
            "break dead-center symmetry on at least one beat (rule of thirds / asymmetric framing)."
        )
    if require_audio:
        if not stream["has_audio"]:
            failures.append("Missing audio stream")
        elif stream["audio_duration_s"] is not None and stream["audio_duration_s"] + 0.06 < stream["video_duration_s"]:
            failures.append(
                f"Audio shorter than video ({stream['audio_duration_s']}s < {stream['video_duration_s']}s)"
            )

    verdict = "FAIL" if failures else ("WARN" if warnings else "PASS")
    sheet_path: str | None = None
    seam_audit_path: str | None = None
    proxy_path: str | None = None
    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        if beat_boundaries_s:
            spans = [(name, int(round(t0 * fps)), max(0, int(round(t1 * fps)) - 1)) for name, t0, t1 in beat_boundaries_s]
        else:
            spans = [(f"shot_{s['idx']:02d}", s["f0"], s["f1"]) for s in shots]
        sp = out_dir / "sheet_beats.png"
        _write_beat_sheet(thumbs, spans, fps, sp)
        sheet_path = str(sp)
        if len(spans) > 1 and thumbs:
            sa_p = out_dir / "seams_audit.png"
            if make_seam_audit_strip(thumbs, spans, sa_p):
                seam_audit_path = str(sa_p)
        pp = out_dir / "review_proxy.mp4"
        pw = min(w, 540)
        ph = max(64, (int(round(pw * h / max(1, w))) // 2) * 2)
        proxy_cmd = [
            "ffmpeg", "-y", "-v", "error", "-i", str(mp4_path),
            "-vf", f"scale={pw}:{ph}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        ]
        if stream["has_audio"]:
            proxy_cmd.extend(["-c:a", "aac", "-b:a", "96k"])
        else:
            proxy_cmd.append("-an")
        proxy_cmd.extend(["-movflags", "+faststart", str(pp)])
        try:
            subprocess.run(proxy_cmd, check=True)
            proxy_path = str(pp)
        except Exception:
            proxy_path = None

    report = {
        "verdict": verdict,
        "video": str(mp4_path),
        "stream": stream,
        "frames": n_frames,
        "duration_s": round(dur_s, 3),
        "num_cuts": num_cuts,
        "shots": shots,
        "motion": {
            "flow_med_mean": round(float(flow_med_arr.mean()), 4),
            "flow_p99_mean": round(flow_mean, 4),
            "flow_p99_max": round(float(flow_p95_arr.max()), 4),
            "flow_p95_mean": round(flow_mean, 4),
            "flow_p95_max": round(float(flow_p95_arr.max()), 4),
            "flow_cv": round(flow_cv, 3),
            "dead_windows_s": dead_windows,
            "sluggish_heads": sluggish_heads,
            "jerk_events": jerk_events,
        },
        "visual": {
            "luma_p99_mean": round(mean_p99, 4),
            "sharpness_mean": round(sharp_mean, 2),
            "symmetry_diff_mean": round(sym_mean, 4),
            "black_frames": black_frames,
        },
        "sheet_beats": sheet_path,
        "seam_audit_png": seam_audit_path,
        "review_proxy": proxy_path,
        "failures": failures,
        "warnings": warnings,
    }
    if out_dir is not None:
        (Path(out_dir) / "metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def make_seam_audit_strip(
    thumbs: list[Any],
    spans: list[tuple[str, int, int]],
    out_png: Path,
) -> Path | None:
    """Render a side-by-side cut-seam inspection strip (3 outgoing frames | red cut | 3 incoming frames) per cut."""
    from PIL import Image, ImageDraw

    if not thumbs or len(spans) < 2:
        return None
    n_tot = len(thumbs)
    th, tw = thumbs[0].shape[:2]
    pad, gap, header = 6, 18, 22
    rows = len(spans) - 1
    canvas = Image.new("RGB", (6 * tw + 5 * pad + gap + 12, rows * (th + header + 10) + 10), (16, 16, 20))
    draw = ImageDraw.Draw(canvas)
    for r in range(rows):
        name_a, _fa0, fa1 = spans[r]
        name_b, fb0, _fb1 = spans[r + 1]
        y0 = 10 + r * (th + header + 10)
        draw.text((8, y0), f"CUT {r + 1}: {name_a} -> {name_b}", fill=(255, 220, 120))
        y_img = y0 + header
        out_idxs = [max(0, min(n_tot - 1, fa1 - 2)), max(0, min(n_tot - 1, fa1 - 1)), max(0, min(n_tot - 1, fa1))]
        in_idxs = [max(0, min(n_tot - 1, fb0)), max(0, min(n_tot - 1, fb0 + 1)), max(0, min(n_tot - 1, fb0 + 2))]
        for ci, fi in enumerate(out_idxs + in_idxs):
            x = 6 + ci * (tw + pad) + (gap if ci >= 3 else 0)
            canvas.paste(Image.fromarray(thumbs[fi]), (x, y_img))
            draw.text((x + 4, y_img + 4), f"f{fi}", fill=(255, 255, 0))
        cx = 6 + 3 * tw + 2 * pad + (pad + gap) // 2
        draw.line([(cx, y_img), (cx, y_img + th)], fill=(255, 55, 55), width=3)
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png)
    return out_png


def main() -> int:
    ap = argparse.ArgumentParser(description="Quantitative motion, cut-rhythm & stream QA gate ($0.00 CPU).")
    ap.add_argument("video", type=Path)
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--require-audio", action="store_true")
    ap.add_argument("--allow-single-shot", action="store_true")
    args = ap.parse_args()
    rep = evaluate_hero_video(
        args.video,
        out_dir=args.out_dir,
        require_audio=args.require_audio,
        require_multibeat=not args.allow_single_shot,
    )
    print(json.dumps(rep, indent=2))
    return 0 if rep["verdict"] != "FAIL" else 1


if __name__ == "__main__":
    raise SystemExit(main())
