import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent


def test_a_misty_ball_comes_out_solid_and_only_where_it_was_rendered(tmp_path):
    film, out, over = tmp_path / "f.mp4", tmp_path / "o.mp4", tmp_path / "over"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=0x406080:s=96x160:r=24:d=0.25", "-pix_fmt", "yuv420p", str(film)], check=True)
    over.mkdir()
    y, x = np.mgrid[:160, :96]
    ball = (x - 48) ** 2 + (y - 80) ** 2 < 18 ** 2
    rgba = np.zeros((160, 96, 4), "uint8")
    rgba[ball] = (170, 170, 170, 200)
    rgba[ball & (x < 48)] = (70, 70, 70, 200)                # a dark patch gone grey in the mist
    Image.fromarray(rgba, "RGBA").save(over / "frame_0003.png")
    subprocess.run([sys.executable, str(ROOT / "scripts/lay_stretch.py"), str(film), str(over), str(out)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), str(tmp_path / "%d.png")], check=True)
    at = lambda n, px: np.asarray(Image.open(tmp_path / f"{n}.png").convert("RGB"))[80, px].astype(int)
    assert len(list(tmp_path.glob("[0-9].png"))) == 6
    assert at(3, 57).min() > 185 and at(3, 39).max() < 60
    assert abs(at(2, 57) - at(3, 5)).max() < 6               # the other frames, and the rest of this one, are untouched
