"""The dress stays outside the legs in poses it was not built for, water answers every step, houses are the same every time."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.street import shophouses
from scripts.water import crowns, footfalls, ripples


@pytest.mark.skipif(not os.environ.get("MPFB_DATA"), reason="needs MPFB_DATA")
@pytest.mark.parametrize("move,when", [("kick", .5), ("duck", .5), ("bound", .4)])
def test_no_leg_comes_through_the_skirt(move, when):
    import scripts.posed_figure as F
    from scripts.mocap import Move
    from scripts.skirt import Skirt
    m = Move(move)
    pose = m.pose(F, when * getattr(m, "length", 1.0))
    s = Skirt(F, hem=.62)
    v = s.settle(pose)
    skin, out, _ = s._surface(pose, np.eye(3), 1.0)
    near = ((v[:, None] - skin[None]) ** 2).sum(2)
    who = near.argmin(1)
    depth = ((v - skin[who]) * out[who]).sum(1)[np.sqrt(near.min(1)) < .10]
    assert np.isfinite(v).all() and v[:, 2].min() > 0
    assert (depth < -.008).mean() < .03                              # nearly nothing lies inside her
    grown = np.linalg.norm(np.diff(s.sheet.x, axis=0), axis=2) / np.linalg.norm(np.diff(s.sheet.rest, axis=0), axis=2)
    assert np.percentile(grown, 95) < 1.35 and max(map(max, s.faces())) == len(v) - 1


def test_water_answers_steps_and_calms_down():
    t = np.arange(0, 2, 1 / 24)
    z = .06 + .2 * np.abs(np.sin(np.pi * t))                         # three landings: 0, 1 and 2 s
    hits = footfalls(np.stack([.5 * t, 0 * t, z], 1), t)
    assert any(abs(h[0] - 1) < .12 for h in hits) and footfalls(np.tile([0, 0, .06], (48, 1)), t) == []      # standing still makes no rings
    xy = np.stack(np.meshgrid(np.linspace(-2, 2, 81), np.linspace(-2, 2, 81)), -1)
    one = [(0.0, 0.0, 0.0, 1.0)]
    early, late, gone = (np.abs(ripples(xy, a, one)) for a in (.3, 1.5, 7))
    assert np.abs(ripples(xy, -.1, one)).max() == 0 == gone.max() and .001 < late.max() < early.max() < .02
    far = np.hypot(*xy.T).T > .6
    assert early[far].max() < 1e-4 < late[far].max()                  # the rings travel
    drops = list(crowns(.1, one))
    assert drops == list(crowns(.1, one)) and len(drops) > 30 and not list(crowns(3, one))


def test_street_is_solid_and_repeatable():
    a, b, other = shophouses(-10, 10, seed=1), shophouses(-10, 10, seed=1), shophouses(-10, 10, seed=2)
    assert {"Walls", "Roofs", "Lattice", "Beams"} <= set(a) and all(np.array_equal(a[k][0], b[k][0]) for k in a)
    assert not np.array_equal(a["Walls"][0][:8], other["Walls"][0][:8])
    for v, f, colour, glow in a.values():
        assert np.isfinite(v).all() and max(map(max, f)) == len(v) - 1 and len(colour) == 3
        assert np.abs(v[:, 0]).min() > 4                              # the street itself stays clear
