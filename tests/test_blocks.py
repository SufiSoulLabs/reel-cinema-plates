"""Blocks animate: the same shapes on every frame, hands real, nothing upside down."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.blocks import capsule, person


def test_capsule_reaches_both_ends_and_is_closed():
    v, f = capsule((0, 0, 0), (0, 0, 1), .1, .2)
    assert v[:, 2].min() == pytest.approx(-.1) and v[:, 2].max() == pytest.approx(1.2)
    assert np.hypot(v[:, 0], v[:, 1]).max() == pytest.approx(.2, abs=2e-3)
    assert max(max(q) for q in f) == len(v) - 1
    assert capsule((0, 0, 0), (0, 0, 1), .1, .2, flat=True)[0][:, 2].max() == pytest.approx(1)      # a hem, not a balloon


@pytest.mark.skipif(not os.environ.get("MPFB_DATA"), reason="needs MPFB_DATA")
def test_person_keeps_its_shape_list_and_has_real_hands():
    import scripts.posed_figure as F
    A = lambda *v: np.array(v, float)
    stand = dict(pel=A(0, 0, .9), pit=0, yaw=0, roll=0, sp=0, tw=0, hp=0, hl=A(.45, -.35, 1.3), hr=A(-.3, 0, .9), el=A(.4, 1, 0), er=A(-.4, 1, 0), fl=A(.1, 0, .075, 0, 0),
                 fr=A(-.1, 0, .075, 0, 0), kl=A(.1, -1, 0), kr=A(-.1, -1, 0), al=A(0, 0, 1), ar=A(0, 0, -1), cl=0, cr=0)
    a, b = person(F, stand, skirt=.45, bun=True), person(F, {**stand, "pel": A(0, .1, .5), "sl": 12}, skirt=.45, bun=True)
    assert a.keys() == b.keys() == {"Skin", "Hair", "Shirt", "Trousers", "Tunic"}
    for k in a:
        assert a[k][1] == b[k][1] and a[k][0].shape == b[k][0].shape and np.isfinite(b[k][0]).all()
        assert max(max(q) for q in a[k][1]) == len(a[k][0]) - 1
    assert len(a["Skin"][0]) > 700                                   # finger detail, not mittens
    assert a["Hair"][0][:, 2].max() > a["Shirt"][0][:, 2].max() > a["Trousers"][0][:, 2].min()
