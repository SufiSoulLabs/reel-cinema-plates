#!/usr/bin/env python3
"""Multi-Beat Hero Sequence Director & Rough-to-Fine Cut Editor (v6.0).

Implements documented multi-shot AI filmmaking practices:
  - CamPilot (arXiv:2609.10943) constrained camera-work schema (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`)
  - FilMaster (arXiv:2506.18899) curated cinematography patterns + Two-Stage Rough Cut -> Fine Cut editing (`edl.json`)
  - Concurrent multi-engine cloud execution: Modal L4 (`blender_worker`) + Modal H100 (`cinema_worker`) + Modal L40S (`soundstage`)
  - Mandatory duration-padded stereo audio muxing + `tempo_gate.py` quantitative QA before delivery
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PATTERNS_PATH = ROOT / "references" / "cinematography_patterns.json"

ALLOWED_SHOT_SIZES = frozenset({"ECU", "CU", "MCU", "MS", "WS", "EWS"})
ALLOWED_CAMERA_ANGLES = frozenset({"eye_level", "low_angle", "high_angle", "overhead", "dutch"})
ALLOWED_CAMERA_MOTIONS = frozenset({
    "static", "dolly_in", "dolly_out", "truck", "pan", "tilt", "orbit", "crane", "flythrough", "whip"
})
ALLOWED_ENGINES = frozenset({
    "blender_native", "vace_depth_style", "i2v_a14b", "vace_matchcut", "vace_3d_project", "vace_3d_photo", "prebuilt_mp4"
})
ALLOWED_TRANSITIONS = frozenset({"hard_cut", "match_cut"})


def load_cinematography_patterns() -> dict[str, Any]:
    """Load curated multi-shot film-grammar patterns from references/cinematography_patterns.json."""
    return json.loads(PATTERNS_PATH.read_text(encoding="utf-8"))["patterns"]


def validate_hero_sequence(spec: dict[str, Any]) -> list[str]:
    """Validate a v6.0 hero_sequence.json manifest offline ($0.00) against CamPilot/FilMaster/exhibit-b rules."""
    from scripts.cinema_optics import EXHIBIT_B_BANNED_LIGHT_EVENTS
    from scripts.cinema_worker import ALLOWED_LOOKS, DEFAULT_LOOK
    from scripts.soundstage import check_exhibit_b_audio_safety

    errors: list[str] = []
    if not isinstance(spec, dict):
        return ["Manifest root must be a JSON object"]

    look = str(spec.get("look") or DEFAULT_LOOK).strip()
    if look not in ALLOWED_LOOKS:
        errors.append(f"Invalid look {look!r}; allowed={sorted(ALLOWED_LOOKS)}")
    exhibit_b_safe = bool(spec["exhibit_b_safe"]) if ("exhibit_b_safe" in spec and spec["exhibit_b_safe"] is not None) else (look == "graphic_twilight")

    pat = spec.get("pattern")
    if pat is not None:
        pats = load_cinematography_patterns()
        if str(pat) not in pats:
            errors.append(f"Unknown cinematography pattern {pat!r}; allowed={sorted(pats)}")

    beats = spec.get("beats")
    if not isinstance(beats, list) or not beats:
        return errors + ["'beats' must be a non-empty list"]

    total_dur = sum(float(b.get("duration_s", 0.0)) for b in beats if isinstance(b, dict))
    single_override = bool(spec.get("single_take_override", False))
    if len(beats) < 2 and total_dur >= 4.5 and not single_override:
        errors.append(
            f"Multi-beat directing required for {total_dur:.1f}s hero sequence (got {len(beats)} beat). "
            "Use 2-4 beats from references/cinematography_patterns.json (or set single_take_override=True with non-dolly motion)."
        )
    if len(beats) == 1 and single_override:
        b0 = beats[0]
        if str(b0.get("camera_motion", "")).strip() == "dolly_in":
            errors.append("single_take_override=True cannot use a plain 'dolly_in' push-in; choose orbit/flythrough/crane.")

    seen_keys: set[str] = set()
    prev_pair: tuple[str, str] | None = None
    for i, b in enumerate(beats):
        if not isinstance(b, dict):
            errors.append(f"beats[{i}]: must be an object")
            continue
        key = str(b.get("key") or "").strip()
        if not key or not all(c.isalnum() or c == "_" for c in key):
            errors.append(f"beats[{i}]: invalid alphanumeric/underscore key {key!r}")
        elif key in seen_keys:
            errors.append(f"beats[{i}]: duplicate key {key!r}")
        seen_keys.add(key)

        sz = str(b.get("shot_size") or "").strip()
        ang = str(b.get("camera_angle") or "").strip()
        mot = str(b.get("camera_motion") or "").strip()
        eng = str(b.get("engine") or "").strip()
        tr = str(b.get("transition_in") or "hard_cut").strip()
        dur = float(b.get("duration_s") or 0.0)

        if sz not in ALLOWED_SHOT_SIZES:
            errors.append(f"beats[{i}] ({key}): invalid shot_size {sz!r}; allowed={sorted(ALLOWED_SHOT_SIZES)}")
        if ang not in ALLOWED_CAMERA_ANGLES:
            errors.append(f"beats[{i}] ({key}): invalid camera_angle {ang!r}; allowed={sorted(ALLOWED_CAMERA_ANGLES)}")
        if mot not in ALLOWED_CAMERA_MOTIONS:
            errors.append(f"beats[{i}] ({key}): invalid camera_motion {mot!r}; allowed={sorted(ALLOWED_CAMERA_MOTIONS)}")
        if eng not in ALLOWED_ENGINES:
            errors.append(f"beats[{i}] ({key}): invalid engine {eng!r}; allowed={sorted(ALLOWED_ENGINES)}")
        if tr not in ALLOWED_TRANSITIONS:
            errors.append(f"beats[{i}] ({key}): invalid transition_in {tr!r}; allowed={sorted(ALLOWED_TRANSITIONS)}")
        if not (0.6 <= dur <= 6.0):
            errors.append(f"beats[{i}] ({key}): duration_s must be in [0.6, 6.0], got {dur}")
        if not str(b.get("action") or "").strip():
            errors.append(f"beats[{i}] ({key}): non-empty 'action' describing what changes on screen is required")

        pair = (sz, mot)
        if prev_pair is not None and pair == prev_pair:
            errors.append(f"beats[{i}] ({key}): consecutive identical (shot_size, camera_motion)={pair}; vary framing or move")
        prev_pair = pair

        le = b.get("light_event")
        if exhibit_b_safe and le is not None and str(le).strip() in EXHIBIT_B_BANNED_LIGHT_EVENTS:
            errors.append(f"beats[{i}] ({key}): light_event {le!r} banned when exhibit_b_safe=True")

        if eng == "blender_native" and not b.get("blender_script"):
            errors.append(f"beats[{i}] ({key}): engine='blender_native' requires 'blender_script'")
        if eng == "prebuilt_mp4" and not b.get("mp4"):
            errors.append(f"beats[{i}] ({key}): engine='prebuilt_mp4' requires 'mp4'")

    if exhibit_b_safe and isinstance(spec.get("soundstage"), dict):
        for w in check_exhibit_b_audio_safety(spec["soundstage"]):
            errors.append(f"soundstage (exhibit_b_safe=True): {w}")

    return errors


def assemble_edl(
    edl: list[dict[str, Any]],
    out_mp4: Path,
    *,
    audio_wav: Path | None = None,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
) -> dict[str, Any]:
    """Assemble editable Rough/Fine Cut EDL (trim_start_s, trim_end_s, speed) -> 1080x1920 @ 30fps CFR BT.709 MP4."""
    from scripts.soundstage import mux_video_audio

    if not edl:
        raise ValueError("EDL must contain at least one beat entry")

    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    beat_boundaries: list[tuple[str, float, float]] = []

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        seg_files: list[Path] = []
        cursor_s = 0.0
        for idx, item in enumerate(edl):
            src = Path(item["mp4"])
            if not src.is_file():
                raise FileNotFoundError(f"EDL beat[{idx}] missing mp4: {src}")
            t_start = max(0.0, float(item.get("trim_start_s", 0.0)))
            dur_s = item.get("duration_s")
            t_end = item.get("trim_end_s")
            speed = max(0.25, min(4.0, float(item.get("speed", 1.0))))
            seg_out = tmp / f"seg_{idx:02d}.mp4"

            vf_parts = [
                f"scale={width}:{height}:force_original_aspect_ratio=increase",
                f"crop={width}:{height}",
            ]
            if abs(speed - 1.0) > 1e-3:
                vf_parts.append(f"setpts=PTS/{speed:.4f}")
            vf_parts.extend([f"fps={fps}", "setsar=1"])

            cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{t_start:.3f}", "-i", str(src)]
            if t_end is not None:
                clip_in_dur = max(0.2, float(t_end) - t_start)
                cmd.extend(["-t", f"{clip_in_dur:.3f}"])
            elif dur_s is not None:
                cmd.extend(["-t", f"{max(0.2, float(dur_s) * speed):.3f}"])
            cmd.extend([
                "-an", "-vf", ",".join(vf_parts),
                "-c:v", "libx264", "-preset", "fast", "-crf", "15",
                "-pix_fmt", "yuv420p", "-r", str(fps), "-vsync", "cfr",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                str(seg_out),
            ])
            subprocess.run(cmd, check=True)

            seg_dur = float(
                subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(seg_out)],
                    text=True,
                ).strip()
            )
            beat_boundaries.append((str(item.get("key") or f"beat_{idx+1:02d}"), round(cursor_s, 3), round(cursor_s + seg_dur, 3)))
            cursor_s += seg_dur
            seg_files.append(seg_out)

        concat_txt = tmp / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in seg_files) + "\n", encoding="utf-8")
        silent_mp4 = tmp / "assembled_silent.mp4" if audio_wav is not None else out_mp4
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                "-pix_fmt", "yuv420p", "-r", str(fps), "-vsync", "cfr",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-movflags", "+faststart", str(silent_mp4),
            ],
            check=True,
        )

        if audio_wav is not None and Path(audio_wav).is_file():
            mux_video_audio(silent_mp4, Path(audio_wav), out_mp4)

    return {
        "out_mp4": str(out_mp4),
        "total_duration_s": round(cursor_s, 3),
        "beats": beat_boundaries,
        "has_audio": bool(audio_wav is not None and Path(audio_wav).is_file()),
    }


def direct_hero_sequence(
    manifest_path: Path,
    out_dir: Path,
    *,
    run_qa: bool = True,
    warm_cache: bool = False,
) -> dict[str, Any]:
    """Execute a full v6.0 multi-beat hero sequence concurrently across Modal L4 + H100 + L40S, assemble EDL & run tempo_gate."""
    from scripts.blender_worker import render_blender_beat
    from scripts.cinema_worker import DEFAULT_LOOK, generate_plates
    from scripts.soundstage import run_soundstage
    from scripts.tempo_gate import evaluate_hero_video

    t0 = time.perf_counter()
    manifest_path = Path(manifest_path).resolve()
    base_dir = manifest_path.parent
    spec = json.loads(manifest_path.read_text(encoding="utf-8"))
    errs = validate_hero_sequence(spec)
    if errs:
        raise ValueError("Invalid hero_sequence manifest:\n  - " + "\n  - ".join(errs))

    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    look = str(spec.get("look") or DEFAULT_LOOK).strip()
    exhibit_b_safe = bool(spec["exhibit_b_safe"]) if ("exhibit_b_safe" in spec and spec["exhibit_b_safe"] is not None) else (look == "graphic_twilight")

    def _res(p: str | None) -> Path | None:
        if not p:
            return None
        pp = Path(p)
        return pp if pp.is_absolute() else (base_dir / pp)

    beats = spec["beats"]
    blender_beats = [b for b in beats if b["engine"] == "blender_native"]
    h100_beats = [b for b in beats if b["engine"] in ("i2v_a14b", "vace_matchcut", "vace_3d_project", "vace_3d_photo", "vace_depth_style")]
    sound_spec = spec.get("soundstage")

    # Stage 1: Concurrent cloud execution (Modal L4 Blender + Modal H100 Wan/VACE + Modal L40S Soundstage)
    def _run_blender() -> dict[str, Path]:
        out_map: dict[str, Path] = {}
        for b in blender_beats:
            b_key = str(b["key"])
            script_p = _res(b["blender_script"])
            assert script_p is not None and script_p.is_file(), f"Missing blender_script: {script_p}"
            n_f = int(b.get("frames") or max(24, int(round(float(b["duration_s"]) * 30.0)) + 6))
            mp4_p = out_dir / "beats" / f"{b_key}.mp4"
            assets_p = {ak: _res(av) for ak, av in (b.get("assets") or {}).items()}
            render_blender_beat(
                script_p,
                out_dir / "blender" / b_key,
                num_frames=n_f,
                samples=int(b.get("samples", 48)),
                chunk_size=int(b.get("chunk_size", 24)),
                look=look,
                mode="beauty",
                assets_paths={k: v for k, v in assets_p.items() if v is not None},
                out_mp4=mp4_p,
            )
            out_map[b_key] = mp4_p
        return out_map

    def _run_h100() -> dict[str, Path]:
        if not h100_beats:
            return {}
        shots_payload: list[dict[str, Any]] = []
        for b in h100_beats:
            sh = dict(b)
            sh["mode"] = sh.pop("engine")
            sh.setdefault("look", look)
            sh.setdefault("exhibit_b_safe", exhibit_b_safe)
            sh.setdefault("role", "hero_full")
            sh.setdefault("gpu_finish", True)
            for pf in ("hero_image", "last_image", "frame_start", "frame_end", "control_video_mp4", "projected_rgb_mp4", "disocclusion_mask_mp4", "backdrop_image", "palette_ref_image"):
                if sh.get(pf):
                    sh[pf] = str(_res(sh[pf]))
            shots_payload.append(sh)
        shots_json = out_dir / "_h100_shots.json"
        shots_json.write_text(json.dumps({"shots": shots_payload}, indent=2), encoding="utf-8")
        generate_plates(shots_json, out_dir / "beats", warm_cache=warm_cache)
        return {str(b["key"]): out_dir / "beats" / f"{b['key']}.mp4" for b in h100_beats}

    def _run_audio() -> Path | None:
        if not sound_spec:
            return None
        s_copy = dict(sound_spec)
        target_dur = sum(float(b["duration_s"]) for b in beats)
        s_copy["total_duration_s"] = max(float(s_copy.get("total_duration_s") or 0.0), target_dur + 0.5)
        s_json = out_dir / "_soundstage.json"
        s_json.write_text(json.dumps(s_copy, indent=2), encoding="utf-8")
        run_soundstage(s_json, out_dir / "audio")
        return out_dir / "audio" / "master_cinema_audio.wav"

    with ThreadPoolExecutor(max_workers=3) as pool:
        f_bl = pool.submit(_run_blender)
        f_h1 = pool.submit(_run_h100)
        f_au = pool.submit(_run_audio)
        beat_mp4s: dict[str, Path] = {}
        beat_mp4s.update(f_bl.result())
        beat_mp4s.update(f_h1.result())
        audio_wav = f_au.result()

    for b in beats:
        if b["engine"] == "prebuilt_mp4":
            bp = _res(b["mp4"])
            assert bp is not None and bp.is_file(), f"Missing prebuilt_mp4: {bp}"
            beat_mp4s[str(b["key"])] = bp

    # Stage 2: Write editable edl.json + Assemble Rough/Fine Cut MP4
    edl: list[dict[str, Any]] = []
    for b in beats:
        k = str(b["key"])
        entry: dict[str, Any] = {
            "key": k,
            "mp4": str(beat_mp4s[k]),
            "trim_start_s": float(b.get("trim_start_s", 0.0)),
            "duration_s": float(b["duration_s"]),
            "speed": float(b.get("speed", 1.0)),
        }
        if b.get("trim_end_s") is not None:
            entry["trim_end_s"] = float(b["trim_end_s"])
        edl.append(entry)

    edl_path = out_dir / "edl.json"
    edl_path.write_text(json.dumps({"title": spec.get("title", "hero"), "audio_wav": str(audio_wav) if audio_wav else None, "edl": edl}, indent=2) + "\n", encoding="utf-8")

    title_slug = "".join(c if (c.isalnum() or c in "_-") else "_" for c in str(spec.get("title") or "hero_master")).strip("_") or "hero_master"
    final_mp4 = out_dir / f"{title_slug}.mp4"
    asm = assemble_edl(edl, final_mp4, audio_wav=audio_wav)

    qa: dict[str, Any] | None = None
    if run_qa:
        qa = evaluate_hero_video(
            final_mp4,
            out_dir=out_dir / "qa",
            beat_boundaries_s=asm["beats"],
            require_audio=bool(audio_wav is not None),
            require_multibeat=not bool(spec.get("single_take_override", False)),
        )

    return {
        "status": "OK",
        "out_mp4": str(final_mp4),
        "edl_path": str(edl_path),
        "assembly": asm,
        "qa": qa,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Direct & assemble a v6.0 multi-beat hero sequence (L4 + H100 + L40S).")
    ap.add_argument("manifest", type=Path, help="Path to hero_sequence.json (or edl.json with --reassemble)")
    ap.add_argument("--out-dir", type=Path, default=Path("outputs/hero"))
    ap.add_argument("--reassemble", action="store_true", help="Fast <2s Fine Cut re-assembly from an edited edl.json")
    ap.add_argument("--warm-cache", action="store_true")
    args = ap.parse_args()
    if args.reassemble:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        out_mp4 = args.out_dir / f"{data.get('title', 'hero_finecut')}.mp4"
        res = assemble_edl(data["edl"], out_mp4, audio_wav=Path(data["audio_wav"]) if data.get("audio_wav") else None)
        print(json.dumps(res, indent=2))
        return 0
    print(json.dumps(direct_hero_sequence(args.manifest, args.out_dir, warm_cache=args.warm_cache), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
