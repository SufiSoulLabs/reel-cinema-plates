#!/usr/bin/env python3
"""Offline contract, math, license, film emulsion, audio mix, and real-FFmpeg tests ($0.00)."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from scripts.blender_rigs import ALLOWED_RIGS, build_blender_rig_script, eval_rig_camera, normalize_depth_sequence
from scripts.cinema_worker import generate_plates, shot_sha256, validate_shots
from scripts.composite_helpers import (
    extract_contact_strip,
    make_paper_aperture_overlay,
    probe_reel_mp4,
    render_fullbleed_to_frame_morph,
)
from scripts.depth_title import find_perspective_coeffs, render_3d_occluded_title
from scripts.film_emulsion import STOCK_LUTS, apply_film_emulsion
from scripts.soundstage import mix_cinema_soundtrack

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
    assert len(mf["models"]) >= 10
    for m in mf["models"]:
        assert m["commercial_ok"] is True
        assert m["spdx"] in allowed, f"Disallowed SPDX license: {m}"


def test_blender_rigs_script_and_camera_poses() -> None:
    for rig in sorted(ALLOWED_RIGS):
        src = build_blender_rig_script(rig, num_frames=17, width=480, height=832)
        assert "bpy.ops.render.render(animation=True)" in src
        for t in (0.0, 0.5, 1.0):
            pos, right, up, fwd = eval_rig_camera(rig, t)
            assert pos.shape == (3,)
            assert abs(np.linalg.norm(fwd) - 1.0) < 1e-6
            assert abs(np.linalg.norm(right) - 1.0) < 1e-6
            assert abs(np.linalg.norm(up) - 1.0) < 1e-6
            assert abs(float(np.dot(right, fwd))) < 1e-6


def test_normalize_depth_sequence_preserves_midas_contrast(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    for i in range(1, 6):
        grad = np.tile(np.linspace(30, 220, 64, dtype=np.uint8)[:, None], (1, 48))
        Image.fromarray(grad, mode="L").save(raw / f"depth_{i:04d}.png")
    out_mp4 = normalize_depth_sequence(raw, tmp_path / "depth_norm.mp4")
    assert out_mp4.is_file() and out_mp4.stat().st_size > 500
    d1 = np.asarray(Image.open(raw / "depth_norm" / "d_0001.png").convert("L"))
    assert d1.max() > 235 and d1.min() < 30


def test_validate_shots_and_sha256_cache_hit(tmp_path: Path) -> None:
    img = tmp_path / "hero.png"
    Image.new("RGB", (64, 64), (20, 30, 40)).save(img)
    shots = [
        {"key": "hook", "mode": "vace_depth", "rig": "window_dive", "prompt": "Dive through arched window"},
        {"key": "bridge", "mode": "vace_matchcut", "frame_start": str(img), "frame_end": str(img), "prompt": "Match cut"},
        {"key": "hero_a14b", "mode": "i2v_a14b", "hero_image": str(img), "prompt": "27B MoE pour-over steam"},
        {"key": "broll", "mode": "i2v", "hero_image": str(img), "prompt": "5B fallback steam"},
    ]
    assert validate_shots(shots) == []
    assert len(validate_shots([{"key": "bad key!", "mode": "unknown", "prompt": ""}])) >= 3

    manifest = tmp_path / "shots.json"
    manifest.write_text(json.dumps({"shots": [shots[2]]}), encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "hero_a14b.mp4").write_bytes(b"fake-mp4")
    ah = [hashlib.sha256(img.read_bytes()).hexdigest()[:16]]
    (out_dir / "cinema_manifest.json").write_text(json.dumps({"hero_a14b": shot_sha256(shots[2], ah)}), encoding="utf-8")
    res = generate_plates(manifest, out_dir)
    assert res == {"status": "CACHE_HIT", "generated": [], "cached": ["hero_a14b"]}


def test_depth_title_emulsion_soundstage_and_composite_real_ffmpeg(tmp_path: Path) -> None:
    # 1. Identity homography + baked MIT Kodak spectral LUT existence
    pts = [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)]
    c = find_perspective_coeffs(pts, pts)
    assert abs(c[0] - 1.0) < 1e-6 and abs(c[4] - 1.0) < 1e-6
    for lut_p in STOCK_LUTS.values():
        assert lut_p.is_file() and lut_p.stat().st_size > 500_000

    # 2. Real 1080x1920 @ 30fps BT.709 3D occluded title pass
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

    # 3. Soundstage EBU R128 -14 LUFS cinema mixer + Kodak 5219->2383 physical film emulsion finisher!
    f1 = _make_dummy_wav(tmp_path / "f1.wav", freq=220, dur=1.5)
    sc = _make_dummy_wav(tmp_path / "score.wav", freq=330, dur=2.0)
    mix = mix_cinema_soundtrack([(f1, 1.0)], sc, tmp_path / "master.wav", total_duration_s=1.0)
    assert -15.5 <= mix["lufs"] <= -12.5 and mix["true_peak_db"] <= -0.8

    graded = apply_film_emulsion(titled, tmp_path / "graded.mp4", audio_wav=tmp_path / "master.wav", preset="ultrafast")
    ginfo = probe_reel_mp4(graded)
    assert (ginfo["width"], ginfo["height"]) == (1080, 1920)
    assert ginfo["r_frame_rate"] == "30/1" and ginfo["color_space"] == "bt709"

    # 4. Paper aperture + full-bleed-to-framed-plate morph + contact strip
    bg = Image.new("RGBA", (1080, 1920), (247, 243, 234, 255))
    ov = make_paper_aperture_overlay(bg, (78, 306, 796, 558))
    assert np.asarray(ov)[400, 300, 3] == 0 and np.asarray(ov)[100, 100, 3] == 255
    morphed = render_fullbleed_to_frame_morph(
        plate, tmp_path / "morphed.mp4", target_box=(78, 306, 796, 558),
        hold_full_frames=2, morph_frames=4, total_out_frames=10,
    )
    strip = extract_contact_strip(morphed, tmp_path / "morph_strip.png", count=4, cols=2)
    assert strip.is_file() and Image.open(strip).size == (720, 1280)
