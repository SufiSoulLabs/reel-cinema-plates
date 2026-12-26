#!/usr/bin/env python3
"""Multi-Beat Hero Sequence Director & Rough-to-Fine Cut Editor (v7.0 — Host-Agnostic Colab + Modal).

Implements documented multi-shot filmmaking & hybrid 3D/AI hero practices:
  - CamPilot constrained camera-work schema (`shot_size`, `camera_angle`, `camera_motion`, `focal_mm`)
  - FilMaster 14 curated cinematography patterns + Two-Stage Rough Cut -> Fine Cut editing (`edl.json`)
  - Two Co-Equal Gold Lanes: Pure Blender 4.5 Optical/NPR (`blender_native` + 5 impossible-camera rigs) AND
    Blender-as-Director -> AI-as-Renderer (`i2v_ttm` / `i2v_ti2v_5b` Dual-Clock TTM + `i2v_a14b` + `vace_*`)
  - Non-linear `speed_ramp` curves (auto 60fps RIFE on slow-mo beats), optional 4-frame optical bridges,
    lossless `-c:v copy` concat, and Fine-Cut auto-resynced `-14 LUFS` J/L-cut audio (`at_beat`).
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
import re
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
    "static", "dolly_in", "dolly_out", "truck", "pan", "tilt", "orbit", "crane",
    "flythrough", "chase_follow", "whip", "dolly_zoom", "whip_pan", "bullet_orbit",
})
ALLOWED_ENGINES = frozenset({
    "blender_native", "vace_depth_style", "ltx25_layout", "i2v_a14b", "i2v_ttm", "i2v_ti2v_5b", "vace_matchcut", "prebuilt_mp4"
})
ALLOWED_COMPUTE_BACKENDS = frozenset({"modal", "local", "colab"})
ALLOWED_TRANSITIONS = frozenset({"hard_cut", "match_cut", "seamless_chain", "whip_pan_left", "whip_pan_right", "zoom_punch"})
OPTICAL_BRIDGE_TRANSITIONS = frozenset({"whip_pan_left", "whip_pan_right", "zoom_punch"})
ALLOWED_SPEED_RAMPS = frozenset({"linear", "bullet_freeze", "whip_accel", "impact_slowmo", "snap_ramp"})
SLOWMO_SPEED_RAMPS = frozenset({"bullet_freeze", "impact_slowmo"})
ALLOWED_CADENCES = frozenset({"smooth_30", "on_twos_15"})
ALLOWED_BEAT_JOBS = frozenset({"emotion", "action", "pressure", "reveal", "aftermath"})
ALLOWED_SCREEN_DIRS = frozenset({
    "left_to_right", "right_to_left", "toward_cam", "away_from_cam", "vertical_up", "vertical_down", "orbit",
})
TRUE_3D_ENGINES = frozenset({"blender_native", "i2v_ttm", "vace_depth_style", "ltx25_layout"})
TRUE_3D_ONLY_MOTIONS = frozenset({"bullet_orbit", "orbit", "flythrough", "chase_follow", "dolly_zoom"})
HERO_SPECTACLE_MOTIONS = frozenset({"bullet_orbit", "orbit", "flythrough", "chase_follow", "dolly_zoom", "whip", "whip_pan", "crane"})


def _is_true_3d_beat(beat: dict[str, Any]) -> bool:
    """Return True when a beat is backed by real 3D geometry/physics/camera trajectories rather than flat 2D photo-animation."""
    eng = str(beat.get("engine") or "").strip()
    if eng in TRUE_3D_ENGINES:
        return True
    if eng == "i2v_ti2v_5b" and bool(beat.get("guide_video_mp4") or beat.get("blender_script")):
        return True
    return False

# Hollow buzzwords & lazy direction phrases that cameras, light meters, and microphones cannot measure.
SLOP_BUZZWORDS = (
    "cinematic",
    "masterpiece",
    "ultra detailed",
    "hyperrealistic",
    "photorealistic",
    "award winning",
    "breathtaking",
    "stunning",
    "epic",
    "8k",
    "4k",
    "beautiful lighting",
    "dynamic camera",
    "intense moment",
    "powerful scene",
)

# Literal rig homonyms inside video-generation prompts trigger metal cranes, dolls, or frying pans (HANDBOOK section 5).
CAMERA_RIG_HOMONYMS = ("crane", "dolly", "pan")
AI_VIDEO_ENGINES = frozenset({"i2v_a14b", "i2v_ttm", "i2v_ti2v_5b", "vace_depth_style", "vace_matchcut", "ltx25_layout"})


def load_cinematography_patterns() -> dict[str, Any]:
    """Load curated multi-shot film-grammar patterns from references/cinematography_patterns.json."""
    return json.loads(PATTERNS_PATH.read_text(encoding="utf-8"))["patterns"]


STATIC_CAMERA_CUES = ("static", "locked", "fixed", "unmoving", "stationary", "tripod", "still camera", "still frame")
REAL_3D_ASSET_CUES = ("fetch_polyhaven_cc0", "fetch_smithsonian_cc0", "import_scene.gltf", ".glb", ".gltf", "import_mesh")


def check_blender_primitive_slop(script_src: str) -> str | None:
    """Warn when a full blender_native beauty script relies solely on raw Python primitives without scanned/sculpted 3D assets."""
    src = str(script_src or "")
    if "primitive_" in src and not any(cue in src for cue in REAL_3D_ASSET_CUES):
        return (
            "Raw primitive-only Blender scene detected (no CC0 Poly Haven / Smithsonian / .glb asset imports). "
            "Use this script as a 'clay_layout'/'depth_canny' 3D director for ltx25_layout or vace_depth_style, "
            "or load real scanned/sculpted 3D assets before shipping blender_native beauty."
        )
    return None


LTX_AUDIO_CUES = (
    "sound", "audio", "ambience", "ambient", "fountain", "water", "rain", "wind", "birds", "birdsong",
    "chime", "bell", "hum", "whisper", "footsteps", "splash", "crackle", "music", "cello", "piano",
    "echo", "silence", "quiet", "hush", "rustl", "drip", "thunder", "waves", "ocean", "voice", "dialogue",
    "shatter", "crack", "roar", "whoosh", "thump",
)


# Film-crew terms that image and video models paint as objects: real flags, windows, wires, lamps in shot
SET_WORDS = (
    "black flags?", "negative fill", "softbox(?:es)?", "window light", "gobos?", "scrims?", "reflectors?", "beauty dish",
    "hang(?:s|ing)? (?:weightless|in the air|in mid-?air)", "key light", "practicals?", "light stands?", "backdrop",
    # comparisons: "a rope of water" gave real rope, "thinner than a pencil" gave pencils
    r"(?:thinner|thicker|smaller|bigger|larger|shorter|longer) than an? \w+", r"(?:rope|blanket|carpet|wall|necklace|crown) of \w+",
)


def find_set_words(text: str) -> list[str]:
    """Crew terms and comparisons in a prompt that a model may paint as real objects in the frame."""
    return [m.group(0) for w in SET_WORDS if (m := re.search(rf"\b{w}\b", text.lower()))]


def lint_antislop_prompts(spec: dict[str, Any], *, base_dir: Path | None = None) -> list[str]:
    """Flag hollow buzzwords, homonym rig words, static beats missing camera-lock, LTX-2.5 tag soup, and 180-deg screen flips."""
    warnings: list[str] = []
    prev_dir: str | None = None
    prev_job_action: tuple[str, str] | None = None
    for i, b in enumerate(spec.get("beats") or []):
        if not isinstance(b, dict):
            continue
        key = str(b.get("key") or f"beat_{i + 1}")
        raw_prompt = str(b.get("prompt") or "").strip()
        prompt_l = raw_prompt.lower()
        txt = f"{prompt_l} {b.get('action', '')}".lower()
        hits = [w for w in SLOP_BUZZWORDS if re.search(rf"\b{re.escape(w)}\b", txt)]
        if hits:
            warnings.append(
                f"beats[{i}] ({key}): hollow anti-slop buzzwords {hits}; replace with observable physics "
                "(light source & direction, material wear, lens, concrete physical change)."
            )
        eng = str(b.get("engine") or "").strip()
        mot = str(b.get("camera_motion") or "").strip()
        if eng in AI_VIDEO_ENGINES and prompt_l:
            hom_hits = [w for w in CAMERA_RIG_HOMONYMS if re.search(rf"\b{w}\b", prompt_l)]
            if hom_hits:
                warnings.append(
                    f"beats[{i}] ({key}): literal homonym camera-rig word(s) {hom_hits} in video prompt "
                    "(can trigger literal cranes/dolls/frying pans); keep rig terms in JSON 'camera_motion' and describe visual movement instead."
                )
        if set_hits := find_set_words(prompt_l):
            warnings.append(
                f"beats[{i}] ({key}): crew term(s) {set_hits} may be painted as real objects; describe what the eye sees instead "
                "('soft light from the left', 'floats', 'dark reflections along the metal edges')."
            )
        if mot == "static" and eng in ("i2v_a14b", "i2v_ttm", "i2v_ti2v_5b") and prompt_l:
            if not any(cue in prompt_l for cue in STATIC_CAMERA_CUES):
                warnings.append(
                    f"beats[{i}] ({key}): camera_motion='static' on {eng} without explicit camera-lock phrasing "
                    "(add e.g. 'locked-off static frame, camera remains completely unmoving throughout')."
                )
        if eng == "ltx25_layout" and raw_prompt:
            n_commas = raw_prompt.count(",")
            n_sents = len([s for s in re.split(r"[.!?]+", raw_prompt) if s.strip()])
            if n_commas >= 6 and n_sents < 2:
                warnings.append(
                    f"beats[{i}] ({key}): ltx25_layout prompt looks like comma-separated tag soup ({n_commas} commas, "
                    f"{n_sents} sentence); rewrite as a flowing 4-8 sentence present-tense shot description."
                )
            if not b.get("audio_guide") and not any(cue in prompt_l for cue in LTX_AUDIO_CUES):
                warnings.append(
                    f"beats[{i}] ({key}): ltx25_layout generates synced audio natively — describe the ambient soundscape "
                    "in the prompt (or provide 'audio_guide') so LTX-2.5 does not invent random background noise."
                )
        if eng == "blender_native" and b.get("blender_script"):
            sp = (base_dir or Path()) / str(b["blender_script"])
            if sp.is_file():
                msg = check_blender_primitive_slop(sp.read_text(encoding="utf-8", errors="ignore"))
                if msg:
                    warnings.append(f"beats[{i}] ({key}): {msg}")
        sdir = str(b.get("screen_dir") or "").strip()
        tr = str(b.get("transition_in") or "hard_cut").strip()
        if sdir and prev_dir and {sdir, prev_dir} == {"left_to_right", "right_to_left"} and tr == "hard_cut" and mot != "orbit":
            warnings.append(
                f"beats[{i}] ({key}): 180-deg screen_dir flip ({prev_dir} -> {sdir}) on a hard_cut; "
                "preserve travel direction for clean eye-trace or bridge with an orbit/match_cut/neutral shot."
            )
        prev_dir = sdir or None
        bjob = str(b.get("beat_job") or "").strip().lower()
        act_norm = re.sub(r"\s+", " ", str(b.get("action") or "").strip().lower())
        if bjob and act_norm:
            cur_ja = (bjob, act_norm)
            if prev_job_action == cur_ja:
                warnings.append(
                    f"beats[{i}] ({key}): non-progressive duplicate (beat_job={bjob!r}, action) across consecutive beats; "
                    "each beat should advance action, raise pressure, or shift emotion."
                )
            prev_job_action = cur_ja
        else:
            prev_job_action = None
    return warnings


def check_subject_locks(spec: dict[str, Any]) -> list[str]:
    """Problems in the optional `subjects` table and in the beats that name them."""
    subs = spec.get("subjects")
    if subs is None:
        subs = {}
    if not isinstance(subs, dict):
        return ["'subjects' must map a short id to {'description': ..., 'sheet': ...}"]
    errors: list[str] = []
    for sid, s in subs.items():
        if not re.fullmatch(r"[A-Za-z_]\w*", str(sid)):
            errors.append(f"subjects.{sid}: use letters, digits and underscores only")
        desc = s.get("description") if isinstance(s, dict) else None
        if not isinstance(desc, str) or len(desc.split()) < 8:
            errors.append(f"subjects.{sid}: 'description' needs at least 8 words of fixed, visible facts (shape, material, colour, marks)")
    for i, b in enumerate(spec.get("beats") or []):
        if not isinstance(b, dict):
            continue
        named = b.get("subjects") or []
        if not isinstance(named, list):
            errors.append(f"beats[{i}] ({b.get('key')}): 'subjects' must be a list of ids")
            continue
        used = set(map(str, named)) | (set(re.findall(r"\{([A-Za-z_]\w*)\}", str(b.get("prompt") or ""))) if subs else set())
        errors += [f"beats[{i}] ({b.get('key')}): unknown subject {u!r}; defined={sorted(subs)}" for u in sorted(used - set(subs))]
    return errors


def apply_subject_locks(spec: dict[str, Any]) -> dict[str, Any]:
    """Put each recurring subject's fixed description, word for word, into every beat that shows it.

    A subject is anything that must look the same twice: a person, animal, object, vehicle or place. Write `{id}` in a prompt
    where it is first mentioned, or list the id in the beat's `subjects` to have the description added at the end.
    """
    subs = spec.get("subjects") or {}
    if not subs:
        return spec
    out = {**spec, "beats": [dict(b) if isinstance(b, dict) else b for b in spec.get("beats") or []]}
    for b in out["beats"]:
        if not isinstance(b, dict) or not b.get("prompt"):
            continue
        prompt = str(b["prompt"]).strip()
        for sid in dict.fromkeys([*re.findall(r"\{([A-Za-z_]\w*)\}", prompt), *map(str, b.get("subjects") or [])]):
            if sid not in subs:
                continue
            desc = str(subs[sid]["description"]).strip().rstrip(".")
            if desc in prompt:
                prompt = prompt.replace("{" + sid + "}", "the same subject")
            elif "{" + sid + "}" in prompt:
                prompt = prompt.replace("{" + sid + "}", desc, 1).replace("{" + sid + "}", "the same subject")
            else:
                prompt = f"{prompt} {desc[0].upper()}{desc[1:]}."
        b["prompt"] = prompt
    return out


CINEMATIC_FINISH = (
    "Finish it like an unretouched frame from a feature film shot on location with one camera. One main light with a clear direction and source; "
    "everything it misses falls away into soft, coloured shadow. A restrained palette of two or three related colours, natural saturation, "
    "with the strongest colour kept for one small area. Air between near and far. Surfaces show use: wear, damp, dust, uneven edges. "
    "Skin keeps its pores, fine hairs and small asymmetries. Focus falls off as it does through a real lens, highlights roll off gently, fine film grain."
)


def look_frame_brief(spec: dict[str, Any], beat_key: str, clay_frame: str) -> dict[str, Any]:
    """Prompt and ordered reference images for painting one look frame with an image-edit model.

    WanGP cannot combine layout control with subject references in one video pass, so a subject's identity is fixed here.
    `finish` on the beat or the manifest replaces `CINEMATIC_FINISH`, for example for an illustrated film; an empty string drops it.
    """
    beat = next((b for b in apply_subject_locks(spec)["beats"] if b.get("key") == beat_key), None)
    raw = next((b for b in spec["beats"] if b.get("key") == beat_key), None)
    if beat is None or raw is None:
        raise ValueError(f"Unknown beat {beat_key!r}")
    subs, refs = spec.get("subjects") or {}, [str(clay_frame)]
    named = dict.fromkeys([*re.findall(r"\{([A-Za-z_]\w*)\}", str(raw.get("prompt") or "")), *map(str, raw.get("subjects") or [])])
    lines = ["Repaint image 1, a plain 3D layout, as a finished film frame. Keep its camera, framing, and the position, pose, size and separation of everything in it. "
        "Add no new objects and join nothing that is apart."]
    for sid in named:
        if subs.get(sid, {}).get("sheet"):
            refs.append(str(subs[sid]["sheet"]))
            lines.append(f"Image {len(refs)} shows the {sid.replace('_', ' ')}: copy its shape, materials, colours and marks, never its pose, angle or background.")
    return {"beat": beat_key, "refs": refs, "prompt": " ".join(filter(None, [*lines, beat["prompt"], raw.get("finish", spec.get("finish", CINEMATIC_FINISH))]))}


NATIVE_24FPS_ENGINES = frozenset({"ltx25_layout", "i2v_ti2v_5b"})
CHAIN_PREV_LAST = "chain_prev_last"
FINE_CUT_TAIL_S = 0.60


def resolve_sequence_fps(spec: dict[str, Any]) -> int:
    """Timeline FPS: explicit `fps`, else 24 when any beat renders natively at 24fps (never pad 24 -> 30), else 30."""
    if spec.get("fps") is not None:
        return int(spec["fps"])
    engines = {str(b.get("engine") or "").strip() for b in (spec.get("beats") or []) if isinstance(b, dict)}
    return 24 if engines & NATIVE_24FPS_ENGINES else 30


def resolve_beat_out_fps(beat: dict[str, Any], seq_fps: int) -> int:
    """Delivery FPS for an AI beat: explicit override, 60fps for slow-mo ramps, native 24 for LTX, else the timeline FPS."""
    if beat.get("out_fps") is not None:
        return int(beat["out_fps"])
    if str(beat.get("speed_ramp") or "linear").strip() in SLOWMO_SPEED_RAMPS:
        return 60
    return 24 if str(beat.get("engine") or "").strip() == "ltx25_layout" else seq_fps


def _source_span_s(beat: dict[str, Any]) -> float:
    """Seconds of source footage a beat consumes, including its trimmed head and speed-up."""
    return float(beat.get("trim_start_s", 0.0)) + float(beat["duration_s"]) * max(0.25, min(4.0, float(beat.get("speed", 1.0))))


def _is_chained(beat: dict[str, Any]) -> bool:
    return str(beat.get("hero_image") or "").strip() == CHAIN_PREV_LAST


def rendered_seconds(beat: dict[str, Any], frames: int, out_fps: int) -> float | None:
    """Seconds of footage an AI engine delivers for `frames` (mirrors `cinema_worker.plan_rife_schedule`)."""
    eng = str(beat.get("engine") or "").strip()
    if eng in NATIVE_24FPS_ENGINES:
        return frames / 24.0
    if eng in ("i2v_a14b", "i2v_ttm", "vace_depth_style"):
        if out_fps == 30:
            return (2 * (frames - 1) + 1) / 30.0
        return (frames - 1) / 16.0 + 1.0 / out_fps
    return None


def smart_frames_for_beat(beat: dict[str, Any], *, base_fps: float | None = None, tail_s: float = FINE_CUT_TAIL_S) -> int:
    """Compute engine-FPS-aware Wan/VACE (4k+1) or LTX-2.5 (8k+1) frame count covering trim_start_s + duration_s*speed + `tail_s`."""
    eng = str(beat.get("engine") or "i2v_a14b").strip()
    if beat.get("frames") is not None:
        raw = int(beat["frames"])
        if eng == "ltx25_layout":
            return max(17, ((raw - 1) // 8) * 8 + 1)
        return max(17, ((raw - 1) // 4) * 4 + 1)
    if eng == "vace_matchcut":
        return 33
    eff_fps = float(base_fps) if base_fps is not None else (24.0 if eng in ("i2v_ti2v_5b", "ltx25_layout") else 16.0)
    # Stay within each engine's non-looping temporal horizon (LTX-2.5 renders proven 121-217f single-pass one-takes)
    max_f = 217 if eng == "ltx25_layout" else (97 if eff_fps >= 22.0 else 81)
    t_start = max(0.0, float(beat.get("trim_start_s", 0.0)))
    dur_s = float(beat.get("duration_s", 2.0))
    speed = max(0.25, min(4.0, float(beat.get("speed", 1.0))))
    # Symmetric 2x midpoint RIFE (16fps -> 32 frames/src-sec stamped at 30fps) runs 1.067x faster than raw 16fps
    tempo_scale = (30.0 / 32.0) if (eff_fps < 20.0 and int(beat.get("out_fps") or 30) == 30) else 1.0
    needed_s = t_start + (dur_s * speed) / tempo_scale + max(0.0, float(tail_s))
    needed_f = int(math.ceil(needed_s * eff_fps - 1e-6))
    if eng == "ltx25_layout":
        snapped = ((max(25, needed_f) - 1 + 7) // 8) * 8 + 1
    else:
        snapped = ((max(33, needed_f) - 1 + 3) // 4) * 4 + 1
    return min(max_f, snapped)


def plan_ltx_chains(beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return beat copies where every `chain_prev_last` handoff is frame-continuous.

    The incoming beat starts from the outgoing beat's LAST rendered frame, so the outgoing beat must play through to that
    frame (no discarded tail), and beats sharing one Blender world must render consecutive slices (1-frame overlap).
    """
    out = [dict(b) for b in beats]
    for i, b in enumerate(out):
        if str(b.get("engine") or "").strip() != "ltx25_layout":
            continue
        if b.get("frames") is None and b.get("blender_frame_start") is not None and b.get("blender_frame_end") is not None:
            b["frames"] = int(b["blender_frame_end"]) - int(b["blender_frame_start"]) + 1
        feeds_next = i + 1 < len(out) and _is_chained(out[i + 1])
        b["frames"] = smart_frames_for_beat(b, tail_s=0.0 if feeds_next else FINE_CUT_TAIL_S)
        if feeds_next and b.get("trim_end_s") is None:
            clip_s = b["frames"] / 24.0
            # The assembler drops one duplicate overlap frame at the head of a seamless_chain beat
            head = max(float(b.get("trim_start_s", 0.0)), 1.0 / 24.0 if b.get("transition_in") == "seamless_chain" else 0.0)
            b["trim_end_s"] = round(clip_s, 6)
            if str(b.get("speed_ramp") or "linear") == "linear":
                b["duration_s"] = round((clip_s - head) / max(0.25, min(4.0, float(b.get("speed", 1.0)))), 6)
        if _is_chained(b) and i > 0 and b.get("blender_script") and b["blender_script"] == out[i - 1].get("blender_script"):
            prev = out[i - 1]
            if b.get("blender_frame_start") is None and not b.get("control_video_mp4"):
                prev_start = int(prev.get("blender_frame_start") or 1)
                prev.setdefault("blender_frame_start", prev_start)
                prev.setdefault("blender_frame_end", prev_start + int(prev["frames"]) - 1)
                b["blender_frame_start"] = int(prev["blender_frame_end"])
                b.setdefault("blender_frame_end", int(b["blender_frame_start"]) + int(b["frames"]) - 1)
    # Every slice of one world must see the same NUM_FRAMES, or camera rigs replay a different path per slice
    world_len: dict[str, int] = {}
    for b in out:
        if b.get("blender_script") and b.get("blender_frame_end") is not None:
            sc = str(b["blender_script"])
            world_len[sc] = max(world_len.get(sc, 0), int(b["blender_frame_end"]))
    for b in out:
        if b.get("blender_frame_end") is not None and str(b.get("blender_script")) in world_len:
            b.setdefault("blender_total_frames", world_len[str(b["blender_script"])])
    return out


