"""Is this body built like a person, can its joints do that, and would it stay standing? Checked before anything is painted. numpy only.

    from scripts.body_check import build, joints, balance, moving
    build(F, "woman")                    # measures outside what 95 of 100 real people have
    joints(F, pose)                      # joints bent further than people can
    balance(F, pose)                     # metres the weight lies outside the feet (0 = stands). For a held pose; a leap or a fast spin may be outside
    moving(F, [pose, pose, ...], turns)  # standing feet that slide or sink over a run of frames
    dithers(F, [pose, pose, ...], fps)   # a knee or elbow that changes its mind: bends, opens and bends again within a quarter second

The painter copies a wrong body faithfully, so it has to be right here. Numbers and sources: `references/anatomy/README.md`.
It tells what is unusual, not what is ugly: a chosen oddity is fine, write it down.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

NUMBERS = json.loads((Path(__file__).resolve().parent.parent / "references/anatomy/numbers.json").read_text())
LIMIT = {"knee": 142, "elbow": 150, "thigh forward": 134, "thigh back": 18, "wrist": 60, "toes up": 14, "toes down": 62}      # degrees, women; men a little less
TWIST = 60       # degrees the chest turns against the hips, a golfer's full swing
SLACK = 5        # degrees: the rig's joints are not exactly where a doctor measures


def _own(F: Any) -> np.ndarray:
    return np.array([F.order[k] for k in F.Wm.argmax(1)])


def _body(F: Any) -> np.ndarray:
    return np.array(sorted({i for f in F.keep["body"] for i in f}))


def build(F: Any, who: str = "woman") -> list[str]:
    idx, own = _body(F), _own(F)
    v, own = F.V[idx], own[idx]
    v = v - [0, 0, v[:, 2].min()]
    tall = v[:, 2].max()
    head = v[own == "head"]
    chin = head[head[:, 1] < head[:, 1].min() + .035][:, 2].min()
    trunk = v[[o.split("_")[0] in ("pelvis", "thigh", "spine") for o in own]]
    low = F.V[idx][:, 2].min()
    wide = lambda p, a, b: float(np.ptp(p[(p[:, 2] > a * tall) & (p[:, 2] < b * tall)][:, 0]))
    foot = v[[o in ("foot_l", "ball_l") for o in own]]
    along = (F.H["ball_l"] - F.H["foot_l"]) * [1, 1, 0]
    hand = max(np.linalg.norm(v[own == f"middle_03_{s}"] - (F.H["hand_" + s] - [0, 0, low]), axis=1).max() for s in "lr")
    got = {"head": (tall - chin), "hand": hand, "foot": float(np.ptp(foot @ along / np.linalg.norm(along))), "hips": wide(trunk, .46, .54), "waist": wide(trunk, .59, .62),
           "knee": F.H["calf_l"][2] - low, "head_w": float(np.ptp(head[head[:, 2] > chin + .72 * (tall - chin)][:, 0]))}
    out = []
    for k, x in {**{k: 100 * x / tall for k, x in got.items()}, "heads": tall / got["head"], "hand_head": hand / got["head"], "foot_head": got["foot"] / got["head"]}.items():
        a, lo, mid, hi, b = NUMBERS[who][k]
        if not a <= x <= b:
            out.append(f"{k}: {x:.2f}, real people {a:.2f} to {b:.2f}, middle {mid:.2f}")
    return out


def _deg(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.degrees(np.arccos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1))))


def angles(F: Any, pose: Any) -> dict[str, float]:
    """Degrees from straight for every hinge; the thigh measured from the pelvis, hand and foot from how they rest."""
    R, P = pose if isinstance(pose, tuple) else F.pose(pose)
    H, out = F.H, {}
    for s in ("_l", "_r"):
        thigh, shin = P["calf" + s] - P["thigh" + s], P["foot" + s] - P["calf" + s]
        upper, fore = P["lowerarm" + s] - P["upperarm" + s], P["hand" + s] - P["lowerarm" + s]
        out["knee" + s], out["elbow" + s] = _deg(thigh, shin), _deg(upper, fore)
        x, y, z = R["pelvis"].T @ thigh / np.linalg.norm(thigh)
        out["thigh back" + s] = float(np.degrees(np.arcsin(np.clip(y, -1, 1))))
        out["thigh forward" + s] = float(np.degrees(np.arctan2(-y, -z))) if np.hypot(y, z) > .5 and y < 0 else 0.0
        out["wrist" + s] = _deg(P["middle_01" + s] - P["hand" + s], fore)
        rest = _deg(H["ball" + s] - H["foot" + s], H["calf" + s] - H["foot" + s])
        out["toes down" + s] = _deg(P["ball" + s] - P["foot" + s], -shin) - rest
        out["toes up" + s] = -out["toes down" + s]
    return out


def joints(F: Any, pose: Any) -> list[str]:
    R, _ = pose if isinstance(pose, tuple) else F.pose(pose)
    out = [f"{k}: {x:.0f} degrees, people reach {LIMIT[k[:-2]]}" for k, x in angles(F, pose).items() if x > LIMIT[k[:-2]] + SLACK]
    return out + ([f"hips against chest: {x:.0f} degrees, people reach {TWIST}"] if (x := twist(R)) > TWIST + SLACK else [])


def twist(R: dict) -> float:
    """Degrees the hips are turned against the chest. Hips that are on back to front bend every knee correctly and still swap the two legs."""
    d = R["pelvis"].T @ R["spine_03"]
    return abs(float(np.degrees(np.arctan2(d[1, 0] - d[0, 1], d[0, 0] + d[1, 1]))))


def weight(F: Any, pose: Any) -> np.ndarray:
    """The middle of the body's weight: the middle of its volume, taking flesh as equally dense everywhere."""
    v = F.skin(pose if isinstance(pose, tuple) else F.pose(pose), np.arange(len(F.V)))[0]
    tri = np.array([t for f in F.keep["body"] for t in ([f[0], f[1], f[2]], [f[0], f[2], f[3]] if len(f) > 3 else [f[0], f[1], f[2]])])
    tri = tri[[len(set(t)) == 3 for t in tri]]
    o = v[np.unique(tri)].mean(0)
    a, b, c = (v[tri[:, i]] - o for i in range(3))
    vol = np.einsum("ij,ij->i", a, np.cross(b, c))
    return o + (vol[:, None] * (a + b + c)).sum(0) / vol.sum() / 4


