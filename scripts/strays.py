"""Take out small things the painter invented. The layout knows where every bullet, petal or bolt is; extras of that kind go.

Works for any small thing given its own colour in the layout with `tag_clay_role(..., tint=)`. Pass that same tint. Colour, size and shape
are learned from the real ones in the layout, so nothing here knows about bullets. Clear or grey things (rain, dust) cannot be told apart
this way. It also numbers innocent look-alikes such as lantern glints, so look at the marked picture and name the ones to take out:

    python scripts/strays.py find layout.png painted.png marked.png --tint .72,.34,.16
    python scripts/strays.py erase layout.png painted.png out.png --tint .72,.34,.16 --take 1,2,5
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


def _like(a: np.ndarray, tint: tuple[float, float, float], strength: float, same: float = 0.9) -> np.ndarray:
    """Pixels whose colour leans the same way as `tint`, however bright or dark they are."""
    t = np.asarray(tint, np.float32) ** (1 / 2.2)       # tints are scene colours; pictures are display colours
    t = t - t.mean()
    if np.linalg.norm(t) < 0.06:
        raise ValueError(f"tint {tint} has no colour of its own; this only works for coloured things")
    c = a - a.mean(-1, keepdims=True)
    size = np.linalg.norm(c, axis=-1)
    return (size > strength) & (c @ (t / np.linalg.norm(t)) > same * size)


def find_strays(layout: Image.Image, painted: Image.Image, tint: tuple[float, float, float], *, strength: float = 32, near: int = 7) -> list[dict[str, Any]]:
    """Things in `painted` with the colour, size and shape of the tinted things in `layout`, where the layout has none."""
    a = np.asarray(layout.convert("RGB").resize(painted.size), np.float32)
    b = np.asarray(painted.convert("RGB"), np.float32)
    size = painted.width / 768
    real = [(x, *_shape(x)) for x in _blobs(_like(a, tint, 18))]
    real = [r for r in real if 6 * size <= r[1] <= 110 * size]     # small things only: a coat of the same colour is not a prop
    if not real:
        return []
    known = np.zeros(a.shape[:2], bool)
    for x, _, _ in real:
        known[x[:, 0], x[:, 1]] = True
    known, out = _grow(known, round(near * size)), []
    lengths, slim = [r[1] for r in real], [r[1] / r[2] for r in real]
    short, long = max(8 * size, 0.5 * float(np.median(lengths))), 2.2 * max(lengths)
    round_, thin = 0.6 * float(np.median(slim)), 2.5 * max(slim)
    for x in _blobs(_like(b, tint, strength)):
        ln, w = _shape(x)
        if not (short <= ln <= long and round_ <= ln / w <= thin) or known[x[:, 0], x[:, 1]].mean() > 0.3:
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
    ap.add_argument("--tint", required=True, type=lambda v: tuple(float(c) for c in v.split(",")), help="the tint used in the layout: r,g,b from 0 to 1")
    a = ap.parse_args(argv)
    im = Image.open(a.painted)
    found = find_strays(Image.open(a.layout), im, a.tint)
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
