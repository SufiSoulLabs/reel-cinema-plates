"""Stage kit: quick grey scenes for a first still (Blender only). People in fitted clothes, ground, rods, rubble and a camera.

    import scripts.stage_kit as stage
    stage.tag = RCP_BLENDER["tag_clay_role"]
"""
from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

from scripts import blocks


def tag(obj, role, tint=None):     # replaced by the world script with blender_worker's own
    return obj


def mesh(name, v, f, role, sub=0, tint=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in v], [], f)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if sub:
        m = o.modifiers.new("Sub", "SUBSURF")
        m.levels = m.render_levels = sub
    tag(o, role, tint)
    return o


def grid(name, fn, nu, nv, role, thick=0.0, tint=None):
    v = [fn(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
    o = mesh(name, v, [[j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i] for j in range(nv) for i in range(nu)], role, tint=tint)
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


def clod(p, r, rnd, role="mid", tint=None):     # a torn lump of earth, stone, ice
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=p)
    o, k = bpy.context.object, rnd.uniform(0, 50)
    for q in o.data.vertices:
        q.co *= 1 + 0.75 * noise.noise(q.co / r * 1.3 + Vector((k, 0, 0)))
    o.scale = (rnd.uniform(0.8, 1.5), rnd.uniform(0.7, 1.2), rnd.uniform(0.5, 0.9))
    tag(o, role, tint)


WEAR = {"Skin": (.50, .29, .19), "Hair": (.035, .03, .03), "Eyes": (.72, .69, .65), "Iris": (.035, .02, .012)}


def dress(F, pose, tunic=0.0, colours=None):
    """Pose a body from `scripts/posed_figure.py` with fitted shirt and trousers; return its turns, joints and height.
    `tunic` adds a loose skirt from the waist down to that fraction of the body height (0.4 is mid-thigh).
    `colours` gives each part its true colour, e.g. {"Shirt": (.7, .1, .05), "Trousers": ...}. Always set it: left the same grey,
    garments get smeared into each other by the painter. Skin and hair have defaults; pass the real ones for your character.
    Signs that catch people out: `pit`, `sp` and `hp` above zero lean BACK (flying forward is about -65 with `hp` +45 to look
    ahead); a foot's fifth number above zero points the toes DOWN; the figure faces -y."""
    V, ti, top = F.V, F.keep["tights"], max(F.V[i][2] for f in F.keep["body"] for i in f)
    span = lambda f: (min(V[i][2] for i in f), max(V[i][2] for i in f), max(abs(V[i][0]) for i in f))
    waist, hem = 0.60 * top, 0.075 * top
    parts = {"Skin": (F.keep["body"], 0.0, "hero"), "Hair": ([f for f in F.keep["hair"] if span(f)[0] > top - 0.12], 0.004, "hero"),
             "Shirt": ([f for f in ti if span(f)[0] > waist - 0.12 and span(f)[2] < 0.42], 0.016, "hero"),
             "Trousers": ([f for f in ti if span(f)[1] < waist + 0.02 and span(f)[0] > hem and span(f)[2] < 0.31], 0.024, "hero")}
    if tunic:
        parts["Tunic"] = ([f for f in F.keep["skirt"] if span(f)[0] > tunic * top], 0.032, "hero")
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
        mesh(name, w, fs, role, sub=1, tint={**WEAR, **(colours or {})}.get(name))
    return R, P, top


def spray(name, bits, role="hero", tint=None):
    """Anything thrown, as one mesh: water, sand, sparks, snow, dust, petals. `bits` yields (position, radius, direction, stretch).

    Stretch 1 is a round drop or grain, 3 to 6 a torn thread or a streak. Thousands are cheap. Make it dense where it starts and ragged
    where it ends, and vary size and stretch. Never use one smooth skin instead: the painter turns that into glass or crust.
    """
    vs, fs = [], []
    ring = [2 * math.pi * k / 8 for k in range(8)]
    for p, r, way, long in bits:
        b, w, p = len(vs), Vector(way).normalized(), Vector(p)
        a = w.orthogonal().normalized()
        c = w.cross(a)
        for q in range(1, 6):
            t = math.pi * q / 6
            vs.extend(p + w * (r * long * math.cos(t)) + (a * math.cos(f) + c * math.sin(f)) * (r * math.sin(t)) for f in ring)
        fs.extend([b + q * 8 + k, b + (q + 1) * 8 + k, b + (q + 1) * 8 + (k + 1) % 8, b + q * 8 + (k + 1) % 8] for q in range(4) for k in range(8))
        fs.extend(([b + k for k in range(8)][::-1], [b + 32 + k for k in range(8)]))
    return mesh(name, vs, fs, role, tint=tint)


def shoot(at, to, lens):
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera, cam.location, cam.data.lens = cam, at, lens
    cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()



def capsule(a, b, ra, rb, tint, role="hero", sides=20):
    """A smooth rounded limb, or with a and b close together a ball."""
    return mesh("Block", *blocks.capsule(a, b, ra, rb, sides), role, tint=tint)


def block_person(F, pose, colours, turn=None, **shape):
    """The default person for a picture that will be painted: plain blocks with real hands (see `scripts/blocks.py` for why and `shape`).
    `turn` is an extra 3x3 world turn; colours as for `dress`. Returns turns and joints."""
    R, P = pose if isinstance(pose, tuple) else F.pose(pose)
    turn = np.eye(3) if turn is None else np.asarray(turn, float)
    for name, (v, f) in blocks.person(F, (R, P), **shape).items():
        mesh(name, v @ turn.T, f, "hero", tint={**WEAR, **colours}.get(name))
    return R, P


def reach(things):
    """Half the longest side of a group of objects: how big the subject is, whatever it is. Call after the scene is placed."""
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in things for c in o.bound_box]
    return max(max(p[k] for p in pts) - min(p[k] for p in pts) for k in range(3)) / 2


