"""Recorded movement must land on our figure upright, facing the right way, in our sizes."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.mocap import Clip, _between, look, mix

SPINE = [("Hips", None, (0, 90, 0)), ("Spine", "Hips", (0, 10, 0)), ("Spine1", "Spine", (0, 20, 0)), ("Neck", "Spine1", (0, 20, 0)), ("Head", "Neck", (0, 10, 0))]
LIMBS = [(s + n, s + p if p in ("Shoulder", "Arm", "ForeArm", "UpLeg", "Leg", "Foot") else p, tuple(np.array(o) * [k, 1, 1])) for s, k in (("Left", 1), ("Right", -1)) for n, p, o in (
    ("Shoulder", "Spine1", (5, 15, 0)), ("Arm", "Shoulder", (12, 0, 0)), ("ForeArm", "Arm", (28, 0, 0)), ("Hand", "ForeArm", (25, 0, 0)),
    ("UpLeg", "Hips", (9, 0, 0)), ("Leg", "UpLeg", (0, -42, 0)), ("Foot", "Leg", (0, -42, 0)), ("ToeBase", "Foot", (0, -5, 14)))]
JOINTS = SPINE + LIMBS


def _bvh(path, frames):
    """frames: list of (hip xyz, {joint: (z, x, y) degrees})."""
    order, out = [], []

    def walk(name, depth):
        off = next(o for n, _, o in JOINTS if n == name)
        order.append(name)
        out.append(f"{'ROOT' if not depth else 'JOINT'} {name}\n{{\nOFFSET {off[0]} {off[1]} {off[2]}")
        out.append("CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation" if not depth else "CHANNELS 3 Zrotation Xrotation Yrotation")
        kids = [n for n, p, _ in JOINTS if p == name]
        for k in kids:
            walk(k, depth + 1)
        if not kids:
            out.append("End Site\n{\nOFFSET 0 1 0\n}")
        out.append("}")

    walk("Hips", 0)
    rows = [" ".join(map(str, [*hip, *(v for j in order for v in turn.get(j, (0, 0, 0)))])) for hip, turn in frames]
    path.write_text("HIERARCHY\n" + "\n".join(out) + f"\nMOTION\nFrames: {len(rows)}\nFrame Time: 0.5\n" + "\n".join(rows) + "\n")
    return path


def _figure():
    """Half the recorded person's size, arms hanging lower than the recording's T-pose."""
    H, PAR = {}, {}
    def add(n, p, at): H[n], PAR[n] = np.array(at, float), p
    add("pelvis", "root", (0, 0, .45)); add("spine_01", "pelvis", (0, 0, .5)); add("spine_02", "spine_01", (0, 0, .55)); add("spine_03", "spine_02", (0, 0, .6)); add("neck_01", "spine_03", (0, 0, .7)); add("head", "neck_01", (0, 0, .75))
    for s, k in (("l", 1), ("r", -1)):
        for n, p, at in (("clavicle", "spine_03", (.02, 0, .68)), ("upperarm", "clavicle", (.08, 0, .68)), ("lowerarm", "upperarm", (.18, 0, .58)), ("hand", "lowerarm", (.27, 0, .49)),
                         ("thigh", "pelvis", (.045, 0, .45)), ("calf", "thigh", (.045, 0, .24)), ("foot", "calf", (.045, 0, .03)), ("ball", "foot", (.045, -.07, 0))):
            add(f"{n}_{s}", p if p in ("pelvis", "spine_03") else f"{p}_{s}", (at[0] * k, at[1], at[2]))
    return SimpleNamespace(H=H, T={n: v + [0, 0, .05] for n, v in H.items()}, PAR=PAR, order=list(H))


def test_standing_is_upright_faces_us_and_uses_our_size(tmp_path):
    F = _figure()
    _, P = Clip(_bvh(tmp_path / "a.bvh", [((0, 90, 0), {})])).pose(F, 0)
    assert P["head"][2] > P["pelvis"][2] > P["foot_l"][2]
    assert P["ball_l"][1] < P["foot_l"][1]                      # toes toward -y
    assert P["hand_l"][0] > .2 and abs(P["hand_l"][2] - P["upperarm_l"][2]) < 1e-6   # the recording's T-pose, not our hanging arms
    assert np.linalg.norm(P["calf_l"] - P["thigh_l"]) == pytest.approx(.21)
    assert P["pelvis"][2] == pytest.approx(.45)


def test_a_front_kick_goes_forward_and_in_between_times_are_smooth(tmp_path):
    F = _figure()
    clip = Clip(_bvh(tmp_path / "k.bvh", [((0, 90, 0), {}), ((0, 90, 20), {"RightUpLeg": (0, -90, 0)})]))
    end, mid = clip.pose(F, .5)[1], clip.pose(F, .25)[1]
    assert end["foot_r"][1] - end["thigh_r"][1] < -.4 and abs(end["foot_r"][2] - end["thigh_r"][2]) < 1e-6
    assert end["foot_l"][2] < .1
    d = mid["foot_r"] - mid["thigh_r"]
    assert d[1] == pytest.approx(d[2], abs=1e-6)                 # 45 degrees, halfway
    assert end["pelvis"][1] == pytest.approx(-.1)                # 20 recorded cm forward is 10 of ours
    turned = clip.pose(F, .5, heading=90, place=(2, 0))[1]
    assert turned["foot_r"][0] - turned["thigh_r"][0] > .4 and turned["pelvis"][0] == pytest.approx(2.1)


@pytest.mark.parametrize("short", [0, 1e-13, 1e-9, 1e-6, 1e-4, 2e-3])
def test_halfway_between_opposite_turns_is_still_a_turn(short):
    for axis in np.vstack([np.eye(3), [[.6, .48, .64]]]):
        k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
        turn = lambda a: np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k
        full = np.pi - short
        for u in (.25, .5, 1):
            got = _between(np.eye(3), turn(full), u)
            assert np.allclose(got @ got.T, np.eye(3), atol=1e-6)
            assert min(np.abs(got - turn(full * u)).max(), np.abs(got - turn(-full * u)).max()) < 2e-3


def test_broken_files_are_refused(tmp_path):
    p = _bvh(tmp_path / "a.bvh", [((0, 90, 0), {}), ((0, 90, 0), {})])
    p.write_text("\n".join(p.read_text().splitlines()[:-1]))
    with pytest.raises(ValueError, match="cut-off"):
        Clip(p)


def test_mix_takes_one_leg_from_another_clip_and_leaves_the_rest(tmp_path):
    F = _figure()
    stand = Clip(_bvh(tmp_path / "a.bvh", [((0, 90, 0), {})])).pose(F, 0)
    tuck = Clip(_bvh(tmp_path / "b.bvh", [((0, 90, 0), {"LeftUpLeg": (0, -90, 0), "RightUpLeg": (0, -90, 0), "Hips": (0, 0, 90)})])).pose(F, 0)
    P = mix(F, stand, tuck, ("thigh_l",), lift=1.0)[1]
    assert P["foot_l"][1] - P["thigh_l"][1] < -.4                # forward for the body it is now on, though that clip was turned
    assert np.allclose(P["foot_r"], stand[1]["foot_r"] + [0, 0, 1]) and np.allclose(P["hand_r"], stand[1]["hand_r"] + [0, 0, 1])
    half = mix(F, stand, tuck, ("thigh_l",), u=.5)[1]
    assert np.linalg.norm(half["calf_l"] - half["thigh_l"]) == pytest.approx(.21)
    with pytest.raises(ValueError, match="no such bones"):
        mix(F, stand, tuck, ("tail",))


def test_look_turns_the_face_to_the_target_within_reason(tmp_path):
    F = _figure()
    body = Clip(_bvh(tmp_path / "a.bvh", [((0, 90, 0), {})])).pose(F, 0)
    ahead = np.array([0, -1.0, 0])
    at = body[1]["head"] + [1, -1, 0]
    assert np.allclose(look(F, body, at, u=1)[0]["head"] @ ahead, [.7071, -.7071, 0], atol=.02)
    far = look(F, body, body[1]["head"] + [1, .5, 0], u=1, limit=60)[0]["head"] @ ahead
    assert np.degrees(np.arccos(-far[1])) == pytest.approx(60, abs=1)
    assert np.allclose(look(F, body, at)[1]["hand_l"], body[1]["hand_l"])


@pytest.mark.skipif(not os.environ.get("MPFB_DATA"), reason="needs MPFB_DATA")
def test_every_ready_move_plays_on_our_figure_and_stands_on_the_floor():
    import scripts.posed_figure as F
    from scripts.mocap import Move, moves
    names = moves()
    assert len(names) == len(set(names)) >= 45
    for n in names:
        m = Move(n)
        low = []
        for t in np.linspace(0, m.seconds, 4):
            R, P = m.pose(F, t)
            assert all(np.allclose(r @ r.T, np.eye(3), atol=2e-3) for r in R.values()), n
            assert np.isclose(np.linalg.norm(P["calf_l"] - P["foot_l"]), np.linalg.norm(F.H["calf_l"] - F.H["foot_l"]), rtol=1e-2), n
            low.append(min(P["ball_l"][2], P["ball_r"][2]))
        assert min(low) > F.H["ball_l"][2] - .02, n
    R, P = Move("back").pose(F, .4)
    assert P["head"][2] < P["pelvis"][2] + .3                 # half way over


@pytest.mark.skipif(not os.environ.get("MPFB_DATA"), reason="needs MPFB_DATA")
def test_hand_shapes_close_and_mirror():
    import scripts.posed_figure as F
    from scripts.mocap import Move, hands
    body = Move("guard").pose(F, 0)
    far = {}
    for shape in ("open", "loose", "fist", "reach"):
        R, P = hands(F, body, shape=shape)
        assert all(np.allclose(r @ r.T, np.eye(3), atol=2e-3) for r in R.values())
        far[shape] = [np.linalg.norm(P["middle_03_" + s] + R["middle_03_" + s] @ (F.T["middle_03_" + s] - F.H["middle_03_" + s]) - P["hand_" + s]) for s in "lr"]
        assert abs(far[shape][0] - far[shape][1]) < .004, shape
    assert far["open"][0] > far["loose"][0] > far["fist"][0]


def test_a_recording_that_does_not_stand_at_rest_keeps_hips_and_chest_the_right_way_round(tmp_path):
    """ACCAD's files rest with the spine lying flat. The hips came out back to front, so the legs swapped sides where the run met the kick."""
    from scripts.body_check import twist
    F = _figure()
    bent = {"LeftUpLeg": (0, -50, 0), "LeftLeg": (0, 70, 0), "RightLeg": (0, 40, 0), "LeftForeArm": (0, 0, -60), "RightForeArm": (0, 0, 60)}
    path = _bvh(tmp_path / "a.bvh", [((0, 90, 0), bent), ((0, 90, 0), bent)])
    plain, odd = Clip(path), Clip(path)
    rng = np.random.default_rng(3)
    own = np.array([np.linalg.qr(rng.normal(size=(3, 3)))[0] for _ in odd.names])
    own *= np.sign(np.linalg.det(own))[:, None, None]
    own[odd.names.index("hips")] = [[0, -1, 0], [0, 0, 1], [-1, 0, 0]]                       # the same movement, every bone with its own odd idea of "rest"
    odd.turn = odd.turn @ own
    odd.offset = np.array([o if p < 0 else own[p].T @ o for o, p in zip(odd.offset, odd.parent)])
    odd.rest = np.zeros_like(odd.rest)
    for j, p in enumerate(odd.parent):
        odd.rest[j] = 0 if p < 0 else odd.rest[p] + odd.offset[j]
    up = odd.rest[odd.map["neck"]] - odd.rest[odd.map["hips"]]
    assert up[1] < .7 * np.linalg.norm(up)
    (R0, P0), (R1, P1) = plain.pose(F, 0), odd.pose(F, 0)
    assert twist(R1) < 5 and R1["pelvis"][1, 1] > .95                                       # hips face the way the chest does
    for b in ("thigh_l", "thigh_r", "foot_l", "foot_r", "hand_l", "hand_r", "neck_01"):
        assert np.linalg.norm(P0[b] - P1[b]) < .03, b
    turned = {b: R @ np.diag([-1., -1, 1]) if b == "pelvis" else R for b, R in R1.items()}
    assert twist(turned) > 150