def balance(F: Any, pose: Any, ground: float = .03) -> float | None:
    """How far outside the standing feet the weight lies, in metres. None when no foot is on the ground."""
    pose = pose if isinstance(pose, tuple) else F.pose(pose)
    own = _own(F)
    feet = np.array([i for i in _body(F) if own[i].split("_")[0] in ("foot", "ball")])
    v = F.skin(pose, feet)[0]
    on = v[v[:, 2] < ground][:, :2]
    if not len(on):
        return None
    c = weight(F, pose)[:2]
    way = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    d = np.stack([np.cos(way), np.sin(way)], 1)
    return max(0.0, float((c @ d.T - (on @ d.T).max(0)).max()))


LIMBS = {f"{n} {s}": (f"{a}_{s}", f"{b}_{s}") for s in "lr" for n, a, b in (("upper arm", "upperarm", "lowerarm"), ("forearm", "lowerarm", "hand"), ("hand", "hand", "middle_02"), ("thigh", "thigh", "calf"), ("shin", "calf", "foot"))}
LIMBS |= {"head": ("head", None), "chest": ("spine_02", "neck_01"), "belly": ("pelvis", "spine_02")}


def overlaps(F: Any, pose: Any, deeper: float = .02) -> list[str]:
    """Limbs that pass through each other, in cm deeper than they already are when the body stands at rest (a rod is only roughly a chest).
    Folded flesh and hands resting on the body also press in a little: look at what it names, large, before changing a pose."""
    rest = _pressed(F, ({b: np.eye(3) for b in F.order}, F.H))
    now = _pressed(F, pose if isinstance(pose, tuple) else F.pose(pose))
    return [f"{x} in {y}: {100 * (v - max(0.0, rest[x, y])):.0f} cm" for (x, y), v in now.items() if v - max(0.0, rest[x, y]) > deeper]


