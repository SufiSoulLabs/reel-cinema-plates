#!/usr/bin/env python3
"""Look for picture faults that the tempo gate cannot see: smearing, flicker and colour drift ($0.00 CPU).

It measures only the picture, so it works for any subject. It does not judge anatomy, faces or taste: it tells you which frames
to open at full size.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

GRID = (12, 8)      # rows, columns of picture tiles


def read_frames(video: Path | str, *, width: int = 432) -> tuple[np.ndarray, float]:
    """Decode to (frames, height, width, 3) uint8 at a small, fixed width, plus the frame rate."""
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                                   "-of", "json", str(video)], text=True)
    s = json.loads(raw)["streams"][0]
    num, _, den = s["r_frame_rate"].partition("/")
    w = min(width, int(s["width"])) // 2 * 2
    h = int(round(int(s["height"]) * w / int(s["width"]))) // 2 * 2
    out = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    n = len(out) // (w * h * 3)
    return np.frombuffer(out[: n * w * h * 3], np.uint8).reshape(n, h, w, 3), float(num) / float(den or 1)


def _tiles(a: np.ndarray) -> np.ndarray:
    r, c = GRID
    h, w = a.shape[0] // r * r, a.shape[1] // c * c
    return a[:h, :w].reshape(r, h // r, c, w // c).mean(axis=(1, 3))


def _ranges(flags: np.ndarray, *, join: int = 2, least: int = 2) -> list[list[int]]:
    out: list[list[int]] = []
    for i in np.flatnonzero(flags):
        if out and i - out[-1][1] <= join:
            out[-1][1] = int(i)
        else:
            out.append([int(i), int(i)])
    return [r for r in out if r[1] - r[0] + 1 >= least]


def check_frames(frames: np.ndarray, fps: float, *, reference: np.ndarray | None = None) -> dict[str, Any]:
    """Return frame ranges (counted from 0) that deserve a look, with the numbers behind them."""
    n = len(frames)
    if n < 3:
        raise ValueError("picture_check needs at least 3 frames")
    detail, change, moved, colour, jump2 = [], [], [], [], []
    grays: list[np.ndarray] = []
    for i, f in enumerate(frames):
        rgb = f.astype(np.float32) / 255.0
        g = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
        fine = np.abs(4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
        # fine detail compared with the coarse edges of the same tile, so an empty sky is not called blurred
        coarse = np.abs(g[4:, 2:-2] - g[:-4, 2:-2]) + np.abs(g[2:-2, 4:] - g[2:-2, :-4])
        d, e = _tiles(fine), _tiles(coarse)
        detail.append(np.where(e > 0.012, d / np.maximum(e, 1e-6), np.nan))
        colour.append(np.concatenate([_tiles(rgb[..., k]).ravel() for k in range(3)]))
        change.append(_tiles(np.abs(g - grays[-1])) if grays else np.zeros(GRID, np.float32))
        # change measured against the tile's own contrast, so dark or soft scenes count the same as bright, crisp ones
        moved.append(np.where(e > 0.012, change[-1] / np.maximum(e, 1e-6), 0.0))
        jump2.append(float(np.abs(g - grays[-2]).mean()) if len(grays) > 1 else 0.0)
        grays = [*grays[-1:], g]
    det, chg, mov = np.stack(detail), np.stack(change), np.stack(moved)
    step = chg.mean(axis=(1, 2))

    # Smear: busy tiles that are moving and have lost fine detail compared with this film's own calm tiles.
    calm = det[mov <= np.median(mov)]
    base = float(np.nanmedian(calm)) if np.isfinite(calm).any() else float("nan")
    moving = np.isfinite(det) & (mov > 0.12)
    soft = moving & (det < 0.60 * base) if np.isfinite(base) else np.zeros_like(moving)
    share = soft.sum(axis=(1, 2)) / np.maximum(1, np.isfinite(det).sum(axis=(1, 2)))
    usual = float(np.median(share))         # a steady soft background is a look; a sudden loss of detail is a fault
    smear = _ranges(share - usual > 0.12)

    # Flicker: a frame unlike both neighbours, while the neighbours match each other.
    odd = np.zeros(n, bool)
    for i in range(1, n - 1):
        into, out = step[i], step[i + 1]
        odd[i] = min(into, out) > 0.012 and jump2[i + 1] < 0.45 * min(into, out)

    rep: dict[str, Any] = {
        "frames": n, "fps": round(float(fps), 3),
        "smear": {"ranges": smear, "worst_frame": int(share.argmax()), "worst_share": round(float(share.max()), 3), "usual_share": round(usual, 3)},
        "flicker": {"frames": [int(i) for i in np.flatnonzero(odd)]},
    }
    if reference is not None:
        ref = np.asarray(Image.fromarray(reference).convert("RGB").resize((frames.shape[2], frames.shape[1]), Image.Resampling.BOX), np.float32) / 255.0
        # palette only (sorted per channel), so camera and subject are free to move
        want = np.sort(np.stack([_tiles(ref[..., k]).ravel() for k in range(3)]), axis=1)
        gap = np.array([float(np.abs(np.sort(c.reshape(3, -1), axis=1) - want).mean()) for c in colour])
        rep["palette"] = {"ranges": _ranges(gap > 0.12, least=6), "worst_frame": int(gap.argmax()), "worst_gap": round(float(gap.max()), 3)}
    rep["look_at"] = sorted({int(f) for f in ([rep["smear"]["worst_frame"]] if smear else [])
                             + [(a + b) // 2 for a, b in smear] + rep["flicker"]["frames"][:6]
                             + ([rep["palette"]["worst_frame"]] if rep.get("palette", {}).get("ranges") else [])})
    rep["ok"] = not rep["look_at"]
    return rep


def check_video(video: Path | str, *, reference: Path | str | None = None, sheet: Path | str | None = None) -> dict[str, Any]:
    """Check one film. `reference` is an approved look frame; `sheet` saves the frames worth opening."""
    frames, fps = read_frames(video)
    rep = check_frames(frames, fps, reference=np.asarray(Image.open(reference).convert("RGB")) if reference else None)
    if sheet and rep["look_at"]:
        Image.fromarray(np.concatenate([frames[i] for i in rep["look_at"][:8]], axis=1)).save(sheet)
        rep["sheet"] = str(sheet)
    return rep


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("video", type=Path)
    ap.add_argument("--reference", type=Path, help="approved look frame, to spot colours drifting away from it")
    ap.add_argument("--sheet", type=Path, help="save the frames worth opening side by side")
    a = ap.parse_args()
    rep = check_video(a.video, reference=a.reference, sheet=a.sheet)
    print(json.dumps(rep, indent=2))
    return 0 if rep["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
