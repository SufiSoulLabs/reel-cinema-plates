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


def skirt_rod(P: dict, skirt: float, build: float = 1.0) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Hips, hem and the radius at each: the skirt follows the knees when they bend or spread. Cloth must collide with this too, or it pokes through."""
    hips, knees = P["pelvis"], (P["calf_l"] + P["calf_r"]) / 2
    hem = np.array([*(0.35 * hips[:2] + 0.65 * knees[:2]), max(0.12, min(skirt, knees[2] + 0.02))])
    spread = 0.5 * float(np.linalg.norm(P["calf_l"][:2] - P["calf_r"][:2]))
    return hips, hem, .16 * build, min(.34, .19 + 0.35 * spread) * build


def _skirt(R: dict, P: dict, skirt: float, build: float) -> tuple[np.ndarray, list[list[int]]]:
    """Waist, hips, hem: wider than deep, like a person."""
    hips, hem, _, wide = skirt_rod(P, skirt, build)
    side = R["pelvis"] @ np.array([1.0, 0, 0])
    keys = [(P["spine_02"], .130, .095), (0.5 * (P["spine_01"] + P["pelvis"]), .172, .120), (hips - [0, 0, .06], .195, .135), (hem, max(.2, wide), max(.15, .74 * wide))]
    rows = []
    for (a, xa, ya), (b, xb, yb) in zip(keys, keys[1:]):
        rows += [((1 - t) * np.asarray(a) + t * np.asarray(b), (1 - t) * xa + t * xb, (1 - t) * ya + t * yb) for t in np.linspace(0, 1, 6, endpoint=False)]
    rows.append(keys[-1])
    q = np.linspace(0, 2 * np.pi, 32, endpoint=False)
    points = []
    for i, (c, x, y) in enumerate(rows):
        d = rows[min(i + 1, len(rows) - 1)][0] - rows[max(i - 1, 0)][0]
        d = d / np.linalg.norm(d)
        u = side - (side @ d) * d
        u = u / np.linalg.norm(u)
        points.append(c + x * np.cos(q)[:, None] * u + y * np.sin(q)[:, None] * np.cross(d, u))
    thigh = np.stack([P["thigh" + s] + t * (P["calf" + s] - P["thigh" + s]) for s in ("_l", "_r") for t in np.linspace(0, 1, 24)])
    for i in range(6, len(rows)):                                    # the cloth goes round both thighs, so no leg comes through
        c, ring = rows[i][0], points[i] - rows[i][0]
        u, w = ring[0], ring[len(q) // 4]
        d = np.cross(u, w) / np.linalg.norm(np.cross(u, w))
        o = thigh - c
        o = o[abs(o @ d) < .06]
        if len(o):
            x, y = np.linalg.norm(u), np.linalg.norm(w)
            points[i] = c + ring * min(1.35, max(1, float(np.hypot(o @ u / x / x, o @ w / y / y).max()) + .45))      # a wide lunge parts the cloth instead of blowing it up
    n = len(q)
    return np.concatenate(points), [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j] for i in range(len(rows) - 1) for j in range(n)]


def person(F: Any, pose: Any, skirt: float = 0.0, bun: bool = False, build: float = 1.0, barefoot: bool = True, look: Any = None) -> dict[str, tuple[np.ndarray, list[list[int]]]]:
    """`skirt` is the hem height in metres (0 for none); `build` widens the skirt (the body's own build comes from `posed_figure`).
    `look` is the point the eyes rest on, in the same space as the pose; without it they look straight ahead."""
    pose = pose if isinstance(pose, tuple) else F.pose(pose)
    R, P = pose
    skull = lambda *v: P["head"] + R["head"] @ (np.array(v, float) - F.H["head"])        # a point given where it is on the standing body
    top = max(F.V[i][2] for f in F.keep["body"] for i in f)
    hair = [_hair(F, pose)]
    if bun:
        hair.append(capsule(skull(0, .045, top + .022), skull(0, .047, top + .03), .036, .036))
    shirt = _real(F, pose, (*SHIRT, "pelvis") if skirt else SHIRT)
    legs = tuple(n for n in LEGS if not (skirt and n == "pelvis"))
    out = {"Skin": _real(F, pose, (*SKIN, *FOOT) if barefoot else SKIN), "Hair": _join(hair), "Shirt": (_loose(*shirt), shirt[1]),
           "Trousers": _real(F, pose, legs if barefoot else (*legs, *FOOT)), **_eyes(F, pose, look)}
    if skirt:
        out["Tunic"] = _skirt(R, P, skirt, build)
    return out
