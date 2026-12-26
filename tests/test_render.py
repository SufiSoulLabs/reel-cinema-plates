"""Regression tests for camera rigs, colour, caching and (when `bpy` is installed) real Blender chunk rendering."""
from __future__ import annotations

import importlib.util
import json
import math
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

COLOURS = np.array([(220, 40, 30), (30, 180, 60), (40, 60, 210), (230, 190, 60)], np.uint8)


def _turns(kfs: list[dict]) -> np.ndarray:
    d = np.array([k["target"] if k.get("euler_xyz") else np.subtract(k["target"], k["loc"]) for k in kfs], float)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return np.degrees(np.arccos(np.clip((d[1:] * d[:-1]).sum(1), -1, 1)))


CIRCLE = [(5 * math.cos(t / 20), 5 * math.sin(t / 20), 1.0) for t in range(97)]


@pytest.mark.parametrize("rig,kw", [
    ("pano_360_pan", {}), ("pano_360_pan", {"whip_ease": False}), ("bullet_time_orbit", {}), ("fpv_spline", {}),
    ("fpv_spline", {"waypoints": [(0, 0, 1), (4, 2, 1), (5, 6, 1), (1, 8, 2)]}), ("chase_follow", {"subject_positions": CIRCLE}),
])
def test_rigs_never_kick_between_frames(rig: str, kw: dict) -> None:
    turn = _turns(bw.compute_camera_rig_keyframes(rig, 97, **kw))
    assert np.abs(np.diff(turn)).max() < 0.8  # was 76 (whip pan) and 2.8 (last FPV frame)


def test_whip_pan_still_completes_the_full_turn() -> None:
    k = bw.compute_camera_rig_keyframes("pano_360_pan", 97)
    assert k[0]["euler_xyz"][2] == pytest.approx(0.0) and k[-1]["euler_xyz"][2] == pytest.approx(2 * math.pi)


def test_keyhole_camera_does_not_brake_inside_the_portal() -> None:
    step = np.diff([q["loc"][1] for q in bw.compute_camera_rig_keyframes("keyhole_portal", 97)])
    assert np.abs(np.diff(step)).max() < 0.1 * step.max()


def _swatch(n: int, w: int = 64, h: int = 96) -> bytes:
    fr = np.repeat(np.repeat(COLOURS.reshape(2, 2, 3), h // 2, 0), w // 2, 1)
    return fr.tobytes() * n


def _shown(mp4: Path, w: int = 64, h: int = 96) -> np.ndarray:
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(mp4), "-frames:v", "1", "-vf", f"scale={w}:{h}:in_color_matrix=bt709,format=rgb24",
        "-f", "rawvideo", "-",
    ])
    a = np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(int)
    return a[[h // 4, h // 4, 3 * h // 4, 3 * h // 4], [w // 4, 3 * w // 4, w // 4, 3 * w // 4]]


def _plate(path: Path, n: int = 48, audio: Path | None = None) -> Path:
    subprocess.run(cw.build_plate_encode_cmd(path, 24, audio_src=audio, size="64x96"), input=_swatch(n), check=True)
    return path


def test_colours_survive_plate_encode_and_every_edit_path(tmp_path: Path) -> None:
    src = _plate(tmp_path / "a.mp4")
    assert np.abs(_shown(src) - COLOURS).max() <= 5
    for name, kw in {"cut": {}, "ramp": {"speed_ramp": "impact_slowmo"}}.items():
        out = tmp_path / f"{name}.mp4"
        hd.assemble_edl([{"key": "a", "mp4": str(src), "duration_s": 1.0, **kw}], out, fps=24, width=64, height=96)
        assert np.abs(_shown(out) - COLOURS).max() <= 6, name  # was off by 23 per pass, twice on ramps


def test_colours_survive_blender_png_encode(tmp_path: Path) -> None:
    from PIL import Image

    for i in range(1, 5):
        Image.frombytes("RGB", (64, 96), _swatch(1)).save(tmp_path / f"frame_{i:04d}.png")
    bw._encode_png_seq_to_mp4(tmp_path, "frame_%04d.png", tmp_path / "o.mp4", 24)
    assert np.abs(_shown(tmp_path / "o.mp4") - COLOURS).max() <= 5


def test_short_native_audio_never_cuts_the_picture(tmp_path: Path) -> None:
    wav = tmp_path / "s.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=d=1.7:r=48000", str(wav)], check=True)
    out = _plate(tmp_path / "a.mp4", 48, wav)
    n = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v", "-count_frames", "-show_entries", "stream=nb_read_frames",
        "-of", "csv=p=0", str(out),
    ], text=True)
    assert int(n.strip().strip(",")) == 48


