"""Iron Kick, the whole film in rough 3D. Run sim.py for both people first; IRON_DIR is where it wrote. See README.md."""
import json
import math
import os
import random
import sys
from pathlib import Path

HERE = Path(os.environ.get("IRON_KICK", Path.cwd() / "examples/iron_kick"))
DATA = Path(os.environ["IRON_DIR"])
sys.path[:0] = [str(HERE), str(HERE.parents[1])]

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

import scripts.stage_kit as stage
from clock import BROOM, FLAT_Y, FREE, GOAL_Y, HIT, LET_GO, orbit, ramp, squash, world
from scripts.stage_kit import grid, mesh, rod
from scripts.staging_check import cause_first, face_reads, orbit_reads

R, n, sc = RCP_BLENDER, NUM_FRAMES, bpy.context.scene                  # noqa: F821
tag = stage.tag = R["tag_clay_role"]
rnd = random.Random(5)
A = lambda *v: np.array(v, float)
EARTH, WOOD, TILE, LEATHER = (.42, .31, .21), (.24, .17, .11), (.20, .21, .23), (.62, .58, .50)
WEAR = {"cook": dict(Skin=(.55, .36, .25), Hair=(.035, .03, .03), Shirt=(.13, .20, .38), Trousers=(.40, .40, .39), Sash=(.46, .075, .035), Belt=(.46, .075, .035), Eyes=(.72, .69, .65), Iris=(.035, .02, .012)),
        "gran": dict(Skin=(.42, .26, .18), Hair=(.55, .54, .52), Shirt=(.32, .10, .24), Trousers=(.10, .10, .11), Skirt=(.38, .37, .36), Eyes=(.72, .69, .65), Iris=(.035, .02, .012))}
GRAN_Y = GOAL_Y - 1.06                                                  # she stands so that her broom head is where the ball ends
turn = Matrix.Translation((0, GRAN_Y, 0)) @ Matrix.Rotation(math.pi, 4, "Z")

# --- the two people, from sim.py ---
T, folk = {}, {}
for who in ("cook", "gran"):
    T[who] = d = json.loads((DATA / f"{who}.json").read_text())
    folk[who] = []
    for part, m in d["mesh"].items():
        o = mesh(f"{who}_{part}", m["v"], m["f"], "hero", tint=WEAR[who].get(part))
        c = o.modifiers.new("Cache", "MESH_CACHE")
        c.cache_format, c.filepath, c.frame_start = "PC2", str(DATA / f"{who}_{part}.pc2"), 1
        if part in ("Sash", "Skirt"):
            s = o.modifiers.new("Thick", "SOLIDIFY")
            s.thickness, s.offset = .006, 0
        s = o.modifiers.new("Sub", "SUBSURF")
        s.levels = s.render_levels = 1
        if who == "gran":
            o.matrix_world = turn
        folk[who].append(o)
R["mark_ttm_mask"](folk["cook"] + folk["gran"])
HEAD, PEL, BALL = (np.array(T["cook"][k]) for k in ("head", "pelvis", "ball"))
SPOT = PEL[HIT - 1] * [1, 1, 0]

# --- the pitch; the ball ploughs it as it passes ---
xs = np.concatenate([np.linspace(-30, -2.4, 24), np.linspace(-2.2, 2.2, 90), np.linspace(2.4, 30, 24)])
ys = np.concatenate([np.linspace(-62, GOAL_Y - 1, 18), np.linspace(GOAL_Y - .9, FLAT_Y + 1.5, 260), np.linspace(FLAT_Y + 2, 30, 50)])
X, Y = np.meshgrid(xs, ys)
Z0 = np.array([[.05 * noise.noise(Vector((x * .5, y * .5, 0))) for x in xs] for y in ys])
ROUGH = np.array([[noise.noise(Vector((x * 6, y * 2.6, 2))) + .6 * noise.noise(Vector((x * 15, y * 9, 5))) for x in xs] for y in ys])
Z0 *= np.clip((np.hypot(X, Y - GRAN_Y) - 1.5) / 3, 0, 1)
CUT = (-.13 * np.exp(-(X / .17) ** 2) + .12 * np.exp(-((np.abs(X) - .34) / .13) ** 2) * (1 + 1.1 * ROUGH)) * np.clip((FLAT_Y + .6 - Y) / 1.6, 0, 1)
nx = len(xs)
pitch = mesh("Pitch", np.stack([X, Y, Z0], -1).reshape(-1, 3), [[j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i] for j in range(len(ys) - 1) for i in range(nx - 1)], "mid", tint=EARTH)