def _absolutize_sound_wavs(sound_spec: dict[str, Any], base_dir: Path) -> dict[str, Any]:
    """Resolve manifest-relative `wav` paths before the spec is rewritten into the output folder."""
    out = dict(sound_spec)
    for field in ("sfx_cues", "sfx_segments"):
        if out.get(field):
            out[field] = [
                {**c, "wav": str(base_dir / c["wav"])} if isinstance(c, dict) and c.get("wav") else c for c in out[field]
            ]
    return out


def resolve_soundstage_cues_to_beats(
    sound_spec: dict[str, Any],
    beat_boundaries: list[tuple[str, float, float]],
) -> dict[str, Any]:
    """Resolve symbolic `at_beat` + `offset_s` (J/L-cut pre-laps) into exact `start_s` timestamps from measured beat cuts."""
    by_key = {k: (float(t0), float(t1)) for k, t0, t1 in beat_boundaries}
    total_dur = max((float(t1) for _, _, t1 in beat_boundaries), default=0.0)
    out = dict(sound_spec)
    resolved_cues: list[dict[str, Any]] = []
    for cue in sound_spec.get("sfx_cues") or []:
        c = dict(cue)
        at_beat = c.get("at_beat")
        if at_beat and str(at_beat) in by_key:
            t0, t1 = by_key[str(at_beat)]
            anchor = t1 if str(c.get("anchor") or "start").strip().lower() == "end" else t0
            offset = float(c.get("offset_s", 0.0))
            c["start_s"] = round(max(0.0, anchor + offset), 3)
        resolved_cues.append(c)
    out["sfx_cues"] = resolved_cues
    if total_dur > 0.0:
        # Mix to exact picture length so the score's closing fade lands on the last frame instead of being cut off
        out["total_duration_s"] = round(total_dur, 3)
    return out


