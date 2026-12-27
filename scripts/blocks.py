"""A person as plain rounded blocks with real hands and bare feet. numpy only, the same shapes on every frame, so it animates.

    from scripts.blocks import person
    parts = person(F, pose, skirt=0.45, bun=True)        # {"Skin": (points, faces), "Hair": ..., "Shirt": ..., "Trousers": ..., "Tunic": ...}

Why: the painter copies what it is given. The same shot was painted twice (Monsoon, frame 308). The detailed 3D woman came back as a stiff
mannequin; the blocks came back as a living woman in real wet cloth. Only the mitten hand failed: it was painted as a thumbs-up. So the body
is blocks and the hands are real. In the brief, say that the shapes only mark where things are and name what each one stands for.
"""
from __future__ import annotations

from typing import Any

import numpy as np

SIDES, CAP = 20, 9
HAND, FOOT = ("hand", "thumb", "index", "middle", "ring", "pinky"), ("foot", "ball")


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


def _real(F: Any, pose: tuple[dict, dict], names: tuple[str, ...]) -> list[tuple[np.ndarray, list[list[int]]]]:
    out = []
    for s in "lr":
        own = [i for i, b in enumerate(F.order) if b.endswith("_" + s) and b.split("_")[0] in names]
        inside = F.Wm[:, own].sum(1) > 0.5
        faces = [f for f in F.keep["body"] if all(inside[i] for i in f)]
        idx = np.array(sorted({i for f in faces for i in f}))
        at = {x: j for j, x in enumerate(idx)}
        out.append((F.skin(pose, idx)[0], [[at[i] for i in f] for f in faces]))
    return out


def skirt_rod(P: dict, skirt: float, build: float = 1.0) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Hips, hem and the radius at each: the skirt follows the knees when they bend or spread. Cloth must collide with this too, or it pokes through."""
    hips, knees = P["pelvis"], (P["calf_l"] + P["calf_r"]) / 2
    hem = np.array([*(0.35 * hips[:2] + 0.65 * knees[:2]), max(0.12, min(skirt, knees[2] + 0.02))])
    spread = 0.5 * float(np.linalg.norm(P["calf_l"][:2] - P["calf_r"][:2]))
    return hips, hem, .16 * build, min(.34, .19 + 0.35 * spread) * build


def person(F: Any, pose: Any, skirt: float = 0.0, bun: bool = False, build: float = 1.0, barefoot: bool = True) -> dict[str, tuple[np.ndarray, list[list[int]]]]:
    """`skirt` is the hem height in metres (0 for none); `build` thickens or thins the body and limbs. Bare feet are real, shoes are blocks."""
    pose = pose if isinstance(pose, tuple) else F.pose(pose)
    R, P = pose
    limb = lambda a, b, ra, rb: capsule(P[a], P[b], ra * build, rb * build)
    face = P["head"] + R["head"] @ np.array([0, -.02, .09])
    at = lambda *v: face + R["head"] @ np.array(v, float)
    skin = [capsule(at(0, 0, -.03), at(0, 0, .03), .078, .088), capsule(P["neck_01"], face, .05, .05)]
    hair = [capsule(at(0, .03, .03), at(0, .025, .05), .092, .09)]
    if bun:
        hair.append(capsule(at(0, .06, .14), at(0, .06, .15), .04, .04))
    top, low = [limb("pelvis", "spine_03", .15, .14), limb("spine_03", "neck_01", .14, .06), limb("upperarm_l", "upperarm_r", .062, .062)], []
    for s in ("_l", "_r"):
        top.append(limb("upperarm" + s, "lowerarm" + s, .05, .045))
        skin += [limb("lowerarm" + s, "hand" + s, .042, .028), *([] if barefoot else [limb("foot" + s, "ball" + s, .048, .04)])]
        low += [limb("thigh" + s, "calf" + s, .085, .06), limb("calf" + s, "foot" + s, .058, .042)]
    out = {"Skin": _join(skin + _real(F, pose, HAND + FOOT if barefoot else HAND)), "Hair": _join(hair), "Shirt": _join(top), "Trousers": _join(low)}
    if skirt:
        out["Tunic"] = capsule(*skirt_rod(P, skirt, build), flat=True)
    return out
