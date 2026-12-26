"""Iron Kick, first grey stills. MOMENT=strike: a noodle cook hits the ball in mid-air. MOMENT=stop: a grandmother stops it with her broom.

Needs MPFB_DATA (see examples/monsoon/README.md). Kung fu football, original people, place and story.
"""
import json
import math
import os
import random
import sys
from pathlib import Path

MOMENT = os.environ.get("MOMENT", "strike")
if MOMENT == "strike":
    os.environ["HERO_SEX"] = "male"
else:
    os.environ["BODY_SHAPE"] = json.dumps({"macrodetails/universal-female-old-averagemuscle-averageweight": 1.0, "macrodetails/asian-female-old": 1.0})
REPO = Path(os.environ.get("RCP_REPO", Path.cwd()))
sys.path[:0] = [str(REPO), str(REPO / "examples/monsoon")]

import bpy
import figure as F
import numpy as np
from mathutils import Vector, noise

tag, rnd = RCP_BLENDER["tag_clay_role"], random.Random(5)               # noqa: F821
A = lambda *v: np.array(v, float)


def mesh(name, v, f, role, sub=0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in v], [], f)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if sub:
        m = o.modifiers.new("Sub", "SUBSURF")
        m.levels = m.render_levels = sub
    tag(o, role)
    return o


def grid(name, fn, nu, nv, role, thick=0.0):
    v = [fn(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
    o = mesh(name, v, [[j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i] for j in range(nv) for i in range(nu)], role)
    if thick:
        o.modifiers.new("T", "SOLIDIFY").thickness = thick
    return o


def rod(a, b, r, role):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=(b - a).length, location=(a + b) / 2, vertices=16)
    o = bpy.context.object
    o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    tag(o, role)
    return o


def box(x, y, z, sx, sy, sz, role, rz=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z), rotation=(0, 0, rz))
    bpy.context.object.scale = (sx, sy, sz)
    tag(bpy.context.object, role)


def clod(p, r, role="mid"):     # a torn lump of earth
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=p)
    o, k = bpy.context.object, rnd.uniform(0, 50)
    for q in o.data.vertices:
        q.co *= 1 + 0.75 * noise.noise(q.co / r * 1.3 + Vector((k, 0, 0)))
    o.scale = (rnd.uniform(0.8, 1.5), rnd.uniform(0.7, 1.2), rnd.uniform(0.5, 0.9))
    tag(o, role)


def dress(pose):
    """Pose the body and its fitted shirt and trousers; return the joint positions and turns."""
    V, ti, top = F.V, F.keep["tights"], max(F.V[i][2] for f in F.keep["body"] for i in f)
    span = lambda f: (min(V[i][2] for i in f), max(V[i][2] for i in f), max(abs(V[i][0]) for i in f))
    waist, hem = 0.60 * top, 0.075 * top
    parts = {"Skin": (F.keep["body"], 0.0, "hero"), "Hair": ([f for f in F.keep["hair"] if span(f)[0] > top - 0.12], 0.004, "hero"),
             "Shirt": ([f for f in ti if span(f)[0] > waist - 0.05 and span(f)[2] < 0.42], 0.016, "hero"),
             "Trousers": ([f for f in ti if span(f)[1] < waist + 0.02 and span(f)[0] > hem and span(f)[2] < 0.31], 0.024, "hero")}
    for name, (faces, off, role) in parts.items():
        idx = np.array(sorted({i for f in faces for i in f}))
        at = {x: j for j, x in enumerate(idx)}
        fs = [[at[x] for x in f] for f in faces]
        w, R, P = F.skin(pose, idx)
        if off:
            q = np.array([f[:4] if len(f) > 3 else f + [f[-1]] for f in fs])
            nn, o = np.cross(w[q[:, 2]] - w[q[:, 0]], w[q[:, 3]] - w[q[:, 1]]), np.zeros_like(w)
            for c in range(4):
                np.add.at(o, q[:, c], nn)
            w = w + off * o / np.maximum(1e-9, np.linalg.norm(o, axis=1, keepdims=True))
        mesh(name, w, fs, role, sub=1)
    return R, P, top


def pitch(trench=False):        # beaten earth, with a furrow torn by the ball
    def ground(u, v):
        x, y = 60 * (u - 0.5), 70 * (v - 0.5)
        z = 0.05 * noise.noise(Vector((x * 0.5, y * 0.5, 0)))
        if trench and y < 0:
            z += -0.20 * math.exp(-(x / 0.22) ** 2) + 0.13 * math.exp(-((abs(x) - 0.42) / 0.16) ** 2) * (1 + noise.noise(Vector((x * 5, y * 3, 2))))
        return x, y, z
    grid("Pitch", ground, 400, 260, "mid")


