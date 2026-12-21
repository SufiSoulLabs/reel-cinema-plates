"""Offline & fast FFmpeg test suite for `reel-cinema-plates` v6.1 ($0.00 GPU, <10s total)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.blender_worker import build_cycles_gpu_config, render_blender_beat
from scripts.cinema_optics import (
    EXHIBIT_B_BANNED_LIGHT_EVENTS,
    LOOK_PRESETS,
    match_shot_palette,
    oklab_to_srgb,
    srgb_to_oklab,
)
from scripts.cinema_worker import (
    ALLOWED_LOOKS,
    ALLOWED_MODES,
    DEFAULT_LOOK,
    _get_look_preset,
    apply_gpu_look_finish_torch,
    generate_plates,
    resolve_exhibit_b_safe,
    resolve_native_720p,
    shot_sha256,
    validate_shots,
)
from scripts.hero_director import (
    ALLOWED_ENGINES,
    assemble_edl,
    direct_hero_sequence,
    lint_antislop_prompts,
    load_cinematography_patterns,
    smart_frames_for_beat,
    validate_hero_sequence,
)
from scripts.soundstage import (
    check_exhibit_b_audio_safety,
    loudnorm_two_pass,
    mix_cinema_soundtrack,
    mux_video_audio,
    run_soundstage,
)
from scripts.tempo_gate import evaluate_hero_video


def _make_synthetic_mp4(
    out_mp4: Path,
    *,
    w: int = 180,
    h: int = 320,
    fps: int = 30,
    frames: list[np.ndarray],
) -> Path:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None
    for fr in frames:
        proc.stdin.write(fr.astype(np.uint8).tobytes())
    proc.stdin.close()
    assert proc.wait() == 0
    return out_mp4


def _make_tone_wav(out_wav: Path, dur_s: float = 2.0, freq: int = 220) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration={dur_s}",
            "-ac", "2", "-ar", "48000", str(out_wav),
        ],
        check=True,
    )
    return out_wav


def test_cinematography_patterns_and_schema_validation() -> None:
    pats = load_cinematography_patterns()
    assert len(pats) >= 6
    assert "editorial_hook_to_evidence" in pats and "kinetic_orbit_payoff" in pats

    # Single slow push-in >= 4.5s MUST be rejected
    bad_single = {
        "look": "graphic_twilight",
        "beats": [{
            "key": "only_one", "shot_size": "MS", "camera_angle": "eye_level",
            "camera_motion": "dolly_in", "engine": "i2v_a14b", "duration_s": 5.0,
            "action": "Camera drifts forward slowly", "hero_image": "a.png", "prompt": "archway",
        }],
    }
    errs = validate_hero_sequence(bad_single)
    assert any("Multi-beat directing required" in e for e in errs)

    # Single take override still blocks plain dolly_in
    bad_override = {**bad_single, "single_take_override": True}
    assert any("cannot use a plain 'dolly_in'" in e for e in validate_hero_sequence(bad_override))

    # Duplicate consecutive (shot_size, camera_motion) + exhibit_b_safe light/audio bans + sfx overshoot
    bad_multi = {
        "look": "graphic_twilight",
        "beats": [
            {
                "key": "b1", "shot_size": "CU", "camera_angle": "eye_level", "camera_motion": "tilt",
                "engine": "i2v_a14b", "duration_s": 2.0, "light_event": "venetian_drift",
                "action": "Brass lamp clicks on", "hero_image": "a.png", "prompt": "lamp",
            },
            {
                "key": "b2", "shot_size": "CU", "camera_angle": "low_angle", "camera_motion": "tilt",
                "engine": "i2v_a14b", "duration_s": 2.0,
                "action": "Clock pendulum swings", "hero_image": "b.png", "prompt": "clock",
            },
        ],
        "soundstage": {
            "sfx_cues": [
                {"key": "hiss", "prompt": "steady room tone hiss and layered whoosh", "start_s": 0.2},
                {"key": "late", "prompt": "distant bell chime", "start_s": 9.0},
            ],
        },
    }
    errs_m = validate_hero_sequence(bad_multi)
    assert any("consecutive identical" in e for e in errs_m)
    assert any("venetian_drift" in e for e in errs_m)
    assert any("exhibit_b_safe" in e for e in errs_m)
    assert any("exceeds sequence duration" in e for e in errs_m)

    # Purged legacy engines are rejected
    assert "vace_3d_project" not in ALLOWED_ENGINES
    assert "vace_3d_photo" not in ALLOWED_ENGINES


def test_antislop_buzzword_lint_and_strict_mode() -> None:
    sloppy = {
        "look": "optical_nocturne",
        "beats": [
            {
                "key": "b1", "shot_size": "CU", "camera_angle": "low_angle", "camera_motion": "tilt",
                "engine": "i2v_a14b", "duration_s": 2.0,
                "action": "An epic cinematic 8k masterpiece prism glows",
                "hero_image": "a.png", "prompt": "Stunning hyperrealistic glowing lens",
            },
            {
                "key": "b2", "shot_size": "WS", "camera_angle": "high_angle", "camera_motion": "crane",
                "engine": "i2v_a14b", "duration_s": 2.5,
                "action": "Lighthouse beam sweeps across dark basalt sea arch",
                "hero_image": "b.png", "prompt": "Single amber lamp beam raking left across wet dark slate",
            },
        ],
    }
    warns = lint_antislop_prompts(sloppy)
    assert len(warns) == 1 and "b1" in warns[0]
    assert validate_hero_sequence(sloppy, strict_antislop=False) == []
    assert len(validate_hero_sequence(sloppy, strict_antislop=True)) == 1


def test_smart_frames_for_beat_and_parallel_h100_fanout(tmp_path: Path, monkeypatch) -> None:
    # Smart frame sizing trims short beats cleanly to 4k+1 in [33, 65]
    assert smart_frames_for_beat({"engine": "i2v_a14b", "duration_s": 1.6, "trim_start_s": 0.2}) == 37
    assert smart_frames_for_beat({"engine": "i2v_a14b", "duration_s": 4.0, "trim_start_s": 0.3}) == 65
    assert smart_frames_for_beat({"engine": "vace_matchcut", "duration_s": 1.5}) == 33
    assert smart_frames_for_beat({"engine": "i2v_a14b", "duration_s": 1.5, "frames": 49}) == 49

    # Verify direct_hero_sequence dispatches i2v_a14b and vace_depth_style into SEPARATE generate_plates calls
    kf1 = tmp_path / "kf1.png"
    kf2 = tmp_path / "kf2.png"
    ctrl = tmp_path / "ctrl.mp4"
    Image.new("RGB", (64, 64), (20, 40, 80)).save(kf1)
    Image.new("RGB", (64, 64), (80, 40, 20)).save(kf2)
    rng = np.random.default_rng(7)
    base_fr = rng.integers(30, 220, size=(160, 96, 3), dtype=np.uint8)
    _make_synthetic_mp4(ctrl, w=96, h=160, fps=16, frames=[base_fr] * 10)

    manifest = tmp_path / "hero.json"
    manifest.write_text(json.dumps({
        "title": "split_h100_test",
        "look": "graphic_twilight",
        "beats": [
            {
                "key": "b1_a14b", "shot_size": "CU", "camera_angle": "eye_level", "camera_motion": "tilt",
                "engine": "i2v_a14b", "duration_s": 1.2, "trim_start_s": 0.1,
                "action": "Brass arm drops", "hero_image": str(kf1), "prompt": "Warm amber lamp beam on green iron",
            },
            {
                "key": "b2_vace", "shot_size": "MS", "camera_angle": "low_angle", "camera_motion": "flythrough",
                "engine": "vace_depth_style", "duration_s": 1.2, "trim_start_s": 0.0,
                "action": "Iron gates swing wide", "hero_image": str(kf2), "control_video_mp4": str(ctrl),
                "prompt": "Green wrought-iron gates opening in deep slate arch",
            },
        ],
    }), encoding="utf-8")

    seen_groups: list[list[str]] = []

    def _fake_gen(shots_json: Path, out_dir: Path, *, warm_cache: bool = False):
        data = json.loads(shots_json.read_text(encoding="utf-8"))
        modes = sorted({s["mode"] for s in data["shots"]})
        seen_groups.append(modes)
        out_dir.mkdir(parents=True, exist_ok=True)
        for s in data["shots"]:
            col = (220, 140, 60) if s["mode"] == "i2v_a14b" else (40, 160, 120)
            frs = []
            for fi in range(45):
                fr = np.full((160, 96, 3), col, dtype=np.uint8)
                x0 = 10 + (fi * 2) % 50
                fr[30:90, x0 : x0 + 25] = (240, 240, 240)
                frs.append(fr)
            _make_synthetic_mp4(out_dir / f"{s['key']}.mp4", w=96, h=160, fps=30, frames=frs)
        return {"status": "OK", "generated": [s["key"] for s in data["shots"]], "cached": []}

    import scripts.cinema_worker as cw
    monkeypatch.setattr(cw, "generate_plates", _fake_gen)

    res = direct_hero_sequence(manifest, tmp_path / "out", run_qa=False)
    assert res["status"] == "OK"
    assert Path(res["out_mp4"]).is_file()
    assert sorted(seen_groups) == [["i2v_a14b"], ["vace_depth_style"]], f"Expected parallel split, got {seen_groups}"


def test_edl_lossless_concat_and_audio_pad_guard(tmp_path: Path) -> None:
    f_a = [np.full((160, 96, 3), (30, 80, 150), dtype=np.uint8) for _ in range(60)]
    f_b = [np.full((160, 96, 3), (180, 70, 40), dtype=np.uint8) for _ in range(60)]
    clip_a = _make_synthetic_mp4(tmp_path / "a.mp4", w=96, h=160, fps=30, frames=f_a)
    clip_b = _make_synthetic_mp4(tmp_path / "b.mp4", w=96, h=160, fps=30, frames=f_b)
    short_wav = _make_tone_wav(tmp_path / "short.wav", dur_s=1.2)

    out_mp4 = tmp_path / "edl_master.mp4"
    asm = assemble_edl(
        [
            {"key": "b1", "mp4": str(clip_a), "trim_start_s": 0.2, "duration_s": 1.2},
            {"key": "b2", "mp4": str(clip_b), "trim_start_s": 0.1, "duration_s": 1.4},
        ],
        out_mp4,
        audio_wav=short_wav,
        width=96,
        height=160,
    )
    assert out_mp4.is_file() and asm["has_audio"] is True
    assert asm["total_duration_s"] >= 2.5
    rep = evaluate_hero_video(out_mp4, require_audio=True, require_multibeat=True)
    assert rep["stream"]["audio_duration_s"] >= rep["stream"]["video_duration_s"] - 0.06
    assert rep["num_cuts"] >= 1


def test_tempo_gate_motion_cuts_symmetry_and_sharpness(tmp_path: Path) -> None:
    w, h = 144, 256
    # 1. Static monotonous video MUST FAIL dead-window check
    static_fr = np.full((h, w, 3), (40, 60, 90), dtype=np.uint8)
    static_mp4 = _make_synthetic_mp4(tmp_path / "static.mp4", w=w, h=h, fps=30, frames=[static_fr] * 60)
    rep_static = evaluate_hero_video(static_mp4, require_multibeat=False)
    assert rep_static["verdict"] == "FAIL" and rep_static["motion"]["dead_windows_s"]

    # 2. Dynamic multi-beat asymmetric textured video MUST PASS cleanly + write sheet_beats.png
    rng = np.random.default_rng(123)
    tex_a = rng.integers(20, 140, size=(h, w, 3), dtype=np.uint8)
    tex_b = rng.integers(90, 230, size=(h, w, 3), dtype=np.uint8)
    dyn_frames: list[np.ndarray] = []
    for i in range(45):
        fr = tex_a.copy()
        y0 = 20 + (i * 3) % 140
        fr[y0 : y0 + 50, 15:65] = (240, 210, 120)  # asymmetric left-side moving subject
        dyn_frames.append(fr)
    for i in range(45):
        fr = tex_b.copy()
        x0 = 55 + (i * 2) % 60
        fr[80:160, x0 : x0 + 35] = (20, 40, 220)   # asymmetric right-side moving subject
        dyn_frames.append(fr)
    dyn_mp4 = _make_synthetic_mp4(tmp_path / "dyn.mp4", w=w, h=h, fps=30, frames=dyn_frames)
    rep_dyn = evaluate_hero_video(dyn_mp4, out_dir=tmp_path / "qa", require_multibeat=True)
    assert rep_dyn["verdict"] == "PASS", rep_dyn
    assert rep_dyn["num_cuts"] >= 1
    assert rep_dyn["motion"]["flow_p99_max"] > 0.05
    assert rep_dyn["visual"]["symmetry_diff_mean"] > 0.085
    assert Path(rep_dyn["sheet_beats"]).is_file()

    # 3. Perfectly symmetric 2-beat video MUST trigger bilateral symmetry warning
    sym_frames: list[np.ndarray] = []
    for i in range(30):
        half = np.full((h, w // 2, 3), (25, 45, 70), dtype=np.uint8)
        y0 = 30 + i * 4
        half[y0 : y0 + 40, 30:70] = (235, 195, 95)
        sym_frames.append(np.concatenate([half, half[:, ::-1]], axis=1))
    for i in range(30):
        half = np.full((h, w // 2, 3), (170, 60, 40), dtype=np.uint8)
        y0 = 150 - i * 3
        half[y0 : y0 + 40, 25:65] = (240, 240, 230)
        sym_frames.append(np.concatenate([half, half[:, ::-1]], axis=1))
    sym_mp4 = _make_synthetic_mp4(tmp_path / "sym.mp4", w=w, h=h, fps=30, frames=sym_frames)
    rep_sym = evaluate_hero_video(sym_mp4, require_multibeat=True)
    assert any("bilateral symmetry" in w_msg for w_msg in rep_sym["warnings"]), rep_sym


def test_blender_worker_cycles_config_and_sha256_cache(tmp_path: Path, monkeypatch) -> None:
    cfg = build_cycles_gpu_config(width=1080, height=1920, samples=48, draft=False, look="graphic_twilight")
    assert cfg["engine"] == "CYCLES" and cfg["use_persistent_data"] is True
    assert cfg["adaptive_threshold"] == 0.015 and cfg["denoising_input_passes"] == "RGB_ALBEDO_NORMAL"
    assert cfg["view_transform"] == "AgX" and cfg["use_compositor"] is True

    cfg_draft = build_cycles_gpu_config(draft=True)
    assert cfg_draft["resolution_percentage"] == 35 and cfg_draft["adaptive_threshold"] == 0.04

    # Verify SHA-256 caching hits on second identical call and invalidates on script edit
    script_p = tmp_path / "scene.py"
    script_p.write_text("# v1\n", encoding="utf-8")
    png_buf = tmp_path / "stub.png"
    Image.new("RGB", (64, 64), (30, 50, 80)).save(png_buf)
    stub_bytes = png_buf.read_bytes()

    calls = [0]

    def _fake_dispatch(script_src, chunks, assets, cfg_in):
        calls[0] += 1
        return [{"frames": {f: stub_bytes for f in ch}, "backend": "CUDA"} for ch in chunks]

    import scripts.blender_worker as bw
    monkeypatch.setattr(bw, "_dispatch_chunks", _fake_dispatch)

    r1 = render_blender_beat(script_p, tmp_path / "bl_out", num_frames=4, fps=16, width=64, height=64, samples=1, chunk_size=2, out_mp4=tmp_path / "bl_out" / "beat.mp4")
    assert r1["status"] == "OK" and calls[0] == 1
    r2 = render_blender_beat(script_p, tmp_path / "bl_out", num_frames=4, fps=16, width=64, height=64, samples=1, chunk_size=2, out_mp4=tmp_path / "bl_out" / "beat.mp4")
    assert r2["status"] == "CACHE_HIT" and calls[0] == 1

    script_p.write_text("# v2 changed\n", encoding="utf-8")
    r3 = render_blender_beat(script_p, tmp_path / "bl_out", num_frames=4, fps=16, width=64, height=64, samples=1, chunk_size=2, out_mp4=tmp_path / "bl_out" / "beat.mp4")
    assert r3["status"] == "OK" and calls[0] == 2


def test_cinema_worker_validation_sha256_and_gpu_finish_ssot(tmp_path: Path, monkeypatch) -> None:
    assert ALLOWED_MODES == frozenset({"i2v_a14b", "i2v_ttm", "vace_depth_style", "vace_matchcut"})
    assert DEFAULT_LOOK == "graphic_twilight"
    assert "miniature_twilight" not in ALLOWED_LOOKS and "custom" in ALLOWED_LOOKS
    assert resolve_exhibit_b_safe({"key": "a", "mode": "i2v_a14b", "prompt": "x"}) is True
    assert resolve_exhibit_b_safe({"key": "a", "mode": "i2v_a14b", "look": "optical_nocturne", "prompt": "x"}) is False
    assert resolve_native_720p({"key": "a", "mode": "i2v_a14b", "role": "hero_full", "prompt": "x"}) is True
    assert resolve_native_720p({"key": "a", "mode": "i2v_a14b", "role": "framed_plate", "prompt": "x"}) is False
    assert resolve_native_720p({"key": "a", "mode": "vace_depth_style", "role": "hero_full", "prompt": "x"}) is False

    # SSOT preset parity between cinema_optics.LOOK_PRESETS and cinema_worker._get_look_preset
    for lk in ALLOWED_LOOKS:
        p = _get_look_preset(lk)
        for k in ("blue_restraint", "sat_scale", "black_floor", "white_scale", "gamma", "halation", "vignette_strength", "grain_strength"):
            assert p[k] == float(LOOK_PRESETS[lk][k]), f"Preset mismatch on {lk}.{k}"
    assert LOOK_PRESETS["noir_painted"]["white_scale"] == 0.900
    assert LOOK_PRESETS["custom"]["grain_strength"] == 0.0

    # shot_sha256 invalidates when gpu_finish or look changes
    base = {"key": "s1", "mode": "i2v_a14b", "hero_image": "a.png", "prompt": "lantern glow"}
    assert shot_sha256(base, ["h1"]) != shot_sha256({**base, "gpu_finish": False}, ["h1"])
    assert shot_sha256(base, ["h1"]) != shot_sha256({**base, "look": "optical_nocturne"}, ["h1"])

    # Validation rejects missing required inputs and banned exhibit-b light_event
    assert any("control_video_mp4" in e for e in validate_shots([{"key": "d1", "mode": "vace_depth_style", "prompt": "x"}]))
    assert any("venetian_drift" in e for e in validate_shots([{"key": "g1", "mode": "i2v_a14b", "hero_image": "a.png", "light_event": "venetian_drift", "prompt": "x"}]))

    # Verify vace_depth_style is routed inside _run_batch_h100_impl
    cw_src = (ROOT / "scripts" / "cinema_worker.py").read_text(encoding="utf-8")
    assert '("vace_matchcut", "vace_depth_style")' in cw_src

    # Verify generate_plates SHA-256 cache hit
    hero = tmp_path / "hero.png"
    Image.new("RGB", (64, 64), (30, 40, 60)).save(hero)
    stub_mp4 = _make_synthetic_mp4(tmp_path / "stub.mp4", w=64, h=64, fps=30, frames=[np.zeros((64, 64, 3), dtype=np.uint8)] * 4)
    shots_p = tmp_path / "shots.json"
    shots_p.write_text(json.dumps({"shots": [{"key": "k1", "mode": "i2v_a14b", "hero_image": str(hero), "prompt": "lantern"}]}), encoding="utf-8")
    import scripts.cinema_worker as cw
    dispatches = [0]

    def _fake_modal(pending, *, modes_needed, warm_cache):
        dispatches[0] += 1
        return {"clips": {"k1": stub_mp4.read_bytes()}, "gpu_finished_keys": ["k1"], "timings": {}, "elapsed_s": 0.1}

    monkeypatch.setattr(cw, "_dispatch_modal_batch", _fake_modal)
    r1 = generate_plates(shots_p, tmp_path / "plates")
    assert r1["status"] == "OK" and dispatches[0] == 1
    r2 = generate_plates(shots_p, tmp_path / "plates")
    assert r2["status"] == "CACHE_HIT" and dispatches[0] == 1

    # Optional torch tensor parity check when torch is installed
    try:
        import torch
        t = torch.full((1, 3, 64, 64), 0.5, dtype=torch.float32)
        out = apply_gpu_look_finish_torch(t, look="graphic_twilight", frame_idx=3, seed=7)
        assert out.shape == t.shape and float(out.min()) >= 0.0 and float(out.max()) <= 1.0
    except ImportError:
        pass


def test_cinema_optics_oklab_palette_lock() -> None:
    src = np.full((32, 32, 3), (40, 140, 200), dtype=np.uint8)
    rt = oklab_to_srgb(srgb_to_oklab(src))
    assert np.max(np.abs(rt * 255.0 - src.astype(np.float32))) < 1.5

    ref = np.full((32, 32, 3), (200, 120, 50), dtype=np.uint8)
    matched = match_shot_palette([src], ref, strength=0.8)[0]
    assert float(matched[..., 0].mean()) > float(src[..., 0].mean()) + 40.0
    assert "venetian_drift" in EXHIBIT_B_BANNED_LIGHT_EVENTS


def test_soundstage_mix_loudnorm_and_exhibit_b_guard(tmp_path: Path) -> None:
    # 1. Silence-safe loudnorm returns JSON-safe None lufs
    sil = tmp_path / "sil.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=1.0", str(sil)], check=True)
    st_sil = loudnorm_two_pass(sil, tmp_path / "sil_out.wav")
    assert st_sil["lufs"] is None

    # 2. Mix + duration padding + stereo pan
    s1 = _make_tone_wav(tmp_path / "s1.wav", dur_s=1.0, freq=260)
    sc = _make_tone_wav(tmp_path / "sc.wav", dur_s=1.5, freq=180)
    mix_out = tmp_path / "mix.wav"
    st = mix_cinema_soundtrack(
        [], sc, mix_out, total_duration_s=3.0,
        sfx_cues=[{"wav": s1, "start_s": 0.4, "dur": 1.0, "gain": 0.9, "pan": -0.3}],
    )
    assert mix_out.is_file() and st["duration_s"] >= 2.95

    # 3. exhibit_b_safe audio safety catches hiss & whoosh
    warns = check_exhibit_b_audio_safety({"sfx_cues": [{"key": "w", "prompt": "room tone hiss and heavy whoosh"}]})
    assert len(warns) >= 2

    # 4. MMAudio legacy foley_clips blocked
    bad_spec = tmp_path / "bad_audio.json"
    bad_spec.write_text(json.dumps({"foley_clips": [{"mp4": "x.mp4"}]}), encoding="utf-8")
    try:
        run_soundstage(bad_spec, tmp_path / "aout")
        raise AssertionError("Expected ValueError for banned MMAudio foley_clips")
    except ValueError as exc:
        assert "MMAudio" in str(exc)

    # 5. mux_video_audio pads short WAV so video is never truncated
    vid = _make_synthetic_mp4(tmp_path / "v.mp4", w=96, h=160, fps=30, frames=[np.full((160, 96, 3), 80, dtype=np.uint8)] * 90)
    muxed = tmp_path / "muxed.mp4"
    mux_video_audio(vid, s1, muxed)
    rep = evaluate_hero_video(muxed, require_audio=True, require_multibeat=False)
    assert rep["stream"]["video_duration_s"] >= 2.95 and rep["stream"]["audio_duration_s"] >= 2.95


def test_license_manifest_100pct_commercial_clean() -> None:
    mf = json.loads((ROOT / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    allowed = set(mf["allowed_spdx"])
    ids = {e["id"] for e in mf["models"]}
    assert "time-to-move/TTM" in ids
    assert "rzgar/Wan2.2_I2V_LightX2V_Slow-Mo_Fix" in ids
    assert len(mf["models"]) >= 12
    for entry in mf["models"]:
        assert entry["commercial_ok"] is True, f"Non-commercial entry: {entry}"
        assert entry["spdx"] in allowed, f"Disallowed SPDX {entry['spdx']} on {entry['id']}"


def test_v62_ttm_lora_presets_blender_npr_and_jcut_sync(tmp_path: Path, monkeypatch) -> None:
    from scripts.blender_worker import build_cycles_gpu_config, render_blender_beat
    from scripts.cinema_worker import (
        resolve_flow_shift,
        resolve_lora_preset,
        resolve_motion_amplitude,
        resolve_nag_scale,
        resolve_steps,
        resolve_ttm_indices,
        shot_sha256,
        validate_shots,
    )
    from scripts.hero_director import (
        assemble_edl,
        load_cinematography_patterns,
        resolve_soundstage_cues_to_beats,
        validate_hero_sequence,
    )

    # 1. Gold #1 & #2: i2v_ttm + Slow-Mo Fix + base_hq resolvers & validation
    ttm_s = {"key": "b2", "mode": "i2v_ttm", "role": "hero_full", "hero_image": "a.png", "guide_video_mp4": "g.mp4", "prompt": "brass pendulum"}
    assert resolve_lora_preset(ttm_s) == "base_hq"
    assert resolve_steps(ttm_s) == 20
    assert resolve_nag_scale(ttm_s) == 0.0
    assert resolve_ttm_indices(ttm_s) == (2, 6)
    assert resolve_flow_shift(ttm_s) == 5.0
    assert resolve_flow_shift({**ttm_s, "native_720p": False}) == 8.0
    assert validate_shots([ttm_s]) == []
    assert any("guide_video_mp4" in e for e in validate_shots([{"key": "b2", "mode": "i2v_ttm", "hero_image": "a.png", "prompt": "x"}]))
    assert any("tweak_index" in e for e in validate_shots([{**ttm_s, "tweak_index": 8, "tstrong_index": 3}]))

    i2v_s = {"key": "b1", "mode": "i2v_a14b", "hero_image": "a.png", "prompt": "amber bead"}
    assert resolve_lora_preset(i2v_s) == "slowmo_fix"
    assert resolve_steps(i2v_s) == 4
    assert resolve_motion_amplitude(i2v_s) == 1.08
    assert resolve_motion_amplitude({**i2v_s, "lora_preset": "base_hq"}) == 1.0
    assert shot_sha256(i2v_s, ["h1"]) != shot_sha256({**i2v_s, "lora_preset": "base_hq"}, ["h1"])

    # 2. Gold #3: Blender 4.5 GPU NPR stylize & ttm_guide dual RGB+Mask config + cache
    cfg_ink = build_cycles_gpu_config(mode="beauty", stylize="graphic_ink")
    assert cfg_ink["stylize"] == "graphic_ink" and cfg_ink["enable_caustics"] is False
    cfg_cau = build_cycles_gpu_config(mode="beauty", stylize="optical_caustics")
    assert cfg_cau["enable_caustics"] is True
    cfg_ttm = build_cycles_gpu_config(mode="ttm_guide", samples=48)
    assert cfg_ttm["samples"] == 16 and cfg_ttm["stylize"] == "none"

    import io
    import scripts.blender_worker as bw
    sc_py = tmp_path / "scene.py"
    sc_py.write_text("# mock", encoding="utf-8")
    png_rgb = io.BytesIO()
    Image.new("RGB", (64, 64), (20, 40, 80)).save(png_rgb, format="PNG")
    png_msk = io.BytesIO()
    Image.new("L", (64, 64), 255).save(png_msk, format="PNG")

    def _fake_bl(script_src, chunks, assets, cfg):
        return [{
            "frames": {f: png_rgb.getvalue() for f in ch},
            "mask_frames": {f: png_msk.getvalue() for f in ch},
            "backend": "OPTIX",
            "elapsed_s": 0.1,
        } for ch in chunks]

    monkeypatch.setattr(bw, "_dispatch_chunks", _fake_bl)
    r_ttm = render_blender_beat(
        sc_py, tmp_path / "bl_ttm", num_frames=4, fps=16, width=64, height=64,
        mode="ttm_guide", out_mp4=tmp_path / "bl_ttm" / "guide.mp4",
    )
    assert r_ttm["status"] == "OK" and r_ttm["num_masks"] == 4
    assert Path(r_ttm["out_mp4"]).is_file() and Path(r_ttm["out_mask_mp4"]).is_file()
    r_ttm_hit = render_blender_beat(
        sc_py, tmp_path / "bl_ttm", num_frames=4, fps=16, width=64, height=64,
        mode="ttm_guide", out_mp4=tmp_path / "bl_ttm" / "guide.mp4",
    )
    assert r_ttm_hit["status"] == "CACHE_HIT"

    # 3. Gold #4: 9 patterns + symbolic at_beat J-cut resolution + on_twos_15 cadence + sluggish_heads telemetry
    pats = load_cinematography_patterns()
    for p_name in ("scale_metamorphosis_match", "light_sweep_revelation", "impossible_physics_chain"):
        assert p_name in pats

    resolved = resolve_soundstage_cues_to_beats(
        {"sfx_cues": [{"key": "hit", "at_beat": "b2", "offset_s": -0.25}, {"key": "tail", "at_beat": "b2", "anchor": "end", "offset_s": -0.1}]},
        [("b1", 0.0, 1.8), ("b2", 1.8, 4.6)],
    )
    assert resolved["sfx_cues"][0]["start_s"] == 1.55
    assert resolved["sfx_cues"][1]["start_s"] == 4.5
    assert resolved["total_duration_s"] >= 5.1

    seq = {
        "title": "v62_check",
        "pattern": "impossible_physics_chain",
        "look": "graphic_twilight",
        "beats": [
            {"key": "b1", "shot_size": "ECU", "camera_angle": "high_angle", "camera_motion": "static", "focal_mm": 85, "engine": "i2v_a14b", "cadence": "on_twos_15", "duration_s": 1.8, "action": "drop releases", "prompt": "single amber beam on wet basalt"},
            {"key": "b2", "shot_size": "MS", "camera_angle": "low_angle", "camera_motion": "orbit", "focal_mm": 35, "engine": "i2v_ttm", "hero_image": "a.png", "blender_script": "s.py", "duration_s": 2.8, "action": "rings part", "prompt": "brass rings part over dark pool"},
        ],
        "soundstage": {"sfx_cues": [{"key": "impact", "at_beat": "b2", "offset_s": -0.25, "prompt": "deep bronze bell"}]},
    }
    assert validate_hero_sequence(seq) == []
    bad_seq = {**seq, "soundstage": {"sfx_cues": [{"key": "x", "at_beat": "missing_beat", "prompt": "bell"}]}}
    assert any("unknown at_beat" in e for e in validate_hero_sequence(bad_seq))

    # End-to-end on_twos_15 assembly + sluggish_heads telemetry check
    moving = [np.roll(np.indices((96, 64))[1].astype(np.uint8) * 3, shift=k * 4, axis=1) for k in range(45)]
    frames_rgb = [np.stack([m, m, m], axis=-1) for m in moving]
    c1 = _make_synthetic_mp4(tmp_path / "c1.mp4", w=64, h=96, fps=30, frames=frames_rgb)
    out_edl = tmp_path / "on_twos.mp4"
    asm = assemble_edl([{"key": "b1", "mp4": str(c1), "duration_s": 1.4, "cadence": "on_twos_15"}], out_edl, width=64, height=96)
    assert out_edl.is_file() and asm["total_duration_s"] >= 1.35
    rep = evaluate_hero_video(out_edl, require_audio=False, require_multibeat=False)
    assert "sluggish_heads" in rep["motion"] and "flow_head_p99" in rep["shots"][0]

    # 4. Ghost-free TTM latent mask (M_0 union M_t + latent dilation) prevents rotating/moving objects from doubling
    from scripts.cinema_worker import build_ttm_latent_mask_np
    m_seq = np.zeros((9, 64, 64), dtype=np.float32)
    m_seq[0, 16:32, 8:24] = 1.0      # Frame 0 object on the left
    m_seq[5:9, 16:32, 40:56] = 1.0   # Later latent block object moved to the right
    m_union = build_ttm_latent_mask_np(m_seq, t_lat=3, h_lat=16, w_lat=16, union_frame0=True, dilate_cells=1)
    m_nounion = build_ttm_latent_mask_np(m_seq, t_lat=3, h_lat=16, w_lat=16, union_frame0=False, dilate_cells=0)
    assert m_union.shape == (1, 1, 3, 16, 16)
    # At latent t=2, union_frame0=True MUST cover BOTH vacated Frame-0 footprint (left) AND new position (right)
    assert float(m_union[0, 0, 2, 6, 3]) > 0.9 and float(m_union[0, 0, 2, 6, 12]) > 0.9
    # Without union, vacated Frame-0 footprint stays 0.0 (causing ghosted double-image in Dual-Clock)
    assert float(m_nounion[0, 0, 2, 6, 3]) == 0.0 and float(m_nounion[0, 0, 2, 6, 12]) > 0.9
    # SHA-256 invalidates if TTM union or dilation changes
    ttm_base = {"key": "t1", "mode": "i2v_ttm", "hero_image": "a.png", "guide_video_mp4": "g.mp4", "prompt": "lantern swings"}
    assert shot_sha256(ttm_base, ["h1", "h2"]) != shot_sha256({**ttm_base, "ttm_union_frame0": False}, ["h1", "h2"])
    assert shot_sha256(ttm_base, ["h1", "h2"]) != shot_sha256({**ttm_base, "ttm_mask_dilate": 0}, ["h1", "h2"])


def test_v63_impossible_camera_rigs_depth_warp_speed_ramps_and_transitions(tmp_path: Path, monkeypatch) -> None:
    import math
    from scripts.blender_worker import ALLOWED_CAMERA_RIGS, compute_camera_rig_keyframes
    from scripts.cinema_worker import (
        ALLOWED_CAMERA_MOVE_PRESETS,
        DEPTH_ANYTHING_V2_SMALL_ID,
        shot_sha256,
        validate_shots,
        warp_image_camera_trajectory_np,
    )
    from scripts.hero_director import (
        ALLOWED_SPEED_RAMPS,
        OPTICAL_BRIDGE_TRANSITIONS,
        _apply_optical_bridge_np,
        assemble_edl,
        direct_hero_sequence,
        load_cinematography_patterns,
        sample_speed_ramp_times,
        validate_hero_sequence,
    )

    # 0. License manifest includes Apache-2.0 Depth-Anything-V2-Small-hf (13/13 commercial-clean)
    mf = json.loads((ROOT / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    assert DEPTH_ANYTHING_V2_SMALL_ID in {e["id"] for e in mf["models"]}
    assert len(mf["models"]) >= 13

    # 1. Gold Pillar 1: Official TTM 6-DoF Depth-Warp + |grad z| discontinuity masking + SHA-256 invalidation
    assert len(ALLOWED_CAMERA_MOVE_PRESETS) == 9
    h, w = 96, 64
    img = np.full((h, w, 3), (30, 50, 90), dtype=np.uint8)
    img[24:72, 16:48] = (230, 170, 70)  # foreground painted object
    disp = np.full((h, w), 0.15, dtype=np.float32)
    disp[24:72, 16:48] = 0.85           # sharp foreground/background depth step
    for preset in ("dolly_zoom", "bullet_arc_right", "gods_eye_drop"):
        frs, masks = warp_image_camera_trajectory_np(img, disp, 9, preset=preset, strength=1.1, edge_grad_thresh=0.045)
        assert len(frs) == 9 and frs[0].shape == (h, w, 3) and masks.shape == (9, h, w)
        assert float(masks[0].mean()) > 0.70  # Frame 0 mostly observed
        assert float(masks[-1].min()) == 0.0 and float(masks[-1].max()) == 1.0  # Has both disoccluded holes (0) & observed pixels (1)

    cm_shot = {"key": "cam1", "mode": "i2v_ttm", "hero_image": "a.png", "camera_move": {"preset": "bullet_arc_right", "strength": 1.15}, "prompt": "teacup splash"}
    assert validate_shots([cm_shot]) == []
    assert any("camera_move" in e for e in validate_shots([{**cm_shot, "camera_move": {"preset": "teleport_9000"}}]))
    assert shot_sha256(cm_shot, ["h1"]) != shot_sha256({**cm_shot, "camera_move": {"preset": "dolly_zoom", "strength": 1.15}}, ["h1"])
    assert shot_sha256(cm_shot, ["h1"]) != shot_sha256({**cm_shot, "out_fps": 60}, ["h1"])

    # 2. Gold Pillar 2: Blender 4.5 5-Rig Pure-Python Math Invariants
    assert ALLOWED_CAMERA_RIGS == frozenset({"keyhole_portal", "pano_360_pan", "bullet_time_orbit", "dolly_zoom", "fpv_spline"})

    # 2a. Vertigo Dolly-Zoom preserves exact lens / dist == const invariant across every frame
    dz = compute_camera_rig_keyframes("dolly_zoom", 25, target=(0.0, 0.0, 1.0), dist_start=2.2, dist_end=6.6, lens_start_mm=24.0)
    assert len(dz) == 25
    ratios = []
    for k in dz:
        dx, dy, dz_v = k["loc"][0], k["loc"][1], k["loc"][2] - 1.0
        dist = math.sqrt(dx * dx + dy * dy + dz_v * dz_v)
        ratios.append(k["lens_mm"] / dist)
    assert max(ratios) - min(ratios) < 1e-4, f"Dolly-zoom invariant violated: {ratios[:3]}..{ratios[-3:]}"

    # 2b. 360-degree panoramic sweep wraps exact 360 deg (2*pi rad)
    p360 = compute_camera_rig_keyframes("pano_360_pan", 31, yaw_deg=360.0)
    assert abs((p360[-1]["euler_xyz"][2] - p360[0]["euler_xyz"][2]) - 2.0 * math.pi) < 1e-4

    # 2c. Keyhole portal surges monotonically through portal_y=0.0 from negative Y to positive Y
    kh = compute_camera_rig_keyframes("keyhole_portal", 25, start_y=-2.4, end_y=2.2, portal_y=0.0)
    assert kh[0]["loc"][1] < -2.0 and kh[-1]["loc"][1] > 2.0
    assert all(kh[i]["loc"][1] <= kh[i + 1]["loc"][1] + 1e-6 for i in range(len(kh) - 1))

    # 2d. Bullet-time orbit traces constant radius around target
    bt = compute_camera_rig_keyframes("bullet_time_orbit", 25, target=(0.0, 0.0, 1.0), radius=3.0, start_deg=0.0, end_deg=360.0)
    radii = [math.hypot(k["loc"][0], k["loc"][1]) for k in bt]
    assert max(radii) - min(radii) < 1e-4 and abs(radii[0] - 3.0) < 1e-4

    # 2e. FPV spline exhibits non-zero banking roll on curved path
    fpv = compute_camera_rig_keyframes("fpv_spline", 25, bank_strength=0.45)
    assert max(abs(k["roll_rad"]) for k in fpv) > 0.05

    # 3. Gold Pillar 3: 14 Patterns, Speed Ramps, Auto-60fps RIFE, Per-Beat Parallel HQ, 4-Frame Optical Bridges
    pats = load_cinematography_patterns()
    assert len(pats) >= 14
    for p_name in ("bullet_time_freeze_orbit", "keyhole_portal_plunge", "panoramic_360_whip_sweep", "vertigo_dolly_reveal", "fpv_needle_thread"):
        assert p_name in pats

    for ramp in ALLOWED_SPEED_RAMPS:
        ts = sample_speed_ramp_times(ramp, 60, 2.0)
        assert len(ts) == 60 and ts[0] == 0.0 and abs(ts[-1] - 2.0) < 1e-5
        assert all(ts[i] <= ts[i + 1] + 1e-6 for i in range(len(ts) - 1))
    # bullet_freeze MUST move much slower in the middle than at the edges
    bf = sample_speed_ramp_times("bullet_freeze", 61, 2.0)
    edge_step = bf[2] - bf[0]
    mid_step = bf[31] - bf[29]
    assert mid_step < edge_step * 0.45, f"Expected deep mid-beat slow-mo in bullet_freeze: mid={mid_step}, edge={edge_step}"

    # Optical bridges modify only edge frames (2 head or 2 tail) and preserve interior frames identically
    test_seq = np.zeros((10, 64, 48, 3), dtype=np.uint8)
    test_seq[:, 16:48, 12:36] = 220
    for tr in OPTICAL_BRIDGE_TRANSITIONS:
        bh = _apply_optical_bridge_np(test_seq, tr, "head")
        bt_arr = _apply_optical_bridge_np(test_seq, tr, "tail")
        assert not np.array_equal(bh[0], test_seq[0]) and np.array_equal(bh[5], test_seq[5])
        assert not np.array_equal(bt_arr[-1], test_seq[-1]) and np.array_equal(bt_arr[4], test_seq[4])

    # End-to-end validation + direct_hero_sequence auto-60fps RIFE + per-beat parallel base_hq + ramped/bridged assembly
    kf1 = tmp_path / "k1.png"
    kf2 = tmp_path / "k2.png"
    Image.new("RGB", (64, 64), (20, 45, 85)).save(kf1)
    Image.new("RGB", (64, 64), (190, 120, 40)).save(kf2)

    seq_v63 = {
        "title": "v63_gold_test",
        "pattern": "bullet_time_freeze_orbit",
        "look": "graphic_twilight",
        "beats": [
            {
                "key": "b1_bullet", "shot_size": "MS", "camera_angle": "eye_level", "camera_motion": "bullet_orbit",
                "focal_mm": 35, "engine": "i2v_ttm", "lora_preset": "base_hq", "hero_image": str(kf1),
                "camera_move": {"preset": "bullet_arc_right", "strength": 1.15},
                "speed_ramp": "bullet_freeze", "duration_s": 1.5,
                "action": "Porcelain teacup amber splash hangs mid-air as camera orbits right",
                "prompt": "Porcelain teacup tipped over dark walnut desk, amber tea arc suspended under warm green banker lamp",
            },
            {
                "key": "b2_vertigo", "shot_size": "WS", "camera_angle": "low_angle", "camera_motion": "dolly_zoom",
                "focal_mm": 24, "engine": "i2v_ttm", "lora_preset": "base_hq", "hero_image": str(kf2),
                "camera_move": {"preset": "dolly_zoom", "strength": 1.15},
                "speed_ramp": "whip_accel", "transition_in": "zoom_punch", "duration_s": 1.4,
                "action": "Arched window frame holds steady while twilight harbor bridge stretches back",
                "prompt": "Rain-streaked arched dark wooden window overlooking lit iron harbor bridge against Prussian twilight",
            },
        ],
    }
    assert validate_hero_sequence(seq_v63, strict_antislop=True) == []
    manifest_p = tmp_path / "v63_seq.json"
    manifest_p.write_text(json.dumps(seq_v63), encoding="utf-8")

    captured_shots: list[dict] = []

    def _fake_gen_v63(shots_json: Path, out_dir: Path, *, warm_cache: bool = False):
        data = json.loads(shots_json.read_text(encoding="utf-8"))
        out_dir.mkdir(parents=True, exist_ok=True)
        for s in data["shots"]:
            captured_shots.append(s)
            fps_out = int(s.get("out_fps") or 30)
            n_fr = fps_out * 2
            col = (210, 150, 70) if s["key"] == "b1_bullet" else (40, 110, 160)
            frs = []
            for fi in range(n_fr):
                fr = np.full((128, 72, 3), col, dtype=np.uint8)
                x0 = 8 + (fi * 2) % 40
                fr[20:90, x0 : x0 + 18] = (240, 240, 230)
                frs.append(fr)
            _make_synthetic_mp4(out_dir / f"{s['key']}.mp4", w=72, h=128, fps=fps_out, frames=frs)
        return {"status": "OK", "generated": [s["key"] for s in data["shots"]], "cached": []}

    import scripts.cinema_worker as cw
    monkeypatch.setattr(cw, "generate_plates", _fake_gen_v63)

    res = direct_hero_sequence(manifest_p, tmp_path / "v63_out", run_qa=False)
    assert res["status"] == "OK" and Path(res["out_mp4"]).is_file()
    by_k = {s["key"]: s for s in captured_shots}
    # Gold Upgrade #2: bullet_freeze automatically requested 60fps RIFE; whip_accel stayed default 30fps
    assert by_k["b1_bullet"].get("out_fps") == 60
    assert by_k["b2_vertigo"].get("out_fps") in (None, 30)
    # edl.json persisted speed_ramp & transition_in for lossless --reassemble
    edl_saved = json.loads(Path(res["edl_path"]).read_text(encoding="utf-8"))["edl"]
    assert edl_saved[0]["speed_ramp"] == "bullet_freeze" and edl_saved[1]["transition_in"] == "zoom_punch"

    # Assemble standalone whip_pan_right + impact_slowmo to confirm 30fps CFR BT.709 output
    whip_out = tmp_path / "whip_test.mp4"
    asm_w = assemble_edl(
        [
            {"key": "a", "mp4": edl_saved[0]["mp4"], "duration_s": 1.0, "speed_ramp": "impact_slowmo"},
            {"key": "b", "mp4": edl_saved[1]["mp4"], "duration_s": 1.0, "transition_in": "whip_pan_right"},
        ],
        whip_out,
        width=72,
        height=128,
    )
    assert whip_out.is_file() and asm_w["total_duration_s"] >= 1.95


