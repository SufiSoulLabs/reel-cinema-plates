"""The painter adds bullets the layout never had; they must be found and erased, and the real ones left alone."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.strays import erase, find_strays, main

COPPER, REAL, FAKE = (190, 100, 55), (100, 200, 130, 207), (200, 330, 232, 338)


def _pair():
    lay, art = Image.new("RGB", (384, 672), (90, 90, 90)), Image.new("RGB", (384, 672), (20, 30, 50))
    for im in (lay, art):
        ImageDraw.Draw(im).ellipse(REAL, fill=COPPER)
    d = ImageDraw.Draw(art)
    d.ellipse(FAKE, fill=COPPER)
    d.ellipse((40, 40, 90, 90), fill=(240, 170, 90))      # a round lantern is not a bullet
    return lay, art


def test_only_the_invented_one_is_found():
    found = find_strays(*_pair())
    assert len(found) == 1 and abs(found[0]["box"][0] - FAKE[0]) <= 2


def test_erase_fills_it_and_leaves_the_rest():
    lay, art = _pair()
    out = np.asarray(erase(art, find_strays(lay, art)), int)
    assert np.abs(out[334, 216] - (20, 30, 50)).max() < 12
    assert tuple(out[203, 115]) == COPPER and tuple(out[65, 65]) == (240, 170, 90)


def test_the_command_needs_named_numbers(tmp_path):
    lay, art = _pair()
    lay.save(tmp_path / "l.png")
    art.save(tmp_path / "p.png")
    f = [str(tmp_path / n) for n in ("l.png", "p.png", "o.png")]
    assert main(["find", *f]) == 0
    with pytest.raises(SystemExit):
        main(["erase", *f])
    assert main(["erase", *f, "--take", "1"]) == 0