# --- the village round it: real roofs, doors and windows, so it stays one place from every side ---
walls, roofs, dark = ([], []), ([], []), ([], [])


def put(to, pts, faces):
    k = len(to[0])
    to[0].extend(pts)
    to[1].extend([[i + k for i in f] for f in faces])


def block(to, M, x0, x1, y0, y1, z0, z1):
    put(to, [M @ Vector(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))],
        [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])


def house(x, y, face):
    """A low timber house whose front looks along `face` (degrees)."""
    w, d, h, up = rnd.uniform(4.2, 6.4), rnd.uniform(3.4, 4.4), rnd.uniform(2.3, 3.0), rnd.uniform(1.0, 1.5)
    M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(face + 90 + rnd.uniform(-7, 7)), 4, "Z")        # its front is its own -y
    block(walls, M, -w / 2, w / 2, -d / 2, d / 2, 0, h)
    for k in range(5):
        u = -w / 2 + w * k / 4
        block(walls, M, u - .07, u + .07, -d / 2 - .06, -d / 2, 0, h)
    door = rnd.choice((-1, 0, 1)) * w / 4
    block(dark, M, door - .5, door + .5, -d / 2 - .03, -d / 2, 0, 2.0)
    for s in (-1, 1):
        if abs(door - s * w / 3) > .9:
            block(dark, M, s * w / 3 - .4, s * w / 3 + .4, -d / 2 - .03, -d / 2, 1.0, 1.75)
    e, a, t = .55, w / 2 + .4, .13                                       # two tiled slopes with deep eaves, in courses
    for s in (-1, 1):
        for c in range(5):
            p, q = c / 5, (c + 1.12) / 5
            yy, zz = lambda u: s * (d / 2 + e) * (1 - u), lambda u: h - .25 + (up + .25) * u
            put(roofs, [M @ Vector(v) for v in ((-a, yy(p), zz(p)), (a, yy(p), zz(p)), (a, yy(q), zz(q)), (-a, yy(q), zz(q)), (-a, yy(p), zz(p) + t), (a, yy(p), zz(p) + t), (a, yy(q), zz(q) + t * .4), (-a, yy(q), zz(q) + t * .4))],
                [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])


for s in (-1, 1):
    y = 16.
    while y > -56:
        house(s * rnd.uniform(15.5, 18.5), y, 180 if s > 0 else 0)
        y -= rnd.uniform(6.5, 9.5)
for yy, face in ((24, -90), (-60, 90)):
    x = -16.
    while x < 17:
        house(x, yy + rnd.uniform(-1.5, 1.5), face)
        x += rnd.uniform(6.2, 8.5)
mesh("Walls", *walls, "bg", tint=WOOD)
mesh("Roofs", *roofs, "bg", tint=TILE)
mesh("Openings", *dark, "bg", tint=(.05, .045, .04))
for name, near, high, col, seed in (("Hills", 62, 17, (.13, .19, .12), 3), ("Peaks", 120, 52, (.20, .28, .34), 9)):
    def ridge(u, v, near=near, high=high, seed=seed):
        a, d = 2 * math.pi * u, near + near * .8 * v
        p = Vector((math.cos(a) * 3.2, math.sin(a) * 3.2, seed))
        h = high * (.45 + .85 * abs(noise.noise(p)) + .30 * noise.noise(p * 3.1) + .12 * noise.noise(p * 9))
        return d * math.cos(a), -18 + d * math.sin(a), h * math.sin(min(1, v * 1.25) * math.pi / 2) * (1 + .18 * noise.noise(Vector((a * 9, v * 5, seed)))) - 1
    grid(name, ridge, 260, 22, "bg", tint=col)

