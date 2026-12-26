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
                "engine": "i2v_ttm", "blender_script": "arch.py", "duration_s": 2.5,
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
    # Smart frame sizing adds +0.60s tail buffer and respects Wan 2.2 ceilings (81f @ 16fps, 97f @ 24fps)
    assert smart_frames_for_beat({"engine": "i2v_a14b", "duration_s": 1.6, "trim_start_s": 0.2}) == 41
    assert smart_frames_for_beat({"engine": "i2v_a14b", "duration_s": 4.5, "trim_start_s": 0.3}) == 81
    assert smart_frames_for_beat({"engine": "i2v_ti2v_5b", "duration_s": 2.0, "trim_start_s": 0.0}) == 65
    assert smart_frames_for_beat({"engine": "i2v_ti2v_5b", "duration_s": 4.0, "trim_start_s": 0.3}) == 97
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
    assert ALLOWED_MODES == frozenset({"i2v_a14b", "i2v_ttm", "i2v_ti2v_5b", "vace_depth_style", "vace_matchcut", "ltx25_layout"})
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
    assert resolve_steps(ttm_s) == 24
    assert resolve_nag_scale(ttm_s) == 0.0
    assert resolve_ttm_indices(ttm_s) == (1, 4)
    assert resolve_flow_shift(ttm_s) == 5.0
    assert resolve_flow_shift({**ttm_s, "native_720p": False}) == 3.5
    assert validate_shots([ttm_s]) == []
    assert any("guide_video_mp4" in e for e in validate_shots([{"key": "b2", "mode": "i2v_ttm", "hero_image": "a.png", "prompt": "x"}]))
    assert any("tweak_index" in e for e in validate_shots([{**ttm_s, "tweak_index": 8, "tstrong_index": 3}]))

    i2v_s = {"key": "b1", "mode": "i2v_a14b", "hero_image": "a.png", "prompt": "amber bead"}
    assert resolve_lora_preset(i2v_s) == "slowmo_fix"
    assert resolve_steps(i2v_s) == 6
    assert resolve_flow_shift({**i2v_s, "native_720p": False}) == 8.0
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
    assert resolved["total_duration_s"] == 4.6  # exact picture length, so the score fade is never cut off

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


