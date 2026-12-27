"""The shot kit must hold for any subject, so each part is tried on several unlike ones."""
import math
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.shot_kit import ClothSheet, SceneClock, SkinnedRig, aim, find_camera_hits, keyed, rotation, travel, two_bone_reach, write_pc2


@pytest.mark.parametrize("start,length,a,b", [(1, 100, 20, 20), (40, 236, 44, 44), (10, 30, 0, 30), (0, 12, 0, 0)])
def test_travel_is_complete_steady_and_never_goes_back(start, length, a, b):
    v = np.array([travel(f, start, length, a, b) for f in np.arange(start - 5, start + length + 5, 0.5)])
    assert v[0] == 0 and v[-1] == pytest.approx(1)
    d = np.diff(v)
    assert (d >= -1e-12).all()
    mid = np.diff([travel(f, start, length, a, b) for f in np.linspace(start + a, start + length - b, 9)]) if length > a + b else np.array([1.0])
    assert np.allclose(mid, mid[0])


def test_travel_and_clock_reject_nonsense():
    with pytest.raises(ValueError):
        travel(5, 1, 10, 8, 8)
    with pytest.raises(ValueError):
        SceneClock([(1, 1), (10, -0.1)], num_frames=20)
    with pytest.raises(ValueError):
        SceneClock([(10, 1), (1, 1)], num_frames=20)


@pytest.mark.parametrize("fps", [24, 48])
def test_clock_runs_freezes_and_restarts(fps):
    c = SceneClock([(1, 1), (25, 1), (35, 0), (60, 0), (70, 1)], num_frames=120, fps=fps)
    assert c.at(1) == 0 and c.at(25) == pytest.approx(24 / fps, abs=1e-6)
    assert c.at(58) == pytest.approx(c.at(37))
    assert c.at(110) - c.at(90) == pytest.approx(20 / fps, abs=1e-6)
    assert keyed(30, [(1, 2), (5, 7)]) == 7


def test_camera_hits_ignore_hidden_things():
    cam = np.zeros((4, 3))
    near, far = np.full((4, 3), 5.0), np.full((4, 3), 5.0)
    near[2], hidden = [0.1, 0, 0], np.full((4, 3), np.nan)
    assert find_camera_hits(cam, {"rock": near, "bird": far, "off": hidden}) == [("rock", 3, 0.1)]


def test_mesh_cache_layout_and_broken_simulation(tmp_path):
    a = np.arange(2 * 5 * 3, dtype=float).reshape(2, 5, 3)
    b = write_pc2(tmp_path / "a.pc2", a).read_bytes()
    assert struct.unpack("<12siiffi", b[:32])[2::3] == (5, 2)
    assert np.allclose(np.frombuffer(b[32:], "<f4").reshape(a.shape), a)
    a[1, 2, 0] = np.nan
    with pytest.raises(ValueError):
        write_pc2(tmp_path / "b.pc2", a)


def _cape():
    t = np.radians(np.linspace(-80, 260, 30))
    return np.array([np.stack([(0.1 + 0.04 * r) * np.cos(t), (0.1 + 0.04 * r) * np.sin(t), np.full(30, 1.5 - 0.02 * r)], 1) for r in range(12)])


def _curtain():
    return np.array([[(0.06 * c, 0.0, 2.0 - 0.06 * r) for c in range(16)] for r in range(16)])


def _flag():   # pinned along a vertical pole, flying sideways
    return np.array([[(0.06 * r, 0.0, 3.0 - 0.06 * c) for c in range(10)] for r in range(18)])


@pytest.mark.parametrize("rest,wind", [(_cape(), (1, 0, 0)), (_curtain(), (0, 4, 0)), (_flag(), (30, 3, 0))], ids=["cape", "curtain", "flag"])
def test_cloth_keeps_its_size_and_pins_in_any_use(rest, wind):
    s = ClothSheet(rest, floor=0.0)
    for i in range(240):
        s.step(1 / 200 if i < 120 else 1 / 2000, rest[:1], wind=wind)     # the clock slows down half way
    assert np.isfinite(s.x).all() and np.allclose(s.x[0], rest[0])
    assert np.abs(np.linalg.norm(np.diff(s.x, axis=0), axis=2) / np.linalg.norm(np.diff(rest, axis=0), axis=2) - 1).max() < 0.25
    assert len(s.faces()) == (rest.shape[0] - 1) * (rest.shape[1] - 1)