def _ltx_project(tmp_path: Path) -> Path:
    for f in ("f0.png", "clay.mp4"):
        (tmp_path / f).write_bytes(b"x")
    shots = [
        {"key": k, "mode": "ltx25_layout", "prompt": "Rain falls on brass.", "control_video_mp4": "clay.mp4", "frames": 97,
         "hero_image": "f0.png" if k == "a" else "chain_prev_last"} for k in "abc"
    ]
    (tmp_path / "shots.json").write_text(json.dumps({"shots": shots}))
    return tmp_path / "shots.json"


def test_crash_keeps_finished_ltx_beats_and_chain_uses_raw_last_frame(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, bytes | None]] = []
    broken = {"c"}

    def fake(jobs, **_):
        out = {"clips": {}, "last_frames": {}, "timings": {}, "elapsed_s": 1.0}
        for j in jobs:
            calls.append((j["key"], j.get("hero_bytes")))
            if j["key"] in broken:
                raise RuntimeError("CUDA out of memory")
            out["clips"][j["key"]] = b"mp4-" + j["key"].encode()
            out["last_frames"][j["key"]] = b"raw-last-" + j["key"].encode()
        return out

    monkeypatch.setattr(cw, "_run_batch_h100_impl", fake)
    shots = _ltx_project(tmp_path)
    with pytest.raises(RuntimeError, match="out of memory"):
        cw.generate_plates(shots, tmp_path / "o", backend="local")
    assert calls == [("a", b"x"), ("b", b"raw-last-a"), ("c", b"raw-last-b")]

    calls.clear()
    broken.clear()
    res = cw.generate_plates(shots, tmp_path / "o", backend="local")
    assert res["cached"] == ["a", "b"] and res["generated"] == ["c"]
    assert calls == [("c", b"raw-last-b")]


class _FakeModal:
    """A deployed function that exists but whose render fails."""

    class Function:
        calls = 0

        @classmethod
        def from_name(cls, *_):
            return cls()

        def hydrate(self):
            return self

        def remote(self, *_, **__):
            type(self).calls += 1
            raise RuntimeError("render failed")

        starmap = remote