def test_v64_true_3d_rigs_gouache_npr_speed_ramps_and_6f_review_gate(tmp_path: Path, monkeypatch) -> None:
    import math
    from scripts.blender_worker import ALLOWED_CAMERA_RIGS, _make_rcp_blender_helpers, compute_camera_rig_keyframes
    from scripts.cinema_worker import shot_sha256, validate_shots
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

    # 0. Fake 2.5D Depth-Anything purged cleanly -> commercial-clean SPDX manifest
    mf = json.loads((ROOT / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    ids = {e["id"] for e in mf["models"]}
    assert "depth-anything/Depth-Anything-V2-Small-hf" not in ids and len(mf["models"]) >= 12
    assert any("guide_video_mp4" in e for e in validate_shots([{"key": "t0", "mode": "i2v_ttm", "hero_image": "a.png", "prompt": "x"}]))
    base_ttm = {"key": "t1", "mode": "i2v_ttm", "hero_image": "a.png", "guide_video_mp4": "g.mp4", "prompt": "keyhole"}
    assert validate_shots([base_ttm]) == []
    assert shot_sha256(base_ttm, ["h1"]) != shot_sha256({**base_ttm, "out_fps": 60}, ["h1"])

    # 1. Blender 4.5 True-3D Gouache/Liquid/Freestyle NPR helpers + 5-Rig Pure-Python Math Invariants
    helpers = _make_rcp_blender_helpers(None)
    for req_h in (
        "make_gouache_material", "make_translucent_liquid_material", "configure_freestyle_ink",
        "rig_keyhole_portal", "rig_pano_360_pan", "rig_bullet_time_orbit", "rig_dolly_zoom", "rig_fpv_spline",
    ):
        assert req_h in helpers and callable(helpers[req_h])

    assert ALLOWED_CAMERA_RIGS == frozenset({"keyhole_portal", "pano_360_pan", "bullet_time_orbit", "dolly_zoom", "fpv_spline", "chase_follow"})

    # 1a. Vertigo Dolly-Zoom preserves exact lens / dist == const invariant across every frame
    dz = compute_camera_rig_keyframes("dolly_zoom", 25, target=(0.0, 0.0, 1.0), dist_start=2.2, dist_end=6.6, lens_start_mm=24.0)
    ratios = [k["lens_mm"] / math.sqrt(k["loc"][0] ** 2 + k["loc"][1] ** 2 + (k["loc"][2] - 1.0) ** 2) for k in dz]
    assert max(ratios) - min(ratios) < 1e-4

    # 1b. 360-degree panoramic sweep wraps exact 360 deg (2*pi rad)
    p360 = compute_camera_rig_keyframes("pano_360_pan", 31, yaw_deg=360.0)
    assert abs((p360[-1]["euler_xyz"][2] - p360[0]["euler_xyz"][2]) - 2.0 * math.pi) < 1e-4

    # 1c. Keyhole portal surges monotonically through portal_y=0.0 from negative Y to positive Y
    kh = compute_camera_rig_keyframes("keyhole_portal", 25, start_y=-2.4, end_y=2.2, portal_y=0.0)
    assert kh[0]["loc"][1] < -2.0 and kh[-1]["loc"][1] > 2.0
    assert all(kh[i]["loc"][1] <= kh[i + 1]["loc"][1] + 1e-6 for i in range(len(kh) - 1))

    # 1d. Bullet-time orbit traces constant radius around target
    bt = compute_camera_rig_keyframes("bullet_time_orbit", 25, target=(0.0, 0.0, 1.0), radius=3.0, start_deg=0.0, end_deg=360.0)
    radii = [math.hypot(k["loc"][0], k["loc"][1]) for k in bt]
    assert max(radii) - min(radii) < 1e-4 and abs(radii[0] - 3.0) < 1e-4

    # 1e. FPV spline exhibits non-zero banking roll on curved path
    fpv = compute_camera_rig_keyframes("fpv_spline", 25, bank_strength=0.45)
    assert max(abs(k["roll_rad"]) for k in fpv) > 0.05

    # 2. 14 Patterns, Speed Ramps, Auto-60fps Blender & RIFE, 4-Frame Optical Bridges, and 6-Frame/Beat Review Gate
    pats = load_cinematography_patterns()
    assert len(pats) >= 14
    for p_name in ("bullet_time_freeze_orbit", "keyhole_portal_plunge", "panoramic_360_whip_sweep", "vertigo_dolly_reveal", "fpv_needle_thread"):
        assert p_name in pats

    for ramp in ALLOWED_SPEED_RAMPS:
        ts = sample_speed_ramp_times(ramp, 60, 2.0)
        assert len(ts) == 60 and ts[0] == 0.0 and abs(ts[-1] - 2.0) < 1e-5
        assert all(ts[i] <= ts[i + 1] + 1e-6 for i in range(len(ts) - 1))
    bf = sample_speed_ramp_times("bullet_freeze", 61, 2.0)
    assert (bf[31] - bf[29]) < (bf[2] - bf[0]) * 0.45

    test_seq = np.zeros((10, 64, 48, 3), dtype=np.uint8)
    test_seq[:, 16:48, 12:36] = 220
    for tr in OPTICAL_BRIDGE_TRANSITIONS:
        bh = _apply_optical_bridge_np(test_seq, tr, "head")
        bt_arr = _apply_optical_bridge_np(test_seq, tr, "tail")
        assert not np.array_equal(bh[0], test_seq[0]) and np.array_equal(bh[5], test_seq[5])
        assert not np.array_equal(bt_arr[-1], test_seq[-1]) and np.array_equal(bt_arr[4], test_seq[4])

    # End-to-end validation + auto-60fps slow-mo on blender_native + 6-frame/beat sheet & review_proxy.mp4
    sc_b1 = tmp_path / "b1.py"
    sc_b2 = tmp_path / "b2.py"
    sc_b1.write_text("# mock 3d teacup", encoding="utf-8")
    sc_b2.write_text("# mock 3d window", encoding="utf-8")

    seq_v64 = {
        "title": "v64_true3d_test",
        "pattern": "bullet_time_freeze_orbit",
        "look": "graphic_twilight",
        "beats": [
            {
                "key": "b1_bullet", "shot_size": "MS", "camera_angle": "eye_level", "camera_motion": "bullet_orbit",
                "focal_mm": 35, "engine": "blender_native", "blender_script": str(sc_b1),
                "speed_ramp": "bullet_freeze", "duration_s": 1.2,
                "action": "Camera orbits 110 degrees around real 3D porcelain teacup and frozen amber splash",
            },
            {
                "key": "b2_vertigo", "shot_size": "WS", "camera_angle": "low_angle", "camera_motion": "dolly_zoom",
                "focal_mm": 24, "engine": "blender_native", "blender_script": str(sc_b2),
                "transition_in": "zoom_punch", "duration_s": 1.2,
                "action": "Real 3D arched window holds steady while twilight iron harbor bridge looms behind",
            },
        ],
    }
    assert validate_hero_sequence(seq_v64, strict_antislop=True) == []
    manifest_p = tmp_path / "v64_seq.json"
    manifest_p.write_text(json.dumps(seq_v64), encoding="utf-8")

    bl_fps_seen: dict[str, int] = {}

    def _fake_bl_beat(script_path, out_dir, *, fps=30, out_mp4=None, **kw):
        key = Path(out_mp4).stem
        bl_fps_seen[key] = int(fps)
        n_fr = int(fps) * 2
        col = (210, 150, 70) if key == "b1_bullet" else (40, 110, 160)
        frs = []
        for fi in range(n_fr):
            fr = np.full((128, 72, 3), col, dtype=np.uint8)
            x0 = 8 + (fi * 2) % 40
            fr[20:90, x0 : x0 + 18] = (240, 240, 230)
            frs.append(fr)
        _make_synthetic_mp4(Path(out_mp4), w=72, h=128, fps=int(fps), frames=frs)
        return {"status": "OK", "out_mp4": str(out_mp4)}

    import scripts.blender_worker as bw
    monkeypatch.setattr(bw, "render_blender_beat", _fake_bl_beat)

    res = direct_hero_sequence(manifest_p, tmp_path / "v64_out", run_qa=True)
    assert res["status"] == "OK" and Path(res["out_mp4"]).is_file()
    assert bl_fps_seen["b1_bullet"] == 60 and bl_fps_seen["b2_vertigo"] == 30
    qa = res["qa"]
    assert Path(qa["sheet_beats"]).is_file()
    assert qa.get("review_proxy") and Path(qa["review_proxy"]).is_file()
    # Confirm upgraded 6-column beat contact sheet width (>= 6 tiles wide)
    sw, _sh = Image.open(qa["sheet_beats"]).size
    assert sw >= 6 * 72


def test_v65_graphic_toon_palettes_brushstroke_maps_paper_finish_and_cc0_loader(tmp_path: Path) -> None:
    from scripts.blender_worker import (
        _make_rcp_blender_helpers,
        fetch_polyhaven_cc0_asset,
        generate_brushstroke_maps,
        generate_painted_sky_canvas,
    )
    from scripts.cinema_optics import (
        ART_PRINT_PALETTES,
        apply_painted_canvas_finish,
        get_art_print_palette,
        make_reference_comparison_strip,
    )

    # 1. All 20 locked user-approved visual anchors exist, stay vibrant (non-muddy), and point to pinned references/taste_anchors/*.jpg
    assert len(ART_PRINT_PALETTES) == 20
    assert "nocturnal_watercolor_ochre" not in ART_PRINT_PALETTES
    assert "handmade_diorama" not in ART_PRINT_PALETTES
    for pname in (
        "graphic_twilight_vermilion",
        "risograph_overprint",
        "shin_hanga_indigo_lantern",
        "eyvind_earle_terracotta",
        "wong_kar_wai_rain",
        "bioluminescent_abyss",
        "sumie_ink_mist",
        "stained_glass_jewel",
        "monument_valley_escher",
        "aerochrome_crimson",
        "cloisonne_enamel",
        "architectural_papercut",
        "wet_cyanotype",
        "dichroic_glass",
        "persian_muqarnas_tilework",
        "backlit_alabaster",
        "tiffany_artnouveau_glass",
        "andalusian_lattice_pool",
        "celadon_porcelain_mist",
        "murano_glass_caustics",
    ):
        pal = get_art_print_palette(pname)
        assert float(pal["sat_scale"]) >= 1.03 and float(pal["white_scale"]) >= 0.97
        anchor_file = ROOT / str(pal["anchor_image"])
        assert anchor_file.is_file(), f"Missing pinned visual taste anchor: {anchor_file}"

    # 2. Fast cold-press paper-tooth & jewel shadow-floor print finish preserves vivid highlights & runs fast
    sample_fr = np.full((128, 72, 3), (220, 120, 60), dtype=np.uint8)
    finished = apply_painted_canvas_finish([sample_fr, sample_fr], palette="eyvind_earle_terracotta")
    assert len(finished) == 2 and finished[0].shape == sample_fr.shape
    assert float(finished[0].std()) > 0.5  # paper tooth adds crisp subtle texture
    assert float(finished[0][..., 0].mean()) > 195.0  # never darkens/crushes vivid sunlit tones

    # 3. Mechanical side-by-side Target Anchor comparison strip stitches anchor directly next to renders
    r_stub = tmp_path / "render_stub.png"
    Image.new("RGB", (108, 192), (50, 110, 120)).save(r_stub)
    strip_out = make_reference_comparison_strip(
        [r_stub], "graphic_twilight_vermilion", tmp_path / "compare.png", labels=["v6.5 Render"], tile_h=240
    )
    assert Path(strip_out).is_file()
    cw, ch = Image.open(strip_out).size
    assert cw > 260 and ch > 240  # Target Anchor + Render side by side

    # 4. Seamless flat-bristle brushstroke height/normal maps & painted sky canvas generate cleanly offline
    hp, np_ = generate_brushstroke_maps(tmp_path / "brushes", size=128, seed=7)
    assert hp.is_file() and np_.is_file()
    h_arr = np.array(Image.open(hp))
    n_arr = np.array(Image.open(np_))
    assert h_arr.shape == (128, 128) and float(h_arr.std()) > 10.0
    assert n_arr.shape == (128, 128, 3) and float(n_arr[..., 2].mean()) > 170.0  # tangent-space +Z normal

    sky_p = generate_painted_sky_canvas(
        tmp_path / "sky.png", (0.045, 0.085, 0.155), (0.94, 0.74, 0.48), width=256, height=128
    )
    assert sky_p.is_file() and Image.open(sky_p).size == (256, 128)

    # 5. All new v6.5 Blender helpers are exposed & Blender 4.5 Freestyle thickness_min fix + Toon BSDF are present
    helpers = _make_rcp_blender_helpers(None, work_dir=tmp_path)
    for h_name in ("make_painted_sky_world", "setup_graphic_light_rig", "fetch_polyhaven_cc0", "apply_painterly_reskin"):
        assert h_name in helpers and callable(helpers[h_name])
    bw_src = (ROOT / "scripts" / "blender_worker.py").read_text(encoding="utf-8")
    assert "ShaderNodeBsdfToon" in bw_src and "thickness_min" in bw_src and "Is Camera Ray" in bw_src

    # 6. Poly Haven CC0 loader degrades gracefully (returns None, never crashes) when slug invalid / offline
    assert fetch_polyhaven_cc0_asset("", cache_dir=tmp_path / "cc0") is None
    assert fetch_polyhaven_cc0_asset("nonexistent_slug_xyz_9999", cache_dir=tmp_path / "cc0", timeout_s=1.0) is None

    # 7. assemble_edl(paper_finish=True) runs end-to-end cleanly
    c_in = _make_synthetic_mp4(tmp_path / "c_in.mp4", w=72, h=128, fps=30, frames=[sample_fr] * 24)
    out_pf = tmp_path / "paper_finished.mp4"
    asm_pf = assemble_edl(
        [{"key": "b1", "mp4": str(c_in), "duration_s": 0.7}],
        out_pf, width=72, height=128, paper_finish=True, palette="shin_hanga_indigo_lantern",
    )
    assert out_pf.is_file() and asm_pf["total_duration_s"] >= 0.65

    # 8. Commercial-clean SPDX includes Poly Haven CC0-1.0
    mf = json.loads((ROOT / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    ids = {e["id"] for e in mf["models"]}
    assert "Poly Haven Public API (3D Models & Textures)" in ids and len(mf["models"]) >= 13


def test_v70_host_agnostic_optical_cc0_and_spdx(tmp_path: Path, monkeypatch) -> None:
    import scripts.blender_worker as bw
    import scripts.cinema_worker as cw
    import scripts.hero_director as hd
    import scripts.soundstage as ss

    # 1. Host-agnostic Modal-optional imports & detect_gpu_tier() VRAM routing
    assert cw.detect_gpu_tier(16.0)["tier"] == "t4_16gb"
    assert cw.detect_gpu_tier(16.0)["dtype"] == "float16"
    assert cw.detect_gpu_tier(16.0)["recommended_i2v"] == "i2v_ti2v_5b"
    assert cw.detect_gpu_tier(24.0)["tier"] == "l4_24gb"
    assert cw.detect_gpu_tier(24.0)["offload"] == "model_cpu"
    assert cw.detect_gpu_tier(40.0)["tier"] == "a100_h100"
    assert cw.detect_gpu_tier(40.0)["allow_direct_vram"] is True
    assert cw.detect_gpu_tier(80.0)["tier"] == "a100_h100"

    # 2. v7.0 Blender optical, gobo, bokeh, dynamic-paint, and CC0 helpers + fast-exit deadlock guard
    helpers = bw._make_rcp_blender_helpers(None, work_dir=tmp_path)
    for h_name in (
        "make_thin_film_glass_material",
        "make_gobo_light",
        "add_living_bokeh_particles",
        "add_dynamic_paint_water",
        "fetch_polyhaven_hdri_cc0",
        "fetch_ambientcg_cc0",
        "fetch_smithsonian_cc0",
    ):
        assert h_name in helpers and callable(helpers[h_name])

    cfg_opt = bw.build_cycles_gpu_config(look="optical_nocturne", mode="beauty")
    assert cfg_opt["optical_finish"] is True
    cfg_gt = bw.build_cycles_gpu_config(look="graphic_twilight", mode="beauty")
    assert cfg_gt["optical_finish"] is False
    bw_src = (ROOT / "scripts" / "blender_worker.py").read_text(encoding="utf-8")
    assert "--fast-exit" in bw_src and "os._exit(0)" in bw_src and "Thin Film Thickness" in bw_src

    # 3. Zero-key CC0 fetchers degrade gracefully (None, never crash) on empty/invalid inputs
    assert bw.fetch_polyhaven_hdri_cc0_asset("", cache_dir=tmp_path / "cc0") is None
    assert bw.fetch_ambientcg_cc0_asset("", cache_dir=tmp_path / "cc0") is None
    assert bw.fetch_smithsonian_cc0_asset("", cache_dir=tmp_path / "cc0") is None

    # 4. i2v_ti2v_5b & compute_backend="colab" validation
    ti2v_shot = {"key": "t5b", "mode": "i2v_ti2v_5b", "role": "hero_full", "hero_image": "a.png", "prompt": "translucent lotus bowl"}
    assert cw.validate_shots([ti2v_shot]) == []
    assert cw.resolve_native_720p(ti2v_shot) is True
    assert cw.resolve_steps(ti2v_shot) == 32
    assert cw.resolve_out_fps(ti2v_shot) == 24
    assert cw.resolve_flow_shift({**ti2v_shot, "native_720p": False}) == 3.0
    assert cw.resolve_nag_scale(ti2v_shot) == 0.0
    assert any("hero_image" in e for e in cw.validate_shots([{"key": "bad5b", "mode": "i2v_ti2v_5b", "prompt": "x"}]))

    seq_colab = {
        "title": "colab_test",
        "compute_backend": "colab",
        "look": "optical_nocturne",
        "beats": [
            {"key": "b1", "shot_size": "CU", "camera_angle": "low_angle", "camera_motion": "tilt", "engine": "i2v_ti2v_5b", "duration_s": 2.0, "action": "Light ripples across jade rim", "hero_image": "a.png", "prompt": "Sunlight refracts through celadon bowl"},
            {"key": "b2", "shot_size": "WS", "camera_angle": "eye_level", "camera_motion": "orbit", "engine": "i2v_ttm", "duration_s": 2.5, "action": "Camera orbits 180 degrees around celadon lotus over misty lake", "hero_image": "b.png", "blender_script": "s.py", "prompt": "Morning mist rises over pale indigo water"},
        ],
    }
    assert hd.validate_hero_sequence(seq_colab) == []
    assert any("compute_backend" in e for e in hd.validate_hero_sequence({**seq_colab, "compute_backend": "bogus"}))

    # 5. Host-agnostic soundstage local backend runs score & SFX sequentially without Modal
    tone_wav = _make_tone_wav(tmp_path / "tone.wav", dur_s=1.2, freq=220)
    tone_bytes = tone_wav.read_bytes()
    order: list[str] = []

    def _fake_score(prompt, *, duration=24.0, lyrics="[Instrumental]", seed=42, **kw):
        order.append("score")
        return {"wav_bytes": tone_bytes, "elapsed_s": 0.1}

    def _fake_sfx(cues, **kw):
        order.append("sfx")
        return {"wavs": {c["key"]: tone_bytes for c in cues}, "elapsed_s": 0.1}

    monkeypatch.setattr(ss, "_render_score_impl", _fake_score)
    monkeypatch.setattr(ss, "_render_sfx_batch_impl", _fake_sfx)
    sp = tmp_path / "sound_local.json"
    sp.write_text(json.dumps({
        "total_duration_s": 2.0,
        "score": {"prompt": "warm underwater glass harp and cello", "duration": 4.0},
        "sfx_cues": [{"key": "pulse", "prompt": "soft deep hydrophone water swell", "start_s": 0.2, "dur": 1.0}],
    }), encoding="utf-8")
    res_au = ss.run_soundstage(sp, tmp_path / "au_out", backend="local")
    assert res_au["status"] == "OK" and res_au["backend"] == "local"
    assert order == ["score", "sfx"]
    assert (tmp_path / "au_out" / "master_cinema_audio.wav").is_file()

    order.clear()
    out_iso = tmp_path / "au_iso"
    r_sc = ss.run_soundstage(sp, out_iso, backend="local", stage="score")
    assert r_sc["stage"] == "score" and order == ["score"] and (out_iso / "score_acestep15.wav").is_file()
    r_sx = ss.run_soundstage(sp, out_iso, backend="local", stage="sfx")
    assert r_sx["stage"] == "sfx" and order == ["score", "sfx"] and (out_iso / "sfx_pulse.wav").is_file()
    r_mx = ss.run_soundstage(sp, out_iso, backend="local", stage="mix")
    assert r_mx["stage"] == "mix" and order == ["score", "sfx"] and (out_iso / "master_cinema_audio.wav").is_file()

    # 6. Commercial-clean SPDX manifest includes Wan2.2-TI2V-5B, AmbientCG, and Smithsonian 3D
    mf = json.loads((ROOT / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    ids = {e["id"] for e in mf["models"]}
    assert len(mf["models"]) >= 16
    for req_id in (
        "Wan-AI/Wan2.2-TI2V-5B-Diffusers",
        "AmbientCG Public API v3",
        "Smithsonian 3D Open Access API (3d-api.si.edu)",
    ):
        assert req_id in ids

    # 7. Ponytail audit regression guards:
    #    (a) i2v_ti2v_5b with guide_video_mp4 invalidates SHA-256 when TTM indices change
    g_shot = {**ti2v_shot, "guide_video_mp4": "g.mp4", "tweak_index": 2, "tstrong_index": 6}
    assert cw.shot_sha256(g_shot, ["h1", "h2"]) != cw.shot_sha256({**g_shot, "tstrong_index": 9}, ["h1", "h2"])

    #    (b) Path-traversal guard (_safe_join) rejects escaping paths; render_blender_beat fails fast on missing asset
    try:
        bw._safe_join(tmp_path, "../escape.bin")
        raise AssertionError("Expected ValueError on path traversal")
    except ValueError:
        pass
    dummy_sc = tmp_path / "s.py"
    dummy_sc.write_text("# empty", encoding="utf-8")
    try:
        bw.render_blender_beat(dummy_sc, tmp_path / "bl_miss", assets_paths={"tex": tmp_path / "missing.png"}, backend="local")
        raise AssertionError("Expected FileNotFoundError on missing blender asset")
    except FileNotFoundError:
        pass

    #    (c) cinema_worker look_preset matches cinema_optics.LOOK_PRESETS SSOT for every look
    from scripts.cinema_optics import LOOK_PRESETS
    for lk, spec_lk in LOOK_PRESETS.items():
        got_lk = cw._get_look_preset(lk)
        for k, v in spec_lk.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                assert got_lk[k] == float(v)

    #    (d) assemble_edl forwards local/colab backend into at_beat soundstage resync (never silently calling Modal)
    seen_backends: list[str] = []
    real_run_ss = ss.run_soundstage

    def _spy_run_ss(spec_p, out_d, *, backend="modal", stage="all"):
        seen_backends.append(backend)
        return real_run_ss(spec_p, out_d, backend="local", stage="mix")

    monkeypatch.setattr(ss, "run_soundstage", _spy_run_ss)
    c_vid = _make_synthetic_mp4(tmp_path / "b_aud.mp4", w=64, h=96, fps=30, frames=[np.full((96, 64, 3), 120, dtype=np.uint8)] * 30)
    au_dir = tmp_path / "au_sync"
    au_dir.mkdir()
    (au_dir / "sfx_hit.wav").write_bytes(tone_bytes)
    hd.assemble_edl(
        [{"key": "b1", "mp4": str(c_vid), "duration_s": 0.8}],
        tmp_path / "resynced.mp4",
        width=64,
        height=96,
        soundstage_spec={"sfx_cues": [{"key": "hit", "wav": str(au_dir / "sfx_hit.wav"), "at_beat": "b1", "dur": 0.5}]},
        audio_dir=au_dir,
        backend="colab",
    )
    assert seen_backends == ["local"]


def test_v71_rife_schedule_and_wan_motion_resolvers() -> None:
    import scripts.cinema_worker as cw

    # 1. Native 24 -> 24 bypass has zero fractional warps
    s24 = cw.plan_rife_schedule(49, 24.0, 24)
    assert len(s24) == 49
    assert all(i0 == i1 and frac == 0.0 for i0, i1, frac in s24)

    # 2. 16 -> 30 uses strictly symmetric 2x midpoints (0.0 and 0.5 only -> zero 5-frame pulldown)
    s30 = cw.plan_rife_schedule(33, 16.0, 30)
    assert len(s30) == 65
    assert {round(frac, 4) for _, _, frac in s30} == {0.0, 0.5}

    # 3. 16 -> 60 uses strictly symmetric 4x quarters
    s60 = cw.plan_rife_schedule(17, 16.0, 60)
    assert len(s60) == 65
    assert {round(frac, 4) for _, _, frac in s60} == {0.0, 0.25, 0.5, 0.75}

    # 4. Scheduler, High-Noise LoRA weight (0.75 default), proportional TTM schedule, and TI2V-5B last_image rejection
    a14_fast = {"key": "a", "mode": "i2v_a14b", "hero_image": "h.png", "prompt": "glass tide"}
    assert cw.resolve_scheduler(a14_fast) == "euler"
    assert cw.resolve_high_lora_weight(a14_fast) == 0.75
    assert cw.resolve_scheduler({**a14_fast, "lora_preset": "base_hq"}) == "unipc"
    assert cw.resolve_ttm_indices({"mode": "i2v_ttm", "steps": 18}) == (1, 3)
    assert cw.resolve_ttm_indices({"mode": "i2v_ttm", "steps": 36}) == (2, 6)
    assert cw.shot_sha256(a14_fast, ["h1"]) != cw.shot_sha256({**a14_fast, "high_lora_weight": 0.9}, ["h1"])
    assert cw.shot_sha256(a14_fast, ["h1"]) != cw.shot_sha256({**a14_fast, "scheduler": "unipc"}, ["h1"])
    assert any("last_image" in e for e in cw.validate_shots([
        {"key": "b5", "mode": "i2v_ti2v_5b", "hero_image": "a.png", "last_image": "b.png", "prompt": "x"}
    ]))


def test_v71_director_fps24_and_static_camera_lint() -> None:
    import scripts.hero_director as hd

    seq = {
        "title": "fps24_test",
        "fps": 24,
        "look": "optical_nocturne",
        "beats": [
            {
                "key": "b1", "shot_size": "CU", "camera_angle": "eye_level", "camera_motion": "static",
                "engine": "i2v_a14b", "duration_s": 2.0, "action": "Water drop falls",
                "hero_image": "a.png", "prompt": "Amber petal over dark emerald pool as drop falls.",
            },
            {
                "key": "b2", "shot_size": "WS", "camera_angle": "low_angle", "camera_motion": "orbit",
                "engine": "i2v_ti2v_5b", "blender_script": "orbit.py", "duration_s": 2.5, "action": "Camera orbits 180 degrees across misty sanctuary",
                "hero_image": "b.png", "prompt": "Slow steady orbital reveal across misty sanctuary.",
            },
        ],
    }
    assert hd.validate_hero_sequence(seq) == []
    assert any("fps" in e for e in hd.validate_hero_sequence({**seq, "fps": 25}))
    bad_last = {**seq, "beats": [seq["beats"][0], {**seq["beats"][1], "last_image": "c.png"}]}
    assert any("last_image" in e for e in hd.validate_hero_sequence(bad_last))

    # Universal static-camera prompt lint catches missing camera-lock wording, clears once present
    warns = hd.lint_antislop_prompts(seq)
    assert any("camera_motion='static'" in w for w in warns)
    locked = {**seq, "beats": [{**seq["beats"][0], "prompt": "Locked-off static frame; amber drop falls."}, seq["beats"][1]]}
    assert not any("camera_motion='static'" in w for w in hd.lint_antislop_prompts(locked))


def test_v71_tempo_gate_detects_lurch_freeze_and_cadence(tmp_path: Path) -> None:
    from scripts.tempo_gate import evaluate_hero_video

    rng = np.random.default_rng(123)
    h, w = 240, 144
    # Textured synthetic canvas (high spatial frequency so 2D-FFT phase correlation & Laplacian sharpness are crisp)
    base = rng.integers(35, 220, size=(h + 64, w + 64, 3), dtype=np.uint8)

    # (a) Smooth continuous pan -> zero lurch, zero freeze-snaps, clean PASS
    smooth_frames = [base[i : i + h, i : i + w].copy() for i in range(45)]
    smooth_mp4 = _make_synthetic_mp4(tmp_path / "smooth.mp4", w=w, h=h, fps=30, frames=smooth_frames)
    rep_ok = evaluate_hero_video(smooth_mp4, require_multibeat=False)
    assert rep_ok["verdict"] == "PASS", rep_ok
    assert rep_ok["shots"][0]["freeze_snaps"] == 0
    assert rep_ok["shots"][0]["global_lurch_ratio"] < 2.0

    # (b) Static hold + sudden 15% frame-width recoil jump -> WARN with lurch ratio & timestamp
    recoil_frames = []
    for i in range(45):
        if i < 26:
            ox = 8
        elif i < 32:
            ox = 8 + (i - 25) * 4  # sudden 24px (~16.7% width) snap in 0.20s
        else:
            ox = 32
        f = base[12 : 12 + h, ox : ox + w].copy()
        f[5:15, 5:15] = (i * 11) % 255  # small active element so dead_windows doesn't trip
        recoil_frames.append(f)
    recoil_mp4 = _make_synthetic_mp4(tmp_path / "recoil.mp4", w=w, h=h, fps=30, frames=recoil_frames)
    rep_lurch = evaluate_hero_video(recoil_mp4, require_multibeat=False)
    assert rep_lurch["shots"][0]["global_lurch_ratio"] >= 3.2
    assert rep_lurch["shots"][0]["max_lurch_pct"] >= 3.5
    assert any("lurch/recoil" in m for m in rep_lurch["warnings"])

    # (c) Repeated 1-frame freeze-snaps & 5-frame pulldown cadence -> FAIL on freeze-snaps + WARN on mod-5 stutter
    stutter_frames = []
    pos = 0
    for i in range(50):
        # Every 5th frame holds still (0px step), then jumps +4px next frame
        if i % 5 != 0:
            pos = min(60, pos + 1)
        stutter_frames.append(base[pos : pos + h, pos : pos + w].copy())
    stutter_mp4 = _make_synthetic_mp4(tmp_path / "stutter.mp4", w=w, h=h, fps=30, frames=stutter_frames)
    rep_st = evaluate_hero_video(stutter_mp4, require_multibeat=False)
    assert rep_st["verdict"] == "FAIL"
    assert rep_st["shots"][0]["freeze_snaps"] >= 4
    assert rep_st["shots"][0]["cadence_mod5_ratio"] >= 2.2
    assert any("freeze-snaps" in m for m in rep_st["failures"])
    assert any("pulldown stutter" in m for m in rep_st["warnings"])


def test_v72_hero_spectacle_hard_gate() -> None:
    import scripts.hero_director as hd

    # 1. Pure 2D flat-photo AI sequence (even with valid framing/prompts) MUST be hard-rejected
    flat_2d_only = {
        "title": "flat_skiff_mistake",
        "fps": 24,
        "look": "optical_nocturne",
        "beats": [
            {"key": "b1", "shot_size": "CU", "camera_angle": "eye_level", "camera_motion": "static", "engine": "i2v_ti2v_5b", "duration_s": 2.1, "action": "Lantern sways softly", "hero_image": "a.jpg", "prompt": "Locked-off static frame."},
            {"key": "b2", "shot_size": "WS", "camera_angle": "high_angle", "camera_motion": "dolly_out", "engine": "i2v_a14b", "duration_s": 2.4, "action": "Mist drifts over lake", "hero_image": "b.jpg", "prompt": "Slow pull back across lake."},
        ],
    }
    errs_flat = hd.validate_hero_sequence(flat_2d_only)
    assert any("Hero Spectacle Hard Gate failed" in e for e in errs_flat)

    # 2. Flat 2D AI beat pretending to do bullet_orbit / orbit / flythrough / dolly_zoom MUST be hard-rejected
    for impossible_mot in ("bullet_orbit", "orbit", "flythrough", "dolly_zoom"):
        fake_3d = {
            "title": "fake_3d",
            "look": "optical_nocturne",
            "beats": [
                {"key": "b1", "shot_size": "MS", "camera_angle": "eye_level", "camera_motion": impossible_mot, "engine": "i2v_a14b", "duration_s": 2.0, "action": "Fake orbit", "hero_image": "a.jpg", "prompt": "glass vessel"},
                {"key": "b2", "shot_size": "WS", "camera_angle": "low_angle", "camera_motion": "static", "engine": "i2v_ti2v_5b", "duration_s": 2.0, "action": "Hold", "hero_image": "b.jpg", "prompt": "Locked-off static frame."},
            ],
        }
        errs_fake = hd.validate_hero_sequence(fake_3d)
        assert any("requires real 3D geometry/trajectories" in e for e in errs_fake), f"Missed {impossible_mot}: {errs_fake}"

    # 3. True 3D beat without any hero camera/time spectacle move (just static/dolly_in) MUST be hard-rejected
    boring_3d = {
        "title": "boring_3d",
        "look": "optical_nocturne",
        "beats": [
            {"key": "b1", "shot_size": "CU", "camera_angle": "eye_level", "camera_motion": "static", "engine": "blender_native", "blender_script": "s1.py", "duration_s": 2.0, "action": "Hold on bowl"},
            {"key": "b2", "shot_size": "WS", "camera_angle": "eye_level", "camera_motion": "dolly_in", "engine": "blender_native", "blender_script": "s2.py", "duration_s": 2.0, "action": "Slow drift"},
        ],
    }
    assert any("Hero Spectacle Hard Gate failed" in e for e in hd.validate_hero_sequence(boring_3d))

    # 4. Real 3D bullet-time 360 orbit / keyhole flythrough / 3D-guided orbit PASS cleanly
    true_3d_bullet = {
        "title": "bullet_time_glass_360",
        "pattern": "bullet_time_freeze_orbit",
        "look": "optical_nocturne",
        "beats": [
            {"key": "b1_drop", "shot_size": "CU", "camera_angle": "low_angle", "camera_motion": "dolly_in", "engine": "blender_native", "blender_script": "b1.py", "duration_s": 1.6, "action": "Glass vessel strikes dark pool"},
            {"key": "b2_orbit", "shot_size": "MS", "camera_angle": "eye_level", "camera_motion": "bullet_orbit", "speed_ramp": "bullet_freeze", "engine": "blender_native", "blender_script": "b2.py", "duration_s": 2.6, "action": "Time freezes as camera whips 360 degrees around suspended glass shards and droplets"},
            {"key": "b3_snap", "shot_size": "WS", "camera_angle": "high_angle", "camera_motion": "dolly_zoom", "engine": "blender_native", "blender_script": "b3.py", "duration_s": 2.0, "action": "Time snaps back to full speed as ripples radiate outward"},
        ],
    }
    assert hd.validate_hero_sequence(true_3d_bullet) == []


def test_v80_3d_directed_cinema_clay_depth_vace_hq_and_ltx25(tmp_path: Path) -> None:
    import scripts.blender_worker as bw
    import scripts.cinema_worker as cw
    import scripts.hero_director as hd

    # 1. Auto-calibrated Mist depth prevents close-up white clipping
    s_close, d_close = bw.compute_mist_range_from_distances(1.2, 4.8)
    assert abs(s_close - 1.05) < 1e-4 and abs(d_close - 5.0) < 1e-4
    s_min, d_min = bw.compute_mist_range_from_distances(0.05, 0.1)
    assert s_min == 0.05 and d_min >= 0.5

    # 2. Fast clay_layout Cycles config + keyframe PNG export
    cfg_clay = bw.build_cycles_gpu_config(width=1088, height=1920, samples=48, mode="clay_layout")
    assert cfg_clay["mode"] == "clay_layout" and cfg_clay["samples"] == 16 and cfg_clay["max_bounces"] == 4
    assert cfg_clay["use_compositor"] is False and cfg_clay["use_motion_blur"] is False
    cfg_depth = bw.build_cycles_gpu_config(width=720, height=1280, samples=48, mode="depth_canny")
    assert cfg_depth["samples"] == 8 and cfg_depth["use_denoising"] is False

    fdir = tmp_path / "clay_frames"
    fdir.mkdir()
    for fi in (1, 13, 25):
        Image.new("RGB", (16, 16), (fi * 8, 80, 90)).save(fdir / f"frame_{fi:04d}.png")
    kfs = bw._export_layout_keyframes(fdir, [1, 13, 25], tmp_path / "clay_out", "clay")
    assert set(kfs.keys()) == {"f0", "fmid", "fend"}
    assert all(Path(p).is_file() for p in kfs.values())

    # 3. Upgraded Apache-2.0 vace_depth_style supports un-distilled base_hq (20 steps, CFG=5, NAG=0) & cache invalidation
    v_fast = {"key": "v1", "mode": "vace_depth_style", "control_video_mp4": "d.mp4", "hero_image": "f0.png", "prompt": "glass vessel"}
    v_hq = {**v_fast, "lora_preset": "base_hq"}
    assert cw.validate_shots([v_fast, {**v_hq, "key": "v2"}]) == []
    assert cw.resolve_steps(v_fast) == 6 and cw.resolve_nag_scale(v_fast) == 3.5
    assert cw.resolve_steps(v_hq) == 20 and cw.resolve_nag_scale(v_hq) == 0.0
    assert cw.shot_sha256(v_fast, ["h1", "h2"]) != cw.shot_sha256(v_hq, ["h1", "h2"])

    # 4. LTX-2.5 22B IC-LoRA Layout-To-Render: validation, 8k+1 frame snapping, CLI builder, True-3D hard-gate compliance
    ltx_shot = {"key": "l1", "mode": "ltx25_layout", "role": "hero_full", "control_video_mp4": "clay.mp4", "hero_image": "f0.png", "prompt": "blown glass orbit"}
    assert cw.validate_shots([ltx_shot]) == []
    assert cw.resolve_out_fps(ltx_shot) == 24 and cw.resolve_nag_scale(ltx_shot) == 0.0 and cw.resolve_steps(ltx_shot) == 8
    assert cw.snap_ltx25_frames(72) == 65 and cw.snap_ltx25_frames(65) == 65 and cw.snap_ltx25_frames(10) == 17
    assert any("clay layout" in e for e in cw.validate_shots([{"key": "bad_ltx", "mode": "ltx25_layout", "prompt": "x"}]))

    cmd_40 = cw.build_ltx25_ic_lora_cmd(
        python_exe="/venv/bin/python", prompt="glass hall", clay_video="clay.mp4", hero_frame="f0.png",
        out_mp4="out.mp4", model_dir="/cache/ltx25", lora_path="/cache/ltx25/loras/layout.safetensors",
        extra_keyframes=["fmid.png", "fend.png"], num_frames=72, width=1088, height=1920, fps=24, seed=7, vram_gb=40.0,
    )
    assert "--stage-2-ic-lora" in cmd_40 and "--quantization" in cmd_40 and "fp8-cast" in cmd_40
    assert cmd_40[cmd_40.index("--num-frames") + 1] == "65"
    assert cmd_40.count("--image") == 3
    cmd_80 = cw.build_ltx25_ic_lora_cmd(
        python_exe="/venv/bin/python", prompt="glass hall", clay_video="clay.mp4", hero_frame="f0.png",
        out_mp4="out.mp4", model_dir="/cache/ltx25", lora_path="/cache/ltx25/loras/layout.safetensors",
        num_frames=65, vram_gb=80.0,
    )
    assert "--quantization" not in cmd_80

    # 5. Director 8k+1 frame snapping, True-3D hard-gate compliance, anti-primitive-slop lint, and optional_community_models manifest
    assert hd.smart_frames_for_beat({"engine": "ltx25_layout", "duration_s": 2.2}) % 8 == 1
    seq_ltx = {
        "title": "v8_ltx_proof",
        "fps": 24,
        "look": "optical_nocturne",
        "beats": [
            {"key": "b1_fpv", "shot_size": "WS", "camera_angle": "eye_level", "camera_motion": "flythrough", "engine": "ltx25_layout", "blender_script": "b1.py", "hero_image": "f0.png", "duration_s": 2.2, "action": "FPV dive down arched hall"},
            {"key": "b2_orbit", "shot_size": "MS", "camera_angle": "low_angle", "camera_motion": "bullet_orbit", "engine": "vace_depth_style", "lora_preset": "base_hq", "blender_script": "b2.py", "hero_image": "f1.png", "duration_s": 2.4, "action": "300-degree bullet-time orbit around frozen splash"},
        ],
    }
    assert hd.validate_hero_sequence(seq_ltx) == []
    assert hd.check_blender_primitive_slop("bpy.ops.mesh.primitive_cube_add(size=1)") is not None
    assert hd.check_blender_primitive_slop("bpy.ops.mesh.primitive_plane_add(); RCP_BLENDER['fetch_polyhaven_cc0']('vase')") is None

    mf = json.loads((ROOT / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    assert len(mf["models"]) == 17
    assert "Wan-AI/Wan2.1-VACE-1.3B-diffusers" in {e["id"] for e in mf["models"]}
    opt_ids = {e["id"] for e in mf.get("optional_community_models") or []}
    assert "Lightricks/LTX-2.5" in opt_ids and "Lightricks/LTX-2.5-22b-IC-LoRA-Layout-To-Render" in opt_ids


def test_v81_wangp_t4_and_arclength_fpv_spline():
    """Verify v8.1: constant-speed centripetal fpv_spline + focus_target, WanGP T4 INT8 builders, RAM/VRAM guards, and manifest."""
    import math
    from scripts import blender_worker as bw
    from scripts import cinema_worker as cw

    # 1. Unevenly spaced waypoints (9.3m vs 2.4m) must NOT cause a 10x braking slam or end-of-curve roll jitter
    uneven_pts = [
        (0.0, -11.8, 4.45),
        (-0.92, -4.0, 2.55),
        (0.88, 4.5, 1.75),
        (0.0, 13.8, 2.45),
        (0.0, 16.2, 2.50),
    ]
    kfs = bw.compute_camera_rig_keyframes("fpv_spline", 73, waypoints=uneven_pts, bank_strength=0.48, lens_mm=22.0)
    steps = [
        math.sqrt(sum((kfs[i + 1]["loc"][c] - kfs[i]["loc"][c]) ** 2 for c in range(3)))
        for i in range(len(kfs) - 1)
    ]
    assert max(steps) / min(steps) < 1.08, f"Expected near-constant arc-length speed, got ratio={max(steps)/min(steps):.3f}"
    assert max(abs(k["roll_rad"]) for k in kfs) > 0.05
    # Verify optional focus_target locks aim cleanly onto centerpiece
    kfs_aim = bw.compute_camera_rig_keyframes("fpv_spline", 25, waypoints=uneven_pts, focus_target=(0.0, 22.0, 2.2))
    assert all(k["target"] == (0.0, 22.0, 2.2) for k in kfs_aim)

    # 2. WanGP T4 INT8 ConvRot job & CLI builders (sdpa attention, 8k+1 frame snap, T4 768x1344 vs A100 1088x1920)
    job_t4 = cw.build_wangp_ltx25_job(
        prompt="sunlit stained-glass conservatory", clay_video="clay.mp4", hero_frame="f0.jpg",
        extra_keyframes=["fmid.jpg"], num_frames=72, seed=7, vram_gb=16.0,
    )
    assert job_t4["model_type"] == "ltx2_25_22B_layout_to_render"
    assert job_t4["video_prompt_type"] == "VGI"
    assert job_t4["video_length"] == 65
    assert job_t4["resolution"] == "768x1344"
    # WanGP v22 `ltx2_25_22B_layout_to_render` rejects >1 image_refs entry with [ERROR], so it caps to primary hero_frame
    assert job_t4["image_refs"] == ["f0.jpg"]
    assert job_t4["prompt"].startswith("Match the appearance reference:")

    job_a100 = cw.build_wangp_ltx25_job(
        prompt="Match the appearance reference: crystal dome", clay_video="clay.mp4", hero_frame="f0.jpg",
        num_frames=73, vram_gb=40.0,
    )
    assert job_a100["resolution"] == "1088x1920" and job_a100["video_length"] == 73
    assert job_a100["prompt"].count("Match the appearance reference") == 1

    wcmd = cw.build_wangp_ltx25_cmd(
        python_exe="/usr/bin/python3", wangp_dir="/cache/wangp", settings_json="/tmp/job.json", out_dir="/tmp/out",
    )
    assert "--attention" in wcmd and wcmd[wcmd.index("--attention") + 1] == "sdpa"
    assert "--profile" in wcmd and wcmd[wcmd.index("--profile") + 1] == "4"
    assert "--quantize-transformer" not in wcmd

    # 3. Native ltx_pipelines RAM/VRAM guards (--offload disk when host_ram < 72GB, --tile when vram < 28GB)
    cmd_l4 = cw.build_ltx25_ic_lora_cmd(
        python_exe="/venv/bin/python", prompt="glass hall", clay_video="clay.mp4", hero_frame="f0.png",
        out_mp4="out.mp4", model_dir="/cache/ltx25", lora_path="/cache/ltx25/loras/layout.safetensors",
        vram_gb=24.0, host_ram_gb=50.0,
    )
    assert "--offload" in cmd_l4 and cmd_l4[cmd_l4.index("--offload") + 1] == "disk"
    assert "--tile" in cmd_l4

    # 4. License manifest tracks deepbeepmeep/WanGP as optional community & excludes MiniMax-H3
    mf = json.loads((ROOT / "references" / "license_manifest.json").read_text(encoding="utf-8"))
    opt_ids = {e["id"] for e in mf.get("optional_community_models") or []}
    excl_ids = {e["id"] for e in mf.get("excluded_models") or []}
    assert "deepbeepmeep/WanGP" in opt_ids
    assert "MiniMax-H3" in excl_ids


def test_v82_best_practices_and_ponytail_audit_fixes(tmp_path: Path):
    """Verify v8.2 & Ponytail audit fixes: audio_guide/guidance_phases, ltx25 style_suffix, tag_clay_role, LTX lints, native audio in assemble_edl, and tempo_gate all-black NaN guard."""
    import math
    import subprocess
    import types
    from scripts import blender_worker as bw
    from scripts import cinema_worker as cw
    from scripts import hero_director as hd
    from scripts import tempo_gate as tg

    # 1. WanGP audio_guide (VGIA) + guidance_phases validation/clamping + cache key invalidation
    job_ag = cw.build_wangp_ltx25_job(
        prompt="sunlit atrium", clay_video="c.mp4", hero_frame="f0.jpg",
        audio_guide="score.wav", guidance_phases=3, vram_gb=16.0,
    )
    assert job_ag["video_prompt_type"] == "VGIA" and job_ag["audio_guide"] == "score.wav"
    assert job_ag["guidance_phases"] == 3
    base_ltx = {"key": "l1", "mode": "ltx25_layout", "control_video_mp4": "c.mp4", "hero_image": "f0.jpg", "prompt": "glass dome"}
    assert cw.validate_shots([{**base_ltx, "guidance_phases": 5}]) != []
    assert cw.shot_sha256(base_ltx, ["h1"]) != cw.shot_sha256({**base_ltx, "guidance_phases": 3}, ["h1"])

    # 2. Ponytail Audit Fix: ltx25_layout does NOT get hijacked by default Prussian-slate gouache style_suffix
    assert cw.resolve_style_suffix(base_ltx) == ""
    assert cw.resolve_style_suffix({**base_ltx, "style_suffix": " custom"}) == " custom"
    assert "gouache" in (cw.resolve_style_suffix({"key": "w1", "mode": "i2v_a14b", "prompt": "x"}) or "").lower()

    # 3. Multi-tone figure-ground clay helper (tag_clay_role -> pass_index 0/1/2/3) & 4-spp fast clay_layout
    assert bw.build_cycles_gpu_config(width=544, height=960, samples=4, mode="clay_layout")["samples"] == 4
    helpers = bw._make_rcp_blender_helpers(None)
    dummy = types.SimpleNamespace(pass_index=0)
    assert helpers["tag_clay_role"](dummy, "hero") == 1 and dummy.pass_index == 1
    assert helpers["tag_clay_role"](dummy, "mid") == 2 and dummy.pass_index == 2
    assert helpers["tag_clay_role"](dummy, "bg") == 3 and dummy.pass_index == 3
    try:
        helpers["tag_clay_role"](dummy, "neon")
        raise AssertionError("Expected ValueError for invalid clay role")
    except ValueError:
        pass

    # 4. LTX-2.5 prose & soundscape prompt linter (catches tag soup & missing audio without false positives)
    bad_ltx_spec = {
        "beats": [{
            "key": "b1", "engine": "ltx25_layout", "camera_motion": "orbit",
            "prompt": "glass dome, teal light, marble floor, palm leaves, morning sun, crisp reflections, golden dust",
        }]
    }
    ltx_warns = hd.lint_antislop_prompts(bad_ltx_spec)
    assert any("tag soup" in w for w in ltx_warns)
    assert any("synced audio" in w for w in ltx_warns)
    good_ltx_spec = {
        "beats": [{
            "key": "b1", "engine": "ltx25_layout", "camera_motion": "orbit",
            "prompt": (
                "Medium shot orbiting smoothly around a sunlit glass fountain in an open marble conservatory. "
                "Warm morning light passes through turquoise stained glass onto the stone basin. "
                "Soft fountain water splashes gently in the quiet room."
            ),
        }]
    }
    assert hd.lint_antislop_prompts(good_ltx_spec) == []

    # 5. Ponytail Audit Fix: assemble_edl preserves native beat audio when audio_wav=None
    beat_with_audio = tmp_path / "beat_native_audio.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=128x224:rate=24:duration=0.6",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=0.6",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
            str(beat_with_audio),
        ],
        check=True,
    )
    out_edl = tmp_path / "assembled_native.mp4"
    res_edl = hd.assemble_edl([{"key": "b1", "mp4": str(beat_with_audio)}], out_edl, fps=24, width=128, height=224)
    assert res_edl["has_audio"] is True
    a_probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(out_edl)],
        text=True,
    ).strip()
    assert a_probe == "aac"

    # 6. Ponytail Audit Fix: tempo_gate emits finite 0.0 (not NaN) symmetry_diff_mean on an all-black clip
    all_black = tmp_path / "all_black.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=black:s=128x224:r=24:d=0.4",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(all_black),
        ],
        check=True,
    )
    rep = tg.evaluate_hero_video(all_black, require_multibeat=False)
    assert not math.isnan(rep["visual"]["symmetry_diff_mean"])
    assert rep["visual"]["symmetry_diff_mean"] == 0.0
    assert rep["verdict"] == "FAIL"


def test_v83_directing_playbook_chase_rig_and_physics_guards() -> None:
    import math
    import scripts.blender_worker as bw
    import scripts.hero_director as hd

    # 1. Playbook exists and is non-empty
    pb = ROOT / "references" / "directing_playbook.md"
    assert pb.is_file() and "Walter Murch" in pb.read_text(encoding="utf-8")

    # 2. 15-axis SAT OBB overlap check (clean aligned stack vs planted 4 cm overlap)
    axes_id = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    clean_boxes = [
        {"name": "shard_a", "center": (0.0, 0.0, 0.0), "axes": axes_id, "extents": (0.5, 0.5, 0.5)},
        {"name": "shard_b", "center": (1.001, 0.0, 0.0), "axes": axes_id, "extents": (0.5, 0.5, 0.5)},
    ]
    assert bw.check_obb_overlaps(clean_boxes) == []
    planted_boxes = [
        {"name": "shard_a", "center": (0.0, 0.0, 0.0), "axes": axes_id, "extents": (0.5, 0.5, 0.5)},
        {"name": "shard_b", "center": (0.96, 0.0, 0.0), "axes": axes_id, "extents": (0.5, 0.5, 0.5)},
    ]
    hits = bw.check_obb_overlaps(planted_boxes)
    assert len(hits) == 1 and abs(hits[0]["depth_m"] - 0.04) < 1e-4

    # 3. Rigid-body "natural, not popcorn" trajectory validator
    clean_rb = {
        "pane_1": [(f, (0.0, 0.0, 1.0)) for f in range(1, 17)]
        + [(f, (0.0, (f - 16) * 0.15, max(0.05, 1.0 - 0.02 * (f - 16)))) for f in range(17, 25)],
    }
    ok_rb = bw.validate_rigidbody_trajectory(
        clean_rb, impact_frame=17, impactor_speed=5.0, restitution=0.3, drop_height=1.0, ground_z=0.0, fps=24.0
    )
    assert ok_rb["ok"] is True and ok_rb["first_motion_frame"] == 17

    # Planted pre-impact explosion + popcorn speed
    popcorn_rb = {
        "pane_1": [(1, (0.0, 0.0, 1.0)), (2, (0.0, 1.2, 1.0)), (3, (0.0, 2.4, -0.5))],
    }
    bad_rb = bw.validate_rigidbody_trajectory(
        popcorn_rb, impact_frame=10, impactor_speed=5.0, restitution=0.3, drop_height=1.0, ground_z=0.0, fps=24.0
    )
    assert bad_rb["ok"] is False
    assert any("before impact_frame" in e for e in bad_rb["errors"])
    assert any("Popcorn speed" in e for e in bad_rb["errors"])

    # 4. 6th camera rig: chase_follow tracks moving curved subject with banking & lead look-ahead
    subj_curve = [(math.sin(i * 0.12) * 2.5, i * 0.8, 1.2) for i in range(25)]
    chase_kfs = bw.compute_camera_rig_keyframes(
        "chase_follow", 25, subject_positions=subj_curve, offset_local=(0.4, -1.8, 0.25), bank_strength=0.4
    )
    assert len(chase_kfs) == 25
    assert chase_kfs[-1]["loc"][1] > chase_kfs[0]["loc"][1] + 15.0
    assert any(abs(kf["roll_rad"]) > 0.01 for kf in chase_kfs)

    # 5. 3D Motion Telemetry for Doppler / closest-approach audio sync
    static_cam = [{"frame": i + 1, "loc": (0.0, 0.0, 1.0), "target": (0.0, 1.0, 1.0)} for i in range(21)]
    passby = [((i - 10) * 1.0, 2.0, 1.0) for i in range(21)]
    tel = bw.compute_motion_telemetry(static_cam, passby, fps=24.0)
    assert tel["closest_frame"] == 11 and abs(tel["closest_distance_m"] - 2.0) < 1e-4
    assert tel["frames"][2]["radial_speed_mps"] < 0.0  # approaching
    assert tel["frames"][18]["radial_speed_mps"] > 0.0  # receding
    assert tel["frames"][0]["pan"] < 0.0 and tel["frames"][-1]["pan"] > 0.0

    # 6. hero_director v8.3: chase_follow True-3D gate, optional beat_job/screen_dir, homonym & 180-deg flip lint
    seq = {
        "look": "optical_nocturne",
        "beats": [
            {
                "key": "b1", "shot_size": "MS", "camera_angle": "low_angle", "camera_motion": "chase_follow",
                "engine": "ltx25_layout", "hero_image": "a.png", "blender_script": "bullet.py",
                "duration_s": 2.4, "beat_job": "action", "screen_dir": "left_to_right",
                "action": "Brass round threads wet neon alley",
                "prompt": "Low-angle tracking shot with a smooth crane move and beautiful lighting. Rain hisses on wet glass.",
            },
            {
                "key": "b2", "shot_size": "CU", "camera_angle": "eye_level", "camera_motion": "tilt",
                "engine": "i2v_a14b", "hero_image": "b.png", "duration_s": 2.0,
                "beat_job": "pressure", "screen_dir": "right_to_left",
                "action": "Glass lantern cracks open",
                "prompt": "Warm amber bulb flickers inside rain-beaded lantern glass.",
            },
        ],
    }
    assert hd.validate_hero_sequence(seq) == []
    warns = hd.lint_antislop_prompts(seq)
    assert any("beautiful lighting" in w for w in warns)
    assert any("homonym camera-rig" in w and "crane" in w for w in warns)
    assert any("180-deg screen_dir flip" in w for w in warns)

    # Flat 2D AI claiming chase_follow MUST be rejected; invalid beat_job/screen_dir MUST be rejected
    bad_flat = {**seq, "beats": [{**seq["beats"][0], "engine": "i2v_a14b", "beat_job": "vibes", "screen_dir": "sideways"}, seq["beats"][1]]}
    errs = hd.validate_hero_sequence(bad_flat)
    assert any("chase_follow" in e and "requires real 3D" in e for e in errs)
    assert any("invalid beat_job" in e for e in errs)
    assert any("invalid screen_dir" in e for e in errs)


def test_v84_one_take_bookend_chunked_chain_and_seam_audit(tmp_path: Path) -> None:
    import scripts.cinema_worker as cw
    import scripts.hero_director as hd
    import scripts.tempo_gate as tg

    # 1. WanGP bookend end_frame (TE) + auto Phase-2 spatial tiling (VGI~) for >=145f on 16GB T4
    j_short = cw.build_wangp_ltx25_job(
        prompt="Wet neon rooftop launch.", clay_video="clay.mp4", hero_frame="f0.png",
        num_frames=73, vram_gb=16.0,
    )
    assert j_short["video_prompt_type"] == "VGI" and "image_end" not in j_short

    j_long = cw.build_wangp_ltx25_job(
        prompt="Unbroken skybridge chase.", clay_video="clay.mp4", hero_frame="f0.png",
        end_frame="fend.png", num_frames=169, vram_gb=16.0,
    )
    assert j_long["video_prompt_type"] == "VGI~"
    assert j_long["image_prompt_type"] == "TE" and j_long["image_end"] == "fend.png"
    assert j_long["video_length"] == 169

    # 2. Lightricks official ltx_pipelines.ic_lora auto-enables --chunked (97f window, 25f latent carry) >121f + pins end_frame
    cmd_long = cw.build_ltx25_ic_lora_cmd(
        python_exe="python", prompt="Unbroken chase.", clay_video="clay.mp4", hero_frame="f0.png",
        end_frame="fend.png", out_mp4="out.mp4", model_dir="/m", lora_path="/l.safetensors",
        num_frames=169, vram_gb=40.0,
    )
    assert "--chunked" in cmd_long
    assert "--chunk-carry-frames" in cmd_long and cmd_long[cmd_long.index("--chunk-carry-frames") + 1] == "25"
    assert "fend.png" in cmd_long

    # 3. Single-pass 7s-9s one-take validation + chain_prev_last & seamless_chain validation
    one_take = {
        "title": "one_take_v3",
        "look": "custom",
        "fps": 24,
        "single_take_override": True,
        "beats": [{
            "key": "b1_full", "shot_size": "MS", "camera_angle": "low_angle", "camera_motion": "chase_follow",
            "engine": "ltx25_layout", "hero_image": "f0.png", "end_frame": "fend.png",
            "blender_script": "scene.py", "duration_s": 7.0, "frames": 169,
            "action": "Continuous bullet flight from muzzle through glass skybridge into bronze bell",
            "prompt": "Rainy twilight flight through clear glass into a vaulted bronze bell chamber. Wind roars then chimes.",
        }],
    }
    assert hd.validate_hero_sequence(one_take) == []
    assert hd.smart_frames_for_beat(one_take["beats"][0]) == 169

    chained_seq = {
        "look": "custom",
        "fps": 24,
        "beats": [
            {
                "key": "c1", "shot_size": "MS", "camera_angle": "low_angle", "camera_motion": "chase_follow",
                "engine": "ltx25_layout", "hero_image": "f0.png", "blender_script": "world.py",
                "duration_s": 3.0, "action": "Bullet clears muzzle toward skybridge",
                "prompt": "Rainy twilight launch over wet steel. Muzzle thump swells into wind.",
            },
            {
                "key": "c2", "shot_size": "MS", "camera_angle": "low_angle", "camera_motion": "chase_follow",
                "engine": "ltx25_layout", "hero_image": "chain_prev_last", "transition_in": "seamless_chain",
                "blender_script": "world.py", "duration_s": 3.0, "action": "Bullet punches clear crystal window",
                "prompt": "Spinning brass round shatters clear glass in rain. Crystal crack rings.",
            },
        ],
    }
    assert hd.validate_hero_sequence(chained_seq) == []
    bad_chain0 = {**chained_seq, "beats": [{**chained_seq["beats"][0], "hero_image": "chain_prev_last"}]}
    assert any("chain_prev_last" in e for e in hd.validate_hero_sequence(bad_chain0))

    # 4. Automated seams_audit.png strip generated for multi-beat clips
    fr_a = np.full((128, 72, 3), (40, 90, 140), dtype=np.uint8)
    fr_b = np.full((128, 72, 3), (210, 130, 50), dtype=np.uint8)
    two_beat = _make_synthetic_mp4(tmp_path / "two_beat.mp4", w=72, h=128, fps=24, frames=[fr_a] * 24 + [fr_b] * 24)
    rep = tg.evaluate_hero_video(
        two_beat, out_dir=tmp_path / "qa_seams", beat_boundaries_s=[("b1", 0.0, 1.0), ("b2", 1.0, 2.0)],
        require_multibeat=False,
    )
    assert rep.get("seam_audit_png") and Path(rep["seam_audit_png"]).is_file()
    sw, sh = Image.open(rep["seam_audit_png"]).size
    assert sw >= 6 * 72 and sh >= 128










