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
sys.path[:0] = [str(REPO), str(REPO / "examples/monsoon")]

import bpy
import figure as F
import numpy as np
from mathutils import Vector, noise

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
    tag(o, "hero")


def scarf(at, along, side):     # her long cotton headscarf, pulled straight by the speed
    along, side = A(*along) / np.linalg.norm(along), A(*side)
    grid("Scarf", lambda u, v: at + along * .62 * v + side * (u - .5) * (.10 + .16 * v) + A(.05, .05, 0) * math.sin(8 * v + 3 * u) * v, 10, 40, "hero", .005)


if MOMENT == "launch":
    def flat(u, v):             # ankle-deep water pushed out in one smooth swell round an empty dish
        x, y = 90 * (u - .5), 90 * (v - .5)
        x, y = math.copysign(abs(x / 45) ** 2.2 * 45, x), math.copysign(abs(y / 45) ** 2.2 * 45, y)
        r = math.hypot(x, y)
        a = math.atan2(y, x)
        front = 2.3 * (1 + .07 * math.sin(3 * a) + .05 * math.sin(7 * a + 1))
        return x, y, .62 * math.exp(-((r - front) / .26) ** 2) * (1 + .5 * noise.noise(Vector((3 * math.cos(a), 3 * math.sin(a), 1)))) - .07 * (r < front) + .05 * math.sin(4.5 * (r - front)) * math.exp(-max(0, r - front) / 2.2) * (r > front)
    grid("Water", flat, 420, 420, "mid")
    for k in range(420):        # spray torn off the top of the swell
        a, h = rnd.uniform(0, 6.283), rnd.random() ** 1.9
        r = 2.3 + rnd.uniform(-.15, .5) + .9 * h
        drop((r * math.cos(a), r * math.sin(a), .45 + 1.3 * h), rnd.uniform(.006, .026) * (1.2 - .7 * h), rnd.uniform(1, 2.2), (math.cos(a), math.sin(a), 1.2))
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
    def cloud(u, v):            # an unbroken sea of cloud with one torn hole where she came through
        x, y = 240 * (u - .5), 200 * v - 14
        r = math.hypot(x - .3, y - 1.5)
        puff = sum(abs(noise.noise(Vector((x * f, y * f, 7)))) / f for f in (.05, .11, .23, .5)) * .42
        return x, y, -9 + puff - 7 * math.exp(-(r / 3.2) ** 2) + 2.2 * math.exp(-((r - 4.4) / 1.5) ** 2)
    grid("Cloud", cloud, 380, 330, "bg")
    for k in range(120):        # mist and drops still following her up
        h = rnd.random()
        drop((rnd.gauss(.3 * h, .10 + .5 * h), 1.5 * h + rnd.gauss(0, .10 + .5 * h), 1.0 - 6 * h), rnd.uniform(.005, .02), rnd.uniform(1, 3))
    R, P, top = dress(F, {**base, "pel": A(0, 0, 1.75), "pit": 30, "roll": -9, "yaw": 16, "sp": 4, "tw": -6, "hp": -26, "hy": 10, "hl": A(.74, .16, 2.28), "hr": A(-.70, .24, 2.05), "al": A(1, .1, .35), "ar": A(-1, .2, .2), "el": A(.6, 1, 0), "er": A(-.6, 1, 0),
                          "fl": A(.16, -.24, .98, 10, 50), "fr": A(-.06, -.02, 1.16, -5, 58), "kr": A(-.2, -1, .4), "cl": 12, "cr": 18}, tunic=.36)
    scarf(P["neck_01"] + A(0, .07, .02), (.45, .75, -.35), (0, .3, .9))
    shoot((1.5, -2.7, 2.75), (.05, .1, 1.75), 25)
