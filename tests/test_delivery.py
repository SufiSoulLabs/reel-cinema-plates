"""Regression tests for picture/sound continuity from director to delivered MP4 (offline, FFmpeg only)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.blender_worker as bw
import scripts.cinema_worker as cw
import scripts.hero_director as hd
import scripts.soundstage as ss
import scripts.tempo_gate as tg

W, H = 64, 96


def _ltx(key: str, **kw) -> dict:
    return {
        "key": key, "engine": "ltx25_layout", "shot_size": "MS", "camera_angle": "low_angle", "camera_motion": "orbit",
        "hero_image": "f0.png", "blender_script": "world.py", "duration_s": 3.0, "action": f"{key} moves",
        "prompt": "Rain falls on brass. Wind hums.", **kw,
    }


def _clip(path: Path, n: int, *, fps: int = 24, tone: int | None = 440, step: int = 3) -> Path:
    """Grey level encodes the frame number, so any dropped or repeated frame is detectable."""
    raw = b"".join(np.full(W * H * 3, 20 + step * i, np.uint8).tobytes() for i in range(n))
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    if tone:
        cmd += ["-f", "lavfi", "-t", str(n / fps), "-i", f"sine=f={tone}:r=48000", "-c:a", "aac", "-ac", "2"]
    subprocess.run([*cmd, "-c:v", "libx264", "-crf", "1", "-pix_fmt", "yuv420p", str(path)], input=raw, check=True)
    return path


def _levels(path: Path) -> np.ndarray:
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"])
    return np.frombuffer(raw, np.uint8).reshape(-1, W * H * 3 // 2)[:, : W * H].mean(1)


def _pcm(path: Path) -> np.ndarray:
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "8000", "-c:a", "pcm_f32le", "-f", "f32le", "-"])
    return np.frombuffer(raw, np.float32)


def _rms(x: np.ndarray, a: float, b: float) -> float:
    return float(np.sqrt(np.mean(x[int(a * 8000) : int(b * 8000)] ** 2)))


def test_timeline_fps_follows_native_24fps_engines() -> None:
    assert hd.resolve_sequence_fps({"beats": [_ltx("a")]}) == 24
    assert hd.resolve_sequence_fps({"beats": [{"engine": "i2v_a14b"}]}) == 30
    assert hd.resolve_sequence_fps({"fps": 30, "beats": [{"engine": "i2v_ti2v_5b"}]}) == 30
    spec = {"look": "custom", "fps": 30, "single_take_override": True, "beats": [_ltx("a")]}
    assert any("pulldown" in e for e in hd.validate_hero_sequence(spec))
    assert hd.validate_hero_sequence({**spec, "fps": 24}) == []


@pytest.mark.parametrize("dur", [4.0, 5.0, 7.04, 9.0])
def test_ltx_one_take_renders_enough_frames(dur: float) -> None:
    n = hd.smart_frames_for_beat(_ltx("a", duration_s=dur))
    assert n % 8 == 1 and n / 24.0 >= dur


def test_validator_rejects_beats_longer_than_the_engine_can_render() -> None:
    spec = {"look": "custom", "single_take_override": True, "beats": [_ltx("a", duration_s=12.0)]}
    assert any("can only render" in e for e in hd.validate_hero_sequence(spec))


def test_chain_requires_consecutive_ltx_beats() -> None:
    a, b = _ltx("a"), _ltx("b", hero_image="chain_prev_last", transition_in="seamless_chain")
    assert hd.validate_hero_sequence({"look": "custom", "beats": [a, b]}) == []
    for bad in ([{**a, "engine": "blender_native"}, b], [a, {**b, "engine": "vace_depth_style"}]):
        assert any("consecutive ltx25_layout" in e for e in hd.validate_hero_sequence({"look": "custom", "beats": bad}))
    assert any("would jump" in e for e in hd.validate_hero_sequence({"look": "custom", "beats": [{**a, "frames": 121}, b]}))


def test_chain_plan_is_frame_continuous_across_one_world() -> None:
    chain = {"hero_image": "chain_prev_last", "transition_in": "seamless_chain"}
    a, b, c = hd.plan_ltx_chains([_ltx("a"), _ltx("b", **chain), _ltx("c", **chain)])
    assert a["trim_end_s"] == pytest.approx(a["frames"] / 24, abs=1e-5)  # plays to the handed-off frame
    assert b["blender_frame_start"] == a["blender_frame_end"] and c["blender_frame_start"] == b["blender_frame_end"]
    for x in (a, b, c):
        assert x["blender_frame_end"] - x["blender_frame_start"] + 1 == x["frames"]
    assert a["blender_total_frames"] == b["blender_total_frames"] == c["blender_total_frames"] == c["blender_frame_end"]


def test_blender_slices_share_one_num_frames(tmp_path: Path, monkeypatch) -> None:
    script = tmp_path / "world.py"
    script.write_text("pass", encoding="utf-8")
    seen: list[int] = []

    def _fake(_src, chunks, _assets, cfg, **_kw):
        seen.append(cfg["num_frames"])
        return [{"frames": {f: b"x" for f in ch}} for ch in chunks]

    monkeypatch.setattr(bw, "_dispatch_chunks", _fake)
    for s, e in ((1, 97), (97, 193)):
        bw.render_blender_beat(script, tmp_path / str(s), frame_start=s, frame_end=e, total_frames=193)
    assert seen == [193, 193]


def test_seamless_join_keeps_every_frame_length_and_sound(tmp_path: Path) -> None:
    a, b = _clip(tmp_path / "a.mp4", 49), _clip(tmp_path / "b.mp4", 49, tone=880)
    out = tmp_path / "o.mp4"
    hd.assemble_edl([
        {"key": "a", "mp4": str(a), "duration_s": 49 / 24},
        {"key": "b", "mp4": str(b), "duration_s": 48 / 24, "transition_in": "seamless_chain"},
    ], out, fps=24, width=W, height=H)
    lv, src = _levels(out), _levels(a)
    idx = [int(np.abs(src - v).argmin()) for v in lv]
    assert idx == [*range(49), *range(1, 49)]
    x = _pcm(out)
    assert _rms(x, 3.9, 4.0) > 0.04  # sound reaches the final frame


@pytest.mark.parametrize("labelled", [False, True])
@pytest.mark.parametrize("cut", [{}, {"speed_ramp": "whip_accel"}], ids=["plain", "ramp"])
def test_colours_survive_assembly_with_or_without_a_colour_label(tmp_path: Path, labelled: bool, cut: dict) -> None:
    patches, w, h = np.array([(200, 40, 30), (30, 170, 60), (30, 60, 200), (230, 150, 40)]), 128, 96
    frame = np.repeat(np.repeat(patches[None], 32, axis=1), h, axis=0).astype(np.uint8)
    label = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    src, out = tmp_path / "a.mp4", tmp_path / "o.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "24", "-i", "-",
         *(label if labelled else []), "-c:v", "libx264", "-crf", "1", "-pix_fmt", "yuv420p", str(src)],
        input=frame.tobytes() * 30, check=True,
    )
    hd.assemble_edl([{"key": "a", "mp4": str(src), "duration_s": 1.0, **cut}], out, fps=24, width=w, height=h)
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(out), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    got = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)[5]
    for i, want in enumerate(patches):
        assert np.abs(got[20:70, i * 32 + 8 : i * 32 + 24].mean((0, 1)) - want).max() < 6


@pytest.mark.parametrize("second", [{"transition_in": "zoom_punch"}, {"speed": 2.0}, {"speed_ramp": "whip_accel"}])
def test_native_audio_survives_bridges_speed_and_ramps(tmp_path: Path, second: dict) -> None:
    a, b = _clip(tmp_path / "a.mp4", 60), _clip(tmp_path / "b.mp4", 60)
    out = tmp_path / "o.mp4"
    hd.assemble_edl([
        {"key": "a", "mp4": str(a), "duration_s": 1.0}, {"key": "b", "mp4": str(b), "duration_s": 1.0, **second},
    ], out, fps=24, width=W, height=H)
    x = _pcm(out)
    assert _rms(x, 0.1, 0.9) > 0.04 and _rms(x, 1.1, 1.9) > 0.04


def test_audio_impact_stays_on_its_frame_through_a_speed_ramp(tmp_path: Path) -> None:
    n = 72
    levels = [20] * 36 + [220] * (n - 36)  # flash at 1.5s
    raw = b"".join(np.full(W * H * 3, v, np.uint8).tobytes() for v in levels)
    src = tmp_path / "hit.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "24", "-i", "-",
        "-f", "lavfi", "-t", "3", "-i", "aevalsrc='if(gte(t,1.5),0.5*sin(2*PI*600*t),0)':s=48000",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2", str(src),
    ], input=raw, check=True)
    out = tmp_path / "o.mp4"
    hd.assemble_edl([{"key": "a", "mp4": str(src), "duration_s": 3.0, "speed_ramp": "whip_accel"}], out, fps=24, width=W, height=H)
    flash_s = int(np.argmax(_levels(out) > 120)) / 24
    hit_s = int(np.argmax(np.abs(_pcm(out)) > 0.1)) / 8000
    assert abs(flash_s - 1.5) > 0.2  # the ramp really moved it
    assert abs(flash_s - hit_s) < 0.06


def test_short_source_is_reported(tmp_path: Path) -> None:
    src = _clip(tmp_path / "a.mp4", 24, tone=None)
    asm = hd.assemble_edl([{"key": "a", "mp4": str(src), "duration_s": 3.0}], tmp_path / "o.mp4", fps=24, width=W, height=H)
    assert any("too short" in w for w in asm["warnings"])


def test_recut_remixes_soundstage_to_new_length(tmp_path: Path, monkeypatch) -> None:
    src = _clip(tmp_path / "a.mp4", 72, tone=None)
    old = tmp_path / "old.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=d=3:r=48000", str(old)], check=True)
    seen: list[float] = []

    def _fake(spec_p, out_d, **_kw):
        seen.append(json.loads(Path(spec_p).read_text())["total_duration_s"])
        (Path(out_d) / "master_cinema_audio.wav").write_bytes(old.read_bytes())

    monkeypatch.setattr(ss, "run_soundstage", _fake)
    kw = dict(fps=24, width=W, height=H, audio_wav=old, soundstage_spec={"score": {"prompt": "cello"}}, audio_dir=tmp_path / "au")
    hd.assemble_edl([{"key": "a", "mp4": str(src), "duration_s": 3.0}], tmp_path / "o1.mp4", **kw)
    assert seen == []
    hd.assemble_edl([{"key": "a", "mp4": str(src), "duration_s": 2.0}], tmp_path / "o2.mp4", **kw)
    assert seen == [2.0]


def _manifest(tmp_path: Path, **beat) -> Path:
    p = tmp_path / "hero.json"
    p.write_text(json.dumps({"title": "take 1/final", "look": "custom", "single_take_override": True, "compute_backend": "local", "beats": [_ltx("a", **beat)]}))
    return p


def test_preflight_stops_before_any_render(tmp_path: Path, monkeypatch) -> None:
    def _boom(*_a, **_k):
        raise AssertionError("GPU work started")

    monkeypatch.setattr(bw, "render_blender_beat", _boom)
    monkeypatch.setattr(cw, "generate_plates", _boom)
    with pytest.raises(FileNotFoundError, match="nothing was rendered"):
        hd.direct_hero_sequence(_manifest(tmp_path), tmp_path / "out")
    with pytest.raises(ValueError, match="'prompt'"):
        hd.direct_hero_sequence(_manifest(tmp_path, prompt=""), tmp_path / "out")


def test_director_end_to_end_ltx_defaults_and_qa_status(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "f0.png").write_bytes(b"x")
    (tmp_path / "world.py").write_text("pass")
    (tmp_path / "bell.wav").write_bytes(b"RIFF")
    monkeypatch.setattr(bw, "render_blender_beat", lambda *_a, **_k: {})

    def _gen(shots_json, out_dir, **_k):
        for s in json.loads(Path(shots_json).read_text())["shots"]:
            _clip(Path(out_dir) / f"{s['key']}.mp4", s["frames"], step=0)

    monkeypatch.setattr(cw, "generate_plates", _gen)
    res = hd.direct_hero_sequence(_manifest(tmp_path, duration_s=6.0), tmp_path / "out")
    assert res["assembly"]["total_duration_s"] == 6.0 and not res["assembly"]["warnings"]
    assert tg._probe_streams(Path(res["out_mp4"]))["fps"] == 24.0
    assert res["status"] == "QA_FAIL"  # frozen synthetic picture must not be reported as OK
    snd = hd._absolutize_sound_wavs({"sfx_cues": [{"wav": "bell.wav"}]}, tmp_path)
    assert Path(snd["sfx_cues"][0]["wav"]).is_file()
