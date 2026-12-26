"""Default casting is deliberate, adult and adjustable."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.human_body import hero_shape, load_human

DATA = os.environ.get("MPFB_DATA", "")


@pytest.mark.parametrize("sex", ["female", "male"])
def test_default_cast_is_one_adult_sex_with_symmetric_features(sex):
    s, other = hero_shape(sex), {"female": "-male-", "male": "-female-"}[sex]
    assert not any(other in k or "child" in k or "baby" in k for k in s)
    assert all(s[k.replace("/l-", "/r-")] == v for k, v in s.items() if "/l-" in k)
    plain = hero_shape(sex, features=0)
    assert sum(abs(v) for k, v in plain.items() if not k.startswith("macrodetails/")) == 0


def test_unknown_cast_is_refused():
    with pytest.raises(ValueError):
        hero_shape("robot")


@pytest.mark.skipif(not DATA, reason="set MPFB_DATA to test against the real body files")
@pytest.mark.parametrize("sex,low,high", [("female", 1.6, 1.8), ("male", 1.7, 1.95)])
def test_default_cast_loads_stands_and_rests(sex, low, high):
    rig, groups = load_human(DATA, hero_shape(sex))
    skin = sorted({i for f in groups["skin"] for i in f})
    assert low < np.ptp(rig.v[skin][:, 2]) < high and rig.v[skin][:, 2].min() > -0.01
    assert np.allclose(rig.skin(*rig.solve(), skin), rig.v[skin])
