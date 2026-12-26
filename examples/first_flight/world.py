"""First Flight, first grey stills. MOMENT=launch: the shallow water leaps away as she leaves the ground. MOMENT=above: over the clouds.

Needs MPFB_DATA (see examples/monsoon/README.md). A salt farmer discovers she can fly. No cape, no emblem, nobody else's hero.
"""
import math
import os
import random
import sys
from pathlib import Path

MOMENT = os.environ.get("MOMENT", "launch")
os.environ["HERO_SEX"] = "female"
REPO = Path(os.environ.get("RCP_REPO", Path.cwd()))
sys.path.insert(0, str(REPO))

import bpy
import numpy as np
from mathutils import Vector, noise

import scripts.posed_figure as F
import scripts.stage_kit as stage
from scripts.stage_kit import dress, grid, mesh, shoot

tag = stage.tag = RCP_BLENDER["tag_clay_role"]                          # noqa: F821
rnd = random.Random(9)
A = lambda *v: np.array(v, float)
base = dict(pit=0, yaw=0, roll=0, sp=0, tw=0, hp=0, el=A(.4, 1, 0), er=A(-.4, 1, 0), kl=A(.1, -1, 0), kr=A(-.1, -1, 0), al=A(.05, -.1, -1), ar=A(-.05, -.1, -1), cl=20, cr=20)