# --- the goal, and her broom ---
for s in (-1, 1):
    rod((s * 2.2, GRAN_Y - .55, 0), (s * 2.12, GRAN_Y - .55, 2.25), .045, "mid")
rod((-2.35, GRAN_Y - .55, 2.22), (2.35, GRAN_Y - .55, 2.28), .045, "mid")
for o in sc.objects:
    if o.name.startswith("Cylinder"):
        tag(o, "mid", WOOD)
TWIGS = [(2 * math.pi * rnd.random(), rnd.random() ** .5, rnd.uniform(-.05, .05)) for _ in range(150)]
SIX = [2 * math.pi * k / 6 for k in range(6)]


def sticks(lines):
    """Thin round sticks as one mesh: (from, to, radius)."""
    vs = []
    for a, b, r in lines:
        d = (b - a) / (np.linalg.norm(b - a) + 1e-9)
        x = np.cross(d, [1., 0, 0] if abs(d[0]) < .9 else [0, 1., 0])
        x /= np.linalg.norm(x)
        y = np.cross(d, x)
        vs += [p + r * (math.cos(q) * x + math.sin(q) * y) for p in (a, b) for q in SIX]
    return np.array(vs)


side_faces = lambda m: [[k * 12 + i, k * 12 + (i + 1) % 6, k * 12 + 6 + (i + 1) % 6, k * 12 + 6 + i] for k in range(m) for i in range(6)]


def broom(f):
    (lo, hi), tip = (np.array(T["gran"]["grip"][f - 1]), np.array(T["gran"]["tip"][f - 1]))
    way = (hi - tip) / np.linalg.norm(hi - tip)
    neck = tip + (hi - tip) * .30
    bend = math.exp(-max(0., world(f) - BROOM) * .25) * (1 if world(f) >= BROOM else 0)
    handle = [(hi + way * .16, neck, .0125)]
    twigs = [(neck + .022 * A(math.cos(a), math.sin(a), 0), tip + A(.17 * q * math.cos(a), .05 * q * math.sin(a) + .09 * bend, z - .04), .0032) for a, q, z in TWIGS]
    flip = lambda L: [(a * [-1, -1, 1] + [0, GRAN_Y, 0], b * [-1, -1, 1] + [0, GRAN_Y, 0], r) for a, b, r in L]
    return sticks(flip(handle)), sticks(flip(twigs))


h0, t0 = broom(1)
handle, twigs = mesh("Handle", h0, side_faces(1), "hero", tint=(.45, .34, .20)), mesh("Twigs", t0, side_faces(150), "hero", tint=(.33, .24, .13))

# --- the ball: true size, black and white, pressed flat along the push ---
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=.115)
football = bpy.context.object
football.name = "Football"
tag(football, "hero", LEATHER)
ROUND = np.array([v.co for v in football.data.vertices])
ICO = np.array([v for s in (-1, 1) for t in (-1, 1) for v in ((0, s, t * 1.618), (s, t * 1.618, 0), (t * 1.618, 0, s))])
ICO /= np.linalg.norm(ICO[0])
spots = football.copy()
spots.data = football.data.copy()
spots.name = "Patches"
sc.collection.objects.link(spots)
unit = ROUND / .115
for o, black in ((football, False), (spots, True)):                     # twelve black patches, as on an old football
    me = o.data
    keep = [p.vertices[:] for p in me.polygons if ((unit[list(p.vertices)].mean(0) @ ICO.T).max() > .935) == black]
    me.clear_geometry()
    me.from_pydata(ROUND.tolist(), [], keep)
    for p in me.polygons:
        p.use_smooth = True
tag(football, "hero", LEATHER)
tag(spots, "hero", (.05, .045, .04))
if os.environ.get("BALL_OVER"):                                        # render mode `overlay`: our ball, to lay over the run to the goal, where the film AI loses it
    R["mark_overlay"]([football, spots])