def village(sign):              # tiled houses on terraces, then mountains
    for k in range(16):
        x, y = -26 + k * 3.5 + rnd.uniform(-0.5, 0.5), sign * (19 + rnd.uniform(0, 3))
        h, w = rnd.uniform(2.4, 4.2), rnd.uniform(3.0, 4.2)
        box(x, y, h / 2, w, 3, h, "bg")
        mesh("Roof", [(x + a * w * 0.62, y + b * 2.1, h + (0.0 if b else 1.2)) for b in (-1, 0, 1) for a in (-1, 1)], [[0, 1, 3, 2], [2, 3, 5, 4]], "bg").modifiers.new("T", "SOLIDIFY").thickness = 0.14
    def ridge(u, v):
        x, d = 260 * (u - 0.5), 45 + 90 * v
        return x, sign * d, max(0.0, 44 * v ** 0.8 * (0.55 + 0.9 * abs(noise.noise(Vector((x * 0.022, v * 2.2, 4))))) + 5 * noise.noise(Vector((x * 0.12, v * 9, 1))))
    grid("Mountains", ridge, 160, 50, "bg")


def shoot(at, to, lens):
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera, cam.location, cam.data.lens = cam, at, lens
    cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


def ball(at, push, squash):     # a leather football pressed flat along `push`
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=0.115, location=at)
    o, d = bpy.context.object, Vector(push).normalized()
    for q in o.data.vertices:
        h = q.co.dot(d)
        q.co += d * (-h * squash if h < 0 else 0.12 * h) + (q.co - d * h) * 0.22 * squash
    for p in o.data.polygons:
        p.use_smooth = True
    tag(o, "hero")


base = dict(pit=0, yaw=0, roll=0, sp=0, tw=0, hp=0, el=A(.4, 1, 0), er=A(-.4, 1, 0), kl=A(.1, -1, 0), kr=A(-.1, -1, 0), al=A(.05, -.1, -1), ar=A(-.05, -.1, -1), cl=20, cr=20)
if MOMENT == "strike":
    pitch()
    village(1)
    R, P, top = dress({**base, "pel": A(0, 0, 1.42), "pit": 38, "roll": 14, "yaw": 8, "sp": -7, "tw": -12, "hp": -34, "hl": A(.72, .30, 1.95), "hr": A(-.62, .52, 1.42), "al": A(1, .1, .6), "ar": A(-1, .4, -.3),
                       "fr": A(-.10, -.86, 1.66, 0, 42), "fl": A(.20, .10, .86, 10, -46), "kr": A(-.2, -.3, 1), "kl": A(.5, -1, .5), "cl": 8, "cr": 12})
    go = A(0.05, -1, .42) / np.linalg.norm(A(0.05, -1, .42))
    ball(0.45 * P["foot_r"] + 0.55 * P["ball_r"] + go * 0.088, go, 0.55)       # touching: pressed flat against the instep
    S0, C0 = R["pelvis"], P["pelvis"]
    def apron(u, v):            # a long cook's apron streaming back between the legs
        x = (u - 0.5) * (0.34 + 0.22 * v)
        return C0 + S0 @ A(x, -0.165 + 0.02 * math.cos(x * 9), 0.10) + v * A(0.10, 0.62, -0.42) * 0.95 + A(0, 0, 0.055) * math.sin(9 * v + 5 * u) * v + A(0.05 * math.sin(7 * v), 0, 0)
    grid("Apron", apron, 24, 40, "hero", 0.006)
    for k in range(230):        # the pitch jumps: dust and clods in a low, uneven crown
        a, r = rnd.uniform(0, 6.283), 0.5 + 3.6 * rnd.random() ** 0.7
        clod((r * math.cos(a), r * math.sin(a), 0.05 + rnd.random() ** 2.2 * (1.1 - 0.16 * r)), rnd.uniform(0.008, 0.045) * (1.5 if rnd.random() < 0.08 else 1))
    shoot((1.30, -2.75, 0.40), (0.0, -0.25, 1.50), 27)
else:
    pitch(trench=True)
    village(1)
    hand = A(-.16, -.36, .86)
    R, P, top = dress({**base, "pel": A(0, 0, .52 * 1.56), "pit": -16, "sp": -7, "hp": -16, "hy": 12, "hl": A(.05, -.36, 1.02), "hr": hand, "al": A(-.6, -.6, -.1), "ar": A(.6, -.6, -.1), "el": A(.8, .2, 0), "er": A(-.8, .2, 0),
                       "fl": A(.11, -.02, .075, 14, 0), "fr": A(-.12, .06, .075, -16, 0), "cl": 62, "cr": 62})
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
    grid("Skirt", skirt, 66, 14, "hero", 0.006)
    for s in (-1, 1):           # the goal: two bent poles and a bar
        rod((s * 2.2, 0.55, 0), (s * 2.12, 0.55, 2.25), 0.045, "mid")
    rod((-2.35, 0.55, 2.22), (2.35, 0.55, 2.28), 0.045, "mid")
    for k in range(260):        # dust and clods thrown to both sides of the furrow, none in front of her face
        y, s = -rnd.uniform(1.2, 7.0), rnd.choice((-1, 1))
        d = 0.42 + 0.30 * (-y - 1.0) * rnd.random()
        if y > -2.6 and s > 0 or y > -1.5:      # keep the ball and the broom in clear view
            continue
        clod((s * d, y, rnd.random() ** 2 * 0.55), rnd.uniform(0.008, 0.05))
    shoot((1.35, -3.1, 0.62), (0.0, -.2, 0.98), 27)
