"""Is the movement right? The checks and pictures to make BEFORE any filming, and again on the film. numpy, Pillow and FFmpeg.

    from scripts.movement_check import review
    review(F, [pose_at(w) for w in every_step])            # in the script that moves the body: all faults of a whole run, each with its worst step

    python scripts/movement_check.py clip LAYOUT.mp4 OUT.mp4 --slow 4                # for the owner: twice at real speed, then slowly
    python scripts/movement_check.py sheet OUT.jpg LAYOUT.mp4 FILM.mp4 --from 1 --to 37   # every frame, layout above film. --slow 4,1 when one of them runs 4x slow

Iron Kick's leap went to the owner twice with legs that changed in mid-air. Each time a sample of frames and the joint limits had passed.
So: every frame, side by side, and the owner sees the rough movement first.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def review(F: Any, poses: list, fps: float = 24) -> list[str]:
    """Every pose through the joint and hip checks, the whole run through the change-of-mind check. `poses` lie one even step of WORLD time apart."""
    from scripts import body_check
    poses = [p if isinstance(p, tuple) else F.pose(p) for p in poses]
    worst: dict[str, tuple[float, int, str, int]] = {}
    for n, p in enumerate(poses):
        for line in body_check.joints(F, p):
            name, value = line.split(":")[0], float(re.search(r": (-?\d+)", line)[1])
            top, at, text, count = worst.get(name, (-1e9, 0, "", 0))
            worst[name] = (value, n, line, count + 1) if value > top else (top, at, text, count + 1)
    return [f"{text} (worst at step {at}, {count} of {len(poses)} steps)" for _, at, text, count in worst.values()] + body_check.dithers(F, poses, fps)


def clip(layout: Path, out: Path, slow: int = 4) -> None:
    """A rough layout rendered `slow` times slower, made into something a person can judge."""
    real = f"select='not(mod(n,{slow}))',setpts=N/24/TB,tpad=stop_mode=clone:stop_duration=0.5"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(layout), "-filter_complex",
                    f"[0:v]split=3[a][b][c];[a]{real}[x];[b]{real}[y];[c]setpts=N/24/TB[z];[x][y][z]concat=n=3:v=1[v]",
                    "-map", "[v]", "-r", "24", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(out)], check=True)


def sheet(out: Path, films: list[Path], first: int, last: int, slow: list[int] | None = None, wide: int = 240, across: int = 8) -> int:
    """Every film frame from `first` to `last` (counted from 1), the films above each other. Returns the number of frames shown."""
    from PIL import Image, ImageDraw
    slow = slow or [1] * len(films)
    if len(slow) != len(films) or not 1 <= first <= last:
        raise ValueError("give one --slow per film, and a stretch that starts at 1 or later")
    rows = []
    with tempfile.TemporaryDirectory() as room:
        for k, (film, s) in enumerate(zip(films, slow)):
            want = f"between(n,{(first - 1) * s},{(last - 1) * s})*not(mod(n,{s}))"
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(film), "-vf", f"select='{want}',scale={wide}:-2", "-fps_mode", "passthrough", f"{room}/{k}_%04d.png"], check=True)
            rows.append([Image.open(p).convert("RGB") for p in sorted(Path(room).glob(f"{k}_*.png"))])
    count = last - first + 1
    if any(len(r) != count for r in rows):
        raise ValueError(f"frames found: {[len(r) for r in rows]}, wanted {count} of each. Is --slow right?")
    tall = sum(r[0].height for r in rows)
    page = Image.new("RGB", (min(across, count) * (wide + 4), -(-count // across) * (tall + 8)))
    for n in range(count):
        x, y = n % across * (wide + 4), n // across * (tall + 8)
        for r in rows:
            page.paste(r[n], (x, y))
            y += r[n].height
        ImageDraw.Draw(page).text((x + 6, n // across * (tall + 8) + 4), str(first + n), fill="yellow", stroke_width=2, stroke_fill="black")
    page.save(out, quality=88)
    return count


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    c = sub.add_parser("clip")
    c.add_argument("layout", type=Path)
    c.add_argument("out", type=Path)
    c.add_argument("--slow", type=int, default=4)
    s = sub.add_parser("sheet")
    s.add_argument("out", type=Path)
    s.add_argument("films", type=Path, nargs="+")
    s.add_argument("--from", dest="first", type=int, required=True)
    s.add_argument("--to", dest="last", type=int, required=True)
    s.add_argument("--slow", help="one number per film, such as 4,1")
    o = p.parse_args()
    if o.do == "clip":
        clip(o.layout, o.out, o.slow)
    else:
        print(sheet(o.out, o.films, o.first, o.last, [int(v) for v in o.slow.split(",")] if o.slow else None), "frames: look at every one")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
