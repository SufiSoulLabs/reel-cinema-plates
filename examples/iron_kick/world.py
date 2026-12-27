"""Iron Kick, first grey stills. MOMENT=strike: a noodle cook hits the ball in mid-air. MOMENT=stop: a grandmother stops it with her broom.

Needs MPFB_DATA (see examples/monsoon/README.md) and, for the strike, MOCAP: the unpacked folder of ACCAD `Male2_bvh.zip`.
Movement: Open Motion Project by ACCAD/The Ohio State University, CC BY 3.0. Kung fu football, original people, place and story.
"""
import json
import math
import os
import random
import sys
from pathlib import Path

MOMENT = os.environ.get("MOMENT", "strike")
WEAR = {"Skin": (.55, .36, .25), "Hair": (.035, .03, .03), "Shirt": (.20, .27, .42), "Trousers": (.45, .45, .44), "Tunic": (.85, .82, .76)} if MOMENT == "strike" else {
    "Skin": (.42, .26, .18), "Hair": (.55, .54, .52), "Shirt": (.32, .13, .24), "Trousers": (.10, .10, .11), "Tunic": (.50, .49, .47)}
if MOMENT == "strike":
    os.environ["HERO_SEX"] = "male"
else:
    os.environ["BODY_SHAPE"] = json.dumps({"macrodetails/universal-female-old-averagemuscle-averageweight": 1.0, "macrodetails/asian-female-old": 1.0})
REPO = Path(os.environ.get("RCP_REPO", Path.cwd()))
sys.path.insert(0, str(REPO))

import bpy
import numpy as np
from mathutils import Vector, noise

import scripts.posed_figure as F
from scripts.mocap import Clip, hands, look, mix
import scripts.stage_kit as stage
from scripts.stage_kit import block_person, box, clod, dress, grid, mesh, rod, shoot

tag = stage.tag = RCP_BLENDER["tag_clay_role"]                          # noqa: F821
rnd = random.Random(5)
EARTH, LEATHER = (.42, .31, .21), (.62, .58, .50)
A = lambda *v: np.array(v, float)


def pitch(trench=False):        # beaten earth, with a furrow torn by the ball
    def ground(u, v):
        x, y = 60 * (u - 0.5), 70 * (v - 0.5)
        z = 0.05 * noise.noise(Vector((x * 0.5, y * 0.5, 0)))
        if trench and y < 0:
            z += -0.20 * math.exp(-(x / 0.22) ** 2) + 0.13 * math.exp(-((abs(x) - 0.42) / 0.16) ** 2) * (1 + noise.noise(Vector((x * 5, y * 3, 2))))
        return x, y, z
    grid("Pitch", ground, 400, 260, "mid", tint=EARTH)


def village(sign, shift=0):              # tiled houses on terraces, then mountains
    for k in range(16):
        x, y = shift - 26 + k * 3.5 + rnd.uniform(-0.5, 0.5), sign * (19 + rnd.uniform(0, 3))
        h, w = rnd.uniform(2.4, 4.2), rnd.uniform(3.0, 4.2)
        box(x, y, h / 2, w, 3, h, "bg")
        mesh("Roof", [(x + a * w * 0.62, y + b * 2.1, h + (0.0 if b else 1.2)) for b in (-1, 0, 1) for a in (-1, 1)], [[0, 1, 3, 2], [2, 3, 5, 4]], "bg").modifiers.new("T", "SOLIDIFY").thickness = 0.14
    def ridge(u, v):
        x, d = 260 * (u - 0.5), 45 + 90 * v
        return x + 2 * shift, sign * d, max(0.0, 44 * v ** 0.8 * (0.55 + 0.9 * abs(noise.noise(Vector((x * 0.022, v * 2.2, 4))))) + 5 * noise.noise(Vector((x * 0.12, v * 9, 1))))
    grid("Mountains", ridge, 160, 50, "bg")


def ball(at, push, squash):     # a leather football pressed flat along `push`
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=0.115, location=at)
    o, d = bpy.context.object, Vector(push).normalized()
    for q in o.data.vertices:
        h = q.co.dot(d)
        q.co += d * (-h * squash if h < 0 else 0.12 * h) + (q.co - d * h) * 0.22 * squash
    for p in o.data.polygons:
        p.use_smooth = True
    tag(o, "hero", LEATHER)


