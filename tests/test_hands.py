"""Hands were once built inside out: `nl` turned the BACK of the hand to the target and curling bent fingers backwards."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
if not os.environ.get("MPFB_DATA"):
    pytest.skip("needs MPFB_DATA", allow_module_level=True)
import scripts.posed_figure as F

A = lambda *v: np.array(v, float)
BASE = dict(pel=A(0, 0, .9), pit=0, yaw=0, roll=0, sp=0, tw=0, hp=0, hl=A(.45, -.35, 1.3), hr=A(-.45, -.35, 1.3), el=A(.4, 1, 0), er=A(-.4, 1, 0),
            fl=A(.1, 0, .075, 0, 0), fr=A(-.1, 0, .075, 0, 0), kl=A(.1, -1, 0), kr=A(-.1, -1, 0), al=A(0, 0, 1), ar=A(0, 0, 1), cl=0, cr=0)


def _tip(R, P, bone):
    return P[bone] + R[bone] @ (F.T[bone] - F.H[bone])


@pytest.mark.parametrize("s", ["l", "r"])
@pytest.mark.parametrize("to", [(0, -1, 0), (1, 0, 0), (-1, 0, 0)])
def test_the_palm_faces_the_target_with_the_thumb_on_the_right_side(s, to):
    R, P = F.pose({**BASE, "n" + s: A(*to)})
    across = P["index_01_" + s] - P["pinky_01_" + s]
    # fingers up, palm toward `to`: a left thumb points along palm x fingers, a right thumb the other way
    want = np.cross(A(*to), A(0, 0, 1)) * (1 if s == "l" else -1)
    assert across @ want > 0.8 * np.linalg.norm(across)
    grip = F.pose({**BASE, "n" + s: A(*to), "c" + s: 25})
    assert (_tip(*grip, "middle_03_" + s) - _tip(R, P, "middle_03_" + s)) @ A(*to) > 0.03      # a fist closes toward the palm


@pytest.mark.parametrize("s", ["l", "r"])
def test_fanning_separates_every_finger(s):
    tips = lambda f: [_tip(*F.pose({**BASE, "s" + s: f}), f"{n}_03_{s}") for n in ("thumb", "index", "middle", "ring", "pinky")]
    gap = lambda t: np.array([np.linalg.norm(a - b) for a, b in zip(t, t[1:])])
    assert (gap(tips(12)) > gap(tips(0)) + 0.004).all()


def test_recorded_hands_get_a_possible_wrist_and_mirror_each_other():
    from scripts.mocap import hands
    stand = dict(pel=np.array([0, 0, .9]), pit=0, yaw=0, roll=0, sp=0, tw=0, hp=0, hl=np.array([.35, -.3, 1.2]), hr=np.array([-.35, -.3, 1.2]), el=np.array([.4, 1, 0]), er=np.array([-.4, 1, 0]),
                 fl=np.array([.1, 0, .075, 0, 0]), fr=np.array([-.1, 0, .075, 0, 0]), kl=np.array([.1, -1, 0]), kr=np.array([-.1, -1, 0]), al=np.array([.2, 1, -1.]), ar=np.array([-.2, 1, -1.]), cl=0, cr=0)
    broken = F.pose(stand)
    for curl in (22, 70):
        R, P = hands(F, broken, curl=curl, limit=40)
        for s in "lr":
            bend = np.degrees(np.arccos(np.clip((np.trace(R["lowerarm_" + s].T @ R["hand_" + s]) - 1) / 2, -1, 1)))
            assert bend < 40.5
        tip = {s: R["hand_" + s].T @ (P["index_03_" + s] - P["hand_" + s]) for s in "lr"}
        thumb = {s: R["hand_" + s].T @ (P["thumb_03_" + s] - P["hand_" + s]) for s in "lr"}
        for a in (tip, thumb):
            assert np.allclose(a["l"] * [-1, 1, 1], a["r"], atol=.012), curl


def test_the_thumb_can_stand_out_beside_an_open_palm():
    """Folded in front of the palm it points at the camera, and the owner saw a hand with no thumb."""
    out = {}
    for t in (0, 28):
        R, P = F.pose({**BASE, "tl": t, "tr": t})
        for s in "lr":
            across = P["index_01_" + s] - P["pinky_01_" + s]
            out[s, t] = (_tip(R, P, "thumb_03_" + s) - P["index_01_" + s]) @ across / np.linalg.norm(across)
    for s in "lr":
        assert out[s, 28] > out[s, 0] + .02
    assert abs(out["l", 28] - out["r", 28]) < .012
