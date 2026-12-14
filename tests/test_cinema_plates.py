#!/usr/bin/env python3
"""Offline contract, math, license, film emulsion, audio mix, and real-FFmpeg tests ($0.00)."""
from __future__ import annotations

import ast
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from scripts.blender_rigs import (
    ALLOWED_RIGS,
    RIG_CONFIGS,
    build_blender_rig_script,
    eval_rig_camera,
    eval_rig_focus_distance,
    eval_rig_lens,
    eval_rig_mist_bounds,
    normalize_depth_sequence,
)
from scripts.cinema_optics import apply_cinema_depth_optics, load_rig_depth_meters
from scripts.cinema_worker import (
    ALLOWED_RIGS as WORKER_ALLOWED_RIGS,
    generate_plates,
    resolve_conditioning_scale,
    resolve_motion_amplitude,
    resolve_nag_scale,
    resolve_native_720p,
    resolve_reward_lora_weight,
    resolve_steps,
    resolve_upscaler,
    shot_sha256,
    validate_shots,
)
from scripts.composite_helpers import (
    apply_paper_light_spill,
    apply_speed_ramp,
    extract_contact_strip,
    make_paper_aperture_overlay,
    probe_reel_mp4,
    render_editorial_breakout_plate,
    render_fullbleed_to_frame_morph,
)
from scripts.depth_title import find_perspective_coeffs, render_3d_occluded_title, render_video_depth_title
from scripts.editorial_bridge import build_hybrid_editorial_reel, resolve_host_episode
from scripts.film_emulsion import STOCK_LUTS, apply_film_emulsion
from scripts.soundstage import mix_cinema_soundtrack
from scripts.video_depth import temporal_smooth_depths

ROOT = Path(__file__).resolve().parent.parent


def _make_dummy_reel_mp4(path: Path, *, frames: int = 12) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"testsrc2=size=1080x1920:rate=30:duration={frames / 30.0:.3f}",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            str(path),
        ],
        check=True,
    )
    return path


def _make_dummy_wav(path: Path, *, freq: int = 220, dur: float = 2.0) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration={dur:.2f}",
            "-ac", "2", str(path),
        ],
        check=True,
    )
    return path


