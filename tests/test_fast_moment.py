import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.blender_worker import scene_time
from scripts.fast_moment import ends, plan, put


def test_plan_fits_the_video_model_and_the_stretched_clock():
    p = plan(318, 340, 4)
    assert (p["frames"] - 1) % 8 == 0 and p["last"] - p["first"] + 1 == p["frames"]
    assert scene_time(p["first"], 4) == 318 and scene_time(p["last"], 4) == p["to"]
    assert scene_time(p["first"] + 1, 4) == 318.25 and scene_time(7) == 7
    assert plan(10, 21, 4)["to"] == 22


def _shade(clip, n):
    return [b for b in subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-vf", "scale=1:1:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout[:n]]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
def test_the_slow_part_goes_back_at_full_speed_and_nothing_else_moves(tmp_path: Path):
    def clip(name, n, luma):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=black:s=64x64:r=24,format=yuv420p,geq=lum='{luma}':cb=128:cr=128", "-frames:v", str(n), "-crf", "4", str(tmp_path / name)], check=True)
        return tmp_path / name

    take, slow = clip("take.mp4", 30, "40+N"), clip("slow.mp4", 33, "150+N")      # the take starts with scene frame 4; frames 10 to 18 are filmed again, 4 times slower
    out = tmp_path / "out.mp4"
    put(take, slow, 10, 18, out, first=4, slow=4)
    was, now = _shade(take, 30), _shade(out, 40)
    assert len(now) == 30
    assert all(abs(x - y) <= 2 for x, y in zip(was[:7] + was[14:], now[:7] + now[14:]))
    step = [b - a for a, b in zip(now[7:13], now[8:14])]
    assert min(now[7:14]) > 140 and all(3 <= d <= 6 for d in step)
    assert len([p for p in ends(take, 10, 18, tmp_path / "e", first=4) if p.is_file()]) == 2
