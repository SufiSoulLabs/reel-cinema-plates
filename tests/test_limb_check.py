"""A painting with an extra leg, or a person in the wrong place, must not pass."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.limb_check import MOVED, check


def _person(legs=(150, 210), arms=((90, 200), (270, 200)), dx=0, hem=250):
    im = Image.new("L", (384, 672))
    d = ImageDraw.Draw(im)
    d.ellipse((155 + dx, 60, 205 + dx, 120), fill=255)
    d.polygon([(150 + dx, 120), (210 + dx, 120), (240 + dx, hem + 80), (120 + dx, hem + 80)], fill=255)
    for x in legs:
        d.line((x + dx, hem, x + dx, 520), fill=255, width=24)
    for x, y in arms:
        d.line((180 + dx, 140, x + dx, y), fill=255, width=18)
    return np.asarray(im)


def test_the_same_body_passes_even_a_little_thicker():
    r = check(_person(), _person(legs=(152, 209)))
    assert r["rows"] == r["columns"] == [] and r["moved"] <= MOVED


def test_a_third_leg_is_found_at_the_shins():
    rows = check(_person(), _person(legs=(130, 180, 230)))["rows"]
    assert rows and all(330 <= a < b <= 540 for a, b in rows)


def test_a_third_arm_is_found():
    r = check(_person(), _person(arms=((90, 200), (270, 200), (290, 120))))
    assert r["rows"] or r["columns"]


def test_a_missing_leg_is_not_an_extra_one_but_a_moved_person_is_seen():
    assert check(_person(), _person(legs=(180,)))["rows"] == []
    assert check(_person(), _person(dx=45))["moved"] > MOVED


def test_an_empty_outline_says_why():
    with pytest.raises(ValueError, match="mark_ttm_mask"):
        check(np.zeros((672, 384), bool), _person())
    with pytest.raises(ValueError, match="no person"):
        check(_person(), np.zeros((672, 384), bool))


def test_overlap_falls_when_cloth_hangs_on_the_other_side():
    left, right = _person().copy(), _person().copy()
    left[120:220, :60] = 255
    right[120:220, -60:] = 255
    assert check(left, left)["overlap"] == 1 and check(left, right)["overlap"] < .8
