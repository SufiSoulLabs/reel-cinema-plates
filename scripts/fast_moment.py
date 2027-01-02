"""Film a fast moment (a dropping hand, a kick, a wing) slowly, then put it back at full speed.

LTX packs 8 frames into one, so a limb that crosses the picture in a few frames smears. Blender knows every moment in between: render the
layout of only those frames `slow` times slower, film it between two clean pictures of the finished take, and keep every `slow`-th frame.

    python scripts/fast_moment.py plan 318 340 --slow 4          # which pictures to render (render_blender_beat(..., slow=4, frame_list=...)) and film
    python scripts/fast_moment.py ends take.mp4 318 340 --first 4 out/     # the two clean pictures, from the take itself
    python scripts/fast_moment.py put take.mp4 slow.mp4 318 340 --first 4 --slow 4 out.mp4

Frames are the scene's own numbers; `--first` is the scene frame the take starts with. Choose ends where the limb is still, or out of sight.
"""
from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import numpy as np


def plan(a: int, b: int, slow: int = 4) -> dict[str, int]:
    """Pictures `first` to `last` on the stretched clock. LTX films 8n+1 frames, so the span is widened at its end until it fits."""
    if b <= a or slow < 2:
        raise ValueError("need a < b and slow of 2 or more")
    while ((b - a) * slow) % 8:
        b += 1
    return {"from": a, "to": b, "first": (a - 1) * slow + 1, "last": (b - 1) * slow + 1, "frames": (b - a) * slow + 1}


def _run(*cmd: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", *cmd], check=True)


def ends(take: Path, a: int, b: int, out: Path, first: int = 1) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    made = [out / f"end_{f:04d}.png" for f in (a, b)]
    for f, p in zip((a, b), made):
        _run("-i", str(take), "-vf", rf"select=eq(n\,{f - first}),scale=in_color_matrix=bt709:in_range=tv", "-frames:v", "1", str(p))
    return made


def _small(clip: Path, frames: list[int]) -> np.ndarray:
    """The named frames, tiny, as (frame, pixel, rgb) from 0 to 1."""
    pick = "+".join(rf"eq(n\,{n})" for n in frames)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-vf", rf"select={pick},scale=72:128:flags=area:in_color_matrix=bt709:in_range=tv,format=rgb24",
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 72 * 128, 3) / 255


def _terms(c: np.ndarray) -> np.ndarray:
    r, g, b = c.T
    return np.stack([np.ones_like(r), r, g, b, r * r, g * g, b * b, r * g, g * b, r * b], 1)


def colour_table(have: np.ndarray, want: np.ndarray, out: Path, n: int = 33) -> Path:
    """The video model shifts colours a little in every clip. Both clips show the same moments, so the shift can be read off pixel by pixel."""
    x = _terms(have)
    fit = np.linalg.solve(x.T @ x + 1e-5 * len(x) * np.eye(x.shape[1]), x.T @ (want - have))
    k = np.linspace(0, 1, n)
    grid = np.stack([g.ravel() for g in np.meshgrid(k, k, k, indexing="ij")][::-1], 1)      # .cube: red runs fastest
    out.write_text(f"LUT_3D_SIZE {n}\n" + "\n".join("%.5f %.5f %.5f" % tuple(v) for v in np.clip(grid + _terms(grid) @ fit, 0, 1)) + "\n")
    return out


def end_table(have: np.ndarray, want: np.ndarray, out: Path, n: int = 33) -> Path:
    """Shift and stretch each colour channel so that one picture of the slow clip gets the take's light. Mild: it cannot go grey."""
    gain = np.clip(want.std(0) / np.maximum(have.std(0), 1e-3), .8, 1.25)
    k = np.linspace(0, 1, n)
    grid = np.stack([g.ravel() for g in np.meshgrid(k, k, k, indexing="ij")][::-1], 1)
    out.write_text(f"LUT_3D_SIZE {n}\n" + "\n".join("%.5f %.5f %.5f" % tuple(v) for v in np.clip((grid - have.mean(0)) * gain + want.mean(0), 0, 1)) + "\n")
    return out


