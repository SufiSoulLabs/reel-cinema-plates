"""A painted key picture must keep its layout's pose and set, or the video jumps."""
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.layout_fit import GOOD, fit, main


def _scene(back, body, box, dx=0, roof=300):
    im = Image.new("RGB", (384, 672), back)
    d = ImageDraw.Draw(im)
    d.rectangle((0, roof, 130, 560), fill=box)
    d.rectangle((280, roof - 80, 384, 560), fill=box)
    d.ellipse((160 + dx, 220, 220 + dx, 280), fill=body)
    d.polygon([(190 + dx, 280), (130 + dx, 470), (250 + dx, 470)], fill=body)
    d.line((190 + dx, 320, 290 + dx, 270), fill=body, width=16)
    return im


LAYOUT = _scene((150, 150, 150), (200, 200, 200), (90, 90, 90))


def test_new_colours_and_soft_light_still_fit():
    painted = _scene((90, 130, 190), (200, 90, 20), (40, 28, 20)).filter(ImageFilter.GaussianBlur(1.5))
    assert fit(LAYOUT, painted) > GOOD


HERO = (120, 210, 300, 480)
MOVED = _scene((90, 130, 190), (200, 90, 20), (40, 28, 20), dx=80)


def test_a_moved_hero_in_the_right_street_is_caught_by_the_hero_box():
    right = _scene((90, 130, 190), (200, 90, 20), (40, 28, 20))
    assert fit(LAYOUT, MOVED) > GOOD                  # the street alone looks fine, which is why the box exists
    assert fit(LAYOUT, MOVED, HERO) < 0.4 * fit(LAYOUT, right, HERO)


OTHER = _scene((90, 130, 190), (200, 90, 20), (40, 28, 20)).transpose(Image.Transpose.FLIP_LEFT_RIGHT).rotate(12)


def test_another_picture_does_not_fit():
    assert fit(LAYOUT, OTHER) < GOOD


def test_bad_input_is_refused_and_command_reports(tmp_path):
    with pytest.raises(ValueError, match="different shapes"):
        fit(LAYOUT, LAYOUT.resize((672, 384)))
    with pytest.raises(ValueError, match="hero box"):
        fit(LAYOUT, LAYOUT, (0, 0, 4, 4))
    LAYOUT.save(tmp_path / "a.png")
    OTHER.save(tmp_path / "b.png")
    a, b, hero = str(tmp_path / "a.png"), str(tmp_path / "b.png"), ["--hero", "120,210,300,480"]
    assert main([a, a, *hero]) == 0 and main([a, b, *hero]) == 1


def test_the_rim_sees_a_moved_hero_and_a_moved_part():
    from scripts.layout_fit import RIM, rim_fit, show_rim
    mask = _scene((0, 0, 0), (255, 255, 255), (0, 0, 0))
    right = _scene((90, 130, 190), (200, 90, 20), (40, 28, 20)).filter(ImageFilter.GaussianBlur(1.5))
    tilted = _scene((90, 130, 190), (90, 130, 190), (40, 28, 20))      # same street and body, but the head sits further left
    d = ImageDraw.Draw(tilted)
    d.ellipse((110, 230, 170, 290), fill=(200, 90, 20))
    d.polygon([(190, 280), (130, 470), (250, 470)], fill=(200, 90, 20))
    d.line((190, 320, 290, 270), fill=(200, 90, 20), width=16)
    good, part, gone = (rim_fit(LAYOUT, x, mask) for x in (right, tilted, MOVED))
    assert good > 2 * RIM and part < good - .1 and gone < RIM
    assert show_rim(right, mask).size == right.size


def test_the_hero_is_cut_out_onto_plain_grey():
    from scripts.layout_fit import cut_out
    mask = Image.new("L", (384, 672))
    ImageDraw.Draw(mask).ellipse((150, 200, 230, 300), fill=255)
    out = cut_out(LAYOUT, mask)
    assert out.getpixel((1, 1)) == (118, 118, 118) and out.width < 130
    assert out.getpixel((out.width // 2, out.height // 2)) == LAYOUT.getpixel((190, 250))
