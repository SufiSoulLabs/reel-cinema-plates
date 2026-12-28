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
from pathlib import Path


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


def put(take: Path, slow_clip: Path, a: int, b: int, out: Path, first: int = 1, slow: int = 4) -> None:
    """The frames between a and b come from the slow clip; a and b themselves, and the sound, stay the take's own. No cross-fade: that doubles edges."""
    i, k = a - first, b - first
    size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(take)],
                          capture_output=True, text=True, check=True).stdout.strip().replace("x", ":")
    _run("-i", str(take), "-i", str(slow_clip), "-filter_complex",
         f"[1:v]select=not(mod(n\\,{slow}))*gt(n\\,0),setpts=N/FRAME_RATE/TB[s0];[0:v]setsar=1,split=2[x][z];[x]trim=end_frame={i + 1},setpts=PTS-STARTPTS[h];"
         f"[s0]trim=end_frame={b - a - 1},setpts=PTS-STARTPTS,scale={size}:flags=lanczos,setsar=1[m];"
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
        if name != "ends":
            q.add_argument("--slow", type=int, default=4)
    o = p.parse_args()
    if o.do == "plan":
        print(plan(o.a, o.b, o.slow))
    elif o.do == "ends":
        print(*ends(o.take, o.a, o.b, o.out, o.first))
    else:
        put(o.take, o.slow_clip, o.a, o.b, o.out, o.first, o.slow)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
