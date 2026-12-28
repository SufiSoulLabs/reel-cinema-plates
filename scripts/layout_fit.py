"""Does a painted key picture still sit on its 3D layout? Run it on every one before any video.

The painter sometimes returns a lovely picture of a different pose or street. Used as a start or end frame it makes the film jump, because the
video model gets a picture and a guide that disagree. The score compares outlines only, so subject, colour and light do not matter.
On our stills good matches scored 0.28 to 0.53 (people, car, whale, clouds, village), wrong ones 0.11 to 0.15, unrelated pictures 0.
Hero boxes scored 0.22 to 0.61 when right and 0.09 when wrong. A score near 0.22 means: look at it.

A right street can hide a wrong pose in one overall score, so always give the hero's box too (left, top, right, bottom in layout pixels):

    python scripts/layout_fit.py layout.png painted.png --hero 60,520,420,1160

Better, give the hero's true shape (`mask_frames/` of a `ttm_guide` render). Then only its rim is scored, so a tilted head, a cape on the wrong side
or a moved wheel shows. On *Monsoon* the best pictures scored 0.31 to 0.48 and wrong poses -0.12 to 0.12, but a right pose shifted by a few pixels also
scored 0.12: under `RIM` means look, with `limb_check.py`'s overlap beside it. `--show` draws the true rim on the painting:

    python scripts/layout_fit.py layout.png painted.png --mask mask_0308.png --show look.png
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

GOOD = 0.22
RIM = 0.20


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


def rim_fit(layout: Image.Image, painted: Image.Image, mask: Image.Image) -> float:
    """How well the painting follows the hero's true rim, averaged over small tiles so a long good leg cannot hide a wrong head. Below `RIM`: look before pinning it."""
    a, b = _outlines(layout), _outlines(painted)
    m = np.asarray(mask.convert("L").resize((a.shape[1], a.shape[0]), Image.Resampling.LANCZOS), float) / 255
    rim = np.hypot(*np.gradient(_blur(m, 1.2)))
    if rim.max() < .05:
        raise ValueError("the mask is empty: mark the hero with RCP_BLENDER['mark_ttm_mask'] and render mode ttm_guide")
    t, got = 64, []
    for y in range(0, a.shape[0] - t // 2, t // 2):
        for x in range(0, a.shape[1] - t // 2, t // 2):
            here = slice(y, y + t), slice(x, x + t)
            if rim[here].sum() < rim.max() * 40:
                continue
            w = _blur((rim[here] > .05).astype(float), 3)
            p, q = a[here] * w, b[here] * w
            got.append(float((p * q).sum() / (np.sqrt((p * p).sum() * (q * q).sum()) + 1e-9)))
    return sum(got) / max(1, len(got))


def show_rim(painted: Image.Image, mask: Image.Image) -> Image.Image:
    out = painted.convert("RGB")
    line = mask.convert("L").resize(out.size, Image.Resampling.LANCZOS).point(lambda v: 255 * (v > 127)).filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
    out.paste((255, 0, 255), (0, 0), line)
    return out


def cut_out(painted: Image.Image, mask: Image.Image, grow: int = 6) -> Image.Image:
    """The hero alone on plain grey, for use as the last reference: same face, clothes or paintwork in every picture, without copying the old background."""
    m = mask.convert("L").resize(painted.size, Image.Resampling.LANCZOS)
    box = m.point(lambda v: 255 * (v > 127)).getbbox()
    if not box:
        raise ValueError("the mask is empty")
    m = m.filter(ImageFilter.MaxFilter(2 * grow + 1)).filter(ImageFilter.GaussianBlur(2))
    out = Image.new("RGB", painted.size, (118, 118, 118))
    out.paste(painted.convert("RGB"), (0, 0), m)
    pad = round(.02 * painted.width) + grow
    return out.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(out.width, box[2] + pad), min(out.height, box[3] + pad)))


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
    ap.add_argument("--mask", type=Path, help="the hero's true shape, white on black")
    ap.add_argument("--show", type=Path, help="write the painting with the true rim drawn on it (needs --mask)")
    ap.add_argument("--cut", type=Path, help="write the hero alone on grey, as a reference for the next picture (needs --mask)")
    a = ap.parse_args(argv)
    if (a.show or a.cut) and not a.mask:
        ap.error("--show and --cut need --mask")
    lay, art = Image.open(a.layout), Image.open(a.painted)
    got = {"whole": fit(lay, art), **({"hero": fit(lay, art, a.hero)} if a.hero else {})}
    ok = min(got.values()) >= GOOD
    if a.mask:
        got["rim"] = rim_fit(lay, art, Image.open(a.mask))
        ok = ok and got["rim"] >= RIM
        if a.show:
            show_rim(art, Image.open(a.mask)).save(a.show)
        if a.cut:
            cut_out(art, Image.open(a.mask)).save(a.cut)
    print("ok" if ok else "MISMATCH", " ".join(f"{k} {v:.2f}" for k, v in got.items()), a.painted.name, "" if a.hero or a.mask else "(hero not checked: pass --mask or --hero)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
