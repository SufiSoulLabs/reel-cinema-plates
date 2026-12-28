"""Has the painter added a leg or an arm, or moved the person? Compare the painted outline with the 3D one, which knows the right answer.

    python scripts/limb_check.py mask_0004.png painted.png [painted.png ...]     # best first; needs `pip install rembg onnxruntime` to outline a painting

The 3D outline comes from a `ttm_guide` render (`mask_frames/`), after `RCP_BLENDER["mark_ttm_mask"]([her body and clothes])`.
Counts the separate pieces crossed line by line, on rows and on columns: a third leg makes 3 where the 3D has 2. Clothes that hang differently can also add
a piece, so an alarm means LOOK, not reject. It cannot see an extra limb lying in front of the body, so `hand_check.py body` still has the last word.
`overlap` is the shared share of both outlines: cloth on the wrong side gave .29, good *Monsoon* pictures .66 to .86. It misses a turned or straightened
head (.84), which `layout_fit.py --mask` sees; that one in turn punishes a shift of a few pixels like a wrong pose. Rank by both, then look.
`moved` is how far she stands from her 3D place, as a share of her height: a moved start or end picture fights the layout in the video.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

MOVED = 0.03         # at .046 an opening picture made her legs cross and slide in the finished film; good pictures measured .008 to .02


def _runs(line: np.ndarray, least: int) -> int:
    d = np.diff(np.r_[0, line.astype(int), 0])
    return int((np.flatnonzero(d == -1) - np.flatnonzero(d == 1) >= least).sum())


def _stretches(truth: np.ndarray, painted: np.ndarray, size: float) -> list[tuple[int, int]]:
    """Runs of rows where the painting has more pieces than the 3D has anywhere close by."""
    least, reach, long = max(3, round(size * .02)), max(1, round(size * .05)), max(2, round(size * .025))
    want = np.array([_runs(r, least) for r in truth])
    near = np.array([want[max(0, i - reach):i + reach + 1].max() for i in range(len(want))])
    more = np.array([_runs(r, least) for r in painted]) > np.maximum(near, 1)
    d = np.diff(np.r_[0, more.astype(int), 0])
    return [(int(a), int(b)) for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)) if b - a >= long]


def check(truth: Any, painted: Any) -> dict[str, Any]:
    """Two outlines of the same shape (True or white = the person) to `rows` and `columns` with too many pieces, `moved` and `overlap`."""
    t, p = (np.asarray(m) > (0 if np.asarray(m).dtype == bool else 127) for m in (truth, painted))
    if t.shape != p.shape:
        raise ValueError(f"different shapes: {t.shape} and {p.shape}")
    if not t.any() or not p.any():
        raise ValueError("an outline is empty: mark the person with mark_ttm_mask before the ttm_guide render" if not t.any() else "no person found in the painting")
    ys, xs = np.nonzero(t)
    size = float(max(np.ptp(ys), np.ptp(xs)) + 1)
    k = max(1, round(size / 120))
    a, b, best = t[::k, ::k], p[::k, ::k], (-1.0, 0, 0)
    n = round(.25 * size / k)
    pad = np.pad(b, n)
    for dy in range(-n, n + 1):
        for dx in range(-n, n + 1):
            hit = float((a & pad[n + dy:n + dy + a.shape[0], n + dx:n + dx + a.shape[1]]).sum())
            if hit > best[0] or (hit == best[0] and abs(dy) + abs(dx) < abs(best[1]) + abs(best[2])):
                best = (hit, dy, dx)
    return {"rows": _stretches(t, p, size), "columns": _stretches(t.T, p.T, size), "moved": round(float(np.hypot(best[1], best[2])) * k / size, 3),
            "overlap": round(float((t & p).sum() / (t | p).sum()), 2)}


def outline(picture: Image.Image, session: Any = None) -> Image.Image:
    """The people in a picture, as a white shape on black."""
    from rembg import new_session, remove
    return remove(picture.convert("RGB"), session=session or new_session("u2net_human_seg"), only_mask=True)


def main(argv: list[str] | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) < 2:
        print(__doc__)
        return 2
    from rembg import new_session

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from scripts.layout_fit import crop_to
    truth, s, found = Image.open(a[0]).convert("L"), new_session("u2net_human_seg"), []
    for name in a[1:]:
        found.append((name, check(truth, crop_to(outline(Image.open(name), s), *truth.size).convert("L"))))
    good = lambda r: not r["rows"] and not r["columns"] and r["moved"] <= MOVED
    for name, r in sorted(found, key=lambda f: (not good(f[1]), len(f[1]["rows"]) + len(f[1]["columns"]), f[1]["moved"])):
        print("ok  " if good(r) else "LOOK", name, r)
    return 0 if any(good(r) for _, r in found) else 1


if __name__ == "__main__":
    raise SystemExit(main())
