"""Does a painted key picture still sit on its 3D layout? Run it on every one before any video.

The painter sometimes returns a lovely picture of a different pose or street. Used as a start or end frame it makes the film jump, because the
video model gets a picture and a guide that disagree. The score compares outlines only, so subject, colour and light do not matter.
On our stills good matches scored 0.28 to 0.53 (people, car, whale, clouds, village), wrong ones 0.11 to 0.15, unrelated pictures 0.
Hero boxes scored 0.22 to 0.61 when right and 0.09 when wrong. A score near 0.22 means: look at it.

A right street can hide a wrong pose in one overall score, so always give the hero's box too (left, top, right, bottom in layout pixels):

    python scripts/layout_fit.py layout.png painted.png --hero 60,520,420,1160
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

GOOD = 0.22


def _blur(e: np.ndarray, s: float) -> np.ndarray:
    r = int(3 * s)
    k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * s * s))
    k /= k.sum()
    line = lambda v: np.convolve(np.pad(v, r, mode="edge"), k, "valid")
    return np.apply_along_axis(line, 0, np.apply_along_axis(line, 1, e))


def _outlines(im: Image.Image, width: int = 384) -> np.ndarray:
    """Edges judged against their own surroundings, so a faint grey edge counts as much as a bright painted one."""
    im = im.convert("RGB").resize((width, round(width * im.height / im.width)), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(1))
    gy, gx = np.gradient(np.log1p(np.asarray(im, np.float32)), axis=(0, 1))
    e = np.hypot(gx, gy).max(-1)
    near = Image.fromarray(e).resize((24, 42), Image.Resampling.BOX).resize(im.size, Image.Resampling.BILINEAR)
    e = _blur(np.clip(e / (np.asarray(near) + 0.02), 0, 3), 1.5)
    return e - _blur(e, 12)


def fit(layout: Image.Image, painted: Image.Image, hero: tuple[int, int, int, int] | None = None) -> float:
    """1 is identical outlines, 0 is unrelated; `hero` scores that box alone. Below `GOOD`, do not use the picture as a start or end frame."""
    if abs(layout.width / layout.height - painted.width / painted.height) > 0.02:
        raise ValueError(f"different shapes: {layout.size} and {painted.size}")
    a, b = _outlines(layout), _outlines(painted)
    if hero:
        k = a.shape[1] / layout.width
        x0, y0, x1, y1 = (round(v * k) for v in hero)
        a, b = a[max(0, y0):y1, max(0, x0):x1], b[max(0, y0):y1, max(0, x0):x1]
        if min(a.shape) < 12:
            raise ValueError(f"hero box {hero} is too small or outside the picture")
    return float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-9))


def crop_to(picture: Image.Image, width: int, height: int) -> Image.Image:
    """The middle of a picture at exactly the video's shape and size. A 768x1344 picture in a 9:16 film came back with a white line top and bottom."""
    k = min(picture.width / width, picture.height / height)
    w, h = round(width * k), round(height * k)
    x, y = (picture.width - w) // 2, (picture.height - h) // 2
    return picture.convert("RGB").crop((x, y, x + w, y + h)).resize((width, height), Image.Resampling.LANCZOS)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("layout", type=Path)
    ap.add_argument("painted", type=Path)
    ap.add_argument("--hero", type=lambda v: tuple(int(c) for c in v.split(",")), help="left,top,right,bottom around the main subject in the layout")
    a = ap.parse_args(argv)
    lay, art = Image.open(a.layout), Image.open(a.painted)
    got = {"whole": fit(lay, art), **({"hero": fit(lay, art, a.hero)} if a.hero else {})}
    ok = min(got.values()) >= GOOD
    print("ok" if ok else "MISMATCH", " ".join(f"{k} {v:.2f}" for k, v in got.items()), a.painted.name, "" if a.hero else "(hero not checked: pass --hero)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
