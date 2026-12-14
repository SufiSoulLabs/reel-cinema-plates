#!/usr/bin/env python3
"""Host-Agnostic 1-Command Editorial Bridge ($0.00 local CPU).

Composites reel-cinema-plates outputs (opening cinema hook + speed ramp + morph, framed 3D breakout
living plates + ambient paper/noir light spill, and narration-ducked J-cut MMAudio hook Foley) onto
ANY 1080x1920 @ 30fps editorial host MP4 — compatible read-only with BOTH:
  - SufiSoulLabs/exhibit-b           (episodes/epNNN/build/reel.mp4)
  - SufiSoulLabs/editorial-dossier-studio (episodes/epNNN/4_video.mp4 + 2_audio.wav)
  - Any custom 1080x1920 @ 30fps MP4 via --host-video
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.composite_helpers import (
    FPS,
    H,
    W,
    apply_paper_light_spill,
    apply_speed_ramp,
    extract_contact_strip,
    probe_reel_mp4,
    render_fullbleed_to_frame_morph,
)
from scripts.film_emulsion import apply_film_emulsion


def resolve_host_episode(
    *,
    host_video: Path | None = None,
    episode_dir: Path | None = None,
    host_audio: Path | None = None,
) -> tuple[Path, Path | None, str]:
    """Auto-detect host video + optional separate audio WAV across exhibit-b, editorial-dossier-studio, or direct MP4."""
    if host_video is not None:
        hv = host_video.resolve()
        if not hv.is_file():
            raise FileNotFoundError(f"Host video not found: {hv}")
        ha = host_audio.resolve() if host_audio and host_audio.is_file() else None
        return hv, ha, "direct"

    if episode_dir is None:
        raise ValueError("Provide either --host-video or --episode-dir")
    ep = episode_dir.resolve()
    # 1) SufiSoulLabs/exhibit-b layout
    exhibit_mp4 = ep / "build" / "reel.mp4"
    if exhibit_mp4.is_file():
        ha = host_audio.resolve() if host_audio and host_audio.is_file() else None
        return exhibit_mp4, ha, "exhibit-b"
    # 2) SufiSoulLabs/editorial-dossier-studio layout
    dossier_mp4 = ep / "4_video.mp4"
    if dossier_mp4.is_file():
        auto_wav = ep / "2_audio.wav"
        ha = host_audio.resolve() if host_audio and host_audio.is_file() else (auto_wav if auto_wav.is_file() else None)
        return dossier_mp4, ha, "editorial-dossier-studio"

    raise FileNotFoundError(
        f"No host Reel found in {ep} (expected build/reel.mp4 for exhibit-b or 4_video.mp4 for editorial-dossier-studio)"
    )


def _has_audio_stream(media_path: Path) -> bool:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(media_path)],
        text=True,
    )
    return bool(out.strip())


def duck_foley_under_host_audio(
    host_source: Path,
    foley_cues: list[dict[str, Any]],
    out_wav: Path,
    *,
    total_duration_s: float,
    foley_gain: float = 0.82,
    duck_threshold: float = 0.04,
    duck_ratio: float = 6.0,
) -> dict[str, Any]:
    """Mix J-cut/L-cut MMAudio hook Foley under host narration using FFmpeg sidechaincompress + -14.0 LUFS loudnorm ($0.00 CPU)."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    host_has_audio = _has_audio_stream(host_source)

    with tempfile.TemporaryDirectory() as td:
        pre = Path(td) / "bridge_pre.wav"
        cmd = ["ffmpeg", "-y", "-v", "error"]
        fc: list[str] = []
        in_idx = 0

        if host_has_audio:
            cmd.extend(["-i", str(host_source)])
            fc.append(
                f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"apad=whole_dur={total_duration_s:.3f},atrim=0:{total_duration_s:.3f},"
                f"asetpts=PTS-STARTPTS,asplit=2[host_main][host_sc]"
            )
            in_idx += 1
        else:
            fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{total_duration_s:.3f}[host_main]")

        foley_labels: list[str] = []
        for k, cue in enumerate(foley_cues):
            wp = Path(cue["wav"])
            start_s = max(0.0, float(cue.get("start_s", 0.0)) - max(0.0, float(cue.get("lead_s", 0.0))))
            dur_s = max(0.10, float(cue.get("dur_s", 3.0)) + max(0.0, float(cue.get("lead_s", 0.0))) + max(0.0, float(cue.get("tail_s", 0.35))))
            gain = float(cue.get("gain", 1.0))
            fade_in = min(dur_s * 0.30, max(0.08, float(cue.get("lead_s", 0.12))))
            fade_out = min(dur_s * 0.35, max(0.16, float(cue.get("tail_s", 0.35))))
            delay_ms = int(round(start_s * 1000.0))

            cmd.extend(["-i", str(wp)])
            fc.append(
                f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"aloop=loop=-1:size=480000,atrim=0:{dur_s:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d={fade_in:.3f},afade=t=out:st={max(0.0, dur_s - fade_out):.3f}:d={fade_out:.3f},"
                f"volume={gain:.3f},adelay={delay_ms}|{delay_ms},apad=whole_dur={total_duration_s:.3f},"
                f"atrim=0:{total_duration_s:.3f}[fc{k}]"
            )
            foley_labels.append(f"[fc{k}]")
            in_idx += 1

        if foley_labels:
            if len(foley_labels) == 1:
                fc.append(f"{foley_labels[0]}highpass=f=45,volume={foley_gain:.3f}[foley_bus]")
            else:
                fc.append(
                    f"{''.join(foley_labels)}amix=inputs={len(foley_labels)}:duration=first:normalize=0,"
                    f"highpass=f=45,volume={foley_gain:.3f}[foley_bus]"
                )
            if host_has_audio:
                fc.append(
                    f"[foley_bus][host_sc]sidechaincompress=threshold={duck_threshold:.3f}:"
                    f"ratio={duck_ratio:.1f}:attack=25:release=280:makeup=1[foley_ducked]"
                )
                fc.append("[host_main][foley_ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.92[mix]")
            else:
                fc.append("[foley_bus]alimiter=limit=0.92[mix]")
        else:
            fc.append("[host_main]alimiter=limit=0.92[mix]")

        cmd.extend(["-filter_complex", ";".join(fc), "-map", "[mix]", "-ar", "48000", "-ac", "2", str(pre)])
        subprocess.run(cmd, check=True)

        p1 = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(pre), "-af", "loudnorm=I=-14.0:TP=-1.2:LRA=7.0:print_format=json", "-f", "null", "-"],
            capture_output=True, text=True, check=True,
        )
        st = json.loads(p1.stderr[p1.stderr.rfind("{") : p1.stderr.rfind("}") + 1])
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-i", str(pre),
                "-af", (
                    f"loudnorm=I=-14.0:TP=-1.2:LRA=7.0:linear=true:"
                    f"measured_I={st['input_i']}:measured_LRA={st['input_lra']}:"
                    f"measured_TP={st['input_tp']}:measured_thresh={st['input_thresh']}:"
                    f"offset={st['target_offset']}"
                ),
                "-ar", "48000", "-ac", "2", str(out_wav),
            ],
            check=True,
        )
        p2 = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(out_wav), "-af", "loudnorm=I=-14:TP=-1.2:LRA=7:print_format=json", "-f", "null", "-"],
            capture_output=True, text=True, check=True,
        )
        j2 = json.loads(p2.stderr[p2.stderr.rfind("{") : p2.stderr.rfind("}") + 1])
        return {
            "out_wav": str(out_wav),
            "lufs": float(j2["input_i"]),
            "true_peak_db": float(j2["input_tp"]),
            "foley_cues": len(foley_cues),
            "ducked": bool(host_has_audio and foley_cues),
        }


