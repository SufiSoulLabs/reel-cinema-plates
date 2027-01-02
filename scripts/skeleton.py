"""Draw a posed 3D person as the coloured stick figure (OpenPose, 18 points) that pose-following painters read.

    from scripts.skeleton import draw
    draw(F, pose, eye, at, lens=25, size=(768, 1344), turn=Z(f)).save("sticks_0124.png")

Blender knows every joint, so nothing is guessed from a picture. Under a wide cape a depth map is only a lump; the sticks still say two legs, here.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from scripts.hand_check import project

LIMBS = ((1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17))
COLOURS = ((255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170),
           (0, 255, 255), (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85))


def points(F: Any, pose: Any, eye: Any, turn: Any = None) -> list[np.ndarray | None]:
    """The 18 joints in the world, None for a face point on the far side of the head. The figure's own right comes first, as in OpenPose."""
    R, P = pose if isinstance(pose, tuple) else F.pose(pose)
    turn = np.eye(3) if turn is None else np.asarray(turn, float)
    at = {k: turn @ np.asarray(P[k], float) for k in [f"{b}_{s}" for b in ("upperarm", "lowerarm", "hand", "thigh", "calf", "foot") for s in "rl"]}
    left = np.asarray(F.EYE, float)
    mid = left * [0, 1, 1]
    face = {"nose": mid + [0, -.025, -.04], "eye_r": left * [-1, 1, 1], "eye_l": left, "ear_r": mid + [-.075, .09, -.02], "ear_l": mid + [.075, .09, -.02]}
    head = lambda q: turn @ (P["head"] + R["head"] @ (np.asarray(q, float) - F.H["head"]))
    ahead, side, look = turn @ R["head"] @ [0, -1, 0], turn @ R["head"] @ [1, 0, 0], np.asarray(eye, float) - head(mid)
    look = look / np.linalg.norm(look)
    front, left_seen = float(ahead @ look), float(side @ look)
    seen = {"nose": front > -.1, "eye_r": front - left_seen > .15, "eye_l": front + left_seen > .15, "ear_r": left_seen < .3, "ear_l": left_seen > -.3}
    f = {k: head(v) if seen[k] else None for k, v in face.items()}
    neck = (at["upperarm_r"] + at["upperarm_l"]) / 2
    return [f["nose"], neck, *(at[f"{b}_{s}"] for s in "rl" for b in ("upperarm", "lowerarm", "hand")), *(at[f"{b}_{s}"] for s in "rl" for b in ("thigh", "calf", "foot")),
            f["eye_r"], f["eye_l"], f["ear_r"], f["ear_l"]]


ENDS = {"right hand": 4, "left hand": 7, "right foot": 10, "left foot": 13, "head": 0}


def out_of_picture(F: Any, pose: Any, eye: Any, at: Any, lens: float, size: tuple[int, int], turn: Any = None, edge: float = .02) -> list[str]:
    """Hands, feet and head (the figure's own right and left) that this view cuts off. Never write about them in the brief: a painter told of a hand
    it cannot see adds a third one."""
    P = points(F, pose, eye, turn)
    P[0] = P[0] if P[0] is not None else P[1]
    x, y, away = np.array([project([P[i]], eye, at, lens, size)[0][:3] for i in ENDS.values()]).T
    w, h = size
    cut = (away <= .02) | (x < edge * w) | (x > (1 - edge) * w) | (y < edge * h) | (y > (1 - edge) * h)
    return [k for k, c in zip(ENDS, cut) if c]


def draw(F: Any, pose: Any, eye: Any, at: Any, lens: float, size: tuple[int, int], turn: Any = None, hidden: tuple[str, ...] = ()) -> Image.Image:
    """`hidden`: names from ENDS. A limb behind the body is left out from the elbow or knee on; drawn through the body, it gets painted in front as a third hand."""
    where = [None if p is None else project([p], eye, at, lens, size)[0] for p in points(F, pose, eye, turn)]
    where = [None if p is None or p[2] <= .02 else p[:2] for p in where]
    for k in hidden:
        where[ENDS[k]] = where[ENDS[k] - 1] = None
    im, thick = Image.new("RGB", size), max(3, round(max(size) / 160))
    d = ImageDraw.Draw(im)
    for (a, b), c in zip(LIMBS, COLOURS):
        if where[a] is not None and where[b] is not None:
            d.line([*where[a], *where[b]], fill=tuple(int(v * .6) for v in c), width=thick * 2)
    for p, c in zip(where, COLOURS):
        if p is not None:
            d.ellipse([p[0] - thick, p[1] - thick, p[0] + thick, p[1] + thick], fill=c)
    return im


def arms_hard_to_read(F: Any, poses: Any, eyes: Any, ats: Any, lens: float, size: tuple[int, int], turn: Any = None, least: float = .5) -> dict[str, list[int]]:
    """Frames (from 1) in which an arm in the picture points so much toward or away from the camera that less than `least` of its length shows.
    Painted from such a view, the folded part comes out as an extra arm or hand. Turn the arm across the view, or put it wholly behind the body: this cannot tell
    whether the body hides it, so look at the frames it names."""
    bad: dict[str, list[int]] = {}
    for n, (pose, eye, at) in enumerate(zip(poses, eyes, ats), 1):
        P, eye = points(F, pose, eye, turn), np.asarray(eye, float)
        for side, i in (("right", 2), ("left", 5)):
            for part, a, b in (("upper arm", i, i + 1), ("forearm", i + 1, i + 2)):
                p = project([P[a], P[b]], eye, at, lens, size)
                if any(q[2] <= .02 or not (0 <= q[0] <= size[0] and 0 <= q[1] <= size[1]) for q in p):
                    continue
                v, look = P[b] - P[a], (P[a] + P[b]) / 2 - eye
                if np.linalg.norm(np.cross(v, look)) / (np.linalg.norm(v) * np.linalg.norm(look)) < least:
                    bad.setdefault(f"{side} {part}", []).append(n)
    return bad
