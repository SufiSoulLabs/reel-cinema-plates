"""Shot kit demo with no people: a long banner on a leaning tower and an uncurling vine, seen in one slow-motion orbit.

Run it through scripts/blender_worker.py in clay_layout mode. Copy the structure, not the subject.
"""
import math
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

from scripts.shot_kit import ClothSheet, SceneClock, SkinnedRig, find_camera_hits, keyed, rotation, travel, write_pc2

N, FPS = NUM_FRAMES, 24.0                                               # noqa: F821 (given by blender_worker)
tag = RCP_BLENDER["tag_clay_role"]                                      # noqa: F821
tmp = Path(tempfile.mkdtemp(prefix="kit_demo_"))
clock = SceneClock([(1, 1.0), (N * 0.25, 1.0), (N * 0.45, 0.08), (N * 0.75, 0.08), (N, 1.0)], num_frames=N, fps=FPS)


def cached(name, frames, faces, role):
    """A mesh whose every frame comes from the kit."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in frames[0]], [], faces)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("Cache", "MESH_CACHE")
    m.cache_format, m.filepath, m.frame_start = "PC2", str(write_pc2(tmp / f"{name}.pc2", frames)), 1
    tag(o, role)
    return o


# the set
bpy.ops.mesh.primitive_plane_add(size=200)
tag(bpy.context.object, "bg")
bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.9, radius2=0.35, depth=7, location=(0, 0, 3.5), rotation=(0, math.radians(6), 0))
tag(bpy.context.object, "mid")
for i in range(9):
    a = i * 2.4
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.6 + 0.35 * (i % 3), location=(6 * math.cos(a), 6 * math.sin(a), 0.2))
    tag(bpy.context.object, "bg")

# banner: pinned to the top of the tower, blown on the scene clock
rest = np.array([[(0.45 + 0.13 * r, 0.0, 6.6 - 0.11 * c) for c in range(12)] for r in range(34)])
sheet, banner, t = ClothSheet(rest, damping=0.985), [], 0.0
for f in range(-60, N + 1):
    target = clock.at(max(1, f)) if f > 0 else t + 1 / FPS
    steps = max(1, math.ceil((target - t) * 200))
    for _ in range(steps if target > t else 0):
        t += (target - t) / steps if f > 0 else 1 / FPS / steps
        sheet.step(1 / 200 if f <= 0 else max(1e-5, (target - clock.at(max(1, f - 1))) / steps), rest[:1],
                   wind=(26 + 9 * math.sin(2.1 * t), 10 * math.sin(3.7 * t), 5 * math.sin(1.3 * t)))
    if f == 0:
        t = 0.0
    if f >= 1:
        banner.append(sheet.x.reshape(-1, 3).copy())
o = cached("Banner", np.stack(banner), sheet.faces(), "hero")
o.modifiers.new("Thick", "SOLIDIFY").thickness = 0.02

# vine: ten bones, uncoiling on the scene clock
B, S = 10, 12
rows = np.linspace(0, B * 0.5, B * 4 + 1)
verts = np.array([((0.22 - 0.036 * h) * math.cos(a) + 2.2, (0.22 - 0.036 * h) * math.sin(a), h) for h in rows for a in np.linspace(0, 2 * math.pi, S, endpoint=False)])
names = [f"b{i}" for i in range(B)]
weights = {b: [(r * S + j, max(0.0, 1 - abs(h / 0.5 - i - 0.5))) for r, h in enumerate(rows) for j in range(S)] for i, b in enumerate(names)}
rig = SkinnedRig(verts, {b: (2.2, 0, i * 0.5) for i, b in enumerate(names)}, {b: (2.2, 0, (i + 1) * 0.5) for i, b in enumerate(names)},
                 {b: names[i - 1] if i else None for i, b in enumerate(names)}, weights)
vine = []
for f in range(1, N + 1):
    s = clock.at(f)
    curl = 34 - 26 * keyed(f, [(1, 0), (N * 0.6, 1)])
    vine.append(rig.skin(*rig.solve({b: rotation((0.4 * math.sin(i), 1, 0), -curl * (0.4 + i / B) + 5 * math.sin(3 * s + i)) for i, b in enumerate(names)})))
cached("Vine", np.stack(vine), [[r * S + j, r * S + (j + 1) % S, (r + 1) * S + (j + 1) % S, (r + 1) * S + j] for r in range(len(rows) - 1) for j in range(S)], "hero")

# one orbit on film time, so it keeps moving while the scene almost stops
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
bpy.context.scene.collection.objects.link(cam)
bpy.context.scene.camera, cam.data.lens, path = cam, 24, []
ease = N * 0.12
for f in range(1, N + 1):
    a = math.radians(-60 + 300 * travel(f, 1, N - 1, ease, ease))
    r, z = keyed(f, [(1, 10.5), (N * 0.6, 7.5), (N, 9.5)]), keyed(f, [(1, 1.0), (N * 0.6, 5.2), (N, 2.0)])
    cam.location = (1.4 + r * math.cos(a), r * math.sin(a), z)
    path.append(tuple(cam.location))
    cam.rotation_euler = (Vector((1.5, 0, keyed(f, [(1, 3.6), (N * 0.6, 4.6), (N, 3.8)]))) - cam.location).to_track_quat("-Z", "Y").to_euler("XYZ", cam.rotation_euler)
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)
hits = find_camera_hits(np.array(path), {"banner tip": np.stack(banner)[:, -1], "vine tip": np.stack(vine)[:, -1]}, min_distance=1.0)
assert not hits, f"too close to the lens: {hits}"
