"""Small things laid over the film: absent from every layout, true in the overlay, cut out where the scene covers them."""
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

CHECK = r'''
import json, os, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); out = Path(sys.argv[2])
import numpy as np; from PIL import Image; import scripts.blender_worker as B
(out / "s.py").write_text("""
import bpy
def ball(name, x, y, r, tint):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, 0)); o = bpy.context.object; o.name = name; RCP_BLENDER["tag_clay_role"](o, "hero", tint, .5); return o
ball("rock", 0, 0, 1, (.2, .2, .2)); coins = [ball("free", -1.6, 0, .3, (1, .05, .02)), ball("half", 1, 2, .5, (1, .05, .02))]
coins[0].hide_render = False; coins[0].keyframe_insert("hide_render", frame=1)
RCP_BLENDER["mark_overlay"](coins)
c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); bpy.context.collection.objects.link(c); c.location = (0, -9, 0); c.rotation_euler = (1.5708, 0, 0); bpy.context.scene.camera = c
""")
px = {}
for mode in ("clay_layout", "overlay"):
    B.render_blender_beat(out / "s.py", out / mode, num_frames=2, width=128, height=128, samples=4, mode=mode, fps=24, backend="local")
    px[mode] = Image.open(out / mode / "frames/frame_0001.png")
clay = np.asarray(px["clay_layout"].convert("RGB"), int); lay = np.asarray(px["overlay"], int)
seen = lay[..., 3] > 128; x = np.nonzero(seen)[1]
print("RESULT" + json.dumps({"mode": px["overlay"].mode, "red_in_clay": int(((clay[..., 0] - clay[..., 1]) > 60).sum()), "left": int((x < 50).sum()), "right": int((x > 78).sum()), "over_rock": int(seen[60:68, 60:68].sum()), "red": float((lay[..., 0] - lay[..., 1])[seen].mean())}), flush=True); os._exit(0)
'''


@pytest.mark.skipif(importlib.util.find_spec("bpy") is None, reason="needs `pip install bpy==4.5.0` (Python 3.11)")
def test_marked_things_leave_the_layout_and_come_back_cut_out(tmp_path: Path) -> None:
    raw = subprocess.run([sys.executable, "-c", CHECK, str(ROOT), str(tmp_path)], capture_output=True, text=True, timeout=300)
    assert "RESULT" in raw.stdout, raw.stderr[-2000:]
    r = json.loads(raw.stdout.split("RESULT")[1].splitlines()[0])
    assert r["mode"] == "RGBA" and r["red_in_clay"] == 0
    assert r["left"] > 40 and r["red"] > 40
    assert 5 < r["right"] and r["over_rock"] == 0      # the one behind the rock shows only its free side


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
def test_lay_over_keeps_the_film_and_places_the_thing(tmp_path: Path) -> None:
    np = pytest.importorskip("numpy")
    from PIL import Image

    (tmp_path / "o").mkdir()
    for f in range(4, 10):
        a = np.zeros((192, 108, 4), "uint8")
        a[80:100, 40:60] = (220, 160, 40, 255)
        Image.fromarray(a).save(tmp_path / f"o/frame_{f:04d}.png")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=0x203040:s=54x96:r=24", "-frames:v", "6", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", str(tmp_path / "f.mp4")], check=True)
    cmd = ["bash", str(ROOT / "scripts/lay_over.sh"), str(tmp_path / "f.mp4"), str(tmp_path / "o"), "4", str(tmp_path / "x.mp4")]
    subprocess.run(cmd, check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp_path / "x.mp4"), "-vf", "scale=in_color_matrix=bt709:in_range=tv", str(tmp_path / "x%d.png")], check=True)
    pics = sorted(tmp_path.glob("x?.png"))
    last = np.asarray(Image.open(pics[-1]).convert("RGB"), int)
    assert len(pics) == 6 and last.shape == (192, 108, 3)
    assert abs(last[90, 50] - (220, 160, 40)).max() < 12 and abs(last[20, 20] - (32, 48, 64)).max() < 8
    (tmp_path / "o/frame_0009.png").unlink()
    assert subprocess.run(cmd, capture_output=True).returncode != 0
