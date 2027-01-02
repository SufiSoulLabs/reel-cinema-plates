"""A person in plain clothes: a real, correctly proportioned body in flat colours. numpy only, same shapes on every frame, so it animates.

    from scripts.blocks import person
    parts = person(F, pose, skirt=0.45, bun=True)        # {"Skin": (points, faces), "Hair": ..., "Shirt": ..., "Trousers": ..., "Tunic": ...}

Why: the painter copies what it is given. The first version built the body from tubes: head 6 cm too high, no ribcage, waist as deep as it was
wide. Every painter returned real skin on those wrong proportions, and the owner saw it at once. So the body is a real one and only the
clothes are plain: no folds, seams or texture for the painter to copy. `tests/test_blocks.py` compares the widths with the real body.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from scripts.skirt import Skirt

SIDES, CAP = 20, 9
HAND, FOOT = ("hand", "thumb", "index", "middle", "ring", "pinky"), ("foot", "ball")
SKIN, SHIRT, LEGS = ("head", "neck", "lowerarm", *HAND), ("spine", "clavicle", "upperarm"), ("pelvis", "thigh", "calf")


def capsule(a: Any, b: Any, ra: float, rb: float, sides: int = SIDES, flat: bool = False) -> tuple[np.ndarray, list[list[int]]]:
    """A rounded limb from a to b, radius ra to rb. `flat` cuts it straight at b, like the hem of a skirt."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    d = d / (np.linalg.norm(d) + 1e-12)
    x = np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0, 0])
    x = x / np.linalg.norm(x)
    y = np.cross(d, x)
    t = np.linspace(0, np.pi / 2, CAP)
    rows = [(a - d * ra * np.cos(q), ra * np.sin(q) + 1e-4) for q in t] + [(b + d * (0 if flat else rb) * np.cos(q), rb * np.sin(q) + 1e-4) for q in t[::-1]]
    ring = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    v = np.concatenate([p + r * (np.cos(ring)[:, None] * x + np.sin(ring)[:, None] * y) for p, r in rows])
    f = [[i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j] for i in range(len(rows) - 1) for j in range(sides)]
    return v, f


def _join(bits: list[tuple[np.ndarray, list[list[int]]]]) -> tuple[np.ndarray, list[list[int]]]:
    n, faces = 0, []
    for v, f in bits:
        faces += [[i + n for i in q] for q in f]
        n += len(v)
    return np.concatenate([v for v, _ in bits]), faces


def _real(F: Any, pose: tuple[dict, dict], names: tuple[str, ...]) -> tuple[np.ndarray, list[list[int]]]:
    """The faces of the real body that belong to these bones. Each face goes to exactly one bone, so the parts meet without gaps."""
    own = np.array([b.split("_")[0] in names for b in F.order])
    balls = {i for eye in F.keep["eyes"] for f in eye for i in f}
    faces = [f for f in F.keep["body"] if f[0] not in balls and own[F.Wm[list(f)].sum(0).argmax()]]
    idx = np.array(sorted({i for f in faces for i in f}))
    at = {x: j for j, x in enumerate(idx)}
    return F.skin(pose, idx)[0], [[at[i] for i in f] for f in faces]


def _loose(v: np.ndarray, faces: list[list[int]], rounds: int = 150) -> np.ndarray:
    """Cloth over a body, not paint on it: smooth small bumps away without shrinking (Taubin), keep the edges where the next part begins."""
    pairs = np.array([(f[i], f[(i + 1) % len(f)]) for f in faces for i in range(len(f))])
    key, count = np.unique(np.sort(pairs, axis=1), axis=0, return_counts=True)
    free = np.ones(len(v), bool)
    free[key[count == 1].ravel()] = False
    a, b = np.concatenate([key[:, 0], key[:, 1]]), np.concatenate([key[:, 1], key[:, 0]])
    n = np.bincount(a, minlength=len(v))[:, None]
    for _ in range(rounds):
        for push in (.6, -.61):
            mean = np.stack([np.bincount(a, v[b, k], len(v)) for k in range(3)], 1) / n
            v = v + push * free[:, None] * (mean - v)
    return v