def _fit_joins_best(have: np.ndarray, want: np.ndarray) -> bool:
    """Which match looks closest to the take at the two joins, where an eye would catch a jump: pixel by pixel over the whole stretch, or the ends alone?
    Where the clips differ in more than colour (a blurred take against a sharp one) the first averages out to grey."""
    x = _terms(have.reshape(-1, 3))
    fit = np.linalg.solve(x.T @ x + 1e-5 * len(x) * np.eye(x.shape[1]), x.T @ (want - have).reshape(-1, 3))
    miss = [0., 0.]
    for e in (0, -1):
        h, w = have[e], want[e]
        gain = np.clip(w.std(0) / np.maximum(h.std(0), 1e-3), .8, 1.25)
        miss[0] += float(np.abs(np.clip(h + _terms(h) @ fit, 0, 1) - w).mean())
        miss[1] += float(np.abs(np.clip((h - h.mean(0)) * gain + w.mean(0), 0, 1) - w).mean())
    return miss[0] <= miss[1]


def put(take: Path, slow_clip: Path, a: int, b: int, out: Path, first: int = 1, slow: int = 4, match: bool = True, cut: int | None = None) -> None:
    """The frames between a and b come from the slow clip; a and b themselves, and the sound, stay the take's own. No cross-fade: that doubles edges.
    `match` brings the slow clip to the take's colours: pixel by pixel if both show the same picture, else from the two joins alone. `cut` is the first frame taken from the slow clip, if the two only agree some frames after `a`."""
    cut = a + 1 if cut is None else cut
    if not a < cut <= b:
        raise ValueError(f"cut must lie after {a} and not after {b}")
    i, k = cut - 1 - first, b - first
    size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(take)],
                          capture_output=True, text=True, check=True).stdout.strip().replace("x", ":")
    room = tempfile.TemporaryDirectory()
    tint = "null"
    if match:
        have, want = _small(slow_clip, [(f - a) * slow for f in range(a, b + 1)]), _small(take, [f - first for f in range(a, b + 1)])
        x, y = have.reshape(-1, 3), want.reshape(-1, 3)
        into, back = "scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=gbrp", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
        if _fit_joins_best(have, want):
            tint = f"{into},lut3d={colour_table(x, y, Path(room.name) / 'match.cube')},{back}"
        else:
            one, two = (end_table(have[e], want[e], Path(room.name) / f"end{e}.cube") for e in (0, -1))
            tint = f"{into},split=2[p][q];[p]lut3d={one}[p1];[q]lut3d={two}[q1];[p1][q1]blend=all_expr='A+(B-A)*min(1,(N+{cut - a})/{b - a})',{back}"
            print("colours matched from the two joins only: the clips differ in more than colour")
    _run("-i", str(take), "-i", str(slow_clip), "-filter_complex",
         f"[1:v]select=not(mod(n\\,{slow}))*gte(n\\,{(cut - a) * slow}),setpts=N/FRAME_RATE/TB[s0];[0:v]setsar=1,split=2[x][z];[x]trim=end_frame={i + 1},setpts=PTS-STARTPTS[h];"
         f"[s0]trim=end_frame={b - cut},setpts=PTS-STARTPTS,scale={size}:flags=lanczos,{tint},setsar=1[m];"
         f"[z]trim=start_frame={k},setpts=PTS-STARTPTS[t];[h][m][t]concat=n=3:v=1:a=0[v]",
         "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "copy",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(out))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    for name, files in (("plan", ()), ("ends", ("take",)), ("put", ("take", "slow_clip"))):
        q = sub.add_parser(name)
        for f in files:
            q.add_argument(f, type=Path)
        q.add_argument("a", type=int)
        q.add_argument("b", type=int)
        if files:
            q.add_argument("out", type=Path)
            q.add_argument("--first", type=int, default=1)
        if name == "put":
            q.add_argument("--cut", type=int, help="first frame from the slow clip, when the two agree only some frames after a")
        if name != "ends":
            q.add_argument("--slow", type=int, default=4)
    o = p.parse_args()
    if o.do == "plan":
        print(plan(o.a, o.b, o.slow))
    elif o.do == "ends":
        print(*ends(o.take, o.a, o.b, o.out, o.first))
    else:
        put(o.take, o.slow_clip, o.a, o.b, o.out, o.first, o.slow, cut=o.cut)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