PUSH = A(*T["cook"]["push"])


def ball_points(f):
    w, c = world(f), BALL[f - 1]
    roll = .5 if w < FREE else .5 - (BALL[HIT - 1][1] - c[1]) * .9        # it skids more than it rolls
    spin = np.array(Matrix.Rotation(roll + (.25 * min(0, w) if w < 0 else 0), 3, "X"))
    p = ROUND @ spin.T
    d = PUSH if w < BROOM else A(0, -1, 0)
    s, h = squash(w), (p @ d)
    return c + p + np.outer(np.where(h < 0, -h * s, .12 * h * s), d) + (p - np.outer(h, d)) * .30 * s


# --- the pitch jumps at the strike, nearest first; and the ball throws earth to both sides as it ploughs ---
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
seed_ball = bpy.context.object
LUMP, LF = np.array([v.co for v in seed_ball.data.vertices]), [p.vertices[:] for p in seed_ball.data.polygons]
bpy.data.objects.remove(seed_ball)
bits, size, shape, start, speed, when = [], [], [], [], [], []


def throw(p, v, w, s):
    size.append(s)
    start.append(p)
    speed.append(v)
    when.append(w)
    q = LUMP * (1 + .42 * np.array([[rnd.uniform(-1, 1)] for _ in LUMP]))
    shape.append(q * [rnd.uniform(.8, 1.5), rnd.uniform(.7, 1.2), rnd.uniform(.5, .9)] @ np.array(Matrix.Rotation(rnd.uniform(0, 6), 3, Vector((rnd.random(), rnd.random(), rnd.random() + .1)).normalized())))


for k in range(7000):
    a, r = rnd.uniform(0, 6.283), .35 + 6.5 * rnd.random() ** .75
    fine = k > 1100
    up = (8.2 - .85 * r) * rnd.random() ** (.9 if fine else 1.2) + .5
    throw(SPOT + A(r * math.cos(a), r * math.sin(a), 0), A(.9 * math.cos(a), .9 * math.sin(a), up), r / 2.4, rnd.uniform(.003, .009) if fine else rnd.uniform(.010, .034) * (1.5 if rnd.random() < .06 else 1))
ran = [(world(f), BALL[f - 1][1]) for f in range(1, n + 1)]
for k in range(2200):
    y, s = rnd.uniform(GOAL_Y + .5, FLAT_Y), rnd.choice((-1, 1))
    w = float(np.interp(-y, [-b for _, b in ran], [a for a, _ in ran]))
    throw(A(s * rnd.uniform(.05, .3), y, 0), A(s * rnd.uniform(.3, 2.4), -rnd.uniform(.5, 5), rnd.uniform(.8, 4.2)), w, rnd.uniform(.005, .016) if k > 420 else rnd.uniform(.014, .045))
size = [min(z, .013) if p[1] < GOAL_Y + 5 else z for z, p in zip(size, start)]   # near her, big lumps are seen close and get painted as wooden blocks
size, start, speed, when, shape = np.array(size), np.array(start), np.array(speed), np.array(when), np.array(shape)
m = len(LUMP)
earth = mesh("Lumps", (start[:, None] + shape * size[:, None, None]).reshape(-1, 3), [[i * m + j for j in q] for i in range(len(size)) for q in LF], "mid", tint=(.36, .26, .17))


def lumps(w):
    t = np.clip((w - when) / 24, 0, None)
    land = 2 * speed[:, 2] / 9.8
    t = np.minimum(t, land)
    at = start + speed * t[:, None]
    at[:, 2] = np.where(t > 0, at[:, 2] - 4.9 * t * t, -.1) + .01
    return at


EYES = []                                                               # a lump this close to the lens would black the picture out