def _ease(F: Any, pose: tuple[dict, dict], part: tuple[np.ndarray, list[list[int]]], rest: np.ndarray, room: float, hang: Any, tuck: float = .9) -> tuple[np.ndarray, list[list[int]]]:
    """Cut a garment wider than the body: snug at waist and shoulder, `room` metres of air at hem and cuff, sagging toward `hang` (down, or where the air pushes it)."""
    v, faces = _loose(part[0], part[1], 60), part[1]
    n = np.zeros_like(v)
    for f in faces:
        q = v[f]
        k = np.cross(q[2] - q[0], q[-1] - q[1])
        n[f] += k
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    wide, low, high = np.abs(rest[:, 0]), rest[:, 2].min(), rest[:, 2].max()
    down = np.clip((high - rest[:, 2]) / (high - low), 0, 1)
    sleeve = np.clip((wide - F.H["upperarm_l"][0]) / (wide.max() - F.H["upperarm_l"][0] + 1e-9), 0, 1) if wide.max() > F.H["upperarm_l"][0] * 1.3 else np.zeros(len(v))
    body_ = .10 + tuck * down * np.clip(1 - 4 * sleeve, 0, 1)
    give = room * np.maximum(body_, .10 + .90 * sleeve)
    h = np.asarray(hang, float)
    under = np.clip(n @ (h / (np.linalg.norm(h) + 1e-9)), 0, 1)
    return v + n * (give * (.55 + .9 * under))[:, None], faces


def band(F: Any, pose: Any, low: float, high: float, room: float = .012) -> tuple[np.ndarray, list[list[int]]]:
    """A belt, sash or waistband: the real body between two heights (metres, on the standing figure), lifted off the skin."""
    own = [b.split("_")[0] in ("pelvis", "spine", "thigh") for b in F.order]
    faces = [f for f in F.keep["body"] if low < F.V[list(f)][:, 2].mean() < high and own[F.Wm[list(f)].sum(0).argmax()]]
    idx = np.array(sorted({i for f in faces for i in f}))
    at = {x: j for j, x in enumerate(idx)}
    v = F.skin(pose, idx)[0]
    mid = pose[1]["spine_01"]
    up = pose[0]["spine_01"][:, 2]
    out = v - mid
    out = out - (out @ up)[:, None] * up
    return v + room * out / (np.linalg.norm(out, axis=1, keepdims=True) + 1e-9), [[at[i] for i in f] for f in faces]


def _eyes(F: Any, pose: tuple[dict, dict], look: Any, limit: float = 28.0) -> dict[str, tuple[np.ndarray, list[list[int]]]]:
    """White eyeballs and a dark iris turned toward `look`. Blank balls left the painter to guess the gaze, and it guessed badly."""
    R, P = pose
    ahead = R["head"] @ np.array([0, -1.0, 0])
    whites, iris = [], []
    for eye in F.keep["eyes"]:
        idx = np.array(sorted({i for f in eye for i in f}))
        at = {x: j for j, x in enumerate(idx)}
        v = F.skin(pose, idx)[0]
        mid = (v.max(0) + v.min(0)) / 2
        r = float(np.linalg.norm(v - mid, axis=1).max())
        d = ahead if look is None else np.asarray(look, float) - mid
        d = d / (np.linalg.norm(d) + 1e-9)
        off = np.degrees(np.arccos(np.clip(d @ ahead, -1, 1)))
        if off > limit:                                              # past this the head turns, not the eye
            side = d - (d @ ahead) * ahead
            side = side / (np.linalg.norm(side) + 1e-9)
            d = np.cos(np.radians(limit)) * ahead + np.sin(np.radians(limit)) * side
        u = np.cross(d, R["head"][:, 2])
        u = u / np.linalg.norm(u)
        w = np.cross(u, d)
        q = np.linspace(0, 2 * np.pi, SIDES, endpoint=False)[:, None]
        rings = [mid + 1.02 * r * (np.cos(a) * d + np.sin(a) * (np.cos(q) * u + np.sin(q) * w)) for a in np.radians([1, 10, 20, 29])]
        whites.append((v, [[at[i] for i in f] for f in eye]))
        iris.append((np.concatenate(rings), [[i * SIDES + j, i * SIDES + (j + 1) % SIDES, (i + 1) * SIDES + (j + 1) % SIDES, (i + 1) * SIDES + j] for i in range(3) for j in range(SIDES)]))
    return {"Eyes": _join(whites), "Iris": _join(iris)}


