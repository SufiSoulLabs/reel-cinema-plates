"""A close pass lands exactly where it was cut from, and a wrong one is refused."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.close_pass import cut, set_back

BOX = (60, 80, 188, 304)


def _scene(seed: int) -> Image.Image:
    im, rnd = Image.new("RGB", (256, 448), (60, 70, 90)), np.random.default_rng(seed)
    d = ImageDraw.Draw(im)
    for _ in range(60):
        x, y, r = rnd.integers(0, 256), rnd.integers(0, 448), rnd.integers(4, 22)
        d.ellipse((x - r, y - r, x + r, y + r), fill=tuple(int(v) for v in rnd.integers(40, 230, 3)))
    return im.filter(ImageFilter.GaussianBlur(0.8))


def test_shifted_and_tinted_crop_is_put_back_in_place():
    frame = _scene(1)
    crop = cut(frame, BOX)
    moved = Image.fromarray(np.clip(np.roll(np.asarray(crop, np.int16), (18, -12), (0, 1)) + 14, 0, 255).astype(np.uint8))
    out, score = set_back(frame, moved, BOX)
    a, b = np.asarray(frame, float), np.asarray(out, float)
    assert score > 0.7 and np.abs(a - b)[110:270, 90:160].mean() < 6
    keep = np.ones(a.shape[:2], bool)
    keep[BOX[1]:BOX[3], BOX[0]:BOX[2]] = False
    assert (a[keep] == b[keep]).all()


def test_wrong_picture_or_shape_is_refused():
    with pytest.raises(ValueError, match="line up"):
        set_back(_scene(1), cut(_scene(2), BOX), BOX)
    with pytest.raises(ValueError, match="shape"):
        cut(_scene(1), (0, 0, 100, 100))
