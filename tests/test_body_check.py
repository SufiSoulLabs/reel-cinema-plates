"""The body the painter copies: true sizes, joints that people have, weight over the feet."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
pytestmark = pytest.mark.skipif(not os.environ.get("MPFB_DATA"), reason="needs MPFB_DATA")
A = lambda *v: np.array(v, float)
STAND = dict(pel=A(0, 0, .89), pit=0, yaw=0, roll=0, sp=0, tw=0, hp=0, hl=A(.30, -.03, .90), hr=A(-.30, -.03, .90), el=A(.4, 1, 0), er=A(-.4, 1, 0), fl=A(.10, 0, .075, 0, 0),
             fr=A(-.10, 0, .075, 0, 0), kl=A(.1, -1, 0), kr=A(-.1, -1, 0), al=A(.1, -.1, -1), ar=A(-.1, -.1, -1), cl=10, cr=10)


def test_our_body_is_built_like_a_person_with_full_size_hands_and_feet():
    import scripts.body_check as C
    import scripts.posed_figure as F
    odd = C.build(F, "woman")
    assert len(odd) <= 3 and not any(o.startswith(("hand", "foot")) for o in odd), odd


def test_a_plain_stand_passes_and_broken_joints_are_named():
    import scripts.body_check as C
    import scripts.posed_figure as F
    assert C.joints(F, STAND) == [] and C.balance(F, STAND) == 0
    assert any(x.startswith("wrist_l") for x in C.joints(F, {**STAND, "al": A(0, 0, 1)}))
    assert any(x.startswith("toes up_l") for x in C.joints(F, {**STAND, "fl": A(.10, 0, .075, 0, -30)}))


def test_falling_over_and_sliding_feet_are_found():
    import scripts.body_check as C
    import scripts.posed_figure as F
    lean = {**STAND, "pel": A(0, -.45, .75)}
    assert C.balance(F, lean) > .1
    step = {**STAND, "fl": A(.10, -.10, .075, 0, 0)}
    assert any("slid" in x for x in C.moving(F, [STAND, step])) and C.moving(F, [STAND, STAND]) == []


def test_limbs_through_each_other_are_named():
    import scripts.body_check as C
    import scripts.posed_figure as F
    assert C.overlaps(F, STAND) == []
    assert any("chest" in x or "belly" in x for x in C.overlaps(F, {**STAND, "hl": A(.02, .02, 1.10)}))
