"""Make a small face feel real: cut a close crop out of a painted frame, repaint it large, and set it back in place. CPU, numpy and PIL.

A face about 55 pixels wide is painted as an average smooth one. Painted large, it gets pores, wet hair and an expression.

    python scripts/close_pass.py cut frame.png 236,404,500,866 crop.png          # then paint crop.png with scripts/look_frames.py
    python scripts/close_pass.py set frame.png painted_crop.png 236,404,500,866 out.png
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

Box = tuple[int, int, int, int]


def cut(frame: Image.Image, box: Box, size: tuple[int, int] = (768, 1344)) -> Image.Image:
    """The crop at painting size. Its shape must match `size` or the painter stretches it."""
    w, h = box[2] - box[0], box[3] - box[1]
    if abs(w / h - size[0] / size[1]) > 0.01:
        raise ValueError(f"crop is {w}x{h}; use the shape of {size[0]}x{size[1]} (for example {w}x{round(w * size[1] / size[0])})")
    return frame.convert("RGB").crop(box).resize(size, Image.Resampling.LANCZOS)


def _edges(im: Image.Image) -> np.ndarray:
    g = np.asarray(im.convert("L").filter(ImageFilter.GaussianBlur(1.5)), np.float32)
    gy, gx = np.gradient(g)
    e = np.hypot(gx, gy)
    return (e - e.mean()) / (e.std() + 1e-6)


def align(old: Image.Image, new: Image.Image, reach: int = 10) -> tuple[Image.Image, float]:
    """Shift and scale `new` so its outlines sit on `old`; returns it with the match (1 is perfect)."""
    w, h = old.size
    e0, pad = _edges(old), reach + 6
    inner = np.s_[pad:h - pad, pad:w - pad]

    def warp(s: float, dx: float, dy: float) -> Image.Image:
        k = 1 / s
        return new.transform((w, h), Image.Transform.AFFINE, (k, 0, w / 2 * (1 - k) - dx * k, 0, k, h / 2 * (1 - k) - dy * k), Image.Resampling.BICUBIC)

    def match(p: tuple[float, float, float]) -> float:
        return float((_edges(warp(*p))[inner] * e0[inner]).mean())

    best = max(((s, float(x), float(y)) for s in (0.96, 0.98, 1.0, 1.02, 1.04) for x in range(-reach, reach + 1, 4) for y in range(-reach, reach + 1, 4)), key=match)
    for ds, d in ((0.01, 2.0), (0.005, 1.0), (0.0025, 0.5)):
        for _ in range(2):
            best = max(((best[0] + i * ds, best[1] + x * d, best[2] + y * d) for i in (-1, 0, 1) for x in (-1, 0, 1) for y in (-1, 0, 1)), key=match)
    return warp(*best), match(best)


def set_back(frame: Image.Image, painted: Image.Image, box: Box, *, feather: float = 0.10, min_match: float = 0.25) -> tuple[Image.Image, float]:
    """Return the frame with the painted crop blended in. Refuses a crop whose outlines do not line up."""
    frame = frame.convert("RGB")
    old = frame.crop(box)
    new, score = align(old, painted.convert("RGB").resize(old.size, Image.Resampling.LANCZOS))
    if score < min_match:
        raise ValueError(f"the painted crop does not line up with the frame (match {score:.2f}); paint it again and keep the framing")
    w, h = old.size
    a, b = np.asarray(old, np.float32), np.asarray(new, np.float32).copy()
    edge = max(3.0, feather * min(w, h))
    x, y = np.minimum(np.arange(w), np.arange(w)[::-1]), np.minimum(np.arange(h), np.arange(h)[::-1])
    t = np.clip(np.minimum(x[None], y[:, None]) / edge, 0, 1)
    m = (t * t * (3 - 2 * t))[..., None]
    ring = (t > 0) & (t < 1)
    b += a[ring].mean(0) - b[ring].mean(0)      # match light and colour at the join
    frame.paste(Image.fromarray(np.clip(a * (1 - m) + b * m, 0, 255).astype(np.uint8)), box[:2])
    return frame, score


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="do", required=True)
    for name, files in (("cut", ("frame",)), ("set", ("frame", "painted"))):
        p = sub.add_parser(name)
        for f in files:
            p.add_argument(f, type=Path)
        p.add_argument("box", type=lambda s: tuple(int(v) for v in s.split(",")), help="x0,y0,x1,y1")
        p.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    if a.do == "cut":
        cut(Image.open(a.frame), a.box).save(a.out)
    else:
        im, score = set_back(Image.open(a.frame), Image.open(a.painted), a.box)
        im.save(a.out)
        print(f"match {score:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
