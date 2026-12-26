"""The picture check judges the picture, not the subject, so unlike pictures must give the same verdict."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.picture_check import check_frames

H, W, N = 384, 216, 48


def _world(kind):
    rng = np.random.default_rng(3)
    big = rng.integers(0, 255, (120, 90, 3), np.uint8) if kind == "speckle" else np.kron(rng.integers(30, 230, (15, 12, 3), np.uint8), np.ones((8, 8, 1), np.uint8))
    im = Image.fromarray(big).resize((W + 200, H + 40), Image.Resampling.NEAREST)
    if kind == "dark":
        im = Image.eval(im, lambda v: v // 3)
    return im


def _film(kind, *, blur=None, flash=None, tint=None, soft_top=False):
    im, out = _world(kind), []
    for i in range(N):
        f = im.crop((i * 3, 5, i * 3 + W, 5 + H))
        if soft_top:
            f.paste(f.crop((0, 0, W, H // 2)).filter(ImageFilter.GaussianBlur(5)), (0, 0))
        if blur and blur[0] <= i <= blur[1]:
            f = f.filter(ImageFilter.GaussianBlur(3))
        a = np.asarray(f).astype(float)
        if flash == i:
            a = a * 0.4
        if tint and i > tint:
            a = a * [1.0, 0.45, 0.3]
        out.append(a.clip(0, 255).astype(np.uint8))
    return np.stack(out)


@pytest.mark.parametrize("kind", ["speckle", "blocks", "dark"])
def test_clean_moving_film_passes(kind):
    f = _film(kind)
    assert check_frames(f, 24, reference=f[0])["ok"]


@pytest.mark.parametrize("kind", ["speckle", "blocks", "dark"])
def test_sudden_smear_is_found_where_it_happens(kind):
    r = check_frames(_film(kind, blur=(20, 27)), 24)["smear"]["ranges"]
    assert len(r) == 1 and abs(r[0][0] - 20) <= 1 and abs(r[0][1] - 27) <= 1


def test_a_steady_soft_background_is_a_look_not_a_fault():
    assert check_frames(_film("blocks", soft_top=True), 24)["smear"]["ranges"] == []


def test_single_odd_frame_is_flicker():
    assert check_frames(_film("blocks", flash=30), 24)["flicker"]["frames"] == [30]


def test_colour_drift_needs_a_reference_and_is_found():
    f = _film("blocks", tint=25)
    assert "palette" not in check_frames(f, 24)
    assert check_frames(f, 24, reference=f[0])["palette"]["ranges"][0][0] in range(24, 29)


def test_too_short_is_an_error():
    with pytest.raises(ValueError):
        check_frames(np.zeros((2, H, W, 3), np.uint8), 24)
