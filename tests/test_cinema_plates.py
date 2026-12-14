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
from scripts.blender_projector import build_projector_blender_script, render_projected_painting
from scripts.cinema_optics import (
    _png_bit_depth,
    apply_cinema_depth_optics,
    apply_dynamic_light_sweep,
    apply_painted_canvas_finish,
    load_rig_depth_meters,
    load_rig_normals,
)
from scripts.cinema_worker import (
    ALLOWED_LOOKS,
    ALLOWED_MODES,
    ALLOWED_PHOTO_RIGS as WORKER_ALLOWED_PHOTO_RIGS,
    ALLOWED_RIGS as WORKER_ALLOWED_RIGS,
    CinemaH100Worker,
    DEFAULT_LOOK,
    PAINTED_NEG,
    PAINTED_STYLE_SUFFIX,
    generate_plates,
    resolve_brush_strength,
    resolve_conditioning_scale,
    resolve_keyframe_indices,
    resolve_look,
    resolve_motion_amplitude,
    resolve_nag_scale,
    resolve_native_720p,
    resolve_negative_prompt,
    resolve_painted_finish,
    resolve_refine_strength,
    resolve_refine_wan22,
    resolve_reward_lora_weight,
    resolve_steps,
    resolve_style_suffix,
    resolve_upscaler,
    shot_sha256,
    validate_shots,
)
from scripts.composite_helpers import (
    apply_charcoal_wash_transition,
    apply_film_gate_flash,
    apply_optical_whip_cut,
    apply_paper_light_spill,
    apply_speed_ramp,
    extract_contact_strip,
    make_paper_aperture_overlay,
    probe_reel_mp4,
    render_editorial_breakout_plate,
    render_frame0_hook_overlay,
    render_fullbleed_to_frame_morph,
)
from scripts.depth_title import find_perspective_coeffs, render_3d_occluded_title, render_video_depth_title
from scripts.editorial_bridge import build_hybrid_editorial_reel, resolve_host_episode
from scripts.film_emulsion import STOCK_LUTS, apply_film_emulsion
from scripts.photo_3d_cam import ALLOWED_PHOTO_RIGS, eval_photo_rig_pose, render_photo_3d_trajectory
from scripts.polyhaven_cache import EDITORIAL_CC0_PROPS
from scripts.scene_composer import (
    ALLOWED_CAMERAS,
    ALLOWED_KINETIC_ACCENTS,
    ALLOWED_LIGHTING_MOODS,
    ALLOWED_OPENERS,
    ALLOWED_PHYSICS,
    ALLOWED_STAGES,
    build_composed_blender_script,
    eval_spec_focus_distance,
    eval_spec_lens,
    eval_spec_mist_bounds,
    render_composed_scene,
    validate_scene_spec,
    wobble_depth_sequence,
)
from scripts.soundstage import mix_cinema_soundtrack, run_soundstage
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