def drop(p, r, long=1.0, way=(0, 0, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=7, radius=r, location=p)
    o = bpy.context.object
    o.scale, o.rotation_euler = (1, 1, long), Vector(way).to_track_quat("Z", "Y").to_euler()
    tag(o, "hero", (.62, .78, .92))


def scarf(at, along, side):     # her long cotton headscarf, pulled straight by the speed
    along, side = A(*along) / np.linalg.norm(along), A(*side)
    grid("Scarf", lambda u, v: at + along * .40 * v + side * (u - .5) * (.07 + .04 * v) + side * .06 * math.sin(9 * v + 2 * u) * v, 8, 40, "hero", .005)


if MOMENT == "launch":
    def flat(u, v):             # ankle-deep water, still in the distance, rippling away from her
        x, y = 90 * (u - .5), 90 * (v - .5)
        x, y = math.copysign(abs(x / 45) ** 2.2 * 45, x), math.copysign(abs(y / 45) ** 2.2 * 45, y)
        r = math.hypot(x, y)
        return x, y, -.05 * (r < 1.5) + .035 * math.sin(5 * (r - 1.5)) * math.exp(-max(0, r - 1.5) / 1.6) * (r > 1.5)

    vs, fs = [], []             # thrown water: thousands of drops and short threads, dense at the foot, ragged above. A smooth skin is painted as glass

    def bead(p, r, way, long):
        b, w = len(vs), Vector(way).normalized()
        a = w.orthogonal().normalized()
        c = w.cross(a)
        for q in range(1, 6):
            t = math.pi * q / 6
            vs.extend(tuple(Vector(p) + w * (r * long * math.cos(t)) + (a * math.cos(f) + c * math.sin(f)) * r * math.sin(t)) for f in [2 * math.pi * k / 8 for k in range(8)])
        fs.extend([b + q * 8 + k, b + (q + 1) * 8 + k, b + (q + 1) * 8 + (k + 1) % 8, b + q * 8 + (k + 1) % 8] for q in range(4) for k in range(8))
        fs.extend(([b + k for k in range(8)][::-1], [b + 32 + k for k in range(8)]))
    for k in range(5200):
        a, u = rnd.uniform(0, 6.283), rnd.random() ** 1.7
        n = noise.noise(Vector((2.2 * math.cos(a), 2.2 * math.sin(a), 4))) + .6 * noise.noise(Vector((7 * math.cos(a), 7 * math.sin(a), 9)))
        top = max(.12, .75 + 1.1 * n)
        h = top * u
        r = 1.45 + .55 * h + .12 * n + rnd.gauss(0, .03 + .16 * u)
        out = (math.cos(a) * .7, math.sin(a) * .7, 1.3 - 1.4 * u)
        bead((r * math.cos(a), r * math.sin(a), h + .01), rnd.uniform(.004, .012) * (1.5 - u) * (2.2 if rnd.random() < .05 else 1), out, rnd.choice((1, 1, 1.4, 3, 6)) * (1.2 - .5 * u))
    tag(mesh("Splash", vs, fs, "hero"), "hero", (.62, .78, .92))
    for k in range(90):         # water dragged up beneath her feet
        h = rnd.random()
        drop((rnd.gauss(0, .05 + .10 * (1 - h)), rnd.gauss(0, .05 + .10 * (1 - h)), .1 + 1.75 * h), rnd.uniform(.006, .02), rnd.uniform(2, 6))
    for k in range(26):         # raked cones of salt standing across the flat
        x, y = rnd.uniform(-30, 30), rnd.uniform(9, 42)
        r = rnd.uniform(.5, .9)
        mesh("Salt", [(x + r * (1 - j / 6) ** .9 * math.cos(t) * (1 + .06 * math.sin(5 * t + k)), y + r * (1 - j / 6) ** .9 * math.sin(t), r * 1.05 * j / 6) for j in range(7) for t in [2 * math.pi * q / 24 for q in range(24)]],
             [[j * 24 + q, j * 24 + (q + 1) % 24, (j + 1) * 24 + (q + 1) % 24, (j + 1) * 24 + q] for j in range(6) for q in range(24)], "bg")
    grid("Hills", lambda u, v: (300 * (u - .5), 120 + 40 * v, max(0, 13 * v * (.6 + noise.noise(Vector((u * 9, v, 3)))))), 120, 14, "bg")
    R, P, top = dress(F, {**base, "pel": A(0, 0, 2.95), "pit": 9, "roll": 5, "sp": 2, "tw": 8, "hp": -14, "hy": 8, "hl": A(.44, .16, 2.72), "hr": A(-.34, -.34, 3.62), "al": A(.5, .1, -1), "ar": A(-.15, -.35, 1), "el": A(.8, .8, 0), "er": A(-.9, .2, 0),
                          "fl": A(.09, .10, 2.10, 6, 52), "fr": A(-.12, -.06, 2.34, -8, 46), "kr": A(-.15, -1, .3), "cl": 16, "cr": 14}, tunic=.36)
    scarf(P["neck_01"] + A(0, .07, .02), (.10, .25, -1), (.9, .3, 0))
    shoot((1.5, -5.4, 2.05), (0, 0, 1.95), 25)
else:
    def cloud(u, v):            # a cloud layer far below: rounded heads, creased between, swelling into a few tall banks
        y = -60 + 1500 * v ** 2
        x = (u - .5) * (260 + 1.7 * (y + 60))
        warp = 14 * noise.noise(Vector((x * .012, y * .012, 2)))
        heads = sum((1 - abs(noise.noise(Vector(((x + warp) * f, (y - warp) * f, 7 + f))) * 2)) ** 2 * -w for f, w in ((.018, 15), (.045, 7), (.11, 3), (.27, 1.2)))
        bank = 34 * max(0, noise.noise(Vector((x * .0065, y * .0065, 11))) - .08)
        return x, y, -52 + heads + bank * min(1, max(0, (y - 60) / 160))
    grid("Cloud", cloud, 520, 620, "bg")
    for k in range(120):        # mist and drops still following her up
        h = rnd.random()
        drop((rnd.gauss(.3 * h, .10 + .5 * h), 1.5 * h + rnd.gauss(0, .10 + .5 * h), 1.0 - 6 * h), rnd.uniform(.005, .02), rnd.uniform(1, 3))
    R, P, top = dress(F, {**base, "pel": A(0, .25, 1.75), "pit": -66, "roll": -8, "yaw": 8, "sp": 7, "tw": -4, "hp": 44, "hy": 6, "hl": A(.86, -.02, 1.98), "hr": A(-.80, .02, 1.72), "al": A(1, .1, .35), "ar": A(-1, .2, .2), "el": A(.6, 1, 0), "er": A(-.6, 1, 0),
                          "fl": A(.11, 1.10, 1.50, 4, 66), "fr": A(-.10, .98, 1.36, -4, 72), "kr": A(-.1, -.3, -1), "kl": A(.1, -.3, -1), "cl": 12, "cr": 18}, tunic=.36)
    scarf(P["neck_01"] + A(0, .07, .04), (.25, 1, .12), (0, .3, .9))
    shoot((2.75, -2.15, 1.95), (0, .38, 1.52), 27)