@pytest.mark.parametrize("mod,call", [
    (bw, lambda: bw._dispatch_chunks("", [[1]], {}, {})),
    (ss, lambda: ss._dispatch_score_modal("p", duration=1.0, lyrics="", seed=1)),
    (ss, lambda: ss._dispatch_sfx_modal([])),
])
def test_failed_remote_job_is_not_silently_paid_for_twice(mod, call, monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeModal.Function.calls = 0
    monkeypatch.setattr(mod, "modal", _FakeModal)
    monkeypatch.setattr(mod, "app", object())
    with pytest.raises(RuntimeError, match="render failed"):
        call()
    assert _FakeModal.Function.calls == 1


def test_interrupted_cc0_download_is_retried_not_cached(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    meta = {"gltf": {"1k": {"gltf": {"url": "https://x/m.gltf", "include": {"tex/a.jpg": {"url": "https://x/a.jpg"}}}}}}
    offline = [True]

    def fetch(url: str, **_):
        if "api." in url:
            return json.dumps(meta).encode()
        if url.endswith("a.jpg") and offline[0]:
            raise OSError("dropped")
        return b"data"

    monkeypatch.setattr(bw, "_http_fetch_bytes", fetch)
    assert bw.fetch_polyhaven_cc0_asset("m", cache_dir=tmp_path) is None
    offline[0] = False
    got = bw.fetch_polyhaven_cc0_asset("m", cache_dir=tmp_path)
    assert got is not None and (got.parent / "tex/a.jpg").is_file()


def test_switching_modes_never_serves_another_modes_frames(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(_src, chunks, _assets, cfg, **_):
        return [{"backend": "CPU", "frames": {f: cfg["mode"].encode() for f in ch}} for ch in chunks]

    monkeypatch.setattr(bw, "_dispatch_chunks", fake)
    (tmp_path / "s.py").write_text("pass")
    got = [
        bw.render_blender_beat(tmp_path / "s.py", tmp_path / "o", num_frames=2, mode=m)["status"]
        for m in ("clay_layout", "clay_layout", "depth_canny", "clay_layout")
    ]
    assert got == ["OK", "CACHE_HIT", "OK", "OK"]
    assert (tmp_path / "o/keyframes/clay_f0.png").read_bytes() == b"clay_layout"


@pytest.mark.parametrize("field,bad", [("duration_s", "two"), ("speed", [1]), ("frames", "many"), ("trim_start_s", float("nan"))])
def test_bad_numbers_are_reported_not_crashed_on(field: str, bad: object) -> None:
    errs = hd.validate_hero_sequence({"beats": [{"key": "a", "duration_s": 2.0, field: bad}]})
    assert any(field in e and "must be a number" in e for e in errs)
    assert any("fps" in e for e in hd.validate_hero_sequence({"fps": "fast", "beats": [{"key": "a"}]}))


def test_mismatched_clip_rate_is_flagged(tmp_path: Path) -> None:
    src = _plate(tmp_path / "a.mp4")
    beat = [{"key": "a", "mp4": str(src), "duration_s": 1.0}]
    assert "stutter" in hd.assemble_edl(beat, tmp_path / "o30.mp4", fps=30, width=64, height=96)["warnings"][0]
    assert hd.assemble_edl(beat, tmp_path / "o24.mp4", fps=24, width=64, height=96)["warnings"] == []


BLENDER_CHECK = r'''
import json, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1]); out = Path(sys.argv[2])
import bpy, numpy as np
from PIL import Image
import scripts.blender_worker as B
SCENE = """
import bpy
bpy.ops.mesh.primitive_plane_add(size=14); g = bpy.context.object
bpy.ops.rigidbody.object_add(); g.rigid_body.type = "PASSIVE"
bpy.ops.mesh.primitive_cube_add(size=.8, location=(0, 0, 4)); bpy.ops.rigidbody.object_add()
c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); bpy.context.collection.objects.link(c)
bpy.context.scene.camera = c
RCP_BLENDER["rig_dolly_zoom"](c, target=(0, 0, 1.5), dist_start=9, dist_end=4)
"""
(out / "s.py").write_text(SCENE)
res = {}
for mode in ("clay_layout", "depth_canny"):
    px = {}
    for size in (24, 8):
        d = out / f"{mode}{size}"
        B.render_blender_beat(out / "s.py", d, num_frames=24, chunk_size=size, width=54, height=96, samples=2, mode=mode, fps=24, backend="local")
        px[size] = [np.asarray(Image.open(d / f"frames/frame_{f:04d}.png").convert("L"), float) for f in range(1, 25)]
    res[mode] = max(float(np.abs(a - b).mean()) for a, b in zip(px[24], px[8]))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.frame_end = 169
R = B._make_rcp_blender_helpers(bpy)
mote = R["add_living_bokeh_particles"](count=1)[0]
z = []
for f in (100, 160): sc.frame_set(f); z.append(mote.location.z)
res["mote_rise_late"] = z[1] - z[0]
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam)
R["rig_bullet_time_orbit"](cam, num_frames=97)
worst = 0.0
for f in range(1, 97):
    sc.frame_set(f); a = cam.matrix_world.to_quaternion(); sc.frame_set(f, subframe=0.5)
    worst = max(worst, np.degrees(a.rotation_difference(cam.matrix_world.to_quaternion()).angle))
res["orbit_half_frame_deg"] = float(worst)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.frame_end = 5; sc.render.resolution_x, sc.render.resolution_y = 108, 192
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.location.z = 10
wide = 10 * cam.data.sensor_width / cam.data.lens * 108 / 192  # width of the picture at the pieces, in metres
bits = []
for i in range(6):
    o = bpy.data.objects.new(f"b{i}", None); sc.collection.objects.link(o); bits.append(o)
    for f in range(1, 6):
        o.location.x = wide * 0.1 * (f - 3); o.keyframe_insert("location", frame=f)
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation = "LINEAR"
res["screen_step"] = B._make_rcp_blender_helpers(bpy)["check_screen_motion"](bits)["worst_step"]
print("RESULT" + json.dumps(res), flush=True); os._exit(0)
'''


def test_fast_pieces_are_reported_with_their_frames() -> None:
    def piece(step: float) -> list[tuple[int, float, float]]:
        return [(f, step * max(0, min(f, 20) - 10), 0.5) for f in range(1, 31)]  # still, then moving on frames 11-20, then still

    slow = bw.find_fast_screen_motion({f"p{i}": piece(0.02) for i in range(10)})
    assert slow["ok"] and slow["worst_step"] == 0.02
    fast = bw.find_fast_screen_motion({f"p{i}": piece(0.09) for i in range(10)})
    assert not fast["ok"] and fast["fast_ranges"] == [[11, 20]]
    # a piece that leaves the picture and comes back elsewhere did not "move" across the gap
    gap = [(1, 0.1, 0.5), (2, 0.1, 0.5), (9, 0.9, 0.5), (10, 0.9, 0.5)]
    assert bw.find_fast_screen_motion({f"p{i}": gap for i in range(10)})["ok"]


@pytest.mark.skipif(importlib.util.find_spec("bpy") is None, reason="needs `pip install bpy==4.5.0` (Python 3.11)")
def test_real_blender_chunks_physics_and_motion(tmp_path: Path) -> None:
    raw = subprocess.run(
        [sys.executable, "-c", BLENDER_CHECK, str(ROOT), str(tmp_path)], capture_output=True, text=True, timeout=300,
    ).stdout
    res = json.loads(raw.split("RESULT")[1].splitlines()[0])
    assert res["clay_layout"] < 0.05 and res["depth_canny"] < 0.05  # chunked render == single-chunk render
    assert res["mote_rise_late"] > 0.3
    assert res["orbit_half_frame_deg"] < 6.0
    assert res["screen_step"] == pytest.approx(0.1, abs=0.002)  # a tenth of the picture width per frame
