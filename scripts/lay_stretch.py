"""Lay true 3D things over PART of a film: a ball, coin or bullet the video model lost for a second.

    python scripts/lay_stretch.py film.mp4 overlay_frames/ out.mp4 [--tint 1.05,1.01,.91]

overlay_frames holds frame_0183.png and so on from blender_worker's mode `overlay`, at the film's size; the number is the film frame, from 1. Frames without a picture stay as they are.
Render them without motion blur, or a small fast thing washes out. Mist in the scene leaves the thing partly see-through and pale: it is made solid here, and its darks deep again.
For a thing that is seen all through the film use lay_over.sh.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def lay(under: np.ndarray, over: np.ndarray, solid: float, white: float, tint=(1, 1, 1)) -> np.ndarray:
    """`solid`: the alpha that counts as fully solid; `white`: the value that counts as white. Both 0 to 255, measured over all frames."""
    a = np.clip(over[..., 3:] / solid, 0, 1)
    colour = np.clip(over[..., :3] / white, 0, 1.15) ** 2.1 * 205 * np.asarray(tint, float)
    return under * (1 - a) + np.clip(colour, 0, 255) * a


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("film")
    p.add_argument("frames", type=Path)
    p.add_argument("out")
    p.add_argument("--tint", default="1,1,1")
    o = p.parse_args()
    over = {int(re.findall(r"\d+", f.stem)[-1]): np.asarray(Image.open(f).convert("RGBA").filter(ImageFilter.GaussianBlur(.6))).astype(float) for f in sorted(o.frames.glob("frame_*.png"))}
    if not over:
        raise SystemExit("no frame_*.png in " + str(o.frames))
    inside = np.concatenate([v[v[..., 3] > .6 * v[..., 3].max()] for v in over.values() if v[..., 3].max() > 40])
    solid, white = np.percentile(inside[:, 3], 60), np.percentile(inside[:, :3].mean(1), 97)
    rate = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", o.film], text=True).strip()
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["ffmpeg", "-v", "error", "-i", o.film, f"{d}/%05d.png"], check=True)
        for n, v in over.items():
            f = Path(d) / f"{n:05d}.png"
            under = np.asarray(Image.open(f).convert("RGB")).astype(float)
            Image.fromarray(lay(under, v, solid, white, [float(x) for x in o.tint.split(",")]).round().astype("uint8")).save(f)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", rate, "-i", f"{d}/%05d.png", "-i", o.film, "-map", "0:v", "-map", "1:a?", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                        "-c:v", "libx264", "-crf", "10", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "copy", o.out], check=True)
    print(f"laid over {len(over)} frames, {min(over)} to {max(over)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
