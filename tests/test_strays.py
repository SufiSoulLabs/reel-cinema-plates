"""The painter adds things the layout never had. Tested on bullets, petals, beads and leaves so the tool cannot settle on one subject."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.strays import erase, find_strays, main

BACK = (20, 30, 50)
# name: tint in the layout, half length and half width of the real thing
KINDS = {"bullet": ((.72, .34, .16), 15, 4), "petal": ((.70, .08, .22), 12, 8), "bead": ((.05, .25, .75), 8, 8), "leaf": ((.12, .50, .10), 20, 7)}


def _pair(kind):
    tint, ln, w = KINDS[kind]
    col = tuple(round(255 * c ** (1 / 2.2)) for c in tint)
    lay, art = Image.new("RGB", (384, 672), (90, 90, 90)), Image.new("RGB", (384, 672), BACK)
    spot = lambda x, y, k=1.0: (x - ln * k, y - w * k, x + ln * k, y + w * k)
    for im in (lay, art):
        d = ImageDraw.Draw(im)
        for x, y in ((90, 200), (150, 260)):
            d.ellipse(spot(x, y), fill=col)
        d.rectangle((0, 560, 384, 672), fill=col)         # a big surface of the same colour, like a coat, is no prop
    d = ImageDraw.Draw(art)
    d.ellipse(spot(250, 400), fill=tuple(round(.7 * c) for c in col))      # the invented one, in darker light
    d.ellipse((40, 40, 60, 60), fill=(200, 200, 200))
    return lay, art, tint, col


@pytest.mark.parametrize("kind", KINDS)
def test_the_invented_one_goes_and_the_rest_stays(kind):
    lay, art, tint, col = _pair(kind)
    found = find_strays(lay, art, tint)
    assert len(found) == 1 and abs(found[0]["box"][0] - (250 - KINDS[kind][1])) <= 2
    out = np.asarray(erase(art, found), int)
    assert np.abs(out[400, 250] - BACK).max() < 12
    assert tuple(out[200, 90]) == col and tuple(out[620, 200]) == col and tuple(out[50, 50]) == (200, 200, 200)


def test_colourless_things_are_refused():
    lay, art, *_ = _pair("bullet")
    with pytest.raises(ValueError, match="no colour"):
        find_strays(lay, art, (.86, .86, .86))


def test_the_command_needs_named_numbers(tmp_path):
    lay, art, *_ = _pair("petal")
    lay.save(tmp_path / "l.png")
    art.save(tmp_path / "p.png")
    f = [str(tmp_path / n) for n in ("l.png", "p.png", "o.png")] + ["--tint", ".70,.08,.22"]
    assert main(["find", *f]) == 0
    with pytest.raises(SystemExit):
        main(["erase", *f])
    assert main(["erase", *f, "--take", "1"]) == 0
