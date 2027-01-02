"""Pinned pictures inside a take, pictures cropped to the video's shape, several takes with the broken ones thrown out, and the stick figure."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import cinema_worker as cw
from scripts.layout_fit import crop_to
from scripts.look_frames import choose, takes

VFX = 'a = {"image_prompt_types_allowed": "T" if alpha else "TE", "custom_frames_injection": False,\n "one_image_ref_needed": True, "one_image_ref_only": True, "x": 1}\n'


def test_pins_are_switched_on_once_and_an_unknown_version_is_left_alone(tmp_path):
    f = tmp_path / "models/ltx2/vfx.py"
    f.parent.mkdir(parents=True)
    f.write_text(VFX)
    assert cw.allow_pinned_pictures(tmp_path) and '"custom_frames_injection": layout' in f.read_text()
    once = f.read_text()
    assert cw.allow_pinned_pictures(tmp_path) and f.read_text() == once
    f.write_text("something new\n")
    assert not cw.allow_pinned_pictures(tmp_path) and f.read_text() == "something new\n"
    assert not cw.allow_pinned_pictures(tmp_path / "nowhere")


def test_pinned_job_puts_pins_first_and_counts_from_one():
    j = cw.build_wangp_ltx25_job(prompt="x", clay_video="c.mp4", hero_frame="a.png", end_frame="z.png", pins={304: "d.png", 120: "b.png"}, num_frames=353)
    assert j["image_refs"] == ["b.png", "d.png", "a.png"] and j["frames_positions"] == "121 305"
    assert j["video_prompt_type"] == "VGIF~" and j["image_end"] == "z.png"
    for bad in ({0: "b.png"}, {352: "b.png"}):
        with pytest.raises(ValueError, match="inside the take"):
            cw.build_wangp_ltx25_job(prompt="x", clay_video="c.mp4", hero_frame="a.png", pins=bad, num_frames=353)


def test_crop_keeps_the_middle_and_the_exact_shape():
    im = Image.new("RGB", (768, 1344), "white")
    im.paste("red", (6, 0, 762, 1344))
    out = np.asarray(crop_to(im, 576, 1024))
    assert out.shape == (1024, 576, 3) and (out == [255, 0, 0]).all()


def test_takes_have_their_own_seeds_and_the_broken_ones_lose():
    t = takes([{"name": "f4", "seed": 3}], 4)
    assert [b["name"] for b in t] == ["f4_s3", "f4_s21", "f4_s7", "f4_s11"] and {b["of"] for b in t} == {"f4"}
    ok, far, legs = ({"rows": r, "columns": [], "moved": m} for r, m in (([], .02), ([], .05), ([(1, 9)], .0)))
    assert choose({"far": far, "legs": legs, "ok": ok}) == "ok" and choose({"far": far, "legs": legs}) is None


def _figure():
    H = {"head": np.array([0, 0, 1.55])}
    for s, x in (("l", 1), ("r", -1)):
        H |= {f"upperarm_{s}": [.18 * x, 0, 1.4], f"lowerarm_{s}": [.3 * x, 0, 1.15], f"hand_{s}": [.35 * x, 0, .9],
              f"thigh_{s}": [.1 * x, 0, .9], f"calf_{s}": [.1 * x, 0, .5], f"foot_{s}": [.1 * x, 0, .08]}
    H = {k: np.array(v, float) for k, v in H.items()}
    return SimpleNamespace(H=H, EYE=np.array([.03, -.09, 1.64])), ({k: np.eye(3) for k in H}, H)


def test_stick_figure_has_right_and_left_the_right_way_round_and_no_face_from_behind():
    from scripts.skeleton import draw, points
    F, pose = _figure()
    p = points(F, pose, (0, -3, 1.2))
    assert len(p) == 18 and p[2][0] < 0 < p[5][0] and p[0] is not None and p[14][0] < p[15][0]
    back = points(F, pose, (0, 3, 1.2))
    assert back[0] is None and back[14] is None and back[16] is not None
    im = draw(F, pose, (0, -3, 1.0), (0, 0, 1.0), 25, (384, 672))
    assert im.size == (384, 672) and len(im.getcolors(1 << 20)) > 25


def test_the_view_says_which_hands_and_feet_it_cuts_off():
    from scripts.skeleton import out_of_picture
    F, pose = _figure()
    assert out_of_picture(F, pose, (0, -4, 1.0), (0, 0, 1.0), 25, (384, 672)) == []
    close = out_of_picture(F, pose, (0, -.8, 1.5), (0, 0, 1.5), 25, (384, 672))
    assert {"right foot", "left foot"} <= set(close) and "head" not in close
    beside = out_of_picture(F, pose, (.9, -3, 1.0), (.9, 0, 1.0), 25, (384, 672))      # the camera slides to her left: her right side leaves first
    assert "right hand" in beside and "left hand" not in beside


def test_an_arm_that_points_at_the_camera_is_named_and_a_hidden_hand_is_not_drawn():
    from scripts.skeleton import arms_hard_to_read, draw
    F, (R, P) = _figure()
    at_us = R, P | {"hand_l": P["lowerarm_l"] + [0, -.25, 0]}
    eye, at, rest = (0, -3, 1.2), (0, 0, 1.2), (25, (384, 672))
    assert arms_hard_to_read(F, [(R, P), at_us], [eye] * 2, [at] * 2, *rest) == {"left forearm": [2]}
    assert arms_hard_to_read(F, [at_us], [(3, 0, 1.2)], [at], *rest) == {}                     # from the side the same arm is plain to see
    def painted(im):
        return int((np.asarray(im).max(2) > 0).sum())
    assert painted(draw(F, (R, P), eye, at, *rest, hidden=("right hand",))) < painted(draw(F, (R, P), eye, at, *rest))
