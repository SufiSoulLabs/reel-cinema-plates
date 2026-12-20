#!/usr/bin/env python3
"""Offline contract, math, license, painted finish, audio mix, and real-FFmpeg/Blender tests ($0.00)."""
from __future__ import annotations

import ast
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from scripts.blender_projector import build_projector_blender_script, render_projected_painting
from scripts.cinema_optics import (
    _png_bit_depth,
    apply_painted_canvas_finish,
    load_rig_depth_meters,
    load_rig_normals,
)
from scripts.cinema_worker import (
    ALLOWED_LOOKS,
    ALLOWED_MODES,
    ALLOWED_PHOTO_RIGS as WORKER_ALLOWED_PHOTO_RIGS,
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
    resolve_steps,
    resolve_style_suffix,
    shot_sha256,
    validate_shots,
)
from scripts.composite_helpers import (
    apply_charcoal_wash_transition,
    apply_paper_light_spill,
    apply_speed_ramp,
    extract_contact_strip,
    probe_reel_mp4,
    render_frame0_hook_overlay,
    render_fullbleed_to_frame_morph,
)
from scripts.depth_title import render_video_depth_title
from scripts.editorial_bridge import build_hybrid_editorial_reel, resolve_host_episode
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
    clear_stale_pngs,
    eval_spec_mist_bounds,
    validate_scene_spec,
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
    assert len(mf["models"]) >= 13
    ids = {m["id"] for m in mf["models"]}
    # Non-commercial MMAudio and purged photo/5B/upscaler models must not be listed
    for banned in (
        "hkchengrex/MMAudio::large_44k_v2",
        "Wan-AI/Wan2.2-TI2V-5B-Diffusers",
        "xinntao/Real-ESRGAN::RealESRGAN_x2plus.pth",
        "JanLohse/spectral_film_lut",
        "OpenImagingLab/FlashVSR_Plus::ruchangyao/FlashVSR_plus",
        "alibaba-pai/Wan2.2-Fun-Reward-LoRAs",
    ):
        assert banned not in ids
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