def update(scene, *_):
    if os.environ.get("BALL_OVER"):
        scene.render.use_motion_blur = False                                  # blurred, it all but disappears
    f = min(n, max(1, scene.frame_current))
    w = world(f)
    p = ball_points(f)
    for o in (football, spots):
        o.data.vertices.foreach_set("co", p.reshape(-1).astype("f4"))
        o.data.update()
    passed = np.clip((Y - (BALL[f - 1][1] - .05)) / .35, 0, 1) if w > FREE else np.zeros_like(Y)
    pitch.data.vertices.foreach_set("co", np.stack([X, Y, Z0 + CUT * passed], -1).reshape(-1).astype("f4"))
    pitch.data.update()
    at = lumps(w)
    clear = np.clip((np.linalg.norm(at - EYES[f - 1], axis=1) - .7) / .5, 0, 1) if EYES else np.ones(len(at))
    earth.data.vertices.foreach_set("co", (at[:, None] + shape * (size * clear)[:, None, None]).reshape(-1).astype("f4"))
    earth.data.update()
    for o, v in zip((handle, twigs), broom(f)):
        o.data.vertices.foreach_set("co", v.reshape(-1).astype("f4"))
        o.data.update()


bpy.app.handlers.frame_change_post.append(update)
update(sc)

# --- one unbroken camera: round him, in to his face, past his shoulder, after the ball, down beside her ---
LENS = 28
END = film_end = next(f for f in range(1, n + 1) if world(f) >= BROOM)


CHASE = [(d, math.exp(-(d / 2.6) ** 2 / 2)) for d in range(-8, 9)]
CHASE = [(d, g / sum(h for _, h in CHASE)) for d, g in CHASE]


def cam_state(f):
    a = math.radians(orbit(f))
    k = ramp(f, [(HIT + 34, 0), (HIT + 72, 1), (HIT + 108, 1), (LET_GO - 2, .35)])
    lean = ramp(f, [(1, .30), (22, .22), (HIT, .38)])
    mid = PEL[f - 1] * (1 - lean) + BALL[f - 1] * lean if f < LET_GO else PEL[LET_GO - 2] * .62 + BALL[LET_GO - 2] * .38
    eye_line = HEAD[min(f, LET_GO) - 1] + A(.02, -.05, .075)
    hub = mid * (1 - k) + eye_line * k
    r = ramp(f, [(1, 5.0), (23, 4.7), (HIT, 3.15), (HIT + 34, 2.85), (HIT + 68, .78), (HIT + 108, .74), (LET_GO - 2, 2.25)])
    z = ramp(f, [(1, .75), (HIT, .62), (HIT + 28, .70), (HIT + 50, .92), (HIT + 74, 2.20), (HIT + 106, 2.30), (LET_GO - 2, 2.75)])
    at = A(hub[0] + r * math.cos(a), hub[1] + r * math.sin(a), z)
    aim = hub + A(0, 0, ramp(f, [(1, -.25), (HIT, -.05), (HIT + 72, -.02)]))
    u = ramp(f, [(LET_GO - 1, 0), (LET_GO + 9, 1)])      # the ball must leave his foot in full view before we turn after it
    aim = aim * (1 - u) + A(.25, -16, 1.2) * u
    if f > LET_GO - 2:
        q = (f - LET_GO + 2) / (END + 7 - LET_GO + 2)
        go = .45 * ramp(q, [(0, 0), (1, 1)]) + .55 * ramp(q ** .72, [(0, 0), (1, 1)])
        at = np.array([at[0] * (1 - go) + 1.32 * go + .35 * math.sin(math.pi * min(1, q)), at[1] * (1 - go) + (GRAN_Y + 3.15) * go, at[2] * (1 - go) ** 4 + .62 * (1 - (1 - go) ** 4)])
        # race close behind the ball: seen from the old distance it was 10 pixels wide, and the film AI left it out
        near = sum(g * BALL[max(LET_GO - 1, min(n, f - 1 + d)) - 1][1] for d, g in CHASE) + 1.75
        stay = ramp(f, [(END - 3, 0), (END + 7, 1)])
        here = ramp(f, [(LET_GO - 2, 0), (LET_GO + 5, 1)]) * (1 - stay)
        side = BALL[f - 1]
        at = at * (1 - here) + A(side[0] + 1.05, near, .78) * here
        aim = aim * (1 - here) + A(side[0] - .75, side[1] - 5, .62) * here
        last = A(.02, GRAN_Y + .25, .86)
        v = ramp(f, [(LET_GO + 6, 0), (END, 1)])
        aim = aim * (1 - v) + last * v
        push = ramp(f, [(END + 12, 0), (n, 1)])
        at = at + (A(.95, GRAN_Y + 2.45, .80) - A(1.32, GRAN_Y + 3.15, .62)) * push * go
        aim = aim + A(0, 0, .12) * push
    return Vector(at), Vector(aim)