def _pressed(F: Any, P: tuple[dict, dict]) -> dict:
    """How deep each pair of limbs is in each other. Each is a rod as thick as its own flesh; neighbours always touch at the joint and are left out."""
    idx, own = _body(F), _own(F)
    own = own[idx]
    group = {"chest": ("spine_02", "spine_03"), "belly": ("pelvis", "spine_01")}
    rods = {}
    for n, (a, b) in LIMBS.items():
        flesh = F.V[idx][np.isin(own, group.get(n, (a,)))]
        start = np.asarray(F.H[a], float)
        end = np.asarray(F.H[b], float) if b else start + 1.4 * (flesh.mean(0) - start)
        d = end - start
        off = flesh - start - np.clip((flesh - start) @ d / (d @ d), 0, 1)[:, None] * d
        put = lambda x: P[1][a] + P[0][a] @ (x - F.H[a])
        rods[n] = put(start), put(end), float(np.percentile(np.linalg.norm(off, axis=1), 50))
    trunk = {"head", "chest", "belly"}
    out = {}
    names = list(rods)
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            same = x[-1] == y[-1] and x not in trunk and y not in trunk
            chain = same and {x[:-2], y[:-2]} in ({"upper arm", "forearm"}, {"forearm", "hand"}, {"thigh", "shin"})
            roots = {x[:-2] if x not in trunk else x, y[:-2] if y not in trunk else y}
            if chain or {x, y} <= trunk or roots in ({"upper arm", "chest"}, {"upper arm", "head"}, {"thigh", "belly"}, {"thigh"}):
                continue
            (a, b, r), (c, d, q) = rods[x], rods[y]
            t = np.linspace(0, 1, 25)[:, None]
            p = a + (b - a) * t
            w = d - c
            gap = np.linalg.norm(p - c - np.clip((p - c) @ w / (w @ w), 0, 1)[:, None] * w, axis=1).min()
            out[x, y] = r + q - gap
    return out


def moving(F: Any, poses: list, turns: list | None = None, slide: float = .02, sink: float = .03) -> list[str]:
    """A foot that stays down must stay put. `turns` are extra 3x3 world turns per frame, as for `block_person`."""
    out, last = [], {}
    for n, p in enumerate(poses):
        P = (p if isinstance(p, tuple) else F.pose(p))[1]
        for s in ("_l", "_r"):
            q = P["ball" + s] if turns is None else P["ball" + s] @ np.asarray(turns[n]).T
            rest = F.H["ball" + s][2]
            if q[2] < rest - sink:
                out.append(f"frame {n}: foot{s} is {rest - q[2]:.2f} m under the ground")
            down = q[2] < rest + .015
            if down and s in last and np.linalg.norm(q[:2] - last[s][:2]) > slide:
                out.append(f"frame {n}: standing foot{s} slid {np.linalg.norm(q[:2] - last[s][:2]):.2f} m")
            last = {**last, s: q} if down else {k: v for k, v in last.items() if k != s}
    return out


def dithers(F: Any, poses: list, fps: float = 24, size: float = 8, within: float = .25) -> list[str]:
    """Knees and elbows that turn back three times within a quarter second, each time by `size` degrees or more.

    Every single pose can be fine and the movement still wrong: where two recordings are joined, a leg may fold, open and fold again. Give it
    poses one even step of WORLD time apart (`fps` of them a second), or a slow-motion passage hides it.
    """
    seen = [angles(F, p) for p in poses]
    return [line for k in seen[0] if k.startswith(("knee", "elbow")) for line in _turns(k, [a[k] for a in seen], fps, size, within)]


def _turns(name: str, v: list[float], fps: float, size: float, within: float) -> list[str]:
    at, top, way = [], 0, 0                     # frames where it turned back; the last extreme; which way it is going
    for i, x in enumerate(v):
        if way == 0:
            if abs(x - v[0]) >= size:
                way, top = (1 if x > v[0] else -1), i
        elif (x - v[top]) * way > 0:
            top = i
        elif (v[top] - x) * way >= size:
            at.append(top)
            way, top = -way, i
    out = []
    for a, c in zip(at, at[2:]):
        if (c - a) / fps <= within + 1e-9 and (not out or a > last):
            out.append(f"{name} turns back three times in {(c - a) / fps:.2f} s, from step {a} to {c}: {', '.join(f'{v[i]:.0f}' for i in at if a <= i <= c)} degrees")
            last = c
    return out