def test_depth_and_normal_loaders(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    for i in range(1, 6):
        grad = np.tile(np.linspace(30, 200, 64, dtype=np.uint8)[:, None], (1, 48))
        Image.fromarray(grad, mode="L").save(raw / f"depth_{i:04d}.png")

    # Verify load_rig_depth_meters and load_rig_normals round-trip cleanly
    zs = load_rig_depth_meters(raw, 0.2, 10.0, target_n=5, target_size=(48, 64))
    assert len(zs) == 5 and zs[0].shape == (64, 48) and 0.2 <= float(zs[0].mean()) <= 10.2
    ndir = tmp_path / "ndir"
    ndir.mkdir()
    enc = np.full((32, 24, 3), (128, 128, 255), dtype=np.uint8)  # (0, 0, +1)
    Image.fromarray(enc).save(ndir / "normal_0001.png")
    norms = load_rig_normals(ndir, target_n=3, target_size=(48, 64))
    assert len(norms) == 3 and norms[0].shape == (64, 48, 3) and float(norms[0][..., 2].mean()) > 0.9


def test_validate_shots_role_routing_and_sha256_cache_hit(tmp_path: Path) -> None:
    from scripts.cinema_worker import LOOK_NEG_PROMPTS, LOOK_STYLE_SUFFIXES
    assert DEFAULT_LOOK == "graphic_twilight" and ALLOWED_LOOKS == {"graphic_twilight", "optical_nocturne", "noir_painted", "custom"}
    assert ALLOWED_MODES == {"vace_3d_project", "vace_matchcut", "vace_3d_photo", "vace_depth_style", "i2v_a14b"}
    img = tmp_path / "hero.png"
    Image.new("RGB", (64, 64), (20, 30, 40)).save(img)
    shots = [
        {"key": "bridge", "mode": "vace_matchcut", "frame_start": str(img), "frame_end": str(img), "prompt": "Portal match cut"},
        {"key": "hero_a14b", "mode": "i2v_a14b", "role": "hero_full", "steps": 6, "hero_image": str(img), "prompt": "Painted steam"},
        {"key": "framed_a14b", "mode": "i2v_a14b", "role": "framed_plate", "hero_image": str(img), "prompt": "Inset editorial plate"},
        {"key": "photo3d", "mode": "vace_3d_photo", "role": "hero_full", "photo_rig": "vertigo_warp_3d", "hero_image": str(img), "prompt": "3D painting vertigo pull"},
        {
            "key": "projected_hero",
            "mode": "vace_3d_project",
            "role": "hero_full",
            "scene_spec": {"stage": "rain_alley", "opener": "arched_window", "camera": "arc_push", "lighting_mood": "hopper_moonlight_slash"},
            "keyframes": {"0": str(img), "-1": str(img)},
            "prompt": "Arc smoothly down wet nocturnal alley painted in matte gouache",
        },
    ]
    assert validate_shots(shots) == []
    assert resolve_keyframe_indices(["0", "-1", "24"], 49) == [0, 24, 48]

    # Routing checks across active modes (v6.0 defaults vace_3d_project+blendback to 480x832 for 3.4x speedup!)
    assert resolve_conditioning_scale(shots[0]) == 1.0
    assert resolve_conditioning_scale(shots[3]) == 0.92
    assert resolve_conditioning_scale(shots[4]) == 0.95
    assert resolve_nag_scale(shots[0]) == 3.5 and resolve_nag_scale(shots[1]) == 3.5 and resolve_nag_scale(shots[4]) == 3.5
    assert resolve_motion_amplitude(shots[1]) == 1.18 and resolve_motion_amplitude(shots[4]) == 1.0
    assert resolve_native_720p(shots[1]) is True and resolve_steps(shots[1]) == 6
    assert resolve_native_720p(shots[2]) is False and resolve_steps(shots[2]) == 4
    assert resolve_native_720p(shots[3]) is True and resolve_native_720p(shots[4]) is False
    assert resolve_native_720p({**shots[4], "blendback": False}) is True
    assert resolve_native_720p({"key": "implicit_framed", "mode": "i2v_a14b", "hero_image": str(img), "prompt": "Inset"}) is False
    assert resolve_native_720p({**shots[2], "native_720p": True}) is True
    assert resolve_look(shots[4]) == "graphic_twilight"
    assert resolve_style_suffix(shots[4]) == LOOK_STYLE_SUFFIXES["graphic_twilight"]
    assert resolve_negative_prompt(shots[4]) == LOOK_NEG_PROMPTS["graphic_twilight"]
    assert resolve_style_suffix({**shots[4], "look": "custom"}) == ""
    assert resolve_style_suffix({**shots[4], "look": "noir_painted"}) == PAINTED_STYLE_SUFFIX
    assert resolve_negative_prompt({**shots[4], "look": "noir_painted"}) == PAINTED_NEG

    # Legacy modes/looks must fail offline validation
    assert len(validate_shots([{"key": "bad key!", "mode": "vace_depth", "look": "cinema_35mm", "role": "weird", "steps": 99, "conditioning_scale": 9.0, "nag_scale": -1.0, "motion_amplitude": 9.0, "photo_rig": "nope", "scene_spec": {"stage": "mars"}, "prompt": ""}])) >= 10
    assert len(validate_shots([{"key": "bad_proj", "mode": "vace_3d_project", "prompt": "Missing projection inputs"}])) >= 1

    manifest = tmp_path / "shots.json"
    manifest.write_text(json.dumps({"shots": [shots[1]]}), encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "hero_a14b.mp4").write_bytes(b"fake-mp4")
    ah = [hashlib.sha256(img.read_bytes()).hexdigest()[:16]]
    (out_dir / "cinema_manifest.json").write_text(json.dumps({"hero_a14b": shot_sha256(shots[1], ah)}), encoding="utf-8")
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
    assert spilled[410, 500, 2] < paper[410, 500, 2] - 4
    assert np.array_equal(spilled[1880, 20], paper[1880, 20])

    # 2. Speed ramp + depth matte fixture for streaming editorial_bridge breakout test
    plate = _make_dummy_reel_mp4(tmp_path / "plate.mp4", frames=15)
    vdepth = tmp_path / "vdepth"
    vdepth.mkdir()
    for i in range(1, 6):
        arr = np.full((64, 36), 30, dtype=np.uint8)
        arr[:, 12:24] = 245
        Image.fromarray(arr, mode="L").save(vdepth / f"vdepth_{i:04d}.png")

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

    # 4. End-to-end streaming host-agnostic editorial bridge (hook morph + breakout inset + sidechain-ducked audio cues)
    foley = _make_dummy_wav(tmp_path / "hook_foley.wav", freq=180, dur=1.2)
    spec = {
        "hook": {"mp4": str(plate), "morph_to_box": [120, 440, 740, 520], "hold_full_frames": 4, "morph_frames": 4, "total_frames": 10},
        "insets": [{"mp4": str(plate), "start_s": 0.4, "end_s": 0.9, "target_box": [120, 440, 740, 520], "breakout": True, "depth_dir": str(vdepth)}],
        "foley_cues": [{"wav": str(foley), "start_s": 0.0, "dur_s": 0.8, "lead_s": 0.0, "tail_s": 0.2}],
    }
    res = build_hybrid_editorial_reel(hv2, spec, tmp_path / "hybrid.mp4", host_audio=ha2, out_strip=tmp_path / "hybrid_strip.png")
    assert res["probe"]["width"] == 1080 and res["probe"]["height"] == 1920
    assert res["audio"]["ducked"] is True and -15.5 <= res["audio"]["lufs"] <= -12.5


def test_soundstage_mix_and_editorial_morph_real_ffmpeg(tmp_path: Path) -> None:
    plate = _make_dummy_reel_mp4(tmp_path / "plate.mp4", frames=12)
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

    morphed = render_fullbleed_to_frame_morph(
        plate, tmp_path / "morphed.mp4", target_box=(78, 306, 796, 558),
        hold_full_frames=2, morph_frames=4, total_out_frames=10,
    )
    strip = extract_contact_strip(morphed, tmp_path / "morph_strip.png", count=4, cols=2)
    assert strip.is_file() and Image.open(strip).size == (720, 1280)


def test_scene_composer_all_axes_and_ast(tmp_path: Path) -> None:
    assert len(ALLOWED_STAGES) == 12 and len(ALLOWED_OPENERS) == 7
    assert len(ALLOWED_PHYSICS) == 8 and len(ALLOWED_CAMERAS) == 8
    assert len(ALLOWED_LIGHTING_MOODS) == 4 and len(ALLOWED_KINETIC_ACCENTS) == 3
    assert {"rain_alley", "spiral_stairwell", "attic_skylight", "night_train_car", "observatory_dome"}.issubset(ALLOWED_STAGES)
    assert "arc_push" in ALLOWED_CAMERAS
    assert "Camera_01" in EDITORIAL_CC0_PROPS

    # Validate script AST + mist bounds across every stage, opener, physics, mood, accent, and camera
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
    for ph in sorted(ALLOWED_PHYSICS):
        spec = {"stage": "chamber", "opener": "none", "camera": "push_through", "props": [{"primitive": "shard_ring", "physics": ph}]}
        assert validate_scene_spec(spec) == []
        ast.parse(build_composed_blender_script(spec, num_frames=9, width=160, height=288))


def test_painted_canvas_finish_matte_ceiling_and_normal_response() -> None:
    h, w = 96, 64
    base_fr = np.full((h, w, 3), 120, dtype=np.uint8)
    base_fr[10:25, 10:25] = (255, 255, 255)
    z_map = np.full((h, w), 2.8, dtype=np.float32)
    z_map[:20, :] = 8.0
    n_map = np.zeros((h, w, 3), dtype=np.float32)
    n_map[:, : w // 2] = (0.75, 0.15, 0.64)
    n_map[:, w // 2 :] = (-0.75, 0.15, 0.64)
    painted = apply_painted_canvas_finish(
        [base_fr, base_fr, base_fr], [z_map] * 3, look="noir_painted", normal_maps=[n_map] * 3,
        light_pos_xy=(0.50, 0.56), breathe_strength=0.14, impasto_strength=0.18,
        linen_strength=0.014, mist_strength=0.15, seed=35,
    )
    assert len(painted) == 3 and painted[0].shape == (h, w, 3) and painted[0].dtype == np.uint8
    assert int(painted[0][14:22, 14:22].max()) <= 238, "Matte gouache curve must prevent clipped glossy specular white!"
    assert int(painted[0].min()) >= 4, "Deep noir matte blacks must remain velvety and readable!"


def test_photo_3d_cam_all_rigs_and_vertigo_invariant(tmp_path: Path) -> None:
    assert WORKER_ALLOWED_PHOTO_RIGS == ALLOWED_PHOTO_RIGS and len(ALLOWED_PHOTO_RIGS) == 5
    pivot = 3.2
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        pos, _, f_scale = eval_photo_rig_pose("vertigo_warp_3d", t, pivot_z=pivot)
        assert abs((pivot - float(pos[2])) / f_scale - pivot) < 1e-4

    w, h = 96, 160
    yy, xx = np.mgrid[0:h, 0:w]
    rgb = np.stack([((xx * 3) % 255), ((yy * 2) % 255), (((xx + yy) * 4) % 255)], axis=-1).astype(np.uint8)
    hero_p = tmp_path / "hero_photo.png"
    Image.fromarray(rgb).save(hero_p)
    depth_ov = np.full((h, w), 0.15, dtype=np.float32)
    depth_ov[30:130, 32:64] = 0.92

    res = render_photo_3d_trajectory(
        hero_p, tmp_path / "p3d", preset="parallax_orbit_35",
        num_frames=9, width=w, height=h, depth_override=depth_ov,
    )
    assert Path(res["warped_mp4"]).is_file() and Path(res["mask_mp4"]).is_file()
    assert Path(res["z_maps_npy"]).is_file()
    assert 0.01 < float(res["mean_mask_frac"]) < 0.75


def test_frame0_hook_and_charcoal_wash_transition(tmp_path: Path) -> None:
    clip_a = _make_dummy_reel_mp4(tmp_path / "clip_a.mp4", frames=12)
    clip_b = _make_dummy_reel_mp4(tmp_path / "clip_b.mp4", frames=12)
    hooked = render_frame0_hook_overlay(
        clip_a, tmp_path / "hooked.mp4",
        kicker="EXHIBIT 04", headline="Inside the Brass Shutter",
        hold_frames=4, fade_frames=3,
    )
    hinfo = probe_reel_mp4(hooked)
    assert (hinfo["width"], hinfo["height"]) == (1080, 1920) and hinfo["r_frame_rate"] == "30/1" and hinfo["color_space"] == "bt709"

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

    # 4. Fix #2: generate_plates() automatically runs apply_painted_canvas_finish() on Modal-rendered shots
    assert resolve_painted_finish({"key": "a", "mode": "vace_3d_project", "prompt": "x"}) is True
    assert resolve_painted_finish({"key": "c", "mode": "i2v_a14b", "painted_finish": False, "prompt": "x"}) is False
    assert resolve_brush_strength({"key": "a", "mode": "vace_3d_project", "prompt": "x"}) == 0.0
    assert resolve_brush_strength({"key": "d", "mode": "i2v_a14b", "prompt": "x"}) == 0.0
    assert resolve_brush_strength({"key": "d", "mode": "i2v_a14b", "look": "noir_painted", "prompt": "x"}) == 0.32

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
                "look": "noir_painted",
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
    import scripts.cinema_worker as cw_mod
    import scripts.scene_composer as sc_mod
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

    # 3. clear_stale_pngs & render_overscan_clay passes --python-exit-code 1
    stale_dir = tmp_path / "stale"
    stale_dir.mkdir()
    (stale_dir / "depth_0050.png").write_bytes(b"old")
    (stale_dir / "keep.txt").write_text("ok", encoding="utf-8")
    clear_stale_pngs(stale_dir, ("depth_*.png",))
    assert not (stale_dir / "depth_0050.png").exists() and (stale_dir / "keep.txt").is_file()

    seen_cmd: list[str] = []
    with monkeypatch.context() as mp:
        def _fake_blender(cmd, **kw):
            seen_cmd.extend(cmd)
            Image.new("RGB", (16, 16), (40, 40, 40)).save(stale_dir / "clay_f01_overscan.png")
        mp.setattr(bp_mod.subprocess, "run", _fake_blender)
        bp_mod.render_overscan_clay({"stage": "chamber", "opener": "none", "camera": "push_through"}, stale_dir, num_frames=5)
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

    # 5. render_video_depth_title handles 16-bit Blender depth_*.png without Pillow clamping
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
    titled16 = render_video_depth_title(dummy_mp4, tmp_path / "titled16.mp4", depth_dir=d16_dir, line1="Test")
    assert (probe_reel_mp4(titled16)["width"], probe_reel_mp4(titled16)["height"]) == (1080, 1920)


def test_v41_overscan_guide_silhouette_guard_and_living_mask(tmp_path: Path) -> None:
    from scripts.blender_projector import render_overscan_clay, render_projected_guide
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

    # 2. Cascaded Project-Then-Paint guide render (projects f01 onto f05 in ~3s CPU)
    guides = render_projected_guide(
        spec, {1: ov_clay}, [5], tmp_path / "guide_out",
        num_frames=5, width=w, height=h, keyframe_overscans={1: 1.15}, bleed_guard_px=4,
    )
    assert 5 in guides and guides[5].is_file() and Image.open(guides[5]).size == (w, h)
    assert (tmp_path / "guide_out" / "kf_bleed_0001.png").is_file()

    # 3. Full projection with 1.15x overscan + EXR silhouette guard + 3D LivingMask + Feathered Masks
    res = render_projected_painting(
        spec, {1: ov_clay, 5: guides[5]}, tmp_path / "proj_v41",
        num_frames=5, width=w, height=h,
        keyframe_overscans={1: 1.15}, bleed_guard_px=4, feather_mask_px=2.0,
        painterly_geometry=True,
    )
    assert Path(res["projected_rgb_mp4"]).is_file()
    assert Path(res["disocclusion_mask_mp4"]).is_file()
    assert float(res["mean_living_frac"]) > 0.005, "3D LivingMask pass must detect flame_core / rain_pane!"
    assert (tmp_path / "proj_v41" / "living_mask_0003.png").is_file()
    pm1 = np.asarray(Image.open(tmp_path / "proj_v41" / "proj_mask_0001.png").convert("L"), dtype=np.float32) / 255.0
    assert float(pm1.mean()) < 0.20, f"Overscan kf1 failed to cover frame 1 (raw mask={pm1.mean():.3f})!"
    m3 = np.asarray(Image.open(tmp_path / "proj_v41" / "vace_mask" / "m_0003.png").convert("L"))
    assert int(((m3 > 10) & (m3 < 245)).sum()) > 10, "Feathered VACE mask must soften mask boundaries!"


def test_v42_sticky_uv_opener_faceted_normals_signed_light_and_atmosphere(tmp_path: Path) -> None:
    from scripts.blender_projector import render_overscan_clay, render_projected_painting
    from scripts.cinema_optics import (
        ALLOWED_PAINTED_ATMOSPHERES,
        ALLOWED_PAINTED_LIGHT_EVENTS,
        _facet_brushstroke_normals,
    )

    assert {"hearth_breath", "passing_lantern", "lighthouse_sweep", "storm_flash", "venetian_drift"} == ALLOWED_PAINTED_LIGHT_EVENTS
    assert {"none", "dust_motes", "rain_streaks"} == ALLOWED_PAINTED_ATMOSPHERES

    # 1. Real Blender Sticky Multi-Camera Projection on animated swinging_doors opener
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
        painterly_geometry=True,
    )
    assert Path(res["projected_rgb_mp4"]).is_file()
    pm2 = np.asarray(Image.open(tmp_path / "sticky_proj" / "proj_mask_0002.png").convert("L"), dtype=np.float32) / 255.0
    assert float(pm2.mean()) < 0.25, f"Sticky projection failed on moving swinging_doors (raw mask={pm2.mean():.3f})!"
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
    z[24:72, 16:48] = 2.0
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

    # 1. Pure silence returns JSON-valid None (no -Infinity, no loudnorm exit 222)
    sil_wav = tmp_path / "silent_mix.wav"
    sil_res = mix_cinema_soundtrack([], None, sil_wav, total_duration_s=1.0)
    assert sil_wav.is_file() and sil_wav.stat().st_size > 1000
    assert sil_res["lufs"] is None and sil_res["true_peak_db"] is None
    json.dumps(sil_res, allow_nan=False)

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

    # 7. Dead apply_shadow_gobo parameter removed in v4.4 purge
    assert "apply_shadow_gobo" not in inspect.signature(render_projected_painting).parameters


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


def test_v441_audit_fixes(tmp_path: Path, monkeypatch) -> None:
    import inspect
    import scripts.soundstage as ss_mod
    import scripts.video_depth as vd_mod

    # 1. All 5 photo_3d_cam presets start at zero translation/rotation & f_scale=1.0 at t=0 (no Frame 0->1 jump)
    for rig in sorted(ALLOWED_PHOTO_RIGS):
        pos0, rot0, f0 = eval_photo_rig_pose(rig, 0.0, pivot_z=3.0)
        assert float(np.linalg.norm(pos0)) < 1e-9, f"{rig} non-zero pos at t=0: {pos0}"
        assert float(np.linalg.norm(rot0)) < 1e-9, f"{rig} non-zero rot at t=0: {rot0}"
        assert abs(f0 - 1.0) < 1e-9, f"{rig} non-unit focal scale at t=0: {f0}"

    # 2. extract_video_depth_maps clears stale tail PNGs when writing a shorter clip into a reused directory
    vd_dir = tmp_path / "vd_reuse"
    vd_dir.mkdir()
    Image.new("L", (16, 16), 128).save(vd_dir / "vdepth_0099.png")
    monkeypatch.setattr(vd_mod, "load_depth_session", lambda *_a, **_kw: object())
    monkeypatch.setattr(vd_mod, "predict_depth_frame", lambda _s, rgb, **_kw: np.full(rgb.shape[:2], 0.5, dtype=np.float32))
    clip3 = _make_dummy_reel_mp4(tmp_path / "clip3.mp4", frames=3)
    saved = vd_mod.extract_video_depth_maps(clip3, vd_dir, sample_stride=1)
    assert len(saved) == 3 and not (vd_dir / "vdepth_0099.png").exists()

    # 3. All 5 painted-finish knobs invalidate shot_sha256
    base_s = {"key": "s1", "mode": "i2v_a14b", "prompt": "Painted room"}
    h0 = shot_sha256(base_s, ["abc"])
    for k, v in (
        ("light_pos_xy", [0.25, 0.35]),
        ("breathe_strength", 0.25),
        ("impasto_strength", 0.30),
        ("linen_strength", 0.03),
        ("mist_strength", 0.28),
    ):
        assert shot_sha256({**base_s, k: v}, ["abc"]) != h0, f"{k} failed to invalidate shot_sha256"

    # 4. run_soundstage caches Modal score WAV by SHA-256 so local mix re-runs make 0 extra GPU calls
    dummy_wav = _make_dummy_wav(tmp_path / "score_src.wav", freq=220, dur=1.2)
    calls = {"n": 0}

    def _fake_score(prompt, *, duration, lyrics, seed):
        calls["n"] += 1
        return {"wav_bytes": dummy_wav.read_bytes(), "elapsed_s": 0.4}

    monkeypatch.setattr(ss_mod, "_dispatch_score_modal", _fake_score)
    spec_p = tmp_path / "sound.json"
    spec_p.write_text(json.dumps({"score": {"prompt": "solo cello noir", "duration": 1.2, "seed": 7}, "total_duration_s": 1.2}), encoding="utf-8")
    out_s = tmp_path / "sound_out"
    r1 = run_soundstage(spec_p, out_s)
    r2 = run_soundstage(spec_p, out_s)
    assert calls["n"] == 1 and r1["score_cached"] is False and r2["score_cached"] is True

    # 5. render_projected_painting exposes light_event & atmosphere matching cinema_worker defaults
    sig = inspect.signature(render_projected_painting).parameters
    assert sig["light_event"].default == "passing_lantern" and sig["atmosphere"].default == "dust_motes"


def test_v50_pixel_space_blendback_exact_lock_and_oklab_seam() -> None:
    from scripts.blender_projector import blend_vace_over_projection

    h, w = 96, 64
    rng = np.random.default_rng(7)
    # Crisp textured painting (high-frequency brushwork) vs slightly blurred & warm-shifted VACE output
    proj = rng.integers(45, 165, size=(h, w, 3), dtype=np.uint8)
    vace = np.clip(proj.astype(np.float32) * 0.85 + 24.0, 0, 255).astype(np.uint8)

    # Frame 0: 0% mask -> MUST be bit-for-bit identical to proj (MAE = 0.0!)
    m0 = np.zeros((h, w), dtype=np.float32)
    # Frame 1: small central disocclusion patch (mask == 1 in 20x20 box)
    m1 = np.zeros((h, w), dtype=np.float32)
    m1[38:58, 22:42] = 1.0

    out = blend_vace_over_projection([vace, vace], [proj, proj], [m0, m1], ring_px=10, feather_px=2.5)
    assert len(out) == 2
    assert np.array_equal(out[0], proj), "0%-mask frame must stay bit-for-bit identical to Blender projection"
    # Far outside the feathered mask (top 20 rows), pixels MUST stay bit-for-bit identical to proj!
    assert np.array_equal(out[1][:20, :], proj[:20, :]), "Unmasked brushwork pixels must stay untouched"
    # Inside the masked patch, local OKLab matching should align mean brightness closely to proj (not raw shifted vace)
    patch_mae_to_proj = float(np.abs(out[1][42:54, 26:38].astype(np.float32).mean() - proj[42:54, 26:38].astype(np.float32).mean()))
    raw_vace_err = float(np.abs(vace[42:54, 26:38].astype(np.float32).mean() - proj[42:54, 26:38].astype(np.float32).mean()))
    assert patch_mae_to_proj < raw_vace_err + 1.0


def test_v50_living_world_blender_cloth_water_shaft_and_blendback(tmp_path: Path) -> None:
    spec = {
        "stage": "chamber",
        "opener": "none",
        "camera": "push_through",
        "camera_ease": "breach_settle",
        "show_pedestal": False,
        "volumetric_shaft": True,
        "props": [
            {"primitive": "curtain", "loc": [-0.85, 2.2, 0.2], "height_m": 2.0, "width_m": 0.9, "physics": "cloth_breeze"},
            {"primitive": "water_plane", "loc": [0.0, 2.0, 0.02], "width_m": 2.4, "depth_m": 2.8, "physics": "water_ripple"},
        ],
    }
    assert validate_scene_spec(spec) == []
    kf1 = tmp_path / "kf1.png"
    rng = np.random.default_rng(19)
    Image.fromarray(rng.integers(35, 175, size=(256, 160, 3), dtype=np.uint8)).save(kf1)

    out_dir = tmp_path / "v50_proj"
    res = render_projected_painting(
        spec,
        {1: kf1},
        out_dir,
        num_frames=5,
        width=160,
        height=256,
        native_30fps_blendback=True,
        blendback_size=(160, 256),
    )
    assert res["blendback_frames"] == 9, f"Expected 9 native-30fps blendback frames for 5@16fps, got {res['blendback_frames']}"
    assert res["shaft_frames"] == 5, f"Expected 5 3D volumetric shaft frames, got {res['shaft_frames']}"
    shaft_arr = np.asarray(Image.open(out_dir / "shaft_0001.png").convert("L"), dtype=np.uint8)
    assert int(shaft_arr.max()) > 20, "3D volumetric light shaft pass should emit non-zero occluded beam"
    # Verify load_rig_shafts and load_blendback_layers decode seamlessly
    from scripts.blender_projector import load_blendback_layers
    from scripts.cinema_optics import load_rig_shafts

    s_maps = load_rig_shafts(out_dir, target_n=9, target_size=(160, 256))
    assert s_maps is not None and len(s_maps) == 9 and float(s_maps[0].max()) > 0.08
    bb = load_blendback_layers(out_dir, target_n=9, target_size=(160, 256))
    assert bb is not None and len(bb[0]) == 9 and len(bb[1]) == 9


def test_v50_surface_locked_linen_tangent_impasto_and_oklab_palette_lock() -> None:
    from scripts.cinema_optics import apply_painted_canvas_finish, match_shot_palette, srgb_to_oklab

    h, w = 96, 64
    base = np.full((h, w, 3), (92, 86, 80), dtype=np.uint8)
    z_grad = np.linspace(1.2, 8.5, h, dtype=np.float32)[:, None] * np.ones((1, w), dtype=np.float32)
    n_slanted = np.zeros((h, w, 3), dtype=np.float32)
    n_slanted[..., 0] = 0.6
    n_slanted[..., 2] = 0.8
    shaft = [np.full((h, w), 0.75, dtype=np.float32) for _ in range(3)]

    f_locked = apply_painted_canvas_finish(
        [base, base, base], [z_grad, z_grad, z_grad],
        normal_maps=[n_slanted, n_slanted, n_slanted],
        shaft_maps=shaft,
        brush_strength=0.0, linen_strength=0.04, surface_locked_linen=True, seed=11,
    )
    f_screen = apply_painted_canvas_finish(
        [base, base, base], [z_grad, z_grad, z_grad],
        normal_maps=[n_slanted, n_slanted, n_slanted],
        shaft_maps=shaft,
        brush_strength=0.0, linen_strength=0.04, surface_locked_linen=False, seed=11,
    )
    assert not np.array_equal(f_locked[-1], f_screen[-1]), "Surface-locked linen should parallax-warp relative to static 2D screen tooth"

    # Cross-shot OKLab palette lock pulls cool blue-shifted clip closer to warm ochre reference painting
    cool_clip = [np.full((64, 48, 3), (55, 72, 118), dtype=np.uint8) for _ in range(3)]
    warm_ref = np.full((64, 48, 3), (126, 98, 68), dtype=np.uint8)
    matched = match_shot_palette(cool_clip, warm_ref, strength=0.8)
    d_before = float(np.linalg.norm(srgb_to_oklab(cool_clip[0] / 255.0).mean(axis=(0, 1)) - srgb_to_oklab(warm_ref / 255.0).mean(axis=(0, 1))))
    d_after = float(np.linalg.norm(srgb_to_oklab(matched[0] / 255.0).mean(axis=(0, 1)) - srgb_to_oklab(warm_ref / 255.0).mean(axis=(0, 1))))
    assert d_after < d_before * 0.35, f"Expected OKLab palette lock to cut delta sharply: before={d_before:.4f} after={d_after:.4f}"


def test_v50_photo3d_sky_mask_clamping_and_da3_path(tmp_path: Path, monkeypatch) -> None:
    import scripts.video_depth as vd_mod
    from scripts.photo_3d_cam import _estimate_depth_and_sky_meters

    # Synthetic painted harbor: top 40% is night sky (sky_mask=True), bottom 60% is foreground buildings
    h, w = 96, 64
    img_p = tmp_path / "harbor.png"
    Image.new("RGB", (w, h), (42, 54, 72)).save(img_p)
    depth_ov = np.linspace(0.1, 1.0, h, dtype=np.float32)[:, None] * np.ones((1, w), dtype=np.float32)
    sky_ov = np.zeros((h, w), dtype=bool)
    sky_ov[:36, :] = True

    z_m, sm = _estimate_depth_and_sky_meters(
        np.full((h, w, 3), 80, dtype=np.uint8),
        depth_range_m=(1.3, 8.5),
        depth_override=depth_ov,
        sky_mask_override=sky_ov,
    )
    assert bool(sm[:36, :].all()) and not bool(sm[36:, :].any())
    assert float(np.abs(z_m[:36, :] - 8.5).max()) < 1e-4, "Detected sky pixels must clamp cleanly to z_far=8.5m"

    res = render_photo_3d_trajectory(
        img_p, tmp_path / "p3d_sky", preset="dolly_push_3d", num_frames=5, width=64, height=96,
        depth_override=depth_ov, sky_mask_override=sky_ov,
    )
    assert res["sky_frac"] > 0.30

    # Verify DA3 ONNX path in predict_depth_and_sky parses baked sky=0 cleanly with float16 input
    class _FakeIn:
        name = "image"
        type = "tensor(float16)"

    class _FakeDA3:
        def get_inputs(self):
            return [_FakeIn()]

        def run(self, _o, feed):
            arr = feed["image"]
            assert arr.dtype == np.float16 and arr.shape == (1, 3, 518, 518)
            out = np.full((1, 1, 518, 518), 2.5, dtype=np.float16)
            out[:, :, :180, :] = 0.0  # baked sky-segmentation head sets sky disparity == 0
            return [out]

    monkeypatch.setattr(vd_mod, "load_da3_session", lambda *_a, **_kw: _FakeDA3())
    disp, sky_m = vd_mod.predict_depth_and_sky(np.full((96, 64, 3), 90, dtype=np.uint8), backend="da3", infer_size=518)
    assert disp.shape == (96, 64) and float(sky_m[:25, :].mean()) > 0.95 and float(sky_m[50:, :].mean()) < 0.05


def test_v50_soundstage_sfx_cues_and_moss_cache(tmp_path: Path, monkeypatch) -> None:
    import scripts.soundstage as ss_mod

    rain_wav = _make_dummy_wav(tmp_path / "rain.wav", freq=180, dur=1.5)
    creak_wav = _make_dummy_wav(tmp_path / "creak.wav", freq=420, dur=0.6)
    score_wav = _make_dummy_wav(tmp_path / "score.wav", freq=260, dur=1.8)

    calls = {"sfx": 0, "score": 0}

    def _fake_sfx(cues):
        calls["sfx"] += 1
        return {"wavs": {c["key"]: creak_wav.read_bytes() for c in cues}, "elapsed_s": 0.5}

    def _fake_score(prompt, *, duration, lyrics, seed):
        calls["score"] += 1
        return {"wav_bytes": score_wav.read_bytes(), "elapsed_s": 0.3}

    monkeypatch.setattr(ss_mod, "_dispatch_sfx_modal", _fake_sfx)
    monkeypatch.setattr(ss_mod, "_dispatch_score_modal", _fake_score)

    spec_p = tmp_path / "sound_v50.json"
    spec_p.write_text(
        json.dumps({
            "total_duration_s": 1.8,
            "score": {"prompt": "muted solo cello noir", "duration": 1.8, "seed": 11},
            "sfx_cues": [
                {"key": "rain_bed", "wav": str(rain_wav), "start_s": 0.0, "dur": 1.8, "gain": 0.7, "pan": -0.25},
                {"key": "door_creak", "prompt": "slow wooden door creaking open in quiet hallway", "start_s": 0.4, "duration": 0.6, "gain": 0.9, "pan": 0.35, "lowpass_hz": 2400},
            ],
        }),
        encoding="utf-8",
    )
    out_dir = tmp_path / "audio_v50"
    r1 = run_soundstage(spec_p, out_dir)
    r2 = run_soundstage(spec_p, out_dir)
    assert calls["sfx"] == 1 and calls["score"] == 1
    assert r1["sfx_generated"] == 1 and r1["sfx_cached"] == 0 and r1["mix"]["sfx_cues"] == 2
    assert r2["sfx_generated"] == 0 and r2["sfx_cached"] == 1 and r2["score_cached"] is True
    assert r1["mix"]["lufs"] is not None and -16.0 <= r1["mix"]["lufs"] <= -12.0
    # Verify license_manifest.json includes both new Apache-2.0 models and stays 100% commercial-clean
    lm = json.loads((Path(__file__).resolve().parent.parent / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    ids = {m["id"] for m in lm["models"]}
    assert "OpenMOSS-Team/MOSS-SoundEffect-v2.0" in ids
    assert any("DA3MONO-LARGE" in mid for mid in ids)
    assert all(m["commercial_ok"] is True and m["spdx"] in lm["allowed_spdx"] for m in lm["models"])


def test_v501_zero_loss_speedups(tmp_path: Path, monkeypatch) -> None:
    import math
    import threading
    from PIL import ImageFilter
    import scripts.soundstage as ss_mod
    from scripts.blender_projector import build_projector_blender_script
    from scripts.cinema_optics import _GAMMA_118_LUT, _apply_depth_silhouette_breakup, srgb_to_oklab

    # 1. Exact uint8 OKLab LUT & <2e-4 float32 gamma-1.18 LUT
    grid = np.linspace(0.0, 1.0, 10001, dtype=np.float32)
    g_err = float(np.max(np.abs(_GAMMA_118_LUT[(grid * 4095.0 + 0.5).astype(np.int32)] - np.power(grid, 1.18))))
    assert g_err < 2e-4
    u8_all = np.arange(256, dtype=np.uint8)[:, None].repeat(3, axis=1)
    assert float(np.max(np.abs(srgb_to_oklab(u8_all) - srgb_to_oklab(u8_all.astype(np.float32) / 255.0)))) < 1e-6

    # 2. Sparse silhouette breakup matches full-grid reference bit-for-bit
    h, w = 64, 48
    rng = np.random.default_rng(13)
    rgb = rng.uniform(0.1, 0.8, size=(h, w, 3)).astype(np.float32)
    z = np.full((h, w), 5.0, dtype=np.float32)
    z[16:48, 12:36] = 1.5
    got = _apply_depth_silhouette_breakup(rgb, z, strength=0.28, step_phase=3, seed=35)
    gz_y, gz_x = np.gradient(z)
    sil = np.clip((np.hypot(gz_x, gz_y) / np.maximum(z, 0.35) - 0.045) * 14.0, 0.0, 1.0).astype(np.float32)
    sil_soft = np.asarray(Image.fromarray((sil * 255.0).round().astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=1.1)), dtype=np.float32) / 255.0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ph = float((3 * 1.37 + 35 * 0.19) % math.tau)
    amp = max(0.6, min(1.8, min(h, w) / 720.0)) * 0.28
    dx = np.round(np.sin(yy * 0.19 + xx * 0.07 + ph) * amp * sil_soft).astype(np.int32)
    dy = np.round(np.cos(xx * 0.17 - yy * 0.09 + ph * 0.7) * amp * sil_soft).astype(np.int32)
    warped = rgb[np.clip(np.arange(h)[:, None] + dy, 0, h - 1), np.clip(np.arange(w)[None, :] + dx, 0, w - 1)]
    out_ref = rgb * (1.0 - sil_soft[..., None] * 0.72) + warped * (sil_soft[..., None] * 0.72)
    umber = sil_soft * np.clip(0.55 + 0.45 * np.sin(xx * 0.31 + yy * 0.27 + ph), 0.0, 1.0) * (0.11 * 0.28)
    out_ref = out_ref * (1.0 - umber[..., None]) + np.array([0.11, 0.085, 0.068], dtype=np.float32) * umber[..., None]
    assert float(np.max(np.abs(got - out_ref))) < 1e-6

    # 3. run_soundstage dispatches Modal SFX & score concurrently (proves overlap via Barrier(2))
    sfx_wav = _make_dummy_wav(tmp_path / "s_par.wav", freq=330, dur=0.8)
    sc_wav = _make_dummy_wav(tmp_path / "sc_par.wav", freq=220, dur=1.2)
    barrier = threading.Barrier(2, timeout=3.0)

    def _par_sfx(cues):
        barrier.wait()
        return {"wavs": {c["key"]: sfx_wav.read_bytes() for c in cues}, "elapsed_s": 0.1}

    def _par_score(prompt, *, duration, lyrics, seed):
        barrier.wait()
        return {"wav_bytes": sc_wav.read_bytes(), "elapsed_s": 0.1}

    monkeypatch.setattr(ss_mod, "_dispatch_sfx_modal", _par_sfx)
    monkeypatch.setattr(ss_mod, "_dispatch_score_modal", _par_score)
    sp = tmp_path / "par_sound.json"
    sp.write_text(json.dumps({
        "total_duration_s": 1.2,
        "score": {"prompt": "cello", "duration": 1.2},
        "sfx_cues": [{"key": "creak", "prompt": "wood creak", "start_s": 0.1, "duration": 0.8}],
    }), encoding="utf-8")
    res = run_soundstage(sp, tmp_path / "par_out")
    assert res["status"] == "OK" and res["sfx_generated"] == 1 and res["score_cached"] is False

    # 4. Blender script emits lossless fast PNG compression=1, shared-frame copy, and half-res shaft pass
    kf = tmp_path / "kf.png"
    Image.new("RGB", (32, 32), (40, 50, 60)).save(kf)
    src = build_projector_blender_script({"stage": "chamber", "volumetric_shaft": True}, {1: str(kf)}, num_frames=17, native_30fps_blendback=True, blendback_size=(720, 1280))
    assert "compression = 1" in src and "_shutil.copyfile" in src and "max(64, W // 2)" in src


def test_v502_audit_fixes(tmp_path: Path, monkeypatch) -> None:
    import inspect
    import wave
    import pytest
    from scripts.cinema_worker import finish_noir_painted_plate

    # 1. Soundstage preserves true stereo at pan=0.0 and fails loudly on missing local WAV
    stereo_wav = tmp_path / "stereo_L_only.wav"
    sr = 48000
    t = np.arange(sr, dtype=np.float32) / sr
    left = (np.sin(2.0 * np.pi * 440.0 * t) * 14000.0).astype(np.int16)
    right = np.zeros_like(left)
    interleaved = np.column_stack([left, right]).ravel()
    with wave.open(str(stereo_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(interleaved.tobytes())
    master_wav = tmp_path / "stereo_master.wav"
    mix_cinema_soundtrack(
        [], None, master_wav, total_duration_s=1.0,
        sfx_cues=[{"wav": stereo_wav, "start_s": 0.0, "dur": 1.0, "pan": 0.0}],
    )
    with wave.open(str(master_wav), "rb") as wf:
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).reshape(-1, 2).astype(np.float32)
    l_rms = float(np.sqrt(np.mean(pcm[:, 0] ** 2)))
    r_rms = float(np.sqrt(np.mean(pcm[:, 1] ** 2)))
    assert l_rms > 5.0 * max(1.0, r_rms), f"Stereo cue collapsed to mono: L_rms={l_rms:.1f}, R_rms={r_rms:.1f}"

    with pytest.raises(FileNotFoundError, match="Missing sfx_cues WAV"):
        mix_cinema_soundtrack([], None, tmp_path / "fail.wav", total_duration_s=1.0, sfx_cues=[{"wav": tmp_path / "nope.wav", "start_s": 0.0, "dur": 1.0}])

    # 2. generate_plates fails fast on missing palette_ref_image / backdrop_image before touching Modal, and warm_cache defaults False
    assert inspect.signature(generate_plates).parameters["warm_cache"].default is False
    hero = tmp_path / "h.png"
    Image.new("RGB", (64, 96), (50, 60, 70)).save(hero)
    bad_mf = tmp_path / "bad_pal.json"
    bad_mf.write_text(json.dumps({"shots": [{
        "key": "s_pal", "mode": "i2v_a14b", "hero_image": str(hero),
        "palette_ref_image": str(tmp_path / "does_not_exist.png"), "prompt": "Painted room",
    }]}), encoding="utf-8")
    monkeypatch.setattr("scripts.cinema_worker._dispatch_modal_batch", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("Modal should not run")))
    with pytest.raises(FileNotFoundError, match="palette_ref_image"):
        generate_plates(bad_mf, tmp_path / "bad_out")

    # 3. vace_3d_photo emits exact native-30fps bb_warped/bb_mask + real finish_noir_painted_plate runs end-to-end (photo3d + rig dir)
    w, h = 64, 96
    rng = np.random.default_rng(21)
    hero_arr = rng.integers(40, 170, size=(h, w, 3), dtype=np.uint8)
    Image.fromarray(hero_arr).save(hero)
    depth_ov = np.linspace(0.2, 0.9, h, dtype=np.float32)[:, None] * np.ones((1, w), dtype=np.float32)
    p3d = render_photo_3d_trajectory(
        hero, tmp_path / "p3d_bb", preset="dolly_push_3d",
        num_frames=5, width=w, height=h, depth_override=depth_ov, native_30fps_blendback=True,
    )
    assert p3d["bb_warped_mp4"] is not None and Path(p3d["bb_warped_mp4"]).is_file()
    assert p3d["bb_mask_mp4"] is not None and Path(p3d["bb_mask_mp4"]).is_file()

    # Create a matching 9-frame raw MP4 and run REAL finish_noir_painted_plate() on the photo3d fixture
    raw9 = tmp_path / "raw_9f.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size={w}x{h}:rate=30",
        "-frames:v", "9", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(raw9),
    ], check=True)
    fin_p3d = finish_noir_painted_plate(
        raw9, tmp_path / "fin_p3d.mp4",
        {"key": "p3d_s1", "mode": "vace_3d_photo", "blendback": True, "brush_strength": 0.0},
        z_maps_npy=Path(p3d["z_maps_npy"]),
    )
    info_p3d = probe_reel_mp4(fin_p3d)
    assert (info_p3d["width"], info_p3d["height"]) == (w, h) and info_p3d["color_space"] == "bt709"

    # Also run REAL finish_noir_painted_plate() on a Blender rig dir with blendback + depth + normal + palette_ref_image
    rig_d = tmp_path / "mini_rig"
    rig_d.mkdir()
    for i in range(1, 10):
        Image.fromarray(hero_arr).save(rig_d / f"blendback_rgb_{i:04d}.png")
        Image.new("L", (w, h), 0).save(rig_d / f"blendback_mask_{i:04d}_{i:04d}.png")
    for i in range(1, 6):
        Image.new("L", (w, h), 140).save(rig_d / f"depth_{i:04d}.png")
        Image.new("RGB", (w, h), (128, 128, 255)).save(rig_d / f"normal_{i:04d}.png")
    pal_ref = tmp_path / "pal_ref.png"
    Image.new("RGB", (w, h), (120, 95, 70)).save(pal_ref)
    fin_rig = finish_noir_painted_plate(
        raw9, tmp_path / "fin_rig.mp4",
        {"key": "rig_s1", "mode": "vace_3d_project", "blendback": True, "palette_ref_image": str(pal_ref)},
        rig_dir=rig_d,
    )
    info_rig = probe_reel_mp4(fin_rig)
    assert (info_rig["width"], info_rig["height"]) == (w, h) and info_rig["color_space"] == "bt709"


def test_v60_cinematography_patterns_and_schema_validation(tmp_path: Path) -> None:
    from scripts.hero_director import load_cinematography_patterns, validate_hero_sequence

    pats = load_cinematography_patterns()
    assert len(pats) >= 6 and "editorial_hook_to_evidence" in pats and "macro_to_world_reveal" in pats

    # Single static dolly_in >= 4.5s must be rejected
    bad_single = {
        "title": "boring_zoom",
        "look": "graphic_twilight",
        "beats": [
            {
                "key": "b1", "shot_size": "WS", "camera_angle": "eye_level",
                "camera_motion": "dolly_in", "engine": "i2v_a14b", "duration_s": 5.0,
                "action": "Camera pushes slowly forward",
            }
        ],
    }
    errs_single = validate_hero_sequence(bad_single)
    assert any("Multi-beat" in e for e in errs_single)

    # Consecutive identical (shot_size, camera_motion) + exhibit-b banned venetian_drift + banned whoosh audio must fail
    bad_exhibit = {
        "title": "bad_exhibit",
        "look": "graphic_twilight",
        "beats": [
            {
                "key": "b1", "shot_size": "CU", "camera_angle": "eye_level",
                "camera_motion": "dolly_in", "engine": "i2v_a14b", "duration_s": 2.0,
                "action": "Semaphore drops", "light_event": "venetian_drift",
            },
            {
                "key": "b2", "shot_size": "CU", "camera_angle": "low_angle",
                "camera_motion": "dolly_in", "engine": "blender_native", "duration_s": 2.5,
                "action": "Gate opens", "blender_script": "s.py",
            },
        ],
        "soundstage": {"sfx_cues": [{"prompt": "loud cinematic whoosh transition"}]},
    }
    errs_ex = validate_hero_sequence(bad_exhibit)
    assert any("consecutive identical" in e for e in errs_ex)
    assert any("venetian_drift" in e for e in errs_ex)
    assert any("whoosh" in e for e in errs_ex)

    # Valid 3-beat graphic_twilight + exhibit-b clean sequence passes with 0 errors
    good_seq = {
        "title": "clean_3beat",
        "look": "graphic_twilight",
        "pattern": "editorial_hook_to_evidence",
        "beats": [
            {"key": "b1", "shot_size": "CU", "camera_angle": "eye_level", "camera_motion": "tilt", "engine": "i2v_a14b", "duration_s": 1.8, "action": "Signal switches red to amber"},
            {"key": "b2", "shot_size": "MS", "camera_angle": "low_angle", "camera_motion": "flythrough", "engine": "blender_native", "duration_s": 2.8, "action": "Vaulted station gates swing open", "blender_script": "s.py"},
            {"key": "b3", "shot_size": "WS", "camera_angle": "eye_level", "camera_motion": "pan", "engine": "i2v_a14b", "duration_s": 2.4, "action": "Golden tram glides across bridge"},
        ],
        "soundstage": {"sfx_cues": [{"prompt": "heavy brass mechanical lever click"}]},
    }
    assert validate_hero_sequence(good_seq) == []


def test_v60_edl_rough_to_fine_cut_trimming_and_audio_pad(tmp_path: Path) -> None:
    from scripts.hero_director import assemble_edl
    from scripts.soundstage import mix_cinema_soundtrack

    def _make_clip(p: Path, color: str, dur_s: float) -> Path:
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", f"color=c={color}:s=360x640:r=30:d={dur_s:.2f}",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(p),
            ],
            check=True,
        )
        return p

    c1 = _make_clip(tmp_path / "c1.mp4", "0x141F33", 3.0)
    c2 = _make_clip(tmp_path / "c2.mp4", "0x2F5947", 3.0)
    short_wav = tmp_path / "short.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=220:duration=1.2", "-ar", "48000", "-ac", "2", str(short_wav)],
        check=True,
    )
    mixed_wav = tmp_path / "mixed.wav"
    mix_res = mix_cinema_soundtrack([(short_wav, 1.2)], None, mixed_wav, total_duration_s=3.2)
    assert mix_res["duration_s"] >= 3.15

    out_mp4 = tmp_path / "finecut.mp4"
    asm = assemble_edl(
        [
            {"key": "b1", "mp4": str(c1), "trim_start_s": 0.4, "duration_s": 1.4},
            {"key": "b2", "mp4": str(c2), "trim_start_s": 0.2, "duration_s": 1.6},
        ],
        out_mp4,
        audio_wav=short_wav,  # Intentionally shorter than 3.0s video — mux_video_audio must pad!
        width=360,
        height=640,
    )
    assert asm["has_audio"] is True and 2.8 <= asm["total_duration_s"] <= 3.2
    a_dur = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration", "-of", "csv=p=0", str(out_mp4)],
            text=True,
        ).strip()
    )
    v_dur = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", str(out_mp4)],
            text=True,
        ).strip()
    )
    assert v_dur >= 2.85 and a_dur >= v_dur - 0.06