def _is_number(v: Any) -> bool:
    try:
        return math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def validate_hero_sequence(spec: dict[str, Any], *, strict_antislop: bool = False) -> list[str]:
    """Validate a v6.4 hero_sequence.json manifest offline ($0.00) against CamPilot/FilMaster/exhibit-b/anti-slop rules."""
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

    cb = spec.get("compute_backend")
    if cb is not None and str(cb).strip().lower() not in ALLOWED_COMPUTE_BACKENDS:
        errors.append(f"Invalid compute_backend {cb!r}; allowed={sorted(ALLOWED_COMPUTE_BACKENDS)}")
    bad_numbers = [
        f"{where}: {f!r} must be a number, got {obj[f]!r}"
        for where, obj in [("manifest", spec)] + [
            (f"beats[{i}] ({b.get('key')})", b) for i, b in enumerate(spec.get("beats") or []) if isinstance(b, dict)
        ]
        for f in ("fps", "duration_s", "trim_start_s", "trim_end_s", "speed", "frames", "out_fps")
        if obj.get(f) is not None and not _is_number(obj[f])
    ]
    if bad_numbers:
        return errors + bad_numbers
    if spec.get("fps") is not None and int(spec["fps"]) not in (24, 30):
        errors.append(f"Invalid fps {spec['fps']!r}; allowed=[24, 30]")
    elif spec.get("fps") is not None and int(spec["fps"]) == 30 and any(
        isinstance(b, dict) and b.get("engine") == "ltx25_layout" for b in (spec.get("beats") or [])
    ):
        errors.append("fps=30 pads native 24fps ltx25_layout beats into 5-frame pulldown stutter; use fps=24 (or omit fps)")

    pat = spec.get("pattern")
    if pat is not None:
        pats = load_cinematography_patterns()
        if str(pat) not in pats:
            errors.append(f"Unknown cinematography pattern {pat!r}; allowed={sorted(pats)}")

    errors.extend(check_subject_locks(spec))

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
            errors.append("single_take_override=True cannot use a plain 'dolly_in' push-in; choose orbit/flythrough/crane/dolly_zoom/bullet_orbit.")

    seq_fps = resolve_sequence_fps(spec)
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
        sr = str(b.get("speed_ramp") or "linear").strip()
        cad = str(b.get("cadence") or "smooth_30").strip()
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
        if sr not in ALLOWED_SPEED_RAMPS:
            errors.append(f"beats[{i}] ({key}): invalid speed_ramp {sr!r}; allowed={sorted(ALLOWED_SPEED_RAMPS)}")
        if cad not in ALLOWED_CADENCES:
            errors.append(f"beats[{i}] ({key}): invalid cadence {cad!r}; allowed={sorted(ALLOWED_CADENCES)}")
        if b.get("beat_job") is not None and str(b["beat_job"]).strip() not in ALLOWED_BEAT_JOBS:
            errors.append(f"beats[{i}] ({key}): invalid beat_job {b['beat_job']!r}; allowed={sorted(ALLOWED_BEAT_JOBS)}")
        if b.get("screen_dir") is not None and str(b["screen_dir"]).strip() not in ALLOWED_SCREEN_DIRS:
            errors.append(f"beats[{i}] ({key}): invalid screen_dir {b['screen_dir']!r}; allowed={sorted(ALLOWED_SCREEN_DIRS)}")
        max_dur = 16.0 if (single_override and len(beats) == 1) else 6.0
        if not (0.6 <= dur <= max_dur):
            errors.append(f"beats[{i}] ({key}): duration_s must be in [0.6, {max_dur}], got {dur}")
        if not str(b.get("action") or "").strip():
            errors.append(f"beats[{i}] ({key}): non-empty 'action' describing what changes on screen is required")

        pair = (sz, mot)
        if prev_pair is not None and pair == prev_pair and tr != "seamless_chain":
            errors.append(f"beats[{i}] ({key}): consecutive identical (shot_size, camera_motion)={pair}; vary framing or move")
        prev_pair = pair

        le = b.get("light_event")
        if exhibit_b_safe and le is not None and str(le).strip() in EXHIBIT_B_BANNED_LIGHT_EVENTS:
            errors.append(f"beats[{i}] ({key}): light_event {le!r} banned when exhibit_b_safe=True")

        if eng == "blender_native" and not b.get("blender_script"):
            errors.append(f"beats[{i}] ({key}): engine='blender_native' requires 'blender_script'")
        if eng == "i2v_ti2v_5b" and b.get("last_image"):
            errors.append(
                f"beats[{i}] ({key}): engine='i2v_ti2v_5b' ignores 'last_image' (expand_timesteps=True in Diffusers); "
                "use engine='i2v_a14b' or 'vace_matchcut' for first+last frame anchoring."
            )
        if eng == "i2v_ttm" and not (
            b.get("hero_image") and (b.get("guide_video_mp4") or b.get("blender_script"))
        ):
            errors.append(
                f"beats[{i}] ({key}): engine='i2v_ttm' requires 'hero_image' and a real 3D 'guide_video_mp4' or 'blender_script'"
            )
        if eng in ("ltx25_layout", "vace_depth_style"):
            if not (b.get("hero_image") and (b.get("control_video_mp4") or b.get("blender_script"))):
                errors.append(
                    f"beats[{i}] ({key}): engine={eng!r} requires 'hero_image' and a real 3D 'control_video_mp4' or 'blender_script'"
                )
            elif _is_chained(b):
                prev_b = beats[i - 1] if i > 0 and isinstance(beats[i - 1], dict) else {}
                if i == 0:
                    errors.append(
                        f"beats[{i}] ({key}): hero_image='chain_prev_last' requires a previous beat (cannot be used on beats[0])"
                    )
                elif eng != "ltx25_layout" or str(prev_b.get("engine") or "").strip() != "ltx25_layout":
                    errors.append(
                        f"beats[{i}] ({key}): hero_image='chain_prev_last' only works between two consecutive ltx25_layout beats"
                    )
                elif prev_b.get("frames") is not None:
                    spare = smart_frames_for_beat(prev_b) / 24.0 - float(prev_b.get("trim_start_s", 0.0)) - float(
                        prev_b.get("duration_s") or 0.0
                    ) * float(prev_b.get("speed", 1.0))
                    if spare > 0.40:
                        errors.append(
                            f"beats[{i}] ({key}): previous beat renders {spare:.2f}s past its cut, so chaining from its last "
                            "frame would jump; drop its 'frames' or raise its duration_s to match"
                        )
        if eng == "prebuilt_mp4" and not b.get("mp4"):
            errors.append(f"beats[{i}] ({key}): engine='prebuilt_mp4' requires 'mp4'")
        if eng in AI_VIDEO_ENGINES:
            if sr == "linear" and b.get("trim_end_s") is None:
                o_fps = resolve_beat_out_fps(b, seq_fps)
                have = rendered_seconds(b, smart_frames_for_beat({**b, "out_fps": o_fps}), o_fps)
                need = float(b.get("trim_start_s", 0.0)) + dur * max(0.25, min(4.0, float(b.get("speed", 1.0))))
                if have is not None and need > have + 0.05:
                    errors.append(
                        f"beats[{i}] ({key}): needs {need:.2f}s of footage but {eng} can only render {have:.2f}s here; "
                        "shorten or split the beat, or raise 'frames'"
                    )
        if mot in TRUE_3D_ONLY_MOTIONS and eng != "prebuilt_mp4" and not _is_true_3d_beat(b):
            errors.append(
                f"beats[{i}] ({key}): camera_motion={mot!r} requires real 3D geometry/trajectories "
                f"(engine in {sorted(TRUE_3D_ENGINES)} or 3D-guided 'i2v_ti2v_5b'), never flat 2D {eng!r}."
            )

    allow_flat_2d = bool(spec.get("allow_flat_2d_ai_only", False))
    non_prebuilt = [b for b in beats if isinstance(b, dict) and str(b.get("engine") or "").strip() != "prebuilt_mp4"]
    if non_prebuilt and not allow_flat_2d:
        has_3d_spectacle = any(
            _is_true_3d_beat(b)
            and (
                str(b.get("camera_motion") or "").strip() in HERO_SPECTACLE_MOTIONS
                or str(b.get("speed_ramp") or "linear").strip() in SLOWMO_SPEED_RAMPS
            )
            for b in non_prebuilt
        )
        if not has_3d_spectacle:
            errors.append(
                "Hero Spectacle Hard Gate failed: sequence has no True-3D spectacle beat. "
                "Flat 2D image-to-video photo-animation alone never counts as a hero shot — include at least one "
                "real 3D beat (blender_native, i2v_ttm, vace_depth_style, or 3D-guided i2v_ti2v_5b) with a hero "
                "camera/time move (bullet_orbit, orbit, flythrough, dolly_zoom, crane, whip, or bullet_freeze/impact_slowmo)."
            )

    sound = spec.get("soundstage")
    if isinstance(sound, dict):
        if exhibit_b_safe:
            for w in check_exhibit_b_audio_safety(sound):
                errors.append(f"soundstage (exhibit_b_safe=True): {w}")
        for ci, cue in enumerate(sound.get("sfx_cues") or []):
            if not isinstance(cue, dict):
                continue
            ab = cue.get("at_beat")
            if ab is not None and str(ab) not in seen_keys:
                errors.append(f"soundstage.sfx_cues[{ci}] ({cue.get('key', ci)}): unknown at_beat {ab!r}; valid={sorted(seen_keys)}")
            elif ab is None and float(cue.get("start_s", 0.0)) > total_dur + 0.5:
                errors.append(
                    f"soundstage.sfx_cues[{ci}] ({cue.get('key', ci)}): start_s={cue.get('start_s')}s exceeds sequence duration ({total_dur:.2f}s)"
                )

    if strict_antislop or bool(spec.get("strict_antislop", False)):
        errors.extend(lint_antislop_prompts(spec))

    return errors