def _hair(F: Any, pose: tuple[dict, dict]) -> tuple[np.ndarray, list[list[int]]]:
    """Wet hair combed back: the real scalp behind a hairline, lifted 8 mm. From the brow line up in front, down to the nape behind."""
    head = [f for f in F.keep["body"] if F.order[F.Wm[list(f)].sum(0).argmax()] == "head"]
    v = F.V[sorted({i for f in head for i in f})]
    top, front, back = v[:, 2].max(), v[:, 1].min(), v[:, 1].max()
    line = lambda y: np.interp((y - front) / (back - front), [0, .25, .5, .62, 1], [top - .045, top - .050, top - .085, top - .15, top - .17])
    faces = [f for f in head if F.V[list(f)][:, 2].mean() > line(F.V[list(f)][:, 1].mean())]
    idx = np.array(sorted({i for f in faces for i in f}))
    at = {x: j for j, x in enumerate(idx)}
    middle = pose[1]["head"] + pose[0]["head"] @ (np.array([0, (front + back) / 2, top - .10]) - F.H["head"])
    w = F.skin(pose, idx)[0]
    out = w - middle
    return w + .008 * out / np.linalg.norm(out, axis=1, keepdims=True), [[at[i] for i in f] for f in faces]


def person(F: Any, pose: Any, skirt: float = 0.0, bun: bool | str = False, build: float = 1.0, barefoot: bool = True, look: Any = None, under: bool = False, loose: float = 0.0, hang: Any = (0, 0, -1)) -> dict[str, tuple[np.ndarray, list[list[int]]]]:
    """`skirt` is the hem height in metres (0 for none), let fall as real cloth: about a second a picture. In a film give 0 here and step your own
    `scripts.skirt.Skirt` with `under=True`, so it swings. `build` widens the skirt (the body's own build comes from `posed_figure`).
    `bun` is a knot on the crown, or "low" for one at the back of the head.
    `loose` is how many metres wider than the body shirt and trousers are at cuff and hem (.03 a work shirt, .05 wide trousers); `hang` is where they sag to.
    `look` is the point the eyes rest on, in the same space as the pose; without it they look straight ahead."""
    pose = pose if isinstance(pose, tuple) else F.pose(pose)
    R, P = pose
    skull = lambda *v: P["head"] + R["head"] @ (np.array(v, float) - F.H["head"])        # a point given where it is on the standing body
    top = max(F.V[i][2] for f in F.keep["body"] for i in f)
    hair = [_hair(F, pose)]
    if bun:
        back = max(F.V[i][1] for f in F.keep["body"] if F.order[F.Wm[list(f)].sum(0).argmax()] == "head" for i in f)      # read from this head: a typed place floated over an old woman's
        y, z = (back + .012, top - .085) if bun == "low" else (back, top + .026)
        hair.append(capsule(skull(0, y - .001, z - .004), skull(0, y + .001, z + .004), .036, .036))
    shirt = _real(F, pose, (*SHIRT, "pelvis") if skirt or under else SHIRT)
    legs = tuple(n for n in LEGS if not ((skirt or under) and n == "pelvis"))
    out = {"Skin": _real(F, pose, (*SKIN, *FOOT) if barefoot else SKIN), "Hair": _join(hair), "Shirt": (_loose(*shirt), shirt[1]),
           "Trousers": _real(F, pose, legs if barefoot else (*legs, *FOOT)), **_eyes(F, pose, look)}
    if loose:
        for k, names in (("Shirt", (*SHIRT, "pelvis") if skirt or under else SHIRT), ("Trousers", legs if barefoot else (*legs, *FOOT))):
            still = _real(F, ({b: np.eye(3) for b in F.order}, F.H), names)[0]
            out[k] = _ease(F, pose, out[k], still, loose, hang, .25 if k == "Shirt" and not (skirt or under) else .9)
    if skirt:
        cloth = Skirt(F, skirt, flare=.14 * build)
        out["Tunic"] = cloth.settle(pose), cloth.faces()
    return out