def test_v60_tempo_gate_static_vs_multibeat(tmp_path: Path) -> None:
    import math
    from scripts.tempo_gate import evaluate_hero_video

    # 1) Synthetic static dead clip (5.0s frozen frame) must FAIL tempo_gate
    static_mp4 = tmp_path / "static.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=0x223344:s=270x480:r=30:d=5.0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(static_mp4),
        ],
        check=True,
    )
    rep_static = evaluate_hero_video(static_mp4, require_audio=False, require_multibeat=True)
    assert rep_static["verdict"] == "FAIL"
    assert len(rep_static["motion"]["dead_windows_s"]) > 0

    # 2) Synthetic 3-beat moving clip with real cuts & bright visual contrast must PASS + emit sheet_beats.png
    w, h, fps = 270, 480, 30
    multi_mp4 = tmp_path / "multi.mp4"
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(multi_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None
    palettes = [((20, 35, 65), (242, 197, 107)), ((47, 89, 71), (243, 241, 232)), ((165, 38, 42), (245, 220, 140))]
    for f in range(150):
        beat = f // 50
        bg, fg = palettes[beat]
        fr = np.zeros((h, w, 3), dtype=np.uint8)
        fr[:, :] = bg
        x_pos = int(20 + ((f % 50) / 49.0) * (w - 90))
        y_pos = int(80 + beat * 95 + 40 * math.sin(f * 0.25))
        fr[y_pos : y_pos + 70, x_pos : x_pos + 70] = fg
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    assert proc.wait() == 0

    qa_dir = tmp_path / "qa_out"
    rep_multi = evaluate_hero_video(multi_mp4, out_dir=qa_dir, require_audio=False, require_multibeat=True)
    assert rep_multi["verdict"] == "PASS", rep_multi
    assert rep_multi["num_cuts"] >= 2
    assert (qa_dir / "sheet_beats.png").is_file() and (qa_dir / "metrics.json").is_file()


def test_v60_cinema_optics_preserves_luminous_blue_and_peak() -> None:
    # Build frame with deep twilight indigo-blue left half + luminous warm gold highlight right half
    h, w = 64, 64
    fr = np.zeros((h, w, 3), dtype=np.uint8)
    fr[:, :32] = (24, 52, 178)    # Rich twilight blue
    fr[:, 32:] = (248, 226, 155)  # Luminous warm highlight
    z = np.full((h, w), 2.5, dtype=np.float32)

    for look_name in ("graphic_twilight", "optical_nocturne", "custom"):
        out = apply_painted_canvas_finish(
            [fr], [z], look=look_name, breathe_strength=0.0, brush_strength=0.0,
            impasto_strength=0.0, linen_strength=0.0, mist_strength=0.0,
            event_strength=0.0, edge_breakup=0.0,
        )[0]
        # Must preserve >= 90% of twilight blue channel (old v5.0 killed 54%!) and >= 0.90 highlight peak!
        blue_ratio = float(out[20:44, 8:24, 2].mean()) / 178.0
        peak_val = float(out[20:44, 40:56, 0].mean()) / 255.0
        assert blue_ratio >= 0.90, f"{look_name} crushed blue: ratio={blue_ratio:.3f}"
        assert peak_val >= 0.90, f"{look_name} crushed highlight peak: peak={peak_val:.3f}"


def test_v60_gpu_finish_torch_parity() -> None:
    from scripts.cinema_optics import LOOK_PRESETS
    from scripts.cinema_worker import ALLOWED_LOOKS, apply_gpu_look_finish_torch

    assert set(LOOK_PRESETS.keys()) == set(ALLOWED_LOOKS)
    assert LOOK_PRESETS["graphic_twilight"]["exhibit_b_safe"] is True
    assert LOOK_PRESETS["graphic_twilight"]["blue_restraint"] == 0.0
    assert LOOK_PRESETS["custom"]["blue_restraint"] == 0.0 and LOOK_PRESETS["custom"]["white_scale"] == 1.0

    try:
        import torch
    except ImportError:
        return  # torch runs inside Modal H100 container; CPU venv verifies preset parity above

    t = torch.zeros((1, 3, 64, 64), dtype=torch.float32)
    t[:, 0, :, 32:] = 0.96
    t[:, 1, :, 32:] = 0.88
    t[:, 2, :, :32] = 0.72
    for look_name in ("graphic_twilight", "optical_nocturne", "noir_painted", "custom"):
        out = apply_gpu_look_finish_torch(t, look=look_name)
        assert out.shape == t.shape
        assert float(out.min()) >= 0.0 and float(out.max()) <= 1.0
        if look_name != "noir_painted":
            assert float(out[0, 2, 24:40, 8:24].mean()) >= 0.65


def test_v60_blender_worker_cycles_config_generation() -> None:
    from scripts.blender_worker import build_cycles_gpu_config

    cfg_fin = build_cycles_gpu_config(width=1080, height=1920, samples=48, draft=False, look="graphic_twilight")
    assert cfg_fin["engine"] == "CYCLES"
    assert cfg_fin["use_persistent_data"] is True
    assert cfg_fin["use_adaptive_sampling"] is True and cfg_fin["adaptive_threshold"] == 0.015
    assert cfg_fin["denoiser"] == "OPENIMAGEDENOISE" and cfg_fin["denoising_input_passes"] == "RGB_ALBEDO_NORMAL"
    assert cfg_fin["denoising_use_gpu"] is True
    assert cfg_fin["view_transform"] == "AgX" and cfg_fin["use_compositor"] is True

    cfg_draft = build_cycles_gpu_config(draft=True)
    assert cfg_draft["resolution_percentage"] == 35 and cfg_draft["adaptive_threshold"] == 0.04


def test_v60_license_manifest_100pct_commercial() -> None:
    mf = json.loads((ROOT / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    allowed = set(mf["allowed_spdx"])
    assert mf["models"], "license_manifest.json must not be empty"
    for entry in mf["models"]:
        assert entry["commercial_ok"] is True, f"Non-commercial entry found: {entry}"
        assert entry["spdx"] in allowed, f"Disallowed SPDX {entry['spdx']} on {entry['id']}"

    cw_src = (ROOT / "scripts" / "cinema_worker.py").read_text(encoding="utf-8")
    assert '"vace_3d_photo", "vace_depth_style"' in cw_src, "vace_depth_style must be routed in vace_jobs"