def sample_speed_ramp_times(speed_ramp: str, n_out: int, clip_dur_s: float) -> list[float]:
    """Return `n_out` smooth, strictly monotonic source timestamps in `[0.0, clip_dur_s]` for a v6.3 speed-ramp preset."""
    ramp = str(speed_ramp or "linear").strip()
    if ramp not in ALLOWED_SPEED_RAMPS:
        raise ValueError(f"Unknown speed_ramp {ramp!r}; allowed={sorted(ALLOWED_SPEED_RAMPS)}")
    n_out = max(2, int(n_out))
    dur = max(0.0, float(clip_dur_s))
    if ramp == "linear" or dur <= 0.0:
        return [round(dur * i / (n_out - 1), 6) for i in range(n_out)]

    # Integrate a smooth strictly-positive speed profile v(u) > 0 for C^infinity ramp transitions (zero frame stutter).
    vels: list[float] = []
    for i in range(n_out):
        u = i / (n_out - 1)
        if ramp == "bullet_freeze":
            # Fast rush-in -> deep ~0.24x Matrix-style slow-mo hang across u in [0.28, 0.72] -> snappy exit
            v = 0.24 + 1.60 * (1.0 - math.exp(-(((u - 0.50) / 0.25) ** 4)))
        elif ramp == "whip_accel":
            # Deliberate opening -> exponential acceleration into the cut (ideal for keyhole portal plunge)
            v = 0.45 + 2.20 * (u ** 2.4)
        elif ramp == "impact_slowmo":
            # Fast impact arrival -> immediate suspended slow-mo -> gentle settle
            v = 0.26 + 1.75 * math.exp(-((u / 0.22) ** 2)) + 0.55 * (max(0.0, u - 0.65) ** 2)
        elif ramp == "snap_ramp":
            # Calm entry -> crisp mid-beat whip surge -> calm landing
            v = 0.35 + 2.40 * math.exp(-(((u - 0.50) / 0.14) ** 2))
        else:
            v = 1.0
        vels.append(v)

    cum = [0.0]
    for i in range(1, n_out):
        cum.append(cum[-1] + 0.5 * (vels[i - 1] + vels[i]))
    total = cum[-1] or 1.0
    return [round(dur * (c / total), 6) for c in cum]


def _apply_optical_bridge_np(frames_rgb, kind: str, edge: str):
    """Apply crisp 2-frame optical bridge blur (`whip_pan_left`, `whip_pan_right`, `zoom_punch`) on beat head or tail.

    Applying 2 frames on Beat k-1's tail + 2 frames on Beat k's head yields a seamless 4-frame (~133ms) optical
    transition while keeping exact cut boundaries intact for sample-accurate `at_beat` J/L-cut audio!
    """
    import numpy as np

    if kind not in OPTICAL_BRIDGE_TRANSITIONS or len(frames_rgb) < 4:
        return frames_rgb

    out = frames_rgb.copy()
    n, h, w, _ = out.shape
    # Stronger blur directly adjacent to the cut, lighter on the outer frame
    targets = [(0, 1.0), (1, 0.48)] if edge == "head" else [(n - 2, 0.48), (n - 1, 1.0)]

    if kind in ("whip_pan_left", "whip_pan_right"):
        sign = 1 if kind == "whip_pan_right" else -1
        if edge == "head":
            sign = -sign  # deceleration smear matching incoming whip direction
        max_shift = max(12, int(round(w * 0.055)))
        taps = 7
        for f_idx, strength in targets:
            src = out[f_idx].astype(np.float32)
            acc = np.zeros_like(src)
            w_sum = 0.0
            for t in range(taps):
                frac = t / float(taps - 1)
                dx = int(round(sign * strength * max_shift * (frac - 0.35)))
                wt = 1.0 - 0.55 * frac
                if dx == 0:
                    shifted = src
                elif dx > 0:
                    shifted = np.concatenate([np.repeat(src[:, :1, :], dx, axis=1), src[:, :-dx, :]], axis=1)
                else:
                    adx = -dx
                    shifted = np.concatenate([src[:, adx:, :], np.repeat(src[:, -1:, :], adx, axis=1)], axis=1)
                acc += shifted * wt
                w_sum += wt
            out[f_idx] = np.clip(np.rint(acc / w_sum), 0, 255).astype(np.uint8)
    elif kind == "zoom_punch":
        yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
        xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
        scales = (1.0, 1.028, 1.058, 1.090, 1.125)
        for f_idx, strength in targets:
            src = out[f_idx].astype(np.float32)
            acc = np.zeros_like(src)
            w_sum = 0.0
            for si, sc0 in enumerate(scales):
                sc = 1.0 + (sc0 - 1.0) * strength
                wt = 1.0 - 0.14 * si
                sy = np.clip(np.rint(((yy / sc) * 0.5 + 0.5) * (h - 1)).astype(np.int32), 0, h - 1)
                sx = np.clip(np.rint(((xx / sc) * 0.5 + 0.5) * (w - 1)).astype(np.int32), 0, w - 1)
                acc += src[sy, sx] * wt
                w_sum += wt
            out[f_idx] = np.clip(np.rint(acc / w_sum), 0, 255).astype(np.uint8)
    return out