def test_license_manifest_strictly_commercial_clean() -> None:
    mf = json.loads((ROOT / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    allowed = set(mf["allowed_spdx"])
    assert len(mf["models"]) >= 16
    for m in mf["models"]:
        assert m["commercial_ok"] is True
        assert m["spdx"] in allowed, f"Disallowed SPDX license: {m}"


def test_blender_rigs_script_and_camera_poses() -> None:
    assert {"desk_macro_push", "archival_flyover", "vault_breach", "probe_slalom", "vertigo_dolly_zoom", "cinebot_plunge"}.issubset(ALLOWED_RIGS)
    assert WORKER_ALLOWED_RIGS == ALLOWED_RIGS
    assert len(ALLOWED_RIGS) >= 10
    for rig in sorted(ALLOWED_RIGS):
        src = build_blender_rig_script(rig, num_frames=17, width=480, height=832)
        ast.parse(src)
        assert "bpy.ops.render.render(animation=True)" in src
        ms, md = eval_rig_mist_bounds(rig)
        assert ms > 0.0 and md > 3.0
        for t in (0.0, 0.5, 1.0):
            pos, right, up, fwd = eval_rig_camera(rig, t)
            lens = eval_rig_lens(rig, t)
            fdist = eval_rig_focus_distance(rig, t)
            assert lens >= 18.0 and fdist >= 0.15
            assert pos.shape == (3,)
            assert abs(np.linalg.norm(fwd) - 1.0) < 1e-6
            assert abs(np.linalg.norm(right) - 1.0) < 1e-6
            assert abs(np.linalg.norm(up) - 1.0) < 1e-6
            assert abs(float(np.dot(right, fwd))) < 1e-6
    assert "WinMullion_" in build_blender_rig_script("vault_breach")
    assert "ScaleRodL" in build_blender_rig_script("probe_slalom")
    assert "HallBackShelf_" in build_blender_rig_script("vertigo_dolly_zoom")

    # Mathematical Vertigo invariant: d(t) / f(t) stays constant across the entire counter-dolly!
    tgt = np.array(RIG_CONFIGS["vertigo_dolly_zoom"]["tgt_start"], dtype=np.float64)
    ratios = []
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        pos, _, _, _ = eval_rig_camera("vertigo_dolly_zoom", t)
        ratios.append(float(np.linalg.norm(tgt - pos)) / eval_rig_lens("vertigo_dolly_zoom", t))
    assert max(ratios) - min(ratios) < 1e-4
    assert eval_rig_lens("vertigo_dolly_zoom", 1.0) > eval_rig_lens("vertigo_dolly_zoom", 0.0) * 2.5


def test_cinema_optics_shallow_dof_godrays_and_anamorphic(tmp_path: Path) -> None:
    # Build synthetic high-frequency checkerboard split into near (0.8m), in-focus (3.0m), and far (7.5m) bands
    h, w = 160, 96
    yy, xx = np.mgrid[0:h, 0:w]
    checker = (((xx // 4) + (yy // 4)) % 2 * 180 + 25).astype(np.uint8)
    frame = np.stack([checker, checker, checker], axis=-1)
    # Hot practical lamp highlight in upper right for anamorphic streak test
    frame[20:28, 70:78] = (255, 245, 220)
    z_map = np.full((h, w), 3.0, dtype=np.float32)
    z_map[:, :24] = 0.85   # near foreground door
    z_map[:, 68:] = 7.50   # deep background library

    out = apply_cinema_depth_optics(
        [frame, frame], [z_map, z_map], [3.0, 3.0],
        aperture_blur_px=6.0, godray_strength=0.18, dust_count=12, anamorphic_strength=0.20, seed=7,
    )
    assert len(out) == 2 and out[0].shape == (h, w, 3) and out[0].dtype == np.uint8
    # Midground focal band stays sharper (higher spatial contrast std) than blurred far background band!
    mid_std = float(out[0][60:120, 32:60].std())
    far_std = float(out[0][60:120, 74:92].std())
    assert mid_std > far_std * 1.15

    # Verify load_rig_depth_meters round-trips linear Mist bounds cleanly
    raw = tmp_path / "rig"
    raw.mkdir()
    for i in range(1, 4):
        Image.fromarray(np.full((32, 24), 128, dtype=np.uint8), mode="L").save(raw / f"depth_{i:04d}.png")
    zs = load_rig_depth_meters(raw, 0.2, 10.0, target_n=5, target_size=(48, 64))
    assert len(zs) == 5 and zs[0].shape == (64, 48) and 0.2 <= float(zs[0].mean()) <= 10.2


def test_normalize_depth_sequence_preserves_midas_contrast_and_global_stability(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    # Frame 1-3: static room gradient; Frame 4-5: bright foreground object enters right side.
    # Clip-global ReShot normalization guarantees static left-wall pixels do NOT breathe!
    for i in range(1, 6):
        grad = np.tile(np.linspace(30, 200, 64, dtype=np.uint8)[:, None], (1, 48))
        if i >= 4:
            grad[:, 28:] = 248
        Image.fromarray(grad, mode="L").save(raw / f"depth_{i:04d}.png")
    out_mp4 = normalize_depth_sequence(raw, tmp_path / "depth_norm.mp4")
    assert out_mp4.is_file() and out_mp4.stat().st_size > 500
    d1 = np.asarray(Image.open(raw / "depth_norm" / "d_0001.png").convert("L"))
    d5 = np.asarray(Image.open(raw / "depth_norm" / "d_0005.png").convert("L"))
    assert d5.max() > 235 and d1.min() < 30
    assert np.array_equal(d1[:, :20], d5[:, :20]), "Static background pixels breathed across frames!"


def test_validate_shots_role_routing_and_sha256_cache_hit(tmp_path: Path) -> None:
    img = tmp_path / "hero.png"
    Image.new("RGB", (64, 64), (20, 30, 40)).save(img)
    shots = [
        {"key": "hook", "mode": "vace_depth", "rig": "vault_breach", "isolate_ref_bg": True, "prompt": "Surge through vault doors"},
        {"key": "bridge", "mode": "vace_matchcut", "frame_start": str(img), "frame_end": str(img), "prompt": "Match cut"},
        {"key": "hero_a14b", "mode": "i2v_a14b", "role": "hero_full", "steps": 6, "hero_image": str(img), "prompt": "27B MoE pour-over steam"},
        {"key": "framed_a14b", "mode": "i2v_a14b", "role": "framed_plate", "hero_image": str(img), "prompt": "Inset editorial plate"},
        {"key": "broll", "mode": "i2v", "hero_image": str(img), "prompt": "5B fallback steam"},
    ]
    assert validate_shots(shots) == []
    assert resolve_conditioning_scale(shots[0]) == 0.85
    assert resolve_conditioning_scale(shots[1]) == 1.0
    assert resolve_nag_scale(shots[0]) == 4.0 and resolve_nag_scale(shots[4]) == 0.0
    assert resolve_upscaler(shots[0]) == "flashvsr_plus"
    assert resolve_upscaler(shots[2]) == "flashvsr_plus"
    assert resolve_upscaler(shots[3]) == "esrgan"
    assert resolve_motion_amplitude(shots[2]) == 1.15 and resolve_motion_amplitude(shots[0]) == 1.0
    assert resolve_reward_lora_weight(shots[2]) == 0.35 and resolve_reward_lora_weight(shots[0]) == 0.0
    assert resolve_native_720p(shots[2]) is True and resolve_steps(shots[2]) == 6
    assert resolve_native_720p(shots[3]) is False and resolve_steps(shots[3]) == 4
    assert resolve_native_720p({"key": "implicit_framed", "mode": "i2v_a14b", "hero_image": str(img), "prompt": "Inset"}) is False
    assert resolve_native_720p({**shots[3], "native_720p": True}) is True
    assert len(validate_shots([{"key": "bad key!", "mode": "unknown", "role": "weird", "upscaler": "bad", "steps": 99, "conditioning_scale": 9.0, "nag_scale": -1.0, "motion_amplitude": 9.0, "reward_lora_weight": 5.0, "prompt": ""}])) >= 10

    manifest = tmp_path / "shots.json"
    manifest.write_text(json.dumps({"shots": [shots[2]]}), encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "hero_a14b.mp4").write_bytes(b"fake-mp4")
    ah = [hashlib.sha256(img.read_bytes()).hexdigest()[:16]]
    (out_dir / "cinema_manifest.json").write_text(json.dumps({"hero_a14b": shot_sha256(shots[2], ah)}), encoding="utf-8")
    res = generate_plates(manifest, out_dir)
    assert res == {"status": "CACHE_HIT", "generated": [], "cached": ["hero_a14b"]}


def test_video_depth_smoothing_and_universal_occluded_title(tmp_path: Path) -> None:
    noisy = [np.full((16, 16), v, dtype=np.float32) for v in (0.2, 0.2, 0.9, 0.2, 0.2)]
    sm = temporal_smooth_depths(noisy, alpha=0.4)
    assert len(sm) == 5 and float(sm[2].mean()) < 0.75

    plate = _make_dummy_reel_mp4(tmp_path / "plate.mp4", frames=10)
    vdepth_dir = tmp_path / "vdepth"
    vdepth_dir.mkdir()
    for i in range(1, 6):
        arr = np.full((64, 36), 30, dtype=np.uint8)
        arr[:, :18] = 245
        Image.fromarray(arr, mode="L").save(vdepth_dir / f"vdepth_{i:04d}.png")

    out = render_video_depth_title(
        plate, tmp_path / "vdepth_titled.mp4", depth_dir=vdepth_dir,
        eyebrow="CHAPTER II", line1="Rain", line2="on Glass",
        depth_cutoff=0.52, fade_in_s=0.0, fade_out_s=0.0,
        out_strip=tmp_path / "vdepth_strip.png",
    )
    info = probe_reel_mp4(out)
    assert (info["width"], info["height"]) == (1080, 1920)
    assert info["r_frame_rate"] == "30/1" and info["color_space"] == "bt709"
    assert (tmp_path / "vdepth_strip.png").is_file()


def test_breakout_light_spill_speed_ramp_and_host_agnostic_bridge(tmp_path: Path) -> None:
    # 1. Live ambient paper light spill visibly tints the perimeter outside target_box
    paper = np.full((1920, 1080, 3), (247, 243, 234), dtype=np.uint8)
    warm_plate = np.full((560, 780, 3), (240, 140, 30), dtype=np.uint8)
    spilled = apply_paper_light_spill(paper, warm_plate, (150, 420, 780, 560), strength=0.22)
    # Near border (10px above box) gets warm shift vs far bottom-left corner untouched
    assert spilled[410, 500, 2] < paper[410, 500, 2] - 4
    assert np.array_equal(spilled[1880, 20], paper[1880, 20])

    # 2. 3D Out-of-bounds editorial subject break-out + speed ramp
    plate = _make_dummy_reel_mp4(tmp_path / "plate.mp4", frames=15)
    vdepth = tmp_path / "vdepth"
    vdepth.mkdir()
    for i in range(1, 6):
        # Center column is near foreground (245) so top subject breaks out above target_box!
        arr = np.full((64, 36), 30, dtype=np.uint8)
        arr[:, 12:24] = 245
        Image.fromarray(arr, mode="L").save(vdepth / f"vdepth_{i:04d}.png")

    br = render_editorial_breakout_plate(
        plate, (247, 243, 234), (140, 460, 740, 560), tmp_path / "breakout.mp4",
        depth_dir=vdepth, depth_cutoff=0.55, breakout_margin_px=90, light_spill=0.16,
        max_frames=10, out_strip=tmp_path / "breakout_strip.png",
    )
    binfo = probe_reel_mp4(br)
    assert (binfo["width"], binfo["height"]) == (1080, 1920)
    assert binfo["r_frame_rate"] == "30/1" and binfo["color_space"] == "bt709"

    ramped = apply_speed_ramp(plate, tmp_path / "ramped.mp4", keyframes=[(0.0, 0.7), (0.25, 2.0), (0.4, 1.0)], out_duration_s=0.4)
    rinfo = probe_reel_mp4(ramped)
    assert (rinfo["width"], rinfo["height"]) == (1080, 1920) and rinfo["r_frame_rate"] == "30/1"

    # 3. Host-agnostic auto-detection works for BOTH exhibit-b AND editorial-dossier-studio
    ex_dir = tmp_path / "ep_exhibit"
    (ex_dir / "build").mkdir(parents=True)
    _make_dummy_reel_mp4(ex_dir / "build" / "reel.mp4", frames=30)
    hv, ha, kind = resolve_host_episode(episode_dir=ex_dir)
    assert kind == "exhibit-b" and hv.name == "reel.mp4" and ha is None

    ed_dir = tmp_path / "ep_dossier"
    ed_dir.mkdir()
    _make_dummy_reel_mp4(ed_dir / "4_video.mp4", frames=30)
    _make_dummy_wav(ed_dir / "2_audio.wav", freq=260, dur=1.2)
    hv2, ha2, kind2 = resolve_host_episode(episode_dir=ed_dir)
    assert kind2 == "editorial-dossier-studio" and hv2.name == "4_video.mp4" and ha2 is not None

    # 4. End-to-end host-agnostic editorial bridge (hook morph + breakout inset + sidechain-ducked MMAudio Foley)
    foley = _make_dummy_wav(tmp_path / "hook_foley.wav", freq=180, dur=1.2)
    spec = {
        "hook": {"mp4": str(plate), "morph_to_box": [120, 440, 740, 520], "hold_full_frames": 4, "morph_frames": 4, "total_frames": 10},
        "insets": [{"mp4": str(plate), "start_s": 0.4, "end_s": 0.9, "target_box": [120, 440, 740, 520], "breakout": True, "depth_dir": str(vdepth)}],
        "foley_cues": [{"wav": str(foley), "start_s": 0.0, "dur_s": 0.8, "lead_s": 0.0, "tail_s": 0.2}],
    }
    res = build_hybrid_editorial_reel(hv2, spec, tmp_path / "hybrid.mp4", host_audio=ha2, out_strip=tmp_path / "hybrid_strip.png")
    assert res["probe"]["width"] == 1080 and res["probe"]["height"] == 1920
    assert res["audio"]["ducked"] is True and -15.5 <= res["audio"]["lufs"] <= -12.5


def test_depth_title_emulsion_soundstage_and_composite_real_ffmpeg(tmp_path: Path) -> None:
    pts = [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)]
    c = find_perspective_coeffs(pts, pts)
    assert abs(c[0] - 1.0) < 1e-6 and abs(c[4] - 1.0) < 1e-6
    for lut_p in STOCK_LUTS.values():
        assert lut_p.is_file() and lut_p.stat().st_size > 500_000

    plate = _make_dummy_reel_mp4(tmp_path / "plate.mp4", frames=12)
    depth_dir = tmp_path / "depth"
    depth_dir.mkdir()
    for i in range(1, 6):
        arr = np.full((64, 36), 40, dtype=np.uint8)
        arr[:, :12] = 245
        Image.fromarray(arr, mode="L").save(depth_dir / f"depth_{i:04d}.png")
    titled = render_3d_occluded_title(
        plate, depth_dir, tmp_path / "titled.mp4",
        rig_name="window_dive", eyebrow="TEST", line1="Hello", line2="World",
        out_strip=tmp_path / "title_strip.png",
    )
    info = probe_reel_mp4(titled)
    assert (info["width"], info["height"]) == (1080, 1920)
    assert info["r_frame_rate"] == "30/1" and info["color_space"] == "bt709"

    f1 = _make_dummy_wav(tmp_path / "f1.wav", freq=220, dur=2.0)
    f2 = _make_dummy_wav(tmp_path / "f2.wav", freq=440, dur=2.0)
    sc = _make_dummy_wav(tmp_path / "score.wav", freq=330, dur=3.0)
    mix = mix_cinema_soundtrack(
        [
            {"wav": f1, "dur": 1.0, "tail_s": 0.35},
            {"wav": f2, "dur": 1.0, "lead_s": 0.45},
        ],
        sc, tmp_path / "master.wav", total_duration_s=2.0,
    )
    assert -15.5 <= mix["lufs"] <= -12.5 and mix["true_peak_db"] <= -0.8
    assert mix["j_l_cuts"] == 2

    graded = apply_film_emulsion(
        titled, tmp_path / "graded.mp4", audio_wav=tmp_path / "master.wav",
        midtone_grain=True, gate_weave=True, edge_ca=True, preset="ultrafast",
    )
    ginfo = probe_reel_mp4(graded)
    assert (ginfo["width"], ginfo["height"]) == (1080, 1920)
    assert ginfo["r_frame_rate"] == "30/1" and ginfo["color_space"] == "bt709"

    bg = Image.new("RGBA", (1080, 1920), (247, 243, 234, 255))
    ov = make_paper_aperture_overlay(bg, (78, 306, 796, 558))
    assert np.asarray(ov)[400, 300, 3] == 0 and np.asarray(ov)[100, 100, 3] == 255
    morphed = render_fullbleed_to_frame_morph(
        plate, tmp_path / "morphed.mp4", target_box=(78, 306, 796, 558),
        hold_full_frames=2, morph_frames=4, total_out_frames=10,
    )
    strip = extract_contact_strip(morphed, tmp_path / "morph_strip.png", count=4, cols=2)
    assert strip.is_file() and Image.open(strip).size == (720, 1280)
