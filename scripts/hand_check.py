"""Look at every limb and every hand, large, beside the 3D hand it was painted from. Hands are small in a full picture, so faults slip past at normal size.

    from scripts.hand_check import seen, boxes
    boxes(F, pose, camera)                                   # where each hand is, and which fingertips the camera can see
    python scripts/hand_check.py sheet out.png layout.png painted.png l,t,r,b [l,t,r,b ...]     # layout above, painting below
    python scripts/hand_check.py body out.png layout.png painted.png l,t,r,b    # whole figure, shadows lifted, top and bottom half: trace each limb from the body to its end
    python scripts/hand_check.py ready l,t,r,b [...]         # is each hand large enough to paint well? if not, use close_pass.py

Run `body` on every painting with a person. A third shin once passed because only the feet were counted: two feet, three legs, dark on dark.

Free detectors of broken hands are weak (best one: at one false alarm in ten it finds about a third), and "not five fingers" condemns good
half-hidden hands. We built the hand, so we know the right answer: count the fingertips `boxes` lists and compare on the sheet.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

FINGERS = ("thumb", "index", "middle", "ring", "pinky")
SMALL = 260          # a hand painted smaller than this many pixels tall loses or fuses fingers
Box = tuple[int, int, int, int]


def project(points: Any, eye: Any, at: Any, lens: float, size: tuple[int, int]) -> np.ndarray:
    """World points to (x, y, depth) in pixels, for a Blender camera with a 36 mm sensor on the longer side."""
    p, eye = np.atleast_2d(np.asarray(points, float)), np.asarray(eye, float)
    fw = np.asarray(at, float) - eye
    fw = fw / np.linalg.norm(fw)
    rt = np.cross(fw, [0, 0, 1.0])
    rt = rt / np.linalg.norm(rt)
    q = p - eye
    d = q @ fw
    k = lens / 36 * max(size)
    return np.stack([size[0] / 2 + k * (q @ rt) / d, size[1] / 2 - k * (q @ np.cross(rt, fw)) / d, d], 1)


def boxes(F: Any, pose: Any, eye: Any, at: Any, lens: float, size: tuple[int, int], turn: Any = None, pad: float = 0.35) -> dict[str, dict]:
    """For each hand in front of the camera: its box in pixels and the fingertips clear of the other fingers and of the palm.
    `turn` is an extra 3x3 world turn of the figure. Clothes and props are not considered."""
    R, P = pose if isinstance(pose, tuple) else F.pose(pose)
    turn, out = np.eye(3) if turn is None else np.asarray(turn, float), {}
    for s in "lr":
        joints = {n: [turn @ P[f"{n}_{i:02d}_{s}"] for i in (1, 2, 3)] + [turn @ (P[f"{n}_03_{s}"] + R[f"{n}_03_{s}"] @ (F.T[f"{n}_03_{s}"] - F.H[f"{n}_03_{s}"]))] for n in FINGERS}
        wrist = turn @ P["hand_" + s]
        px = {n: project(j, eye, at, lens, size) for n, j in joints.items()}
        w = project([wrist], eye, at, lens, size)
        every = np.concatenate([*px.values(), w])
        if (every[:, 2] <= 0.02).any():
            continue
        (x0, y0), (x1, y1) = every[:, :2].min(0), every[:, :2].max(0)
        if x1 < 0 or y1 < 0 or x0 > size[0] or y0 > size[1]:
            continue
        g = pad * max(x1 - x0, y1 - y0)
        thick = lens / 36 * max(size) * 0.008 / float(w[0, 2])                # half a finger, in pixels
        seen = []
        for n in FINGERS:
            tip, hidden = px[n][3], False
            bones = [(px[m][i], px[m][i + 1]) for m in FINGERS if m != n for i in range(3)] + [(w[0], px[m][0]) for m in FINGERS[1:]]
            for a, b in bones:
                ab = b[:2] - a[:2]
                u = float(np.clip((tip[:2] - a[:2]) @ ab / (ab @ ab + 1e-9), 0, 1))
                near = a + u * (b - a)
                hidden |= bool(np.linalg.norm(tip[:2] - near[:2]) < thick and near[2] < tip[2] - 0.004)
            if not hidden and 0 <= tip[0] <= size[0] and 0 <= tip[1] <= size[1]:
                seen.append(n)
        out[s] = {"box": tuple(int(round(v)) for v in (x0 - g, y0 - g, x1 + g, y1 + g)), "tall": round(float(np.hypot(x1 - x0, y1 - y0))), "seen": seen}
    return out


def sheet(layout: Image.Image, painted: Image.Image, found: list[Box], cell: int = 520) -> Image.Image:
    layout, painted = layout.convert("RGB").resize(painted.size, Image.Resampling.LANCZOS), painted.convert("RGB")
    out = Image.new("RGB", (len(found) * (cell + 8), 2 * cell + 8))
    for i, (x0, y0, x1, y1) in enumerate(found):
        cx, cy, h = (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) / 2
        for row, im in enumerate((layout, painted)):
            out.paste(im.crop((round(cx - h), round(cy - h), round(cx + h), round(cy + h))).resize((cell, cell), Image.Resampling.LANCZOS), (i * (cell + 8), row * (cell + 8)))
        ImageDraw.Draw(out).text((i * (cell + 8) + 8, 8), f"hand {i + 1}: count the fingers in both", fill=(255, 230, 90))
    return out


def body(layout: Image.Image, painted: Image.Image, box: Box, cell: int = 760) -> Image.Image:
    """Four tiles: top and bottom half of the figure, each 3D beside painting, with the shadows lifted so dark limbs on a dark ground show."""
    layout, painted = layout.convert("RGB").resize(painted.size, Image.Resampling.LANCZOS), painted.convert("RGB")
    x0, y0, x1, y1 = box
    half, lap = (y1 - y0) / 2, (y1 - y0) * 0.06
    side = max(x1 - x0, half + lap)
    cx = (x0 + x1) / 2
    out = Image.new("RGB", (4 * (cell + 8), cell))
    for i, (cy, ask) in enumerate(((y0 + half / 2, "two arms? trace shoulder to fingers"), (y1 - half / 2, "two legs? trace hip to toes, then count feet"))):
        for k, im in enumerate((layout, painted)):
            tile = im.crop((round(cx - side / 2), round(cy - side / 2), round(cx + side / 2), round(cy + side / 2))).resize((cell, cell), Image.Resampling.LANCZOS)
            out.paste(tile.point([round(255 * (v / 255) ** 0.55) for v in range(256)] * 3), ((2 * i + k) * (cell + 8), 0))
        ImageDraw.Draw(out).text((2 * i * (cell + 8) + 8, 8), ask, fill=(255, 230, 90))
    return out


def main(argv: list[str] | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) < 2 or a[0] not in ("sheet", "body", "ready") or (a[0] != "ready" and len(a) < 5):
        print(__doc__)
        return 2
    found = [tuple(int(v) for v in b.split(",")) for b in a[1 if a[0] == "ready" else 4:]]
    if a[0] == "body":
        body(Image.open(a[2]), Image.open(a[3]), found[0]).save(a[1])
        print("open", Path(a[1]), "and trace every limb")
        return 0
    if a[0] == "sheet":
        sheet(Image.open(a[2]), Image.open(a[3]), found).save(a[1])
        print("open", Path(a[1]), "and count")
        return 0
    small = [b for b in found if max(b[2] - b[0], b[3] - b[1]) < SMALL]
    for b in found:
        print("too small: paint it in a close pass" if b in small else "large enough", b)
    return 1 if small else 0


if __name__ == "__main__":
    raise SystemExit(main())