def _probe_duration_s(media: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(media)], text=True
        ).strip()
    )


def _probe_video_fps_and_dur(mp4_path: Path) -> tuple[float, float]:
    """Return `(fps, duration_s)` for a video file via ffprobe."""
    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=avg_frame_rate,r_frame_rate:format=duration",
            "-of", "json", str(mp4_path),
        ],
        text=True,
    )
    info = json.loads(raw)
    dur = float((info.get("format") or {}).get("duration") or 0.0)
    streams = info.get("streams") or [{}]
    r_str = streams[0].get("avg_frame_rate") or streams[0].get("r_frame_rate") or "30/1"
    if "/" in str(r_str):
        num, den = str(r_str).split("/", 1)
        fps = float(num) / max(1.0, float(den))
    else:
        fps = float(r_str)
    return (fps if fps > 1.0 else 30.0), dur


NATIVE_SR = 48000
SEAM_XFADE_S = 0.08


def _beat_native_audio(
    src: Path, *, t_start: float, out_s: float, speed: float, warp: tuple[list[float], int] | None = None,
):
    """Decode one beat's native audio as float32 `(n, 2)` @ 48 kHz, retimed exactly like its picture.

    Includes up to `SEAM_XFADE_S` of real audio past the cut for seamless crossfades. `warp=(source_times, fps)` follows
    a speed ramp (pitch bends with the slow-mo so impacts stay on frame); constant `speed` uses pitch-preserving atempo.
    """
    import numpy as np

    want_s = out_s + SEAM_XFADE_S
    span_s = (max(warp[0]) + SEAM_XFADE_S) if warp else want_s * speed
    af = [
        f"aresample={NATIVE_SR}:async=1:first_pts=0", "aformat=channel_layouts=stereo",
        f"atrim=start={t_start:.6f}:end={t_start + span_s:.6f}", "asetpts=PTS-STARTPTS",
    ]
    if warp is None and abs(speed - 1.0) > 1e-3:
        rest = speed
        while rest < 0.5:  # atempo accepts 0.5..100 per stage
            af.append("atempo=0.5")
            rest /= 0.5
        af.append(f"atempo={rest:.6f}")
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(src), "-map", "0:a:0", "-af", ",".join(af),
         "-c:a", "pcm_f32le", "-f", "f32le", "-"]
    )
    pcm = np.frombuffer(raw[: len(raw) // 8 * 8], dtype=np.float32).reshape(-1, 2)
    if warp is None or len(pcm) < 2:
        return pcm[: int(round(want_s * NATIVE_SR))]
    times, fps = warp
    out_t = np.arange(int(round(out_s * NATIVE_SR))) / NATIVE_SR
    pos = np.interp(out_t, np.arange(len(times)) / float(fps), times) * NATIVE_SR
    idx = np.arange(len(pcm))
    return np.stack([np.interp(pos, idx, pcm[:, c], right=0.0) for c in (0, 1)], axis=1).astype(np.float32)


def _join_native_audio(tracks: list[Any], durs_s: list[float], seamless: list[bool]):
    """Lay beats on one timeline without changing length; seamless joins crossfade using audio from past the cut."""
    import numpy as np

    edges = np.rint(np.cumsum([0.0, *durs_s]) * NATIVE_SR).astype(int)
    out = np.zeros((int(edges[-1]), 2), dtype=np.float32)
    tail = None
    for i, pcm in enumerate(tracks):
        a, b = int(edges[i]), int(edges[i + 1])
        body = np.zeros((b - a, 2), dtype=np.float32)
        if pcm is not None:
            body[: min(len(pcm), b - a)] = pcm[: b - a]
        if seamless[i] and tail is not None and len(tail):
            n = min(len(tail), len(body))
            w = np.linspace(0.0, 1.0, n, dtype=np.float32)[:, None]
            body[:n] = body[:n] * w + tail[:n] * (1.0 - w)
        out[a:b] = body
        tail = pcm[b - a :] if pcm is not None else None
    return out


def _title_slug(title: Any) -> str:
    return "".join(c if (c.isalnum() or c in "_-") else "_" for c in str(title or "hero_master")).strip("_") or "hero_master"


def assemble_edl(
    edl: list[dict[str, Any]],
    out_mp4: Path,
    *,
    audio_wav: Path | None = None,
    soundstage_spec: dict[str, Any] | None = None,
    audio_dir: Path | None = None,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
    paper_finish: bool = False,
    look: str = "graphic_twilight",
    palette: str = "graphic_twilight_vermilion",
    backend: str = "modal",
) -> dict[str, Any]:
    """Assemble editable Rough/Fine Cut EDL (trim, speed, speed_ramp, 4-frame optical bridges, cadence, optional paper finish) -> 1080x1920 @ 30fps CFR BT.709 MP4."""
    import numpy as np
    from scripts.cinema_optics import apply_painted_canvas_finish
    from scripts.soundstage import mux_video_audio, run_soundstage

    if not edl:
        raise ValueError("EDL must contain at least one beat entry")

    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    beat_boundaries: list[tuple[str, float, float]] = []
    warnings: list[str] = []
    seg_durs: list[float] = []
    native_tracks: list[Any] = []

    def _probe_has_audio(p: Path) -> bool:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(p)],
            text=True,
        ).strip()
        return bool(out)

    will_replace_audio = (audio_wav is not None) or (
        soundstage_spec is not None and audio_dir is not None and any(
            isinstance(c, dict) and c.get("at_beat") for c in (soundstage_spec.get("sfx_cues") or [])
        )
    )
    beat_has_audio = [False] * len(edl)
    if not will_replace_audio:
        for bi, b_item in enumerate(edl):
            bp = Path(b_item["mp4"])
            if bp.is_file():
                beat_has_audio[bi] = _probe_has_audio(bp)
    preserve_native_audio = (not will_replace_audio) and any(beat_has_audio)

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
            speed_ramp = str(item.get("speed_ramp") or "linear").strip()
            cadence = str(item.get("cadence") or "smooth_30").strip()
            in_tr = str(item.get("transition_in") or "hard_cut").strip() if idx > 0 else "hard_cut"
            if in_tr == "seamless_chain" and t_start < (0.5 / max(1.0, float(fps))):
                t_start = 1.0 / max(1.0, float(fps))  # Drop 1 duplicate overlap frame cleanly
            # Seek 2ms early: a rounded timestamp past the frame's PTS skips that frame and stutters on the next one
            seek_s = f"{max(0.0, t_start - 0.002):.6f}"
            audio_warp: tuple[list[float], int] | None = None
            next_tr = str(edl[idx + 1].get("transition_in") or "hard_cut").strip() if idx + 1 < len(edl) else "hard_cut"
            in_bridge = in_tr if in_tr in OPTICAL_BRIDGE_TRANSITIONS else None
            out_bridge = next_tr if next_tr in OPTICAL_BRIDGE_TRANSITIONS else None
            seg_out = tmp / f"seg_{idx:02d}.mp4"

            use_frame_engine = (
                (speed_ramp != "linear")
                or (in_bridge is not None)
                or (out_bridge is not None)
                or bool(paper_finish)
            )
            src_rate = _probe_video_fps_and_dur(src)[0]
            if speed_ramp == "linear" and abs(speed - 1.0) <= 1e-3 and cadence != "on_twos_15":
                ratio = max(src_rate, float(fps)) / min(src_rate, float(fps))
                if abs(ratio - round(ratio)) > 0.02:
                    warnings.append(
                        f"Beat {item.get('key') or idx!r} is {src_rate:.4g}fps in a {fps}fps timeline: frames repeat or drop "
                        "unevenly (visible stutter); match the timeline 'fps' to it"
                    )
            if not use_frame_engine:
                vf_parts = [
                    # AI clips carry no colour label: convert here, or labelling them bt709 below would shift every hue
                    f"scale={width}:{height}:force_original_aspect_ratio=increase"
                    ":out_color_matrix=bt709:out_range=tv:flags=bicubic+accurate_rnd+full_chroma_int,format=yuv420p",
                    f"crop={width}:{height}",
                    "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709",
                ]
                if abs(speed - 1.0) > 1e-3:
                    vf_parts.append(f"setpts=PTS/{speed:.4f}")
                if cadence == "on_twos_15":
                    vf_parts.append("fps=15")  # Spider-Verse / tactile 15fps held-twos cadence inside 30fps CFR stream
                vf_parts.extend([f"fps={fps}", "setsar=1"])

                cmd = ["ffmpeg", "-y", "-v", "error", "-ss", seek_s, "-i", str(src)]
                if t_end is not None:
                    clip_in_dur = max(0.2, float(t_end) - t_start)
                    cmd.extend(["-t", f"{clip_in_dur:.6f}"])
                elif dur_s is not None:
                    cmd.extend(["-t", f"{max(0.2, float(dur_s) * speed):.6f}"])
                cmd.extend([
                    "-map", "0:v:0", "-an",
                    "-vf", ",".join(vf_parts),
                    "-c:v", "libx264", "-preset", "fast", "-crf", "15",
                    "-pix_fmt", "yuv420p", "-r", str(fps),
                    "-video_track_timescale", "30000",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                ])
                cmd.append(str(seg_out))
                subprocess.run(cmd, check=True)
            else:
                src_fps, src_total_dur = _probe_video_fps_and_dur(src)
                if t_end is not None:
                    in_span_s = max(0.2, float(t_end) - t_start)
                    target_out_s = float(dur_s) if dur_s is not None else (in_span_s / speed)
                elif dur_s is not None:
                    target_out_s = float(dur_s)
                    in_span_s = max(0.2, min(max(0.2, src_total_dur - t_start), target_out_s * speed))
                else:
                    in_span_s = max(0.2, src_total_dur - t_start)
                    target_out_s = in_span_s / speed

                vf_dec = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1"
                raw_bytes = subprocess.check_output(
                    [
                        "ffmpeg", "-v", "error", "-ss", seek_s, "-i", str(src),
                        "-t", f"{in_span_s:.6f}", "-vf", vf_dec,
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
                    ]
                )
                frame_bytes = width * height * 3
                n_src = len(raw_bytes) // frame_bytes
                if n_src < 2:
                    raise RuntimeError(f"EDL beat[{idx}] decoded too few frames ({n_src}) from {src}")
                src_arr = np.frombuffer(raw_bytes[: n_src * frame_bytes], dtype=np.uint8).reshape(n_src, height, width, 3)

                n_out = max(6, int(round(target_out_s * float(fps))))
                src_span_eff = max(1e-3, (n_src - 1) / max(1.0, src_fps))
                times_s = sample_speed_ramp_times(speed_ramp, n_out, src_span_eff)
                pos = np.clip(np.asarray(times_s, dtype=np.float64) * src_fps, 0.0, n_src - 1)
                idxs = np.rint(pos).astype(np.int32)
                if speed_ramp != "linear":
                    audio_warp = (times_s, fps)
                elif dur_s is not None or t_end is not None:
                    speed = src_span_eff / max(1e-3, (n_out - 1) / float(fps))
                if cadence == "on_twos_15":
                    idxs = idxs[(np.arange(n_out) // 2) * 2]
                out_arr = src_arr[idxs].copy()
                if speed_ramp != "linear" and cadence != "on_twos_15":
                    # Deep slow-mo needs in-between frames: repeating one source frame 2-3x reads as freeze-snap stutter
                    for fi in np.flatnonzero(np.gradient(pos) < 0.95):
                        lo = min(int(pos[fi]), n_src - 2)
                        w1 = float(pos[fi]) - lo
                        mixed = src_arr[lo].astype(np.float32) * (1.0 - w1) + src_arr[lo + 1].astype(np.float32) * w1
                        out_arr[fi] = np.rint(mixed).astype(np.uint8)
                if in_bridge is not None:
                    out_arr = _apply_optical_bridge_np(out_arr, in_bridge, "head")
                if out_bridge is not None:
                    out_arr = _apply_optical_bridge_np(out_arr, out_bridge, "tail")
                if paper_finish:
                    finished = apply_painted_canvas_finish(
                        [out_arr[fi] for fi in range(len(out_arr))],
                        look=look,
                        palette=palette,
                    )
                    out_arr = np.stack(finished, axis=0)

                ff_ramp = [
                    "ffmpeg", "-y", "-v", "error",
                    "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
                    "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-an",
                    "-vf", "scale=out_color_matrix=bt709:out_range=tv",  # Match the plain-cut beats' colours exactly
                    "-c:v", "libx264", "-preset", "fast", "-crf", "15",
                    "-pix_fmt", "yuv420p", "-r", str(fps),
                    "-video_track_timescale", "30000",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                ]
                ff_ramp.append(str(seg_out))
                proc = subprocess.Popen(ff_ramp, stdin=subprocess.PIPE)
                assert proc.stdin is not None
                proc.stdin.write(out_arr.tobytes())
                proc.stdin.close()
                if proc.wait() != 0:
                    raise RuntimeError(f"FFmpeg encode failed for ramped/bridged beat[{idx}]")

            seg_dur = _probe_duration_s(seg_out)
            beat_boundaries.append((str(item.get("key") or f"beat_{idx + 1:02d}"), round(cursor_s, 3), round(cursor_s + seg_dur, 3)))
            planned_s = ((float(t_end) - t_start) / speed) if t_end is not None else (float(dur_s) if dur_s is not None else seg_dur)
            if seg_dur < planned_s - 0.10:
                warnings.append(f"Beat {beat_boundaries[-1][0]!r} is {seg_dur:.2f}s, not the requested {planned_s:.2f}s: source clip too short")
            if preserve_native_audio:
                native_tracks.append(
                    _beat_native_audio(src, t_start=t_start, out_s=seg_dur, speed=speed, warp=audio_warp) if beat_has_audio[idx] else None
                )
            seg_durs.append(seg_dur)
            cursor_s += seg_dur
            seg_files.append(seg_out)

        # Re-mix on local CPU ($0.00, cached WAVs!) for symbolic `at_beat` cues, or when a Fine Cut changed the picture length
        effective_wav = audio_wav
        has_at_beat = soundstage_spec is not None and any(
            isinstance(c, dict) and c.get("at_beat") for c in (soundstage_spec.get("sfx_cues") or [])
        )
        stale_mix = (
            soundstage_spec is not None and audio_wav is not None and Path(audio_wav).is_file()
            and abs(_probe_duration_s(Path(audio_wav)) - cursor_s) > 0.10
        )
        if soundstage_spec is not None and audio_dir is not None and (has_at_beat or stale_mix):
            synced_spec = resolve_soundstage_cues_to_beats(soundstage_spec, beat_boundaries)
            synced_json = Path(audio_dir) / "_soundstage_synced.json"
            synced_json.parent.mkdir(parents=True, exist_ok=True)
            synced_json.write_text(json.dumps(synced_spec, indent=2), encoding="utf-8")
            ss_backend = "local" if str(backend).strip().lower() in ("local", "colab") else "modal"
            run_soundstage(synced_json, Path(audio_dir), backend=ss_backend)
            effective_wav = Path(audio_dir) / "master_cinema_audio.wav"

        concat_txt = tmp / "concat.txt"
        concat_lines = [f"file '{str(p.resolve()).replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for p in seg_files]
        concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
        silent_mp4 = tmp / "assembled_silent.mp4" if (effective_wav is not None or preserve_native_audio) else out_mp4
        # Lossless stream-copy concat (all segments share exact H.264 / timescale / bt709 params)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-c:v", "copy", "-an", "-movflags", "+faststart", str(silent_mp4),
            ],
            check=True,
        )

        if preserve_native_audio and effective_wav is None:
            native_wav = tmp / "native_audio.wav"
            seamless = [i > 0 and str(e.get("transition_in") or "").strip() == "seamless_chain" for i, e in enumerate(edl)]
            pcm = _join_native_audio(native_tracks, seg_durs, seamless)
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(NATIVE_SR), "-ac", "2", "-i", "-", str(native_wav)],
                input=pcm.tobytes(), check=True,
            )
            effective_wav = native_wav

        if effective_wav is not None and Path(effective_wav).is_file():
            mux_video_audio(silent_mp4, Path(effective_wav), out_mp4)

    has_final_audio = bool((effective_wav is not None and Path(effective_wav).is_file()) or preserve_native_audio)
    return {
        "out_mp4": str(out_mp4),
        "total_duration_s": round(cursor_s, 3),
        "beats": beat_boundaries,
        "has_audio": has_final_audio,
        "warnings": warnings,
        "audio_wav": str(effective_wav) if (effective_wav is not None and Path(effective_wav).is_file()) else None,
    }


