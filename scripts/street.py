"""An old market street of timber shophouses, solid enough that the painter keeps the same houses in every picture. numpy only.

    for name, (v, f, colour, glow) in shophouses(y0=-46, y1=46, seed=11).items():
        o = mesh(name, v, f, "bg"); tag_clay_role(o, "bg", colour, glow)

Why: plain boxes were painted as a different street each time (tiled roofs once, concrete flats the next), which would flicker in a film.
Each house has a pitched tiled roof, deep eaves, posts, sliding lattice doors, shutters and here and there a lit window.
"""
from __future__ import annotations

import math
import random

import numpy as np

COLOURS = {"Walls": (.115, .075, .05), "Beams": (.07, .045, .032), "Roofs": (.075, .085, .10), "Lattice": (.16, .10, .06), "Paper": (.80, .50, .22), "Shutters": (.09, .10, .09)}
CUBE = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]


def shophouses(y0: float = -46, y1: float = 46, half_width: float = 6.2, seed: int = 11, lit: float = .35) -> dict[str, tuple]:
    """Two facing rows along y, a street `2 * half_width` wide between them. `lit` is the share of windows with a light behind them."""
    rnd, parts = random.Random(seed), {k: ([], []) for k in (*COLOURS, "Lit")}

    def solid(k: str, pts: list) -> None:
        v, f = parts[k]
        n = len(v)
        v.extend(pts)
        f.extend([[n + i for i in q] for q in CUBE])

    for side in (-1, 1):
        def box(k: str, depth: float, y: float, z: float, sd: float, sy: float, sz: float, base: float) -> None:      # depth: metres out from the house front, toward the street
            x = base - side * depth
            solid(k, [(x + a * sd / 2, y + b * sy / 2, z + c * sz / 2) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)])

        def slope(k: str, d0: float, za: float, d1: float, zb: float, ya: float, yb: float, thick: float, base: float) -> None:
            solid(k, [(base - side * d, y, z + c) for d, z in ((d0, za), (d1, zb)) for y in (ya, yb) for c in (0, thick)])

        y = y0
        while y < y1:
            w, floors = rnd.uniform(3.4, 4.8), rnd.choice((1, 2, 2, 2, 3))
            base, mid, top = side * (half_width + rnd.uniform(0, .5)), y + w / 2, 3.0 + 2.5 * floors
            box("Walls", -2.0, mid, top / 2, 4.0, w - .06, top, base)
            slope("Roofs", .95, top - .28, -2.2, top + 1.35, y - .1, y + w + .1, .10, base)
            slope("Roofs", -2.2, top + 1.35, -4.4, top + .3, y - .1, y + w + .1, .10, base)
            for j in range(int(w / .36) + 1):                                                                           # rows of round tiles, running down the slope
                yy = y + j * .36
                slope("Roofs", .97, top - .20, -2.2, top + 1.43, yy - .045, yy + .045, .07, base)
            slope("Roofs", 1.45, 2.45, .0, 3.0, y + .03, y + w - .03, .08, base)                                        # the deep eave over the pavement
            for j in range(int(w / .36) + 1):
                slope("Roofs", 1.47, 2.52, .0, 3.07, y + .06 + j * .355, y + .14 + j * .355, .06, base)
            box("Beams", 1.32, mid, 2.38, .12, w - .1, .16, base)
            for u in (.05, .95):
                box("Beams", 1.32, y + w * u, 1.18, .13, .13, 2.36, base)
            doors = 4                                                                                                   # sliding doors: paper behind a lattice
            glow = rnd.random() < lit
            for j in range(doors):
                c = y + w * (.12 + .76 * (j + .5) / doors)
                box("Lit" if glow else "Paper", .02, c, 1.28, .04, .76 * w / doors - .08, 1.9, base)
                for q in range(5):
                    box("Lattice", .06, c + (q - 2) * .76 * w / doors / 5, 1.28, .05, .028, 1.95, base)
                for z in (.32, .9, 1.55, 2.24):
                    box("Lattice", .06, c, z, .06, .76 * w / doors, .045, base)
            box("Beams", .10, mid, .14, .34, w * .86, .28, base)
            for k in range(floors):
                z = 4.25 + 2.5 * k
                glow = rnd.random() < lit
                for u in (.3, .7):
                    c = y + w * u
                    box("Lit" if glow else "Paper", .01, c, z, .04, w * .24, 1.15, base)
                    for q in range(6):
                        box("Lattice", .05, c + (q - 2.5) * w * .24 / 5, z, .05, .03, 1.2, base)
                    for zz in (-.6, 0, .6):
                        box("Lattice", .05, c, z + zz, .06, w * .26, .05, base)
                    for s in (-1, 1):
                        box("Shutters", .05, c + s * w * .16, z, .05, w * .07, 1.25, base)
                box("Beams", .18, mid, z - .85, .40, w * .92, .10, base)
                for j in range(9):
                    box("Beams", .36, y + w * (.06 + .11 * j), z - .55, .035, .035, .5, base)
                box("Beams", .36, mid, z - .30, .06, w * .92, .05, base)
            y += w
    out = {}
    for k, (v, f) in parts.items():
        if v:
            out[k] = (np.array(v, float), f, COLOURS.get(k, (1, .50, .16)), .06 if k == "Lit" else 0.0)
    return out