def test_license_manifest_strictly_commercial_clean(tmp_path: Path) -> None:
    mf = json.loads((ROOT / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    allowed = set(mf["allowed_spdx"])
    assert len(mf["models"]) >= 16
    ids = {m["id"] for m in mf["models"]}
    # Non-commercial MMAudio (CC-BY-NC-4.0) was removed in v4.0 — 100% of models must be commercial-clean!
    assert "hkchengrex/MMAudio::large_44k_v2" not in ids
    for m in mf["models"]:
        assert m["commercial_ok"] is True
        assert m["spdx"] in allowed, f"Disallowed SPDX license: {m}"

    # Verify soundstage rejects legacy non-commercial foley_clips cleanly
    spec_p = tmp_path / "sound.json"
    spec_p.write_text(json.dumps({"foley_clips": [{"key": "s1", "mp4": "dummy.mp4", "duration": 2.0}]}), encoding="utf-8")
    try:
        run_soundstage(spec_p, tmp_path / "out")
        raise AssertionError("Expected ValueError for removed non-commercial MMAudio foley_clips")
    except ValueError as exc:
        assert "CC-BY-NC-4.0" in str(exc)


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
    assert DEFAULT_LOOK == "noir_painted" and ALLOWED_LOOKS == {"noir_painted", "cinema_35mm"}
    img = tmp_path / "hero.png"
    Image.new("RGB", (64, 64), (20, 30, 40)).save(img)
    shots = [
        {"key": "hook", "mode": "vace_depth", "look": "cinema_35mm", "role": "hero_full", "rig": "vault_breach", "isolate_ref_bg": True, "prompt": "Surge through vault doors"},
        {"key": "bridge", "mode": "vace_matchcut", "look": "cinema_35mm", "frame_start": str(img), "frame_end": str(img), "prompt": "Match cut"},
        {"key": "hero_a14b", "mode": "i2v_a14b", "look": "cinema_35mm", "role": "hero_full", "steps": 6, "hero_image": str(img), "prompt": "27B MoE pour-over steam"},
        {"key": "framed_a14b", "mode": "i2v_a14b", "look": "cinema_35mm", "role": "framed_plate", "hero_image": str(img), "prompt": "Inset editorial plate"},
        {"key": "broll", "mode": "i2v", "look": "cinema_35mm", "hero_image": str(img), "prompt": "5B fallback steam"},
        {"key": "photo3d", "mode": "vace_3d_photo", "look": "cinema_35mm", "role": "hero_full", "photo_rig": "vertigo_warp_3d", "hero_image": str(img), "prompt": "3D photo vertigo pull"},
        {
            "key": "composed",
            "mode": "vace_depth",
            "look": "cinema_35mm",
            "role": "hero_full",
            "frame0_image": str(img),
            "scene_spec": {"stage": "corridor", "opener": "dilating_iris", "camera": "push_through", "props": [{"primitive": "shard_ring", "physics": "rigidbody_freeze"}]},
            "prompt": "Push through brass iris into brutalist corridor",
        },
        # Default look (omitted -> 'noir_painted')
        {
            "key": "painted_hero",
            "mode": "vace_depth",
            "role": "hero_full",
            "frame0_image": str(img),
            "frame_last_image": str(img),
            "scene_spec": {"stage": "chamber", "opener": "arched_window", "camera": "arc_push"},
            "prompt": "Arc smoothly through garret window toward brass lantern",
        },
        # v4.0 True 3D Projected Living Painting (default noir_painted)
        {
            "key": "projected_hero",
            "mode": "vace_3d_project",
            "role": "hero_full",
            "scene_spec": {"stage": "rain_alley", "opener": "arched_window", "camera": "arc_push", "lighting_mood": "hopper_moonlight_slash"},
            "keyframes": {"0": str(img), "-1": str(img)},
            "prompt": "Arc smoothly down wet nocturnal alley painted in matte gouache",
        },
    ]
    assert "vace_3d_project" in ALLOWED_MODES
    assert validate_shots(shots) == []
    assert resolve_keyframe_indices(["0", "-1", "24"], 49) == [0, 24, 48]
    # 1. Explicit cinema_35mm routing
    assert resolve_conditioning_scale(shots[0]) == 0.85
    assert resolve_conditioning_scale(shots[1]) == 1.0
    assert resolve_conditioning_scale(shots[5]) == 0.92
    assert resolve_nag_scale(shots[0]) == 4.0 and resolve_nag_scale(shots[4]) == 0.0 and resolve_nag_scale(shots[5]) == 4.0
    assert resolve_upscaler(shots[0]) == "flashvsr_plus"
    assert resolve_upscaler(shots[2]) == "flashvsr_plus"
    assert resolve_upscaler(shots[3]) == "esrgan"
    assert resolve_upscaler(shots[5]) == "flashvsr_plus"
    assert resolve_refine_wan22(shots[0]) is True
    assert resolve_refine_wan22(shots[5]) is True
    assert resolve_refine_wan22(shots[6]) is True
    assert resolve_refine_wan22(shots[3]) is False
    assert resolve_refine_wan22({**shots[0], "role": "framed_plate"}) is False
    assert resolve_refine_strength(shots[0]) == 0.28
    assert resolve_motion_amplitude(shots[2]) == 1.15 and resolve_motion_amplitude(shots[0]) == 1.0
    assert resolve_reward_lora_weight(shots[2]) == 0.35 and resolve_reward_lora_weight(shots[0]) == 0.0
    assert resolve_native_720p(shots[2]) is True and resolve_steps(shots[2]) == 6
    assert resolve_native_720p(shots[3]) is False and resolve_steps(shots[3]) == 4
    assert resolve_native_720p({"key": "implicit_framed", "mode": "i2v_a14b", "hero_image": str(img), "prompt": "Inset"}) is False
    assert resolve_native_720p({**shots[3], "native_720p": True}) is True

    # 2. Default noir_painted routing (when 'look' is omitted)
    ph = shots[7]
    assert resolve_look(ph) == "noir_painted"
    assert resolve_style_suffix(ph) == PAINTED_STYLE_SUFFIX
    assert resolve_negative_prompt(ph) == PAINTED_NEG
    assert resolve_native_720p(ph) is True
    assert resolve_conditioning_scale(ph) == 0.68
    assert resolve_nag_scale(ph) == 3.5
    assert resolve_upscaler(ph) == "bicubic"
    assert resolve_refine_wan22(ph) is False
    assert resolve_reward_lora_weight({"key": "pi2v", "mode": "i2v_a14b", "hero_image": str(img), "prompt": "Painted"}) == 0.0

    # 3. v4.0 True 3D Projected Living Painting routing
    pj = shots[8]
    assert resolve_look(pj) == "noir_painted"
    assert resolve_conditioning_scale(pj) == 0.95
    assert resolve_native_720p(pj) is True
    assert resolve_upscaler(pj) == "bicubic"
    assert resolve_nag_scale(pj) == 3.5
    assert resolve_refine_wan22(pj) is False

    assert len(validate_shots([{"key": "bad key!", "mode": "unknown", "look": "neon_plastic", "role": "weird", "upscaler": "bad", "steps": 99, "conditioning_scale": 9.0, "nag_scale": -1.0, "motion_amplitude": 9.0, "reward_lora_weight": 5.0, "refine_strength": 0.99, "photo_rig": "nope", "scene_spec": {"stage": "mars"}, "prompt": ""}])) >= 14
    assert len(validate_shots([{"key": "bad_proj", "mode": "vace_3d_project", "prompt": "Missing projection inputs"}])) >= 1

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


def test_scene_composer_all_axes_and_real_blender_smoke(tmp_path: Path) -> None:
    assert len(ALLOWED_STAGES) == 12 and len(ALLOWED_OPENERS) == 7
    assert len(ALLOWED_PHYSICS) == 6 and len(ALLOWED_CAMERAS) == 8
    assert len(ALLOWED_LIGHTING_MOODS) == 4 and len(ALLOWED_KINETIC_ACCENTS) == 3
    assert {"rain_alley", "spiral_stairwell", "attic_skylight", "night_train_car", "observatory_dome"}.issubset(ALLOWED_STAGES)
    assert "arc_push" in ALLOWED_CAMERAS
    assert "Camera_01" in EDITORIAL_CC0_PROPS

    # Validate script AST + analytical camera/mist evaluators across every stage, opener, physics, mood, accent, and camera
    for st in sorted(ALLOWED_STAGES):
        spec = {"stage": st, "opener": "dilating_iris", "camera": "push_through"}
        assert validate_scene_spec(spec) == []
        ast.parse(build_composed_blender_script(spec, num_frames=9, width=160, height=288))
    for mood in sorted(ALLOWED_LIGHTING_MOODS):
        spec = {"stage": "chamber", "opener": "arched_window", "camera": "arc_push", "lighting_mood": mood}
        assert validate_scene_spec(spec) == []
        ast.parse(build_composed_blender_script(spec, num_frames=9, width=160, height=288))
    for acc in sorted(ALLOWED_KINETIC_ACCENTS):
        spec = {"stage": "rain_alley", "opener": "none", "camera": "push_through", "kinetic_accent": acc}
        assert validate_scene_spec(spec) == []
        ast.parse(build_composed_blender_script(spec, num_frames=9, width=160, height=288))
    for op in sorted(ALLOWED_OPENERS):
        spec = {"stage": "corridor", "opener": op, "camera": "push_through"}
        assert validate_scene_spec(spec) == []
        ast.parse(build_composed_blender_script(spec, num_frames=9, width=160, height=288))
    for cam in sorted(ALLOWED_CAMERAS):
        spec = {"stage": "colonnade", "opener": "none", "camera": cam}
        assert validate_scene_spec(spec) == []
        ast.parse(build_composed_blender_script(spec, num_frames=9, width=160, height=288))
        ms, md = eval_spec_mist_bounds(spec)
        assert ms > 0.0 and md > 3.0
        assert eval_spec_lens(spec, 0.5) >= 18.0 and eval_spec_focus_distance(spec, 0.5) >= 0.2
    for ph in sorted(ALLOWED_PHYSICS):
        spec = {"stage": "chamber", "opener": "none", "camera": "push_through", "props": [{"primitive": "shard_ring", "physics": ph}]}
        assert validate_scene_spec(spec) == []
        ast.parse(build_composed_blender_script(spec, num_frames=9, width=160, height=288))

    # Real headless Blender 4.0.2 fast smoke test (5 frames @ 160x288): verifies painterly_geometry + Kuwahara clay + Normals!
    smoke_spec = {
        "stage": "corridor",
        "opener": "dilating_iris",
        "camera": "arc_push",
        "lighting_mood": "hopper_moonlight_slash",
        "kinetic_accent": "swaying_lamp",
        "painterly_geometry": True,
        "clay_frames": [1, 5],
        "props": [{"primitive": "shard_ring", "loc": [0.0, 3.1, 1.05], "physics": "rigidbody_freeze"}],
    }
    res = render_composed_scene(
        smoke_spec, tmp_path / "blender_smoke", num_frames=5, width=160, height=288,
        export_normals=True, painterly_clay=True, painterly_depth=True,
    )
    assert Path(res["depth_mp4"]).is_file() and Path(res["clay_f01"]).is_file()
    assert (tmp_path / "blender_smoke" / "depth_0001.png").is_file()
    assert (tmp_path / "blender_smoke" / "normal_0001.png").is_file()
    assert _png_bit_depth(tmp_path / "blender_smoke" / "depth_0001.png") == 16
    assert _png_bit_depth(tmp_path / "blender_smoke" / "normal_0001.png") == 16
    assert (tmp_path / "blender_smoke" / "depth_painterly" / "d_0001.png").is_file()


def test_painted_canvas_finish_and_depth_wobble(tmp_path: Path) -> None:
    # 1. Painterly depth edge wobble perturbs razor-straight silhouette edges organically
    ndir = tmp_path / "depth_norm"
    ndir.mkdir()
    sharp = np.full((96, 64), 40, dtype=np.uint8)
    sharp[:, 32:] = 220
    for i in range(1, 5):
        Image.fromarray(sharp, mode="L").save(ndir / f"d_{i:04d}.png")
    w_mp4 = wobble_depth_sequence(ndir, tmp_path / "depth_wobble.mp4", amplitude_px=1.6, seed=35)
    assert w_mp4.is_file() and w_mp4.stat().st_size > 200
    w1 = np.asarray(Image.open(tmp_path / "depth_painterly" / "d_0001.png").convert("L"))
    assert not np.array_equal(sharp, w1)
    assert float(np.abs(w1.astype(np.float32) - sharp.astype(np.float32)).mean()) < 15.0

    # 2. apply_painted_canvas_finish() enforces matte ceiling (<= 235), rich noir floor, & 3D normal response
    h, w = 96, 64
    base_fr = np.full((h, w, 3), 120, dtype=np.uint8)
    # Include a bright white highlight patch (255) that matte gouache curve must pull down below pure clipped white
    base_fr[10:25, 10:25] = (255, 255, 255)
    z_map = np.full((h, w), 2.8, dtype=np.float32)
    z_map[:20, :] = 8.0
    n_map = np.zeros((h, w, 3), dtype=np.float32)
    n_map[:, : w // 2] = (0.75, 0.15, 0.64)   # faces lantern at center-right
    n_map[:, w // 2 :] = (-0.75, 0.15, 0.64)  # faces away
    painted = apply_painted_canvas_finish(
        [base_fr, base_fr, base_fr], [z_map] * 3, normal_maps=[n_map] * 3,
        light_pos_xy=(0.50, 0.56), breathe_strength=0.14, impasto_strength=0.18,
        linen_strength=0.014, mist_strength=0.15, seed=35,
    )
    assert len(painted) == 3 and painted[0].shape == (h, w, 3) and painted[0].dtype == np.uint8
    assert int(painted[0][14:22, 14:22].max()) <= 238, "Matte gouache curve must prevent clipped glossy specular white!"
    assert int(painted[0].min()) >= 4, "Deep noir matte blacks must remain velvety and readable!"


def test_photo_3d_cam_all_rigs_and_vertigo_invariant(tmp_path: Path) -> None:
    assert WORKER_ALLOWED_PHOTO_RIGS == ALLOWED_PHOTO_RIGS and len(ALLOWED_PHOTO_RIGS) == 5
    # Verify Vertigo mathematical invariant: (pivot_z - tz) / f_scale == pivot_z!
    pivot = 3.2
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        pos, _, f_scale = eval_photo_rig_pose("vertigo_warp_3d", t, pivot_z=pivot)
        assert abs((pivot - float(pos[2])) / f_scale - pivot) < 1e-4

    # Synthetic textured 2-layer scene (foreground column at 1.6m, deep backdrop at 7.5m)
    w, h = 96, 160
    yy, xx = np.mgrid[0:h, 0:w]
    rgb = np.stack([((xx * 3) % 255), ((yy * 2) % 255), (((xx + yy) * 4) % 255)], axis=-1).astype(np.uint8)
    hero_p = tmp_path / "hero_photo.png"
    Image.fromarray(rgb).save(hero_p)
    depth_ov = np.full((h, w), 0.15, dtype=np.float32)  # far
    depth_ov[30:130, 32:64] = 0.92                      # near foreground column

    res = render_photo_3d_trajectory(
        hero_p, tmp_path / "p3d", preset="parallax_orbit_35",
        num_frames=9, width=w, height=h, depth_override=depth_ov,
    )
    assert Path(res["warped_mp4"]).is_file() and Path(res["mask_mp4"]).is_file()
    assert Path(res["z_maps_npy"]).is_file()
    assert 0.01 < float(res["mean_mask_frac"]) < 0.75


def test_dynamic_light_sweep_frame0_hook_and_cinema_transitions(tmp_path: Path) -> None:
    # 1. Exact-normal 3D dynamic light sweep visibly relights surfaces facing the sweeping key light
    h, w = 96, 64
    base_fr = np.full((h, w, 3), 90, dtype=np.uint8)
    z_map = np.full((h, w), 3.0, dtype=np.float32)
    # Left half faces left (-X), right half faces right (+X)
    n_map = np.zeros((h, w, 3), dtype=np.float32)
    n_map[:, : w // 2] = (-0.85, 0.15, 0.50)
    n_map[:, w // 2 :] = (0.85, 0.15, 0.50)
    for mode in ("golden_sweep", "aperture_reveal", "storm_flash", "venetian_sweep"):
        lit = apply_dynamic_light_sweep([base_fr, base_fr, base_fr], [z_map] * 3, normal_maps=[n_map] * 3, mode=mode, strength=0.45)
        assert len(lit) == 3 and lit[0].shape == (h, w, 3) and lit[0].dtype == np.uint8
    # Verify load_rig_normals reads encoded normal_0001.png back to unit vectors
    ndir = tmp_path / "ndir"
    ndir.mkdir()
    enc = np.full((32, 24, 3), (128, 128, 255), dtype=np.uint8)  # (0, 0, +1)
    Image.fromarray(enc).save(ndir / "normal_0001.png")
    norms = load_rig_normals(ndir, target_n=3, target_size=(48, 64))
    assert len(norms) == 3 and norms[0].shape == (64, 48, 3) and float(norms[0][..., 2].mean()) > 0.9

    # 2. Unclipped Frame-0 muted hook overlay + 35mm film gate-flash + optical whip-cut transitions
    clip_a = _make_dummy_reel_mp4(tmp_path / "clip_a.mp4", frames=12)
    clip_b = _make_dummy_reel_mp4(tmp_path / "clip_b.mp4", frames=12)
    hooked = render_frame0_hook_overlay(
        clip_a, tmp_path / "hooked.mp4",
        kicker="EXHIBIT 04", headline="Inside the Brass Shutter",
        hold_frames=4, fade_frames=3,
    )
    hinfo = probe_reel_mp4(hooked)
    assert (hinfo["width"], hinfo["height"]) == (1080, 1920) and hinfo["r_frame_rate"] == "30/1" and hinfo["color_space"] == "bt709"

    flashed = apply_film_gate_flash(clip_a, clip_b, tmp_path / "flashed.mp4", flash_frames=4)
    finfo = probe_reel_mp4(flashed)
    assert (finfo["width"], finfo["height"]) == (1080, 1920) and finfo["r_frame_rate"] == "30/1" and finfo["color_space"] == "bt709"

    whipped = apply_optical_whip_cut(clip_a, clip_b, tmp_path / "whipped.mp4", whip_frames=4, direction="right")
    winfo = probe_reel_mp4(whipped)
    assert (winfo["width"], winfo["height"]) == (1080, 1920) and winfo["r_frame_rate"] == "30/1" and winfo["color_space"] == "bt709"

    washed = apply_charcoal_wash_transition(clip_a, clip_b, tmp_path / "washed.mp4", wash_frames=4)
    cinfo = probe_reel_mp4(washed)
    assert (cinfo["width"], cinfo["height"]) == (1080, 1920) and cinfo["r_frame_rate"] == "30/1" and cinfo["color_space"] == "bt709"


def test_blender_projector_real_3d_projection_and_pure_blender_fastpath(tmp_path: Path) -> None:
    spec = {
        "stage": "chamber",
        "opener": "none",
        "camera": "arc_push",
        "painterly_geometry": False,
    }
    w, h = 160, 288
    yy, xx = np.mgrid[0:h, 0:w]
    k1 = tmp_path / "k1.png"
    k5 = tmp_path / "k5.png"
    # Synthetic rich matte gouache-like pattern for keyframe 1 and keyframe 5
    arr1 = np.stack([
        (40 + (xx * 110 // w)).astype(np.uint8),
        (35 + (yy * 80 // h)).astype(np.uint8),
        (55 + ((xx + yy) * 40 // (w + h))).astype(np.uint8),
    ], axis=-1)
    arr5 = np.stack([
        (60 + (yy * 90 // h)).astype(np.uint8),
        (45 + (xx * 75 // w)).astype(np.uint8),
        (40 + ((xx + yy) * 35 // (w + h))).astype(np.uint8),
    ], axis=-1)
    Image.fromarray(arr1).save(k1)
    Image.fromarray(arr5).save(k5)

    # AST check first
    ast.parse(build_projector_blender_script(spec, {1: k1, 5: k5}, num_frames=5, width=w, height=h))

    pure_out = tmp_path / "pure_blender.mp4"
    res = render_projected_painting(
        spec,
        {1: k1, 5: k5},
        tmp_path / "proj_smoke",
        num_frames=5,
        width=w,
        height=h,
        pure_blender_out=pure_out,
    )
    assert Path(res["projected_rgb_mp4"]).is_file()
    assert Path(res["disocclusion_mask_mp4"]).is_file()
    assert Path(res["pure_blender_mp4"]).is_file()
    assert 0.0 <= float(res["mean_mask_frac"]) < 0.75
    assert (tmp_path / "proj_smoke" / "depth_0001.png").is_file()
    assert (tmp_path / "proj_smoke" / "normal_0001.png").is_file()
    # v4.0.1: verify true 16-bit linear depth & 16-bit linear RGB normals (no 8-bit quantization!)
    assert _png_bit_depth(tmp_path / "proj_smoke" / "depth_0001.png") == 16
    assert _png_bit_depth(tmp_path / "proj_smoke" / "normal_0001.png") == 16
    z16 = load_rig_depth_meters(tmp_path / "proj_smoke", 0.14, 11.0, target_n=1, target_size=(w, h))[0]
    assert len(np.unique(z16)) > 256, "16-bit Blender depth must preserve >256 distinct levels!"
    n16 = load_rig_normals(tmp_path / "proj_smoke", target_n=1, target_size=(w, h))[0]
    assert n16.shape == (h, w, 3) and abs(float(np.linalg.norm(n16[h // 2, w // 2])) - 1.0) < 1e-3

    # Exact keyframe frames must be pixel-locked (mask == 0)
    m1 = np.asarray(Image.open(tmp_path / "proj_smoke" / "vace_mask" / "m_0001.png").convert("L"))
    m5 = np.asarray(Image.open(tmp_path / "proj_smoke" / "vace_mask" / "m_0005.png").convert("L"))
    assert int(m1.max()) == 0 and int(m5.max()) == 0

    pinfo = probe_reel_mp4(pure_out)
    assert (pinfo["width"], pinfo["height"]) == (1080, 1920)
    assert pinfo["r_frame_rate"] == "30/1" and pinfo["color_space"] == "bt709"


def test_v401_depth_import_auto_painted_finish_snapshot_and_16bit(tmp_path: Path, monkeypatch) -> None:
    import scripts.cinema_worker as cw
    import scripts.video_depth as vd
    from scripts.photo_3d_cam import _estimate_depth_meters

    # 1. Fix #1: photo_3d_cam default depth path (NO depth_override!) imports load_depth_session & predict_depth_frame cleanly
    assert callable(vd.load_depth_session) and callable(vd.predict_depth_frame)

    class _DummyInput:
        name = "pixel_values"

    class _DummySess:
        def get_inputs(self):
            return [_DummyInput()]

        def run(self, _outs, feed):
            inp = feed["pixel_values"]
            _, _, sh, sw = inp.shape
            grad = np.linspace(0.0, 10.0, sh * sw, dtype=np.float32).reshape(1, sh, sw)
            return [grad]

    monkeypatch.setattr(vd, "load_depth_session", lambda *_a, **_kw: _DummySess())
    rgb = np.full((96, 64, 3), 120, dtype=np.uint8)
    zm = _estimate_depth_meters(rgb)
    assert zm.shape == (96, 64) and zm.dtype == np.float32
    assert 1.25 <= float(zm.min()) <= 1.45 and 8.2 <= float(zm.max()) <= 8.6

    # 2. Fix #3: CinemaH100Worker is a @app.cls with @modal.enter(snap=True) pre-importing ML runtime
    assert CinemaH100Worker is not None
    assert hasattr(CinemaH100Worker, "_snapshot_imports") and hasattr(CinemaH100Worker, "render_batch")

    # 3. Fix #4: 16-bit RGB normal PNG lossless decoding (>1000 distinct unit directions survive via ffmpeg rgb48le!)
    n16_dir = tmp_path / "norm16"
    n16_dir.mkdir()
    theta = np.linspace(-1.2, 1.2, 64 * 64, dtype=np.float32).reshape(64, 64)
    nx = np.round((np.sin(theta) * 0.5 + 0.5) * 65535.0).astype("<u2")
    ny = np.full((64, 64), 32768, dtype="<u2")
    nz = np.round((np.cos(theta) * 0.5 + 0.5) * 65535.0).astype("<u2")
    arr_rgb16 = np.stack([nx, ny, nz], axis=-1)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", "64x64", "-i", "-",
            "-pix_fmt", "rgb48be", str(n16_dir / "normal_0001.png"),
        ],
        input=arr_rgb16.tobytes(),
        check=True,
    )
    assert _png_bit_depth(n16_dir / "normal_0001.png") == 16
    dec_n = load_rig_normals(n16_dir, target_n=1, target_size=(64, 64))[0]
    assert len(np.unique(dec_n[..., 0])) > 1000, "16-bit RGB normals must NOT truncate to 8-bit!"

    # 4. Fix #2: generate_plates() automatically runs apply_painted_canvas_finish() on Modal-rendered noir_painted shots!
    assert resolve_painted_finish({"key": "a", "mode": "vace_3d_project", "prompt": "x"}) is True
    assert resolve_painted_finish({"key": "b", "mode": "i2v_a14b", "look": "cinema_35mm", "prompt": "x"}) is False
    assert resolve_painted_finish({"key": "c", "mode": "i2v_a14b", "painted_finish": False, "prompt": "x"}) is False
    assert resolve_brush_strength({"key": "a", "mode": "vace_3d_project", "prompt": "x"}) == 0.0
    assert resolve_brush_strength({"key": "d", "mode": "vace_depth", "prompt": "x"}) == 0.42

    # Build a synthetic bright-white (255) raw MP4 + 16-bit rig_dir; verify auto-finish pulls white down below matte ceiling!
    rig_dir = tmp_path / "auto_rig"
    rig_dir.mkdir()
    d16 = np.full((64, 36), 32768, dtype="<u2")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "gray16le", "-s", "36x64", "-i", "-",
            "-pix_fmt", "gray16be", str(rig_dir / "depth_0001.png"),
        ],
        input=d16.tobytes(),
        check=True,
    )
    raw_white_mp4 = tmp_path / "raw_white.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=white:s=96x160:r=30:d=0.10",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p",
            str(raw_white_mp4),
        ],
        check=True,
    )
    hero_img = tmp_path / "hero.png"
    Image.new("RGB", (64, 64), (40, 50, 60)).save(hero_img)
    manifest = tmp_path / "shots_auto.json"
    manifest.write_text(
        json.dumps({
            "shots": [{
                "key": "auto_painted",
                "mode": "i2v_a14b",
                "hero_image": str(hero_img),
                "rig_dir": str(rig_dir),
                "prompt": "Matte gouache lantern in quiet garret",
            }]
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        cw,
        "_dispatch_modal_batch",
        lambda *_a, **_kw: {"clips": {"auto_painted": raw_white_mp4.read_bytes()}, "elapsed_s": 0.1, "timings": {}},
    )
    out_dir = tmp_path / "auto_out"
    res = generate_plates(manifest, out_dir)
    assert res["status"] == "OK" and res["painted_finished"] == ["auto_painted"]
    finished_mp4 = out_dir / "auto_painted.mp4"
    assert finished_mp4.is_file()
    raw_out = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(finished_mp4), "-vframes", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    )
    first_fr = np.frombuffer(raw_out, dtype=np.uint8).reshape(160, 96, 3)
    assert int(first_fr.max()) <= 240, f"Expected matte gouache finish to pull pure white <=240, got {int(first_fr.max())}"


def test_v402_audit_hardening_regression(tmp_path: Path, monkeypatch) -> None:
    import scripts.blender_projector as bp_mod
    import scripts.blender_rigs as br_mod
    import scripts.cinema_worker as cw_mod
    from scripts.blender_rigs import clear_stale_pngs
    from scripts.depth_title import read_mp4_rgb_frames

    # 1. living_mask_boxes invalidates shot_sha256
    hero_p = tmp_path / "hero.png"
    Image.new("RGB", (32, 32), (40, 40, 40)).save(hero_p)
    base_shot = {
        "key": "p1", "mode": "vace_3d_project", "prompt": "Painted room",
        "scene_spec": {"stage": "chamber", "opener": "none", "camera": "arc_push"},
        "keyframes": {"0": str(hero_p), "-1": str(hero_p)},
    }
    assert shot_sha256(base_shot, ["abc"]) != shot_sha256({**base_shot, "living_mask_boxes": [[0.4, 0.4, 0.6, 0.6]]}, ["abc"])

    # 2. vace_3d_project maps 0-based {0, 1, 24, -1} -> 1-based Blender {1, 2, 25, 49} with no frame-1 collision
    captured_kf: dict[int, Path] = {}
    dummy_mp4 = _make_dummy_reel_mp4(tmp_path / "dummy.mp4", frames=4)

    def _fake_proj(spec, kf_map, out_dir, **kwargs):
        captured_kf.update(kf_map)
        return {"projected_rgb_mp4": dummy_mp4, "disocclusion_mask_mp4": dummy_mp4, "rig_dir": out_dir}

    monkeypatch.setattr(bp_mod, "render_projected_painting", _fake_proj)
    monkeypatch.setattr(
        cw_mod, "_dispatch_modal_batch",
        lambda *_a, **_kw: {"clips": {"proj_kf": dummy_mp4.read_bytes()}, "elapsed_s": 0.1, "timings": {}},
    )
    kf_a, kf_b, kf_c = tmp_path / "ka.png", tmp_path / "kb.png", tmp_path / "kc.png"
    for p in (kf_a, kf_b, kf_c):
        Image.new("RGB", (32, 32), (40, 40, 40)).save(p)
    mf = tmp_path / "shots_kf.json"
    mf.write_text(json.dumps({"shots": [{
        "key": "proj_kf", "mode": "vace_3d_project", "frames": 49, "painted_finish": False,
        "scene_spec": {"stage": "chamber", "opener": "none", "camera": "arc_push"},
        "keyframes": {"0": str(kf_a), "1": str(kf_b), "24": str(kf_c), "-1": str(kf_a)},
        "prompt": "Painted room",
    }]}), encoding="utf-8")
    generate_plates(mf, tmp_path / "kf_out")
    assert captured_kf == {1: kf_a, 2: kf_b, 25: kf_c, 49: kf_a}

    # 3. clear_stale_pngs & render_blender_rig_depth passes --python-exit-code 1
    stale_dir = tmp_path / "stale"
    stale_dir.mkdir()
    (stale_dir / "depth_0050.png").write_bytes(b"old")
    (stale_dir / "keep.txt").write_text("ok", encoding="utf-8")
    clear_stale_pngs(stale_dir, ("depth_*.png",))
    assert not (stale_dir / "depth_0050.png").exists() and (stale_dir / "keep.txt").is_file()

    seen_cmd: list[str] = []
    with monkeypatch.context() as mp:
        mp.setattr(br_mod.subprocess, "run", lambda cmd, **kw: seen_cmd.extend(cmd))
        mp.setattr(br_mod, "normalize_depth_sequence", lambda d, o: o)
        br_mod.render_blender_rig_depth("window_dive", stale_dir, num_frames=5)
    assert "--python-exit-code" in seen_cmd and "1" in seen_cmd

    # 4. Non-1080p MP4 scales cleanly instead of scrambling byte stride
    small_mp4 = tmp_path / "small_360x640.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=0.2",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(small_mp4),
        ],
        check=True,
    )
    frs_scaled = read_mp4_rgb_frames(small_mp4)
    assert len(frs_scaled) >= 4 and frs_scaled[0].shape == (1920, 1080, 3)
    ramped_small = apply_speed_ramp(small_mp4, tmp_path / "ramped_small.mp4", keyframes=[(0.0, 1.0)], out_duration_s=0.2)
    assert (probe_reel_mp4(ramped_small)["width"], probe_reel_mp4(ramped_small)["height"]) == (1080, 1920)

    # 5. render_3d_occluded_title handles 16-bit Blender depth_*.png without Pillow clamping
    d16_dir = tmp_path / "d16_title"
    d16_dir.mkdir()
    d16 = np.full((64, 36), 32768, dtype="<u2")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "gray16le", "-s", "36x64", "-i", "-",
            "-pix_fmt", "gray16be", str(d16_dir / "depth_0001.png"),
        ],
        input=d16.tobytes(),
        check=True,
    )
    titled16 = render_3d_occluded_title(dummy_mp4, d16_dir, tmp_path / "titled16.mp4", rig_name="window_dive", line1="Test")
    assert (probe_reel_mp4(titled16)["width"], probe_reel_mp4(titled16)["height"]) == (1080, 1920)


def test_v41_overscan_guide_silhouette_guard_living_mask_and_gobo(tmp_path: Path) -> None:
    from scripts.blender_projector import (
        _apply_shadow_only_gobo,
        render_overscan_clay,
        render_projected_guide,
    )
    from scripts.scene_composer import ALLOWED_LIVING_ZONE_KINDS

    assert {"flame_core", "rain_pane", "smoke_plume", "dust_beam"} == ALLOWED_LIVING_ZONE_KINDS
    spec = {
        "stage": "night_train_car",
        "opener": "none",
        "camera": "arc_push",
        "lighting_mood": "noir_venetian_slats",
        "kinetic_accent": "drifting_slats",
        "painterly_geometry": True,
        "props": [{"primitive": "brass_scale", "loc": [0.0, 3.1, 0.90]}],
        "living_zones": [
            {"kind": "flame_core", "loc": [0.0, 3.1, 1.15], "radius": 0.16},
            {"kind": "rain_pane", "loc": [0.0, 7.28, 1.66], "size": [1.4, 0.08, 1.55]},
        ],
    }
    assert validate_scene_spec(spec) == []
    assert len(validate_scene_spec({**spec, "living_zones": [{"kind": "invalid_kind", "loc": [0, 0]}]})) >= 2

    w, h = 160, 288
    # 1. Overscan 1.15x clay render (real Blender 4.0.2)
    ov_clay = render_overscan_clay(spec, tmp_path / "ov_clay", frame=1, overscan=1.15, num_frames=5, width=w, height=h)
    assert ov_clay.is_file() and Image.open(ov_clay).size == (w, h)

    # 2. Cascaded Project-Then-Paint guide render (projects f01 onto f05 in ~3s CPU!)
    guides = render_projected_guide(
        spec, {1: ov_clay}, [5], tmp_path / "guide_out",
        num_frames=5, width=w, height=h, keyframe_overscans={1: 1.15}, bleed_guard_px=4,
    )
    assert 5 in guides and guides[5].is_file() and Image.open(guides[5]).size == (w, h)
    # EXR Silhouette Bleed Guard PNG must exist for keyframe 1
    assert (tmp_path / "guide_out" / "kf_bleed_0001.png").is_file()

    # 3. Full projection with 1.15x overscan + EXR silhouette guard + 3D LivingMask + Shadow-Only Gobo + Feathered Masks!
    res = render_projected_painting(
        spec, {1: ov_clay, 5: guides[5]}, tmp_path / "proj_v41",
        num_frames=5, width=w, height=h,
        keyframe_overscans={1: 1.15}, bleed_guard_px=4, feather_mask_px=2.0,
        apply_shadow_gobo=True, painterly_geometry=True,
    )
    assert Path(res["projected_rgb_mp4"]).is_file()
    assert Path(res["disocclusion_mask_mp4"]).is_file()
    assert res["gobo_applied"] is True
    assert float(res["mean_living_frac"]) > 0.005, "3D LivingMask pass must detect flame_core / rain_pane!"
    assert (tmp_path / "proj_v41" / "living_mask_0003.png").is_file()
    assert (tmp_path / "proj_v41" / "gobo_0003.png").is_file()
    # Overscan keyframe 1 must project cleanly onto frame 1 with <20% raw mask at 160x288 (broken lens snapback hits ~74%!)
    pm1 = np.asarray(Image.open(tmp_path / "proj_v41" / "proj_mask_0001.png").convert("L"), dtype=np.float32) / 255.0
    assert float(pm1.mean()) < 0.20, f"Overscan kf1 failed to cover frame 1 (raw mask={pm1.mean():.3f})!"
    # Non-keyframe feathered mask should contain intermediate gray values (0 < m < 255) for seamless VACE blending!
    m3 = np.asarray(Image.open(tmp_path / "proj_v41" / "vace_mask" / "m_0003.png").convert("L"))
    assert int(((m3 > 10) & (m3 < 245)).sum()) > 10, "Feathered VACE mask must soften mask boundaries!"

    # 4. Shadow-Only Gobo invariant: strictly darkens in [shadow_floor, 1.0] (never brightens/amplifies dark paint!)
    base = np.full((64, 64, 3), 180, dtype=np.uint8)
    g_p = tmp_path / "gobo_unit.png"
    g_arr = np.tile(np.linspace(0, 255, 64, dtype=np.uint8)[None, :], (64, 1))
    Image.fromarray(g_arr, mode="L").save(g_p)
    shadowed = _apply_shadow_only_gobo(base, g_p, shadow_floor=0.54)
    assert int(shadowed.max()) <= 180 and int(shadowed.min()) >= 95


def test_v42_sticky_uv_opener_faceted_normals_signed_light_and_atmosphere(tmp_path: Path) -> None:
    from scripts.blender_projector import render_overscan_clay, render_projected_painting
    from scripts.cinema_optics import (
        ALLOWED_PAINTED_ATMOSPHERES,
        ALLOWED_PAINTED_LIGHT_EVENTS,
        _facet_brushstroke_normals,
    )

    assert {"hearth_breath", "passing_lantern", "lighthouse_sweep", "storm_flash", "venetian_drift"} == ALLOWED_PAINTED_LIGHT_EVENTS
    assert {"none", "dust_motes", "rain_streaks"} == ALLOWED_PAINTED_ATMOSPHERES

    # 1. Real Blender Sticky Multi-Camera Projection on animated swinging_doors opener!
    #    Doors swing 70 deg between f01 and f05; Sticky Object-Space projection MUST keep door faces painted (not masked!)
    spec = {
        "stage": "colonnade",
        "opener": "swinging_doors",
        "camera": "push_through",
        "lighting_mood": "hopper_moonlight_slash",
        "kinetic_accent": "none",
        "painterly_geometry": True,
        "props": [{"primitive": "brass_prism", "loc": [0.0, 3.2, 1.05]}],
    }
    w, h = 160, 288
    ov1 = render_overscan_clay(spec, tmp_path / "ov1", frame=1, overscan=1.15, num_frames=9, width=w, height=h)
    ov5 = render_overscan_clay(spec, tmp_path / "ov5", frame=5, overscan=1.15, num_frames=9, width=w, height=h)
    ov9 = render_overscan_clay(spec, tmp_path / "ov9", frame=9, overscan=1.0, num_frames=9, width=w, height=h)
    res = render_projected_painting(
        spec, {1: ov1, 5: ov5, 9: ov9}, tmp_path / "sticky_proj",
        num_frames=9, width=w, height=h,
        keyframe_overscans={1: 1.15, 5: 1.15}, bleed_guard_px=3, feather_mask_px=2.0,
        apply_shadow_gobo=False, painterly_geometry=True,
    )
    assert Path(res["projected_rgb_mp4"]).is_file()
    # Frame 2: swinging doors have already rotated open; Sticky Object-Space projection keeps raw mask < 25%!
    pm2 = np.asarray(Image.open(tmp_path / "sticky_proj" / "proj_mask_0002.png").convert("L"), dtype=np.float32) / 255.0
    assert float(pm2.mean()) < 0.25, f"Sticky projection failed on moving swinging_doors (raw mask={pm2.mean():.3f})!"
    # Verify generated Blender script actually created StickyProj_ materials for SwingDoor_*!
    src_py = (tmp_path / "sticky_proj" / "project_scene.py").read_text()
    assert "StickyProj_" in src_py and "_is_animated_obj" in src_py

    # 2. Cody Gindy faceted brushstroke normals preserve unit length and smooth noisy normals into flat planes
    yy, xx = np.mgrid[0:64, 0:64].astype(np.float32)
    ang = (xx / 63.0 - 0.5) * 1.4
    raw_n = np.stack([np.sin(ang), np.zeros_like(ang), np.cos(ang)], axis=-1).astype(np.float32)
    fac_n = _facet_brushstroke_normals(raw_n, radius=2)
    norms_len = np.linalg.norm(fac_n, axis=-1)
    assert float(norms_len.min()) > 0.99 and float(norms_len.max()) < 1.01

    # 3. Signed Light-Event Sweep + 16-bit Silhouette Edge Breakup + Split-Cadence 3-Band Depth-Occluded Atmosphere
    fr = np.full((96, 64, 3), 110, dtype=np.uint8)
    z = np.full((96, 64), 6.0, dtype=np.float32)
    z[24:72, 16:48] = 2.0  # crisp foreground silhouette jump (6m -> 2m)
    n_hemi = np.zeros((96, 64, 3), dtype=np.float32)
    n_hemi[:, :32] = (-0.7, 0.1, 0.707)
    n_hemi[:, 32:] = (0.7, 0.1, 0.707)
    for ev_name, atm_name in (("passing_lantern", "dust_motes"), ("lighthouse_sweep", "rain_streaks"), ("storm_flash", "none")):
        out_f = apply_painted_canvas_finish(
            [fr, fr, fr, fr], [z] * 4, normal_maps=[n_hemi] * 4,
            brush_strength=0.0, light_event=ev_name, event_strength=0.28,
            facet_normals=True, edge_breakup=0.30, step_cadence=2, atmosphere=atm_name, seed=42,
        )
        assert len(out_f) == 4 and out_f[0].shape == (96, 64, 3) and out_f[0].dtype == np.uint8
        assert int(out_f[0].max()) <= 240
    # Signed sweep must shift illumination between start (t=0, left) and end (t=1, right)!
    sweep = apply_painted_canvas_finish(
        [fr, fr, fr, fr], [z] * 4, normal_maps=[n_hemi] * 4,
        brush_strength=0.0, light_event="passing_lantern", event_strength=0.32,
        facet_normals=True, edge_breakup=0.25, step_cadence=2, atmosphere="dust_motes", seed=42,
    )
    assert float(np.abs(sweep[0].astype(np.float32) - sweep[-1].astype(np.float32)).mean()) > 1.5


def test_v421_ponytail_audit_fixes(tmp_path: Path, monkeypatch) -> None:
    import hashlib
    import inspect
    import math
    import time
    import pytest
    from scripts.cinema_optics import _despeckle_bright_outliers
    from scripts.composite_helpers import _read_rgb_frames
    from scripts.editorial_bridge import build_hybrid_editorial_reel
    from scripts.scene_composer import _camera_curve_for_spec
    from scripts.soundstage import mix_cinema_soundtrack

    # 1. Pure silence no longer crashes two-pass loudnorm (exit 222)
    sil_wav = tmp_path / "silent_mix.wav"
    sil_res = mix_cinema_soundtrack([], None, sil_wav, total_duration_s=1.0)
    assert sil_wav.is_file() and sil_wav.stat().st_size > 1000
    assert not math.isfinite(sil_res["lufs"])

    # 2. Enclosed stages clamp camera waypoints strictly inside interior walls
    for st, r_lim in (("observatory_dome", 2.56), ("spiral_stairwell", 2.26)):
        for cam in ("push_through", "arc_push", "vertigo_dolly_zoom"):
            pts = _camera_curve_for_spec({"stage": st, "camera": cam})["pts"]
            assert all(math.hypot(x, y - 3.10) <= r_lim for x, y, _ in pts), f"{st}+{cam} leaked outside wall"
    pts_sh = _camera_curve_for_spec({"stage": "vertical_shaft", "camera": "push_through"})["pts"]
    assert all(abs(x) <= 1.86 and abs(y - 3.10) <= 1.86 for x, y, _ in pts_sh)

    # 3. validate_shots() catches invalid light_event & atmosphere offline before H100 boot
    hero = tmp_path / "hero.png"
    Image.new("RGB", (64, 64), (40, 50, 60)).save(hero)
    bad_errs = validate_shots([{
        "key": "bad_v42", "mode": "i2v_a14b", "hero_image": str(hero),
        "prompt": "test", "light_event": "moonbeam", "atmosphere": "snow",
    }])
    assert any("light_event" in e for e in bad_errs) and any("atmosphere" in e for e in bad_errs)

    # 4. _despeckle_bright_outliers() at 1080p runs fast (<300ms steady-state vs old 2,780ms) and removes bright 1px lint specks
    arr1080 = np.full((1920, 1080, 3), 0.15, dtype=np.float32)
    arr1080[500, 500] = (0.95, 0.95, 0.95)
    _despeckle_bright_outliers(arr1080, thresh=0.085)  # warm up page faults
    t0 = time.perf_counter()
    cleaned = _despeckle_bright_outliers(arr1080, thresh=0.085)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    assert dt_ms < 300.0, f"1080p despeckle too slow: {dt_ms:.1f}ms"
    assert float(cleaned[500, 500, 0]) < 0.25

    # 5. editorial_bridge fails loudly on missing foley_cues WAV & keeps looping breakout mask synced
    host_mp4 = tmp_path / "host_6f.mp4"
    ins_mp4 = tmp_path / "ins_2f.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x101418:s=1080x1920:r=30",
        "-frames:v", "6", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(host_mp4),
    ], check=True)
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0xe8d090:s=1080x1920:r=30",
        "-frames:v", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(ins_mp4),
    ], check=True)
    with pytest.raises(FileNotFoundError, match="foley_cues"):
        build_hybrid_editorial_reel(
            host_mp4,
            {"foley_cues": [{"wav": "does_not_exist.wav", "start_s": 0.0, "dur_s": 0.5}]},
            tmp_path / "fail_out.mp4",
        )
    mdir = tmp_path / "loop_masks"
    mdir.mkdir()
    Image.new("L", (64, 112), 255).save(mdir / "vdepth_0001.png")
    Image.new("L", (64, 112), 0).save(mdir / "vdepth_0002.png")
    out_loop = tmp_path / "loop_out.mp4"
    build_hybrid_editorial_reel(
        host_mp4,
        {"insets": [{
            "mp4": str(ins_mp4), "start_s": 0.0, "end_s": 0.20, "target_box": [120, 420, 840, 620],
            "breakout": True, "depth_dir": str(mdir), "depth_cutoff": 0.50, "light_spill": 0.0,
        }]},
        out_loop,
    )
    frs_out, _, _ = _read_rgb_frames(out_loop)
    # Inset wraps every 2 frames: f0 & f2 break out bright cream above target_box (y=360); f1 & f3 stay dark host!
    assert float(frs_out[0][350:390, 400:680].mean()) > 150.0
    assert float(frs_out[1][350:390, 400:680].mean()) < 40.0
    assert float(frs_out[2][350:390, 400:680].mean()) > 150.0
    assert float(frs_out[3][350:390, 400:680].mean()) < 40.0

    # 6. generate_plates resumes saved _raw_{key}.mp4 locally without re-dispatching Modal H100
    raw_dir = tmp_path / "resume_out"
    raw_dir.mkdir()
    shot_r = {
        "key": "resume_s1", "mode": "i2v_a14b", "look": "noir_painted",
        "hero_image": str(hero), "prompt": "painted test",
    }
    h_r = shot_sha256(shot_r, [hashlib.sha256(hero.read_bytes()).hexdigest()[:16]])
    _make_dummy_reel_mp4(raw_dir / "_raw_resume_s1.mp4", frames=3)
    (raw_dir / "cinema_manifest.json").write_text(json.dumps({"_raw:resume_s1": h_r}), encoding="utf-8")
    manifest_r = tmp_path / "resume_manifest.json"
    manifest_r.write_text(json.dumps({"shots": [shot_r]}), encoding="utf-8")

    def _boom(*args, **kwargs):
        raise AssertionError("Should not dispatch Modal when matching _raw MP4 exists")

    def _fake_finish(raw_mp4, out_mp4, shot, **kwargs):
        out_mp4.write_bytes(raw_mp4.read_bytes())
        return out_mp4

    monkeypatch.setattr("scripts.cinema_worker._dispatch_modal_batch", _boom)
    monkeypatch.setattr("scripts.cinema_worker.finish_noir_painted_plate", _fake_finish)
    res_r = generate_plates(manifest_r, raw_dir)
    assert res_r["status"] == "CACHE_HIT" and "resume_s1" in res_r["cached"]
    assert (raw_dir / "resume_s1.mp4").is_file() and not (raw_dir / "_raw_resume_s1.mp4").exists()

    # 7. render_projected_painting defaults apply_shadow_gobo to False consistently
    assert inspect.signature(render_projected_painting).parameters["apply_shadow_gobo"].default is False


def test_v43_cinema_upgrades(tmp_path: Path) -> None:
    from scripts.blender_projector import build_projector_blender_script, plan_projection_keyframes
    from scripts.scene_composer import (
        ALLOWED_CAMERA_EASES,
        ALLOWED_PHYSICS,
        _ease_camera_t,
        build_composed_blender_script,
        validate_scene_spec,
    )

    # 1. Non-linear camera_ease curves: endpoints [0, 1], monotonic, distinct midpoints, validated offline
    assert {"linear", "breach_settle", "slow_surge", "pendulum_breath"} <= set(ALLOWED_CAMERA_EASES)
    for ease in ALLOWED_CAMERA_EASES:
        vals = [_ease_camera_t(k / 10.0, ease) for k in range(11)]
        assert abs(vals[0] - 0.0) < 1e-6 and abs(vals[-1] - 1.0) < 1e-6
        assert all(vals[i] <= vals[i + 1] + 1e-9 for i in range(10))
    assert _ease_camera_t(0.5, "breach_settle") > 0.70  # bursts fast then settles
    assert _ease_camera_t(0.5, "slow_surge") < 0.30     # creeps slow then surges
    assert any("camera_ease" in e for e in validate_scene_spec({"camera_ease": "turbo_spin"}))

    # 2. Living kinetic world props (sway_pendulum, float_drift) + show_pedestal=False emission
    assert {"sway_pendulum", "float_drift"} <= set(ALLOWED_PHYSICS)
    spec = {
        "stage": "open_terrace",
        "opener": "none",
        "camera": "push_through",
        "camera_ease": "breach_settle",
        "show_pedestal": False,
        "props": [
            {"primitive": "brass_prism", "loc": [0.0, 1.5, 2.2], "height_m": 0.4, "physics": "sway_pendulum"},
            {"primitive": "brass_prism", "loc": [0.2, 3.0, 1.1], "height_m": 0.3, "physics": "float_drift"},
        ],
    }
    assert validate_scene_spec(spec) == []
    sc_src = build_composed_blender_script(spec, num_frames=17, stop_before_render=True)
    assert "CAMERA_EASE, SHOW_PEDESTAL = 'breach_settle', False" in sc_src
    assert "SwayPivot_" in sc_src and 'elif phys == "float_drift":' in sc_src

    # 3. Analytical plan_projection_keyframes(): 180-deg orbit gets 5 keyframes, simple push gets fewer
    kf_orbit = plan_projection_keyframes({"stage": "observatory_dome", "camera": "bullet_orbit_180"}, num_frames=49)
    assert kf_orbit[0] == 1 and kf_orbit[-1] == 49 and len(kf_orbit) == 5
    kf_push = plan_projection_keyframes({"stage": "chamber", "camera": "push_through", "camera_ease": "breach_settle"}, num_frames=49)
    assert kf_push[0] == 1 and kf_push[-1] == 49 and 3 <= len(kf_push) <= 5

    # 4. BackdropVista curved horizon dome emitted with 0% sky mask when backdrop_image is supplied
    kf_p = tmp_path / "kf1.png"
    bd_p = tmp_path / "vista.png"
    Image.new("RGB", (32, 32), (30, 40, 55)).save(kf_p)
    Image.new("RGB", (32, 32), (20, 32, 48)).save(bd_p)
    proj_src = build_projector_blender_script(spec, {1: str(kf_p)}, num_frames=17, backdrop_image=bd_p)
    assert "BackdropVista" in proj_src and str(bd_p.resolve()) in proj_src
    assert "if BACKDROP_IMG:" in proj_src

    # 5. vace_matchcut passes reference_images=[img_a, img_b] in cinema_worker.py
    cw_src = (Path(__file__).resolve().parent.parent / "scripts" / "cinema_worker.py").read_text(encoding="utf-8")
    assert "reference_images=([img_a, img_b] + extra_refs)[:3]" in cw_src





