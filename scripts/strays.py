"""Take out small things the painter invented. The layout knows where every bullet, bolt or petal is; anything of that kind elsewhere goes.

Give the kind a colour in the layout (`tag_clay_role(..., tint=)`), paint, then compare. It also numbers innocent things such as lantern
glints, so look at the marked picture and name the ones to take out:

    python scripts/strays.py find layout.png painted.png marked.png
    python scripts/strays.py erase layout.png painted.png out.png --take 1,2,5
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _blobs(mask: np.ndarray) -> list[np.ndarray]:
    """Connected groups of true pixels, each as an (n, 2) array of row, column."""
    todo, out = {(int(y), int(x)) for y, x in np.argwhere(mask)}, []
    while todo:
        stack, blob = [todo.pop()], []
        while stack:
            y, x = stack.pop()
            blob.append((y, x))
            for q in ((y + j, x + i) for j in (-1, 0, 1) for i in (-1, 0, 1)):
                if q in todo:
                    todo.remove(q)
                    stack.append(q)
        out.append(np.array(blob))
    return out


def _shape(blob: np.ndarray) -> tuple[float, float]:
    """Length and width in pixels along the blob's own axes."""
    if len(blob) < 3:
        return float(len(blob)), 1.0
    c = blob - blob.mean(0)
    p = c @ np.linalg.eigh(np.cov(c.T))[1]
    w, ln = np.ptp(p, axis=0) + 1
    return float(ln), float(w)


def _grow(mask: np.ndarray, px: int) -> np.ndarray:
    return np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(2 * px + 1))) > 127


def _warm(a: np.ndarray, lift: float) -> np.ndarray:
    """Copper, brass and orange: red over green over blue, by at least `lift`."""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return (r - b > lift) & (r > g * 1.12) & (g > b * 0.8)


def find_strays(layout: Image.Image, painted: Image.Image, *, lift: float = 45, near: int = 7, ratio: float = 2.0) -> list[dict[str, Any]]:
    """Long, thin, copper-coloured things in `painted` that `layout` does not have there."""
    a = np.asarray(layout.convert("RGB").resize(painted.size), np.float32)
    b = np.asarray(painted.convert("RGB"), np.float32)
    size = painted.width / 768
    props = [x for x in _blobs(_warm(a, 25)) if 8 * size <= _shape(x)[0] <= 90 * size and len(x) < 1500 * size**2]
    if not props:
        return []
    known, longest = np.zeros(a.shape[:2], bool), max(_shape(x)[0] for x in props)
    for x in props:
        known[x[:, 0], x[:, 1]] = True
    known, out = _grow(known, round(near * size)), []
    for x in _blobs(_warm(b, lift)):
        ln, w = _shape(x)
        if not 11 * size <= ln <= 2.2 * longest or ln < ratio * w or known[x[:, 0], x[:, 1]].mean() > 0.3:
            continue
        y0, x0 = x.min(0)
        y1, x1 = x.max(0)
        out.append({"box": (int(x0), int(y0), int(x1) + 1, int(y1) + 1), "pixels": x, "length": ln, "width": w})
    return sorted(out, key=lambda s: s["box"][1])


def erase(painted: Image.Image, strays: list[dict[str, Any]], *, grow: int = 5) -> Image.Image:
    """Fill each stray from what surrounds it. Made for small things over water, sky or soft background."""
    x = np.asarray(painted.convert("RGB"), np.float32).copy()
    hole = np.zeros(x.shape[:2], bool)
    yy, xx = np.mgrid[:x.shape[0], :x.shape[1]].astype(np.float32)
    for s in strays:                                    # a capsule along the thing, a little longer so its pale tip goes too
        c = s["pixels"].mean(0)
        axis = np.linalg.eigh(np.cov((s["pixels"] - c).T))[1][:, 1]
        along = (yy - c[0]) * axis[0] + (xx - c[1]) * axis[1]
        off = np.hypot((yy - c[0]) - along.clip(-0.62 * s["length"], 0.62 * s["length"]) * axis[0], (xx - c[1]) - along.clip(-0.62 * s["length"], 0.62 * s["length"]) * axis[1])
        hole |= off < s["width"] / 2 + grow * painted.width / 768
    rng, left = np.random.default_rng(0), hole.copy()
    while left.any():                                   # work inwards from the edge, one ring at a time
        k, tot, n = np.pad(~left, 1).astype(np.float32), np.zeros_like(x), np.zeros(left.shape, np.float32)
        px = np.pad(x, ((1, 1), (1, 1), (0, 0)))
        for j in range(3):
            for i in range(3):
                w = k[j:j + left.shape[0], i:i + left.shape[1]]
                tot += px[j:j + left.shape[0], i:i + left.shape[1]] * w[..., None]
                n += w
        ring = left & (n > 0)
        if not ring.any():
            break
        x[ring] = tot[ring] / n[ring][:, None]
        left &= ~ring
    soft = np.asarray(Image.fromarray(x.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), np.float32)
    x[hole] = (soft + rng.normal(0, 1.5, x.shape[:2])[..., None])[hole]
    return Image.fromarray(x.clip(0, 255).astype(np.uint8))


def mark(painted: Image.Image, strays: list[dict[str, Any]]) -> Image.Image:
    im = painted.convert("RGB").copy()
    d = ImageDraw.Draw(im)
    for i, s in enumerate(strays, 1):
        x0, y0, x1, y1 = s["box"]
        d.rectangle((x0 - 5, y0 - 5, x1 + 5, y1 + 5), outline=(0, 255, 120))
        d.text((x1 + 8, y0 - 6), str(i), fill=(0, 255, 120))
    return im


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("do", choices=("find", "erase"))
    for f in ("layout", "painted", "out"):
        ap.add_argument(f, type=Path)
    ap.add_argument("--take", default="", help="numbers from the marked picture to erase, e.g. 1,2,5")
    a = ap.parse_args(argv)
    im = Image.open(a.painted)
    found = find_strays(Image.open(a.layout), im)
    if a.do == "find":
        mark(im, found).save(a.out)
        print(f"{len(found)} found:", [s["box"] for s in found])
        return 0
    take = {int(k) for k in a.take.split(",") if k.strip()}
    if not take or not take <= set(range(1, len(found) + 1)):
        ap.error(f"--take needs numbers from 1 to {len(found)}")
    erase(im, [s for i, s in enumerate(found, 1) if i in take]).save(a.out)
    print(f"erased {len(take)} of {len(found)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