def check_render_ready(beats: list[dict[str, Any]]) -> list[str]:
    """Fields the GPU worker insists on; `validate_hero_sequence` tolerates their absence so drafts can be linted early."""
    errors: list[str] = []
    for i, b in enumerate(beats):
        eng = str(b.get("engine") or "").strip()
        if eng not in AI_VIDEO_ENGINES:
            continue
        need = ["prompt"]
        if eng in ("i2v_a14b", "i2v_ti2v_5b"):
            need.append("hero_image")
        if eng == "vace_matchcut":
            need += ["frame_start", "frame_end"]
        errors += [f"beats[{i}] ({b.get('key')}): engine={eng!r} requires {f!r}" for f in need if not str(b.get(f) or "").strip()]
    return errors


def direct_hero_sequence(
    manifest_path: Path,
    out_dir: Path,
    *,
    run_qa: bool = True,
    warm_cache: bool = False,
    compute_backend: str | None = None,
) -> dict[str, Any]:
    """Execute a full v7.0 multi-beat hero sequence on Colab/local GPU (`compute_backend='colab'|'local'`) OR Modal."""
    from scripts.blender_worker import render_blender_beat
    from scripts.cinema_worker import DEFAULT_LOOK, generate_plates
    from scripts.soundstage import run_soundstage
    from scripts.tempo_gate import evaluate_hero_video

    t0 = time.perf_counter()
    manifest_path = Path(manifest_path).resolve()
    base_dir = manifest_path.parent
    spec = json.loads(manifest_path.read_text(encoding="utf-8"))
    errs = validate_hero_sequence(spec) or check_render_ready(spec["beats"])
    if errs:
        raise ValueError("Invalid hero_sequence manifest:\n  - " + "\n  - ".join(errs))

    spec = apply_subject_locks(spec)
    antislop_warnings = lint_antislop_prompts(spec, base_dir=base_dir)
    for w in antislop_warnings:
        print(f"[director] WARNING {w}", file=sys.stderr, flush=True)

    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    look = str(spec.get("look") or DEFAULT_LOOK).strip()
    exhibit_b_safe = bool(spec["exhibit_b_safe"]) if ("exhibit_b_safe" in spec and spec["exhibit_b_safe"] is not None) else (look == "graphic_twilight")
    target_fps = resolve_sequence_fps(spec)
    eff_backend = str(compute_backend or spec.get("compute_backend") or "modal").strip().lower()
    if eff_backend not in ALLOWED_COMPUTE_BACKENDS:
        raise ValueError(f"Invalid compute_backend {eff_backend!r}; allowed={sorted(ALLOWED_COMPUTE_BACKENDS)}")
    use_local = eff_backend in ("local", "colab")

    def _res(p: str | None) -> Path | None:
        if not p:
            return None
        pp = Path(p)
        return pp if pp.is_absolute() else (base_dir / pp)

    beats = plan_ltx_chains(spec["beats"])

    # Preflight every input file before any GPU spends a cent
    missing: list[str] = []
    for b in beats:
        refs: list[tuple[str, Any]] = [
            (f, b.get(f)) for f in (
                "blender_script", "mp4", "hero_image", "last_image", "end_frame", "frame_start", "frame_end",
                "control_video_mp4", "guide_video_mp4", "mask_video_mp4", "audio_guide",
            ) if not (f == "hero_image" and _is_chained(b))
        ]
        refs += [("ref_images", r) for r in (b.get("ref_images") or [])]
        refs += [(f"assets.{ak}", av) for ak, av in (b.get("assets") or {}).items()]
        missing += [f"{b['key']}.{f}: {_res(str(v))}" for f, v in refs if v and not _res(str(v)).is_file()]
    sound_spec = _absolutize_sound_wavs(spec["soundstage"], base_dir) if spec.get("soundstage") else None
    for field in ("sfx_cues", "sfx_segments"):
        missing += [
            f"soundstage.{field}: {c['wav']}" for c in ((sound_spec or {}).get(field) or [])
            if c.get("wav") and not Path(c["wav"]).is_file()
        ]
    missing += [
        f"subjects.{sid}.sheet: {s['sheet']}" for sid, s in (spec.get("subjects") or {}).items()
        if s.get("sheet") and not _res(str(s["sheet"])).is_file()
    ]
    if missing:
        raise FileNotFoundError("Missing input files (nothing was rendered):\n  - " + "\n  - ".join(missing))

    blender_beats = [b for b in beats if b["engine"] == "blender_native"]
    a14b_all = [b for b in beats if b["engine"] in ("i2v_a14b", "i2v_ttm")]
    a14b_hq = [b for b in a14b_all if str(b.get("lora_preset") or ("base_hq" if b["engine"] == "i2v_ttm" else "slowmo_fix")).strip() == "base_hq"]
    a14b_fast = [b for b in a14b_all if str(b.get("lora_preset") or ("base_hq" if b["engine"] == "i2v_ttm" else "slowmo_fix")).strip() != "base_hq"]
    ti2v_5b_beats = [b for b in beats if b["engine"] == "i2v_ti2v_5b"]
    vace_beats = [b for b in beats if b["engine"] in ("vace_matchcut", "vace_depth_style")]
    ltx25_beats = [b for b in beats if b["engine"] == "ltx25_layout"]

    # Pre-compute planned beat boundaries so symbolic `at_beat` audio cues render & mix cleanly on the first pass too!
    planned_bounds: list[tuple[str, float, float]] = []
    cur = 0.0
    for b in beats:
        d = float(b["duration_s"])
        planned_bounds.append((str(b["key"]), round(cur, 3), round(cur + d, 3)))
        cur += d

    def _run_blender() -> dict[str, Path]:
        out_map: dict[str, Path] = {}
        for b in blender_beats:
            b_key = str(b["key"])
            script_p = _res(b["blender_script"])
            assert script_p is not None and script_p.is_file(), f"Missing blender_script: {script_p}"
            sr = str(b.get("speed_ramp") or "linear").strip()
            bl_fps = int(b.get("fps") or (60 if sr in SLOWMO_SPEED_RAMPS else target_fps))
            n_f = int(b.get("frames") or max(24, int(math.ceil(_source_span_s(b) * float(bl_fps))) + 6))
            mp4_p = out_dir / "beats" / f"{b_key}.mp4"
            assets_p = {ak: _res(av) for ak, av in (b.get("assets") or {}).items()}
            bl_kw: dict[str, Any] = dict(
                num_frames=n_f,
                fps=bl_fps,
                samples=int(b.get("samples", 48)),
                chunk_size=int(b.get("chunk_size", 24)),
                look=look,
                mode="beauty",
                stylize=str(b.get("stylize") or "graphic_ink"),
                assets_paths={k: v for k, v in assets_p.items() if v is not None},
                out_mp4=mp4_p,
            )
            if use_local:
                bl_kw["backend"] = "local"
            render_blender_beat(script_p, out_dir / "blender" / b_key, **bl_kw)
            out_map[b_key] = mp4_p
        return out_map

    def _run_h100_group(group_name: str, group_beats: list[dict[str, Any]]) -> dict[str, Path]:
        if not group_beats:
            return {}
        shots_payload: list[dict[str, Any]] = []
        for b in group_beats:
            sh = dict(b)
            eng = str(sh.pop("engine"))
            sh["mode"] = eng
            sh.setdefault("look", look)
            sh.setdefault("exhibit_b_safe", exhibit_b_safe)
            sh.setdefault("role", "hero_full")
            sh.setdefault("gpu_finish", True)
            # Gold Upgrade #2: slow-motion speed ramps auto-source 60fps MIT RIFE frames on GPU for buttery slow-mo hangs
            sh.setdefault("out_fps", resolve_beat_out_fps(b, target_fps))
            if eng == "vace_matchcut" and sh.get("out_frames") is None:
                # 33 generated frames are eased across the cut length (41f default is only 1.4s)
                sh["out_frames"] = max(41, int(math.ceil(_source_span_s(b) * int(sh["out_fps"]))) + 1)
            sh["frames"] = smart_frames_for_beat({**b, "out_fps": sh["out_fps"]})
            # Auto-render Blender 3D guide (ttm_guide / clay_layout / depth_canny) if blender_script is provided without prebuilt video
            if eng in ("i2v_ttm", "i2v_ti2v_5b") and b.get("blender_script") and not b.get("guide_video_mp4"):
                b_key = str(b["key"])
                script_p = _res(b["blender_script"])
                assert script_p is not None and script_p.is_file(), f"Missing blender_script: {script_p}"
                ttm_dir = out_dir / "blender" / f"{b_key}_ttm"
                guide_mp4 = ttm_dir / "guide.mp4"
                mask_mp4 = ttm_dir / "mask.mp4"
                assets_p = {ak: _res(av) for ak, av in (b.get("assets") or {}).items()}
                hi_w = 704 if eng == "i2v_ti2v_5b" else 720
                ttm_kw: dict[str, Any] = dict(
                    num_frames=int(sh["frames"]),
                    fps=24 if eng == "i2v_ti2v_5b" else 16,
                    width=hi_w if sh.get("native_720p", True) else 480,
                    height=1280 if sh.get("native_720p", True) else 832,
                    samples=int(b.get("ttm_samples", 12)),
                    chunk_size=int(b.get("chunk_size", 25)),
                    look=look,
                    mode="ttm_guide",
                    assets_paths={k: v for k, v in assets_p.items() if v is not None},
                    out_mp4=guide_mp4,
                    out_mask_mp4=mask_mp4,
                )
                if use_local:
                    ttm_kw["backend"] = "local"
                res_ttm = render_blender_beat(script_p, ttm_dir, **ttm_kw)
                sh["guide_video_mp4"] = str(guide_mp4)
                if res_ttm.get("out_mask_mp4") and mask_mp4.is_file():
                    sh["mask_video_mp4"] = str(mask_mp4)
            elif eng in ("ltx25_layout", "vace_depth_style") and b.get("blender_script") and not b.get("control_video_mp4"):
                b_key = str(b["key"])
                script_p = _res(b["blender_script"])
                assert script_p is not None and script_p.is_file(), f"Missing blender_script: {script_p}"
                is_ltx = (eng == "ltx25_layout")
                bl_mode = "clay_layout" if is_ltx else "depth_canny"
                ctrl_dir = out_dir / "blender" / f"{b_key}_{bl_mode}"
                ctrl_mp4 = ctrl_dir / f"{bl_mode}.mp4"
                assets_p = {ak: _res(av) for ak, av in (b.get("assets") or {}).items()}
                ctrl_kw: dict[str, Any] = dict(
                    num_frames=int(sh["frames"]),
                    fps=24 if is_ltx else 16,
                    width=int(b.get("layout_width", 544 if is_ltx else (720 if sh.get("native_720p", False) else 480))),
                    height=int(b.get("layout_height", 960 if is_ltx else (1280 if sh.get("native_720p", False) else 832))),
                    samples=int(b.get("layout_samples", 4 if is_ltx else 6)),
                    chunk_size=int(b.get("chunk_size", 25)),
                    look=look,
                    mode=bl_mode,
                    assets_paths={k: v for k, v in assets_p.items() if v is not None},
                    out_mp4=ctrl_mp4,
                )
                if b.get("blender_frame_start") is not None:
                    ctrl_kw["frame_start"] = int(b["blender_frame_start"])
                if b.get("blender_frame_end") is not None:
                    ctrl_kw["frame_end"] = int(b["blender_frame_end"])
                if b.get("blender_total_frames") is not None:
                    ctrl_kw["total_frames"] = int(b["blender_total_frames"])
                if use_local:
                    ctrl_kw["backend"] = "local"
                render_blender_beat(script_p, ctrl_dir, **ctrl_kw)
                sh["control_video_mp4"] = str(ctrl_mp4)
            for pf in ("hero_image", "last_image", "end_frame", "frame_start", "frame_end", "control_video_mp4", "guide_video_mp4", "mask_video_mp4", "audio_guide"):
                if sh.get(pf):
                    if pf == "hero_image" and str(sh[pf]).strip() == "chain_prev_last":
                        continue
                    sh[pf] = str(_res(sh[pf]))
            if sh.get("ref_images"):
                sh["ref_images"] = [str(_res(rp)) for rp in sh["ref_images"] if rp]
            shots_payload.append(sh)
        group_dir = out_dir / "beats" / group_name
        group_dir.mkdir(parents=True, exist_ok=True)
        shots_json = out_dir / f"_h100_{group_name}_shots.json"
        shots_json.write_text(json.dumps({"shots": shots_payload}, indent=2), encoding="utf-8")
        if use_local:
            generate_plates(shots_json, group_dir, warm_cache=warm_cache, backend="local")
        else:
            generate_plates(shots_json, group_dir, warm_cache=warm_cache)
        return {str(b["key"]): group_dir / f"{b['key']}.mp4" for b in group_beats}

    def _run_audio() -> Path | None:
        if not sound_spec:
            return None
        s_copy = resolve_soundstage_cues_to_beats(sound_spec, planned_bounds)
        s_json = out_dir / "_soundstage.json"
        s_json.write_text(json.dumps(s_copy, indent=2), encoding="utf-8")
        if use_local:
            run_soundstage(s_json, out_dir / "audio", backend="local")
        else:
            run_soundstage(s_json, out_dir / "audio")
        return out_dir / "audio" / "master_cinema_audio.wav"

    beat_mp4s: dict[str, Path] = {}
    if use_local:
        # Run sequentially on single Colab/local GPU so Blender, Wan/VACE/LTX-2.5, and Soundstage never fight for VRAM!
        beat_mp4s.update(_run_blender())
        beat_mp4s.update(_run_h100_group("a14b_fast", a14b_fast))
        beat_mp4s.update(_run_h100_group("a14b_hq", a14b_hq))
        beat_mp4s.update(_run_h100_group("ti2v_5b", ti2v_5b_beats))
        beat_mp4s.update(_run_h100_group("vace", vace_beats))
        beat_mp4s.update(_run_h100_group("ltx25", ltx25_beats))
        audio_wav = _run_audio()
    else:
        # Concurrent Modal fan-out: L4 Blender + H100 A14B fast + per-beat parallel H100 base_hq + TI2V-5B + VACE + LTX-2.5 + L40S Soundstage
        hq_groups = [(f"a14b_hq_{hi}", [hb]) for hi, hb in enumerate(a14b_hq)] if len(a14b_hq) > 1 else ([("a14b_hq", a14b_hq)] if a14b_hq else [])
        max_workers = max(7, 6 + len(hq_groups))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            f_bl = pool.submit(_run_blender)
            f_fast = pool.submit(_run_h100_group, "a14b_fast", a14b_fast)
            f_hqs = [pool.submit(_run_h100_group, gname, gbeats) for gname, gbeats in hq_groups]
            f_5b = pool.submit(_run_h100_group, "ti2v_5b", ti2v_5b_beats)
            f_vace = pool.submit(_run_h100_group, "vace", vace_beats)
            f_ltx = pool.submit(_run_h100_group, "ltx25", ltx25_beats)
            f_au = pool.submit(_run_audio)
            beat_mp4s.update(f_bl.result())
            beat_mp4s.update(f_fast.result())
            for fh in f_hqs:
                beat_mp4s.update(fh.result())
            beat_mp4s.update(f_5b.result())
            beat_mp4s.update(f_vace.result())
            beat_mp4s.update(f_ltx.result())
            audio_wav = f_au.result()

    for b in beats:
        if b["engine"] == "prebuilt_mp4":
            bp = _res(b["mp4"])
            assert bp is not None and bp.is_file(), f"Missing prebuilt_mp4: {bp}"
            beat_mp4s[str(b["key"])] = bp

    edl: list[dict[str, Any]] = []
    for b in beats:
        k = str(b["key"])
        entry: dict[str, Any] = {
            "key": k,
            "mp4": str(beat_mp4s[k]),
            "trim_start_s": float(b.get("trim_start_s", 0.0)),
            "duration_s": float(b["duration_s"]),
            "speed": float(b.get("speed", 1.0)),
            "speed_ramp": str(b.get("speed_ramp") or "linear"),
            "transition_in": str(b.get("transition_in") or "hard_cut"),
            "cadence": str(b.get("cadence") or "smooth_30"),
        }
        if b.get("trim_end_s") is not None:
            entry["trim_end_s"] = float(b["trim_end_s"])
        edl.append(entry)

    edl_path = out_dir / "edl.json"
    paper_finish = bool(spec.get("paper_finish", False))
    palette = str(spec.get("palette") or "graphic_twilight_vermilion").strip()
    edl_payload: dict[str, Any] = {
        "title": spec.get("title", "hero"),
        "fps": target_fps,
        "look": look,
        "palette": palette,
        "paper_finish": paper_finish,
        "compute_backend": eff_backend,
        "single_take_override": bool(spec.get("single_take_override", False)),
        "audio_wav": str(audio_wav) if audio_wav else None,
        "audio_dir": str(out_dir / "audio") if sound_spec else None,
        "soundstage": sound_spec,
        "edl": edl,
    }
    edl_path.write_text(json.dumps(edl_payload, indent=2) + "\n", encoding="utf-8")

    final_mp4 = out_dir / f"{_title_slug(spec.get('title'))}.mp4"
    asm = assemble_edl(
        edl,
        final_mp4,
        fps=target_fps,
        audio_wav=audio_wav,
        soundstage_spec=sound_spec,
        audio_dir=(out_dir / "audio") if sound_spec else None,
        paper_finish=paper_finish,
        look=look,
        palette=palette,
        backend=eff_backend,
    )

    for w in asm["warnings"]:
        print(f"[director] WARNING {w}", file=sys.stderr, flush=True)

    qa: dict[str, Any] | None = None
    if run_qa:
        qa = evaluate_hero_video(
            final_mp4,
            out_dir=out_dir / "qa",
            beat_boundaries_s=asm["beats"],
            require_audio=bool(asm.get("has_audio")),
            require_multibeat=not bool(spec.get("single_take_override", False)),
        )

    return {
        "status": "QA_FAIL" if (qa is not None and qa["verdict"] == "FAIL") else "OK",
        "compute_backend": eff_backend,
        "out_mp4": str(final_mp4),
        "edl_path": str(edl_path),
        "assembly": asm,
        "qa": qa,
        "antislop_warnings": antislop_warnings,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Direct & assemble a v7.1 multi-beat hero sequence (Colab/local OR Modal).")
    ap.add_argument("manifest", type=Path, help="Path to hero_sequence.json (or edl.json with --reassemble)")
    ap.add_argument("--out-dir", type=Path, default=Path("outputs/hero"))
    ap.add_argument("--reassemble", action="store_true", help="Fast <2s Fine Cut re-assembly from an edited edl.json (auto-resyncs at_beat audio)")
    ap.add_argument("--qa", action="store_true", help="With --reassemble: also run the tempo gate and exit non-zero on FAIL")
    ap.add_argument("--warm-cache", action="store_true")
    ap.add_argument("--backend", choices=["modal", "local", "colab"], default=None, help="Override compute backend (default: manifest compute_backend or modal)")
    args = ap.parse_args()
    if args.reassemble:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        out_mp4 = args.out_dir / f"{_title_slug(data.get('title'))}.mp4"
        res = assemble_edl(
            data["edl"],
            out_mp4,
            fps=int(data.get("fps") or 30),
            audio_wav=Path(data["audio_wav"]) if data.get("audio_wav") else None,
            soundstage_spec=data.get("soundstage"),
            audio_dir=Path(data["audio_dir"]) if data.get("audio_dir") else None,
            paper_finish=bool(data.get("paper_finish", False)),
            look=str(data.get("look") or "graphic_twilight"),
            palette=str(data.get("palette") or "graphic_twilight_vermilion"),
            backend=str(args.backend or data.get("compute_backend") or "modal"),
        )
        if args.qa:
            from scripts.tempo_gate import evaluate_hero_video

            res["qa"] = evaluate_hero_video(
                out_mp4, out_dir=args.out_dir / "qa", beat_boundaries_s=res["beats"],
                require_audio=bool(res["has_audio"]), require_multibeat=not bool(data.get("single_take_override", False)),
            )
        for w in res["warnings"]:
            print(f"[director] WARNING {w}", file=sys.stderr, flush=True)
        print(json.dumps(res, indent=2))
        return 1 if (args.qa and res["qa"]["verdict"] == "FAIL") else 0
    res = direct_hero_sequence(args.manifest, args.out_dir, warm_cache=args.warm_cache, compute_backend=args.backend)
    print(json.dumps(res, indent=2))
    return 0 if res["status"] == "OK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