base = dict(pit=0, yaw=0, roll=0, sp=0, tw=0, hp=0, el=A(.4, 1, 0), er=A(-.4, 1, 0), kl=A(.1, -1, 0), kr=A(-.1, -1, 0), al=A(.05, -.1, -1), ar=A(-.05, -.1, -1), cl=20, cr=20)
if MOMENT == "strike":
    pitch()
    village(1)
    village(1, -44)
    # a recorded kick, with the standing leg tucked as in a recorded leap; heading turns the foot toward -y
    clips, name, t = Path(os.environ["MOCAP"]), "G20_ReverseSpinCrescentRight", 1.0
    clip = Clip(clips / f"Male2_{name}.bvh")
    _, P = clip.pose(F, t)
    s, tuck = ("r", "l") if P["foot_r"][2] > P["foot_l"][2] else ("l", "r")
    foot = P["foot_" + s] - P["pelvis"]
    air = mix(F, clip.pose(F, t, heading=-90 - math.degrees(math.atan2(foot[1], foot[0]))), Clip(clips / "Male2_C19_RunToJumpToWalk.bvh").pose(F, 0.87), ("thigh_" + tuck,), u=0.3, lift=0.45)
    shift = A(*(-air[1]["pelvis"][:2]), 0)
    air = air[0], {b: v + shift for b, v in air[1].items()}
    go = air[1]["foot_" + s] - air[1]["calf_" + s]
    go = go / np.linalg.norm(go)                       # lands along the shin
    at = air[1]["foot_" + s] + go * 0.135
    bpy.context.scene["clay_sky"] = (.36, .46, .66, .75)        # light the layout: a low sun behind him, cool sky. The painter copies the light it sees
    sun = bpy.data.objects.new("LowSun", bpy.data.lights.new("LowSun", "SUN"))
    sun.data.energy, sun.data.color, sun.data.angle = 5.0, (1, .62, .32), 0.03
    bpy.context.scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(-68), 0, math.radians(-48))
    R, P = block_person(F, hands(F, look(F, air, at), curl=22), WEAR)
    ball(at, go, 0.50)
    S0, C0 = R["pelvis"], P["pelvis"]
    def apron(u, v):            # a long cook's apron streaming back between the legs
        x = (u - 0.5) * (0.34 + 0.22 * v)
        return C0 + S0 @ A(x, -0.165 + 0.02 * math.cos(x * 9), 0.10) + v * A(0.10, 0.62, -0.42) * 0.95 + A(0, 0, 0.055) * math.sin(9 * v + 5 * u) * v + A(0.05 * math.sin(7 * v), 0, 0)
    grid("Apron", apron, 24, 40, "hero", 0.006, tint=WEAR["Tunic"])
    for k in range(230):        # the pitch jumps: dust and clods in a low, uneven crown
        a, r = rnd.uniform(0, 6.283), 0.5 + 3.6 * rnd.random() ** 0.7
        clod((r * math.cos(a), r * math.sin(a), 0.05 + rnd.random() ** 2.2 * (1.1 - 0.16 * r)), rnd.uniform(0.008, 0.045) * (1.5 if rnd.random() < 0.08 else 1), rnd, tint=EARTH)
    shoot((2.35, -2.25, 0.42), (0.0, -0.40, 1.36), 31)      # from his side, so foot, ball and face all read
else:
    pitch(trench=True)
    village(1)
    hand = A(-.16, -.36, .86)
    R, P, top = dress(F, {**base, "pel": A(0, 0, .52 * 1.56), "pit": -16, "sp": -7, "hp": -16, "hy": 12, "hl": A(.05, -.36, 1.02), "hr": hand, "al": A(-.6, -.6, -.1), "ar": A(.6, -.6, -.1), "el": A(.8, .2, 0), "er": A(-.8, .2, 0),
                       "fl": A(.11, -.02, .075, 14, 0), "fr": A(-.12, .06, .075, -16, 0), "cl": 62, "cr": 62}, colours=WEAR)
    tip = A(-.10, -.92, .10)
    top_ = hand + (hand - tip) * 0.55
    rod(top_, tip + (hand - tip) * 0.35, 0.013, "hero")
    for k in range(120):        # broom twigs, splayed by the ball
        a, q = rnd.uniform(0, 6.283), rnd.random() ** 0.5
        s = tip + (hand - tip) * 0.42
        rod(s + 0.02 * A(math.cos(a), math.sin(a), 0), tip + A(0.15 * q * math.cos(a), 0.05 * q * math.sin(a) + 0.05, rnd.uniform(-.05, .05)), 0.0028, "hero")
    ball((-.08, -1.06, .12), (0, -1, 0), 0.34)
    def skirt(u, v):
        a = 2 * math.pi * u
        c = P["pelvis"] + A(0, -0.02, 0.10) + v * A(0, 0.02, -0.50)
        r = 0.150 + 0.085 * v + 0.012 * v * math.sin(11 * a)
        return c + A(1.12 * r * math.cos(a), r * math.sin(a), 0)
    grid("Skirt", skirt, 66, 14, "hero", 0.006, tint=WEAR["Tunic"])
    for s in (-1, 1):           # the goal: two bent poles and a bar
        rod((s * 2.2, 0.55, 0), (s * 2.12, 0.55, 2.25), 0.045, "mid")
    rod((-2.35, 0.55, 2.22), (2.35, 0.55, 2.28), 0.045, "mid")
    for k in range(260):        # dust and clods thrown to both sides of the furrow, none in front of her face
        y, s = -rnd.uniform(1.2, 7.0), rnd.choice((-1, 1))
        d = 0.42 + 0.30 * (-y - 1.0) * rnd.random()
        if y > -2.6 and s > 0 or y > -1.5:      # keep the ball and the broom in clear view
            continue
        clod((s * d, y, rnd.random() ** 2 * 0.55), rnd.uniform(0.008, 0.05), rnd)
    shoot((1.35, -3.1, 0.62), (0.0, -.2, 0.98), 27)