states = [cam_state(f) for f in range(1, n + 1)]
(DATA / "camera.json").write_text(json.dumps(dict(lens=LENS, at=[[list(p), list(t)] for p, t in states])))     # for skeleton.py
EYES.extend(np.array(s[0]) for s in states)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
sc.collection.objects.link(cam)
sc.camera, cam.data.lens, cam.data.clip_start, cam.data.clip_end, cam.rotation_mode = cam, LENS, .03, 600, "QUATERNION"
lastq = None
for f, (p, t) in enumerate(states, 1):
    q = (t - p).to_track_quat("-Z", "Y")
    if lastq and q.dot(lastq) < 0:
        q.negate()
    lastq = q
    cam.location, cam.rotation_quaternion = p, q
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_quaternion", frame=f)
for ac in bpy.data.actions:
    for fc in ac.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"

# --- light: a low sun over the roofs behind him when we reach his face, a cool sky, and dust-warm light on both faces ---
sc["clay_sky"] = (.36, .46, .66, .75)
sun = bpy.data.objects.new("LowSun", bpy.data.lights.new("LowSun", "SUN"))
sun.data.energy, sun.data.color, sun.data.angle = 5.0, (1, .62, .32), .03
sc.collection.objects.link(sun)
sun.rotation_euler = Vector((math.cos(math.radians(150)), math.sin(math.radians(150)), .36)).to_track_quat("Z", "Y").to_euler()
eyes_ = [s[0] for s in states]
faces_ = [HEAD[f - 1] + A(.02, -.05, .075) for f in range(1, n + 1)]
stage.face_light(eyes_, faces_, folk["cook"], strength=.9, color=(1, .74, .50))

# --- does it read? ---
def px(p, size, f, tall=1024):
    eye, aim = states[f - 1]
    v, look_ = Vector(p) - eye, (aim - eye).normalized()
    ahead = v.dot(look_)
    return size * LENS / 36 * tall / ahead if ahead > .1 and v.angle(look_) < math.radians(33) else 0.


fronts = [(f, px(faces_[f - 1], .235, f)) for f in range(1, LET_GO) if (Vector(eyes_[f - 1]) - Vector(faces_[f - 1])).normalized().dot(Vector((.35, -.93, 0))) > .35]
seen = [px(BALL[f - 1], .23, f, 1) for f in range(1, n + 1)]
circle = range(HIT, LET_GO - 2)                          # the frozen moment: the camera goes round, he must not
round_ = lambda a: np.degrees(np.unwrap(np.radians(a))).tolist()
turns = orbit_reads(round_([math.degrees(math.atan2(eyes_[f - 1][1] - faces_[f - 1][1], eyes_[f - 1][0] - faces_[f - 1][0])) for f in circle]), round_([T["cook"]["facing"][f - 1] for f in circle]))
for w in turns + cause_first(seen, 20, height=1, big=.02, arrives=HIT) + face_reads([p for _, p in fronts]):
    print("STAGING LOOK", w, flush=True)
run = [1024 * seen[f - 1] for f in range(LET_GO, END)]
print("BALL on its run: smallest", round(min(run)), "px of 1024 high", "" if min(run) >= 48 else "STAGING LOOK: too small, the film AI will drop it", flush=True)
big = [(f, p) for f, p in fronts if p >= 200]
print("FACE widest", round(max(p for _, p in fronts) * .64), "px wide; 128 px or more in", sum(p * .64 >= 128 for _, p in fronts), "of", len(fronts), "frames that show it", flush=True)
