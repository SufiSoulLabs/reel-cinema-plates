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
    assert a.keys() == b.keys() == {"Skin", "Hair", "Shirt", "Trousers", "Tunic", "Eyes", "Iris"}
    for k in a:
        assert a[k][1] == b[k][1] and a[k][0].shape == b[k][0].shape and np.isfinite(b[k][0]).all()
        assert max(max(q) for q in a[k][1]) == len(a[k][0]) - 1
    assert len(a["Skin"][0]) > 700                                   # finger detail, not mittens
    assert a["Hair"][0][:, 2].max() > a["Shirt"][0][:, 2].max() > a["Trousers"][0][:, 2].min()


@pytest.mark.skipif(not os.environ.get("MPFB_DATA"), reason="needs MPFB_DATA")
def test_eyes_look_where_they_are_told_and_no_further():
    import scripts.posed_figure as F
    rest = ({b: np.eye(3) for b in F.order}, {k: np.array(v, float) for k, v in F.H.items()})
    at = lambda look: (lambda p: p["Iris"][0].mean(0) - p["Eyes"][0].mean(0))(person(F, rest, look=look))
    ahead, left, behind = at(None), at((2, -5, F.EYE[2])), at((5, 5, F.EYE[2]))
    assert ahead[1] < 0 and abs(ahead[0]) < 1e-3
    assert left[0] > .002 and behind[1] < 0                         # an eye never rolls into the skull


@pytest.mark.skipif(not os.environ.get("MPFB_DATA"), reason="needs MPFB_DATA")
def test_person_has_the_proportions_of_a_real_body():
    """A tube body with a stretched neck went to three painters, and all of them painted a deformed woman."""
    import scripts.posed_figure as F
    parts = person(F, ({b: np.eye(3) for b in F.order}, {k: np.array(v, float) for k, v in F.H.items()}), skirt=.45, bun=True)
    body = np.concatenate([parts[k][0] for k in ("Skin", "Shirt", "Trousers")])
    real = F.V[sorted({i for f in F.keep["body"] for i in f})]
    for z in (1.6, 1.46, 1.34, 1.24, 1.08, .9, .7, .49, .35, .1):
        a, b = (np.ptp(p[abs(p[:, 2] - z) < .02][:, :2], axis=0) for p in (body, real))
        assert np.allclose(a, b, atol=.035), (z, a, b)           # cloth may even out a few centimetres
    assert parts["Hair"][0][:, 2].max() < real[:, 2].max() + .08
    tunic = parts["Tunic"][0]
    hips = tunic[abs(tunic[:, 2] - .85) < .04]
    assert np.ptp(hips[:, 1]) < .8 * np.ptp(hips[:, 0])