def _ride(o, eyes, aims, away: float, up: float, side: float, near: bool = False) -> None:
    """Key a lamp to stay on one side of the camera's view: beyond the subject, or (`near`) on the camera's own side."""
    o.rotation_mode = "QUATERNION"
    last = None
    for f, (eye, aim) in enumerate(zip(eyes, aims), 1):
        aim = Vector(aim)
        back = aim - Vector(eye)
        back.z = 0
        if near:
            back.negate()
        spot = aim + Matrix.Rotation(math.radians(side), 3, "Z") @ back.normalized() * away + Vector((0, 0, up))
        q = (aim - spot).to_track_quat("-Z", "Y")
        if last and q.dot(last) < 0:
            q.negate()
        last = q
        o.location, o.rotation_quaternion = spot, q
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_quaternion", frame=f)


def edge_light(eyes, aims, only, *, side: float = 38.0, strength: float = 1.0, color: tuple[float, float, float] = (.55, .72, 1.0),
               name: str = "Edge"):
    """A light that stays behind the subject while the camera moves, so its outline never sinks into the background.

    `eyes` and `aims` are the camera's place and aim at every frame from 1. `side` is how many degrees off the far side it stands.
    `only` is the subject's objects, of any size from a watch to a whale: distance, size and power follow from how big they are, and nothing
    else is lit (on open ground or water it would lay a milky haze). `color` is cool for night; use a warm one for low sun.
    """
    big = reach(only)
    away, up = big * 3.5, big * 1.7
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.energy, lamp.color, lamp.size = 60.0 * strength * away * away, color, big * 1.6
    o = bpy.data.objects.new(name, lamp)
    bpy.context.scene.collection.objects.link(o)
    o.visible_camera = o.visible_glossy = False
    o["rcp_extra"] = True         # so a scene without lights of its own still gets the default sun
    lit = bpy.data.collections.new(name + "Lit")
    for thing in only:
        lit.objects.link(thing)
    o.light_linking.receiver_collection = lit
    _ride(o, eyes, aims, away, up, side)
    return o


def face_light(eyes, faces, only, *, size: float = 0.24, side: float = 42.0, strength: float = 1.0, color: tuple[float, float, float] = (1.0, .84, .66),
               name: str = "Face"):
    """A soft light on the camera's side, so the face (or a watch's dial, a creature's head) is never left in its own shadow.

    `faces` is the middle of the face at every frame from 1 and `size` its height in metres. It is large and close, so it flatters, stands a
    little above the eyes and `side` degrees off the lens, so the face keeps a shaded cheek and a glint in both eyes. Give it the colour of a light
    the picture already shows: lanterns, low sun, a window. Too strong and it looks like a flash: start at 1 and compare with the scene.
    """
    away = size * 7
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.energy, lamp.color, lamp.size = 6.0 * strength * away * away, color, size * 4
    o = bpy.data.objects.new(name, lamp)
    bpy.context.scene.collection.objects.link(o)
    o.visible_camera = False
    o["rcp_extra"] = True
    lit = bpy.data.collections.new(name + "Lit")
    for thing in only:
        lit.objects.link(thing)
    o.light_linking.receiver_collection = lit
    _ride(o, eyes, faces, away, size * 2.6, side, near=True)
    return o

def _curve(o, path, k=0):
    act = o.animation_data.action if o.animation_data else None
    return act.fcurves.find(path, index=k) if act else None


def streaks(things, eyes, *, back=(-1, 0, 0), longer: float = 12.0, tint: tuple[float, float, float] = (.62, .74, .86), glow: float = .03):
    """A thin straight thread behind each fast thing (bullet, ball, arrow, car): water, dust or air it has torn.

    Small fast things read by what they drag, not by being enlarged. Length and thickness follow from the size of the thing. `back` is its
    rear in its own axes. `eyes` is the camera's place at every frame from 1: a thread too close to the lens is hidden, as it looks like a stick.
    Key the things' "location" (and "hide_render", if used) first.
    """
    made = []
    back = Vector(back).normalized()
    turn = Vector((-1, 0, 0)).rotation_difference(back).to_matrix()
    for o in things:
        size = [max(c[k] for c in o.bound_box) - min(c[k] for c in o.bound_box) for k in range(3)]
        long = sum(abs(back[k]) * size[k] for k in range(3))
        wide = min(size)
        far = longer * long
        v, f = [], []
        rows = ((long * .6, .07), (far * .12, .19), (far * .33, .16), (far * .67, .10), (far, .02))
        for u, q in rows:
            v += [tuple(turn @ Vector((-u, q * wide * math.cos(a), q * wide * math.sin(a)))) for a in (0, 1.05, 2.09, 3.14, 4.19, 5.24)]
        for r in range(len(rows) - 1):
            f += [[r * 6 + k, r * 6 + (k + 1) % 6, r * 6 + 6 + (k + 1) % 6, r * 6 + 6 + k] for k in range(6)]
        me = bpy.data.meshes.new("Streak")
        me.from_pydata(v, [], f)
        w = bpy.data.objects.new("Streak_" + o.name, me)
        bpy.context.scene.collection.objects.link(w)
        tag(w, "mid", tint, glow)
        w.parent = o
        loc, gone = [_curve(o, "location", k) for k in range(3)], _curve(o, "hide_render")
        for i, eye in enumerate(eyes, 1):
            at = Vector([loc[k].evaluate(i) if loc[k] else o.location[k] for k in range(3)])
            w.hide_render = (at - Vector(eye)).length < 1.8 * far or bool(gone and gone.evaluate(i) > .5)
            w.keyframe_insert("hide_render", frame=i)
        made.append(w)
    return made