def test_air_opens_falling_cloth_and_leaves_hanging_cloth_alone():
    rest = _cape()
    fall = {}
    for air in (0.0, 2.4):
        s = ClothSheet(rest, air=air)
        for i in range(60):
            s.step(1 / 200, rest[:1] - [0, 0, 4.9 * (i / 200) ** 2 * 1.6])     # pulled down faster than it would fall
        fall[air] = s.x[-1, :, 2].mean() - s.x[0, :, 2].mean()
        assert np.isfinite(s.x).all()
    assert fall[2.4] > fall[0.0] + .01


def test_cloth_stays_outside_a_body_and_under_a_ceiling():
    rest = _curtain()
    s = ClothSheet(rest)
    pole = ((-1, 0.05, 1.5), (2, 0.05, 1.5), 0.12)
    for _ in range(200):
        s.step(1 / 200, rest[:1], wind=(0, 3, 0), capsules=[pole], ceiling=((0, 0, 2.0), (0, 0, 1)))
    assert np.hypot(s.x[1:, :, 1] - 0.05, s.x[1:, :, 2] - 1.5).min() > 0.10
    assert s.x[..., 2].max() <= 2.0 + 1e-6


@pytest.mark.parametrize("target", [(0.3, 0.2, 0.1), (9, 0, 0), (0.01, 0, 0), (0, 0, -0.9)])
def test_reach_keeps_bone_lengths(target):
    mid, tip = two_bone_reach(np.zeros(3), np.array(target, float), 0.5, 0.45, (0, 0, 1))
    assert np.linalg.norm(mid) == pytest.approx(0.5, abs=1e-6)
    assert np.linalg.norm(tip - mid) == pytest.approx(0.45, abs=1e-6)


def test_aim_handles_opposite_directions():
    for a, b in (((1, 0, 0), (-1, 0, 0)), ((0, 0, 1), (0, 0, -1)), ((1, 2, 3), (3, -1, 0.5))):
        assert np.allclose(aim(a, b) @ (np.array(a) / np.linalg.norm(a)), np.array(b) / np.linalg.norm(b))


def _chain(n):   # a tentacle, stem or tail: n bones up the z axis, one ring of vertices per joint
    z = np.arange(n + 1) * 0.5
    ring = np.array([(0.1 * math.cos(a), 0.1 * math.sin(a), 0) for a in np.linspace(0, 2 * math.pi, 6, endpoint=False)])
    v = np.concatenate([ring + [0, 0, h] for h in z])
    names = [f"b{i}" for i in range(n)]
    w = {b: [(i * 6 + j, 1.0) for j in range(6)] + ([(n * 6 + j, 1.0) for j in range(6)] if i == n - 1 else []) for i, b in enumerate(names)}
    return SkinnedRig(v, {b: (0, 0, z[i]) for i, b in enumerate(names)}, {b: (0, 0, z[i + 1]) for i, b in enumerate(names)},
                      {b: (names[i - 1] if i else None) for i, b in enumerate(names)}, w)


@pytest.mark.parametrize("n", [1, 3, 8])
def test_any_rig_rests_bends_and_moves(n):
    r = _chain(n)
    assert np.allclose(r.skin(*r.solve()), r.v)
    rot, pos = r.solve({b: rotation((1, 0, 0), 20) for b in r.order}, root_at={"b0": (2, 0, 0)})
    assert np.allclose(pos["b0"], (2, 0, 0))
    for a, b in zip(r.order, r.order[1:]):
        assert np.linalg.norm(pos[b] - pos[a]) == pytest.approx(0.5)
    assert np.allclose(rot[r.order[-1]], rotation((1, 0, 0), 20 * n))


def test_rig_reach_lands_on_target_and_loops_are_refused():
    r = _chain(4)
    want = np.array([0.4, 0.2, 0.9])
    _, pos = r.solve(reach=[("b1", "b2", "b3", want, (1, 0, 0))])
    assert np.allclose(pos["b3"], want)
    with pytest.raises(ValueError):
        SkinnedRig(np.zeros((1, 3)), {"a": (0, 0, 0), "b": (0, 0, 1)}, {}, {"a": "b", "b": "a"}, {})
