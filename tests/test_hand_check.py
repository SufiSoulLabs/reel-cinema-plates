"""Every hand gets looked at, large, and compared with the fingers its own 3D hand shows."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.hand_check import FINGERS, body, boxes, main, project, sheet


def _flat_hand():
    """A plain open left hand in the x-z plane, fingers up, seen square on by a camera at -y."""
    H, T = {"hand_l": np.array([0, 0, 1.0])}, {}
    for i, n in enumerate(FINGERS):
        x = 0.03 * (i - 2)
        for j in (1, 2, 3):
            H[f"{n}_{j:02d}_l"], T[f"{n}_{j:02d}_l"] = np.array([x, 0, 1.06 + 0.03 * j]), np.array([x, 0, 1.09 + 0.03 * j])
    for k in list(H):
        H[k[:-1] + "r"] = H[k] + [0, 50, 0]
    for k in list(T):
        T[k[:-1] + "r"] = T[k] + [0, 50, 0]
    return SimpleNamespace(H=H, T=T), ({k: np.eye(3) for k in H}, {k: v.copy() for k, v in H.items()})


def test_projection_centres_the_target_and_scales_with_distance():
    p = project([[0, 0, 1], [0.1, 0, 1]], (0, -1, 1), (0, 0, 1), 36, (768, 1344))
    assert np.allclose(p[0], [384, 672, 1]) and p[1][0] == pytest.approx(384 + 134.4)


def test_square_on_shows_five_and_edge_on_shows_fewer():
    F, pose = _flat_hand()
    size = (768, 1344)
    front = boxes(F, pose, (0, -1, 1.1), (0, 0, 1.1), 36, size)["l"]
    assert front["seen"] == list(FINGERS)
    edge = boxes(F, pose, (-1, 0, 1.1), (0, 0, 1.1), 36, size)["l"]
    assert len(edge["seen"]) == 1
    x0, y0, x1, y1 = front["box"]
    assert x0 < 384 < x1 and y0 < 672 < y1


def test_sheet_and_size_warning(tmp_path):
    Image.new("RGB", (768, 1344), (90, 90, 90)).save(tmp_path / "a.png")
    Image.new("RGB", (768, 1344), (200, 120, 90)).save(tmp_path / "b.png")
    out = sheet(Image.open(tmp_path / "a.png"), Image.open(tmp_path / "b.png"), [(0, 0, 100, 140), (300, 300, 420, 400)])
    assert out.size == (2 * 528, 1048) and out.getpixel((260, 260)) == (90, 90, 90) and out.getpixel((260, 800)) == (200, 120, 90)
    assert main(["ready", "0,0,100,100"]) == 1 and main(["ready", "0,0,300,300"]) == 0
    assert main(["sheet", str(tmp_path / "s.png"), str(tmp_path / "a.png"), str(tmp_path / "b.png"), "0,0,100,100"]) == 0 and (tmp_path / "s.png").exists()


def test_body_sheet_shows_dark_legs_on_dark_water(tmp_path):
    a, b = Image.new("RGB", (400, 800), (10, 12, 16)), Image.new("RGB", (400, 800), (10, 12, 16))
    for x in (150, 200, 250):                                   # three legs painted where the layout has two
        b.paste((16, 26, 28), (x, 500, x + 20, 760))
        if x != 200:
            a.paste((16, 26, 28), (x, 500, x + 20, 760))
    a.save(tmp_path / "a.png"), b.save(tmp_path / "b.png")
    assert main(["body", str(tmp_path / "s.png"), str(tmp_path / "a.png"), str(tmp_path / "b.png"), "100,40,320,780"]) == 0
    out = np.asarray(Image.open(tmp_path / "s.png")).astype(int)[500, :, 1]
    legs = [int((np.diff((out[k * 768:k * 768 + 760] > 60).astype(int)) == 1).sum()) for k in (2, 3)]
    assert legs == [2, 3]


@pytest.mark.skipif(not os.environ.get("MPFB_DATA"), reason="needs MPFB_DATA")
def test_real_hand_fanned_toward_the_camera_shows_all_five():
    import scripts.posed_figure as F
    A = lambda *v: np.array(v, float)
    base = dict(pel=A(0, 0, .9), pit=0, yaw=0, roll=0, sp=0, tw=0, hp=0, hl=A(.45, -.35, 1.3), hr=A(-.3, 0, .9), el=A(.4, 1, 0), er=A(-.4, 1, 0), fl=A(.1, 0, .075, 0, 0),
                fr=A(-.1, 0, .075, 0, 0), kl=A(.1, -1, 0), kr=A(-.1, -1, 0), al=A(0, 0, 1), ar=A(0, 0, -1), cl=0, cr=0, sl=10, nl=A(0, -1, 0))
    assert boxes(F, base, (.45, -2, 1.35), (.45, 0, 1.35), 35, (768, 1344))["l"]["seen"] == list(FINGERS)