def _read_rgb_frames(mp4_path: Path) -> list[np.ndarray]:
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(mp4_path), "-vf", f"scale={W}:{H},fps={FPS}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    )
    fb = W * H * 3
    return [np.frombuffer(raw[i * fb : (i + 1) * fb], dtype=np.uint8).reshape(H, W, 3) for i in range(len(raw) // fb)]


def build_hybrid_editorial_reel(
    host_video: Path,
    spec: dict[str, Any],
    out_mp4: Path,
    *,
    base_dir: Path | None = None,
    host_audio: Path | None = None,
    out_strip: Path | None = None,
) -> dict[str, Any]:
    """Composite cinema hooks, framed breakout plates with live light spill, and auto-ducked MMAudio Foley onto ANY host editorial MP4."""
    base = (base_dir or host_video.parent).resolve()

    def _res(p: str | None) -> Path | None:
        if not p:
            return None
        pp = Path(p)
        return pp if pp.is_absolute() else (base / pp)

    host_frames = _read_rgb_frames(host_video)
    if not host_frames:
        raise RuntimeError(f"Empty host video: {host_video}")
    n_total = len(host_frames)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        # 1) Optional Opening Cinema Hook (with optional speed ramp, Kodak 35mm optics, and smooth morph into editorial card)
        hook_cfg = spec.get("hook")
        if hook_cfg:
            hp = _res(hook_cfg["mp4"])
            assert hp is not None and hp.is_file(), f"Missing hook mp4: {hp}"
            work_hook = hp
            if hook_cfg.get("speed_ramp"):
                work_hook = apply_speed_ramp(
                    work_hook,
                    tmp / "hook_ramped.mp4",
                    keyframes=[(float(a), float(b)) for a, b in hook_cfg["speed_ramp"]],
                    out_duration_s=hook_cfg.get("duration_s"),
                )
            if hook_cfg.get("emulsion_stock"):
                work_hook = apply_film_emulsion(
                    work_hook,
                    tmp / "hook_35mm.mp4",
                    stock=str(hook_cfg["emulsion_stock"]),
                    preset="fast",
                )
            if hook_cfg.get("morph_to_box"):
                tx, ty, tw, th = [int(v) for v in hook_cfg["morph_to_box"]]
                bg_rgb = tuple(int(v) for v in hook_cfg.get("bg_rgb", (247, 243, 234)))
                hold_f = int(hook_cfg.get("hold_full_frames", 18))
                morph_f = int(hook_cfg.get("morph_frames", 12))
                tot_f = int(hook_cfg.get("total_frames", hold_f + morph_f + 15))
                work_hook = render_fullbleed_to_frame_morph(
                    work_hook,
                    tmp / "hook_morphed.mp4",
                    target_box=(tx, ty, tw, th),
                    hold_full_frames=hold_f,
                    morph_frames=morph_f,
                    total_out_frames=tot_f,
                    bg_rgb=(bg_rgb[0], bg_rgb[1], bg_rgb[2]),
                )
            hook_frames = _read_rgb_frames(work_hook)
            replace_n = min(n_total, len(hook_frames))
            for i in range(replace_n):
                host_frames[i] = hook_frames[i]

        # 2) Optional Framed Living Inset Plates (live ambient paper/noir light spill + optional 3D foreground break-out!)
        for idx, ins in enumerate(spec.get("insets") or []):
            ip = _res(ins["mp4"])
            assert ip is not None and ip.is_file(), f"Missing inset mp4: {ip}"
            work_ins = ip
            if ins.get("emulsion_stock"):
                work_ins = apply_film_emulsion(work_ins, tmp / f"ins_{idx}_35mm.mp4", stock=str(ins["emulsion_stock"]), preset="fast")
            ins_frames = _read_rgb_frames(work_ins)
            if not ins_frames:
                continue

            f_start = max(0, int(round(float(ins.get("start_s", 0.0)) * FPS)))
            f_end = min(n_total, int(round(float(ins.get("end_s", n_total / float(FPS))) * FPS)))
            if f_end <= f_start:
                continue

            tx, ty, tw, th = [int(v) for v in ins["target_box"]]
            spill = float(ins.get("light_spill", 0.16))
            border_w = int(ins.get("border_width", 3))
            border_col = tuple(int(v) for v in ins.get("border_color", (22, 31, 48)))
            do_breakout = bool(ins.get("breakout", False))
            margin = int(ins.get("breakout_margin_px", 88)) if do_breakout else 0
            cutoff = float(ins.get("depth_cutoff", 0.56))
            soft = max(1e-3, float(ins.get("softness", 0.07)))

            mask_frames: list[np.ndarray] = []
            if do_breakout:
                mdir = _res(ins.get("depth_dir")) or (tmp / f"mask_{idx}")
                mmode = str(ins.get("mask_mode", "depth"))
                if mmode == "birefnet":
                    mfiles = sorted(mdir.glob("matte_*.png"))
                    if not mfiles:
                        from scripts.video_depth import extract_birefnet_mattes
                        mfiles = extract_birefnet_mattes(work_ins, mdir)
                else:
                    mfiles = sorted(mdir.glob("vdepth_*.png")) or sorted(mdir.glob("depth_*.png"))
                    if not mfiles:
                        from scripts.video_depth import extract_video_depth_maps
                        mfiles = extract_video_depth_maps(work_ins, mdir)
                from scripts.blender_rigs import _read_depth_png_linear
                mask_frames = [
                    _read_depth_png_linear(p) if p.name.startswith("depth_")
                    else np.asarray(Image.open(p).convert("L"), dtype=np.float32) / 255.0
                    for p in mfiles
                ]

            ex0, ey0 = max(0, tx - margin // 2), max(0, ty - margin)
            ex1, ey1 = min(W, tx + tw + margin // 2), min(H, ty + th)
            ew, eh = ex1 - ex0, ey1 - ey0
            in_box = np.zeros((eh, ew), dtype=np.float32)
            in_box[ty - ey0 : ty - ey0 + th, tx - ex0 : tx - ex0 + tw] = 1.0

            span = max(1, f_end - f_start)
            for k, fi in enumerate(range(f_start, f_end)):
                u = k / max(1, span - 1)
                src_rgb = ins_frames[min(len(ins_frames) - 1, k % len(ins_frames))]
                sc = max(ew / float(W), eh / float(H)) * (1.0 + 0.03 * u)
                rw, rh = max(ew, int(round(W * sc))), max(eh, int(round(H * sc)))
                x0, y0 = (rw - ew) // 2, int(round((rh - eh) * 0.44))
                p_exp = np.asarray(Image.fromarray(src_rgb).resize((rw, rh), Image.Resampling.LANCZOS).crop((x0, y0, x0 + ew, y0 + eh)), dtype=np.uint8)
                p_box = p_exp[ty - ey0 : ty - ey0 + th, tx - ex0 : tx - ex0 + tw]

                canvas = apply_paper_light_spill(host_frames[fi], p_box, (tx, ty, tw, th), strength=spill).copy()
                canvas[ty : ty + th, tx : tx + tw] = p_box
                if border_w > 0:
                    imc = Image.fromarray(canvas, mode="RGB")
                    ImageDraw.Draw(imc).rectangle(
                        [tx - border_w, ty - border_w, tx + tw + border_w, ty + th + border_w],
                        outline=(border_col[0], border_col[1], border_col[2]),
                        width=border_w,
                    )
                    canvas = np.asarray(imc, dtype=np.uint8).copy()

                if do_breakout and mask_frames:
                    mf = u * (len(mask_frames) - 1)
                    m0, m1 = min(len(mask_frames) - 1, int(mf)), min(len(mask_frames) - 1, int(mf) + 1)
                    raw_m = mask_frames[m0] * (1.0 - (mf - m0)) + mask_frames[m1] * (mf - m0)
                    m_res = np.asarray(
                        Image.fromarray(np.clip(raw_m * 255.0, 0, 255).astype(np.uint8)).resize((rw, rh), Image.Resampling.BILINEAR),
                        dtype=np.float32,
                    ) / 255.0
                    m_exp = m_res[y0 : y0 + eh, x0 : x0 + ew]
                    fg_a = np.clip((m_exp - cutoff) / soft + 0.5, 0.0, 1.0)
                    br_a = fg_a * (1.0 - in_box)
                    if float(br_a.max()) > 0.02:
                        sh_im = Image.fromarray(np.clip(br_a * 255.0, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=10))
                        sh_arr = (np.asarray(sh_im, dtype=np.float32) / 255.0) * 0.26
                        sh_shift = np.zeros_like(sh_arr)
                        sh_shift[12:, 8:] = sh_arr[:-12, :-8]
                        sp3 = (sh_shift * (1.0 - in_box))[:, :, None]
                        roi = canvas[ey0:ey1, ex0:ex1].astype(np.float32)
                        canvas[ey0:ey1, ex0:ex1] = np.clip(roi * (1.0 - sp3) + np.array([32.0, 22.0, 14.0]) * sp3, 0, 255).astype(np.uint8)
                        a3 = br_a[:, :, None]
                        roi = canvas[ey0:ey1, ex0:ex1].astype(np.float32)
                        canvas[ey0:ey1, ex0:ex1] = np.clip(roi * (1.0 - a3) + p_exp.astype(np.float32) * a3, 0, 255).astype(np.uint8)
                host_frames[fi] = canvas

        # 3) Mix auto-ducked J-cut MMAudio hook Foley under host narration
        total_dur_s = n_total / float(FPS)
        foley_cues = [
            {**c, "wav": str(_res(c["wav"]))}
            for c in (spec.get("foley_cues") or [])
            if _res(c.get("wav")) and _res(c.get("wav")).is_file()
        ]
        audio_src = host_audio if (host_audio and host_audio.is_file()) else host_video
        master_wav = tmp / "bridge_audio.wav"
        mix_info = duck_foley_under_host_audio(
            audio_src,
            foley_cues,
            master_wav,
            total_duration_s=total_dur_s,
            foley_gain=float(spec.get("foley_gain", 0.82)),
        )

        # 4) Encode final broadcast 1080x1920 @ 30fps CFR BT.709 hybrid master
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.Popen(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
                "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                "-i", str(master_wav),
                "-map", "0:v", "-map", "1:a", "-shortest",
                "-c:a", "aac", "-b:a", "192k",
                "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-movflags", "+faststart", str(out_mp4),
            ],
            stdin=subprocess.PIPE,
        )
        assert proc.stdin is not None
        for fr in host_frames:
            proc.stdin.write(fr.tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"FFmpeg encode failed for hybrid editorial master: {out_mp4}")

    if out_strip:
        extract_contact_strip(out_mp4, out_strip, count=8, cols=4)
    return {"out_mp4": str(out_mp4), "probe": probe_reel_mp4(out_mp4), "audio": mix_info}


def main() -> int:
    ap = argparse.ArgumentParser(description="Host-agnostic editorial bridge ($0.00 CPU) for exhibit-b & editorial-dossier-studio.")
    ap.add_argument("--host-video", type=Path, default=None, help="Direct path to any 1080x1920@30fps host MP4")
    ap.add_argument("--episode-dir", type=Path, default=None, help="Auto-detect exhibit-b (build/reel.mp4) or editorial-dossier-studio (4_video.mp4)")
    ap.add_argument("--host-audio", type=Path, default=None, help="Optional separate host narration WAV")
    ap.add_argument("--bridge-spec", type=Path, required=True, help="JSON spec declaring hook, insets, and MMAudio foley_cues")
    ap.add_argument("--out-mp4", type=Path, required=True)
    ap.add_argument("--out-strip", type=Path, default=None)
    args = ap.parse_args()

    hv, ha, host_kind = resolve_host_episode(host_video=args.host_video, episode_dir=args.episode_dir, host_audio=args.host_audio)
    spec = json.loads(args.bridge_spec.read_text(encoding="utf-8"))
    res = build_hybrid_editorial_reel(hv, spec, args.out_mp4, base_dir=args.bridge_spec.parent, host_audio=ha, out_strip=args.out_strip)
    res["host_kind"] = host_kind
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
