"""The review must see a whole run, and the sheet must show every frame."""
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import body_check
from scripts.movement_check import clip, review, sheet


def test_review_names_the_worst_step_of_each_fault_and_counts_them(monkeypatch):
    knees = [10, 150, 170, 20]
    monkeypatch.setattr(body_check, "joints", lambda F, p: [f"knee_l: {p[0]} degrees, people reach 142"] if p[0] > 147 else [])
    monkeypatch.setattr(body_check, "dithers", lambda F, poses, fps: [f"{len(poses)} poses at {fps}"])
    got = review(SimpleNamespace(), [(k, None) for k in knees])
    assert got == ["knee_l: 170 degrees, people reach 142 (worst at step 2, 2 of 4 steps)", "4 poses at 24"]


def _film(path, frames):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size=90x160:rate=24:duration={frames / 24}", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def test_sheet_shows_every_frame_and_refuses_the_wrong_speed(tmp_path):
    from PIL import Image
    slow, real = _film(tmp_path / "slow.mp4", 37), _film(tmp_path / "real.mp4", 12)
    assert sheet(tmp_path / "s.jpg", [slow, real], 2, 9, slow=[4, 1], wide=90) == 8
    assert np.array(Image.open(tmp_path / "s.jpg")).shape[:2] == (328, 752)
    with pytest.raises(ValueError, match="--slow"):
        sheet(tmp_path / "s.jpg", [slow, real], 2, 30, slow=[4, 1])


def test_clip_plays_twice_at_real_speed_then_slowly(tmp_path):
    clip(_film(tmp_path / "slow.mp4", 49), tmp_path / "c.mp4", slow=4)
    n = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(tmp_path / "c.mp4")], capture_output=True, text=True).stdout
    assert int(n) == 2 * (13 + 12) + 49
