"""Break any closed mesh into solid pieces and fly them on a `SceneClock` ($0.00 CPU).

The motion is a formula of scene time, not a simulation, so a break can slow, freeze, or run backwards without being redone.
`burst_paths` needs only NumPy. `fracture` and `shatter` need Blender's Python.
"""
from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np


def crack_points(low: Sequence[float], high: Sequence[float], impact: Sequence[float], count: int, *, seed: int = 1, focus: float = 2.2) -> np.ndarray:
    """Seeds for the pieces: dense near the impact and sparse far away, as in real breaks. `focus=0` spreads them evenly."""
    rng, low, high, hit = np.random.default_rng(seed), np.asarray(low, float), np.asarray(high, float), np.asarray(impact, float)
    p = rng.uniform(low, high, (count * 12, 3))
    d = np.linalg.norm((p - hit) / max(float(np.linalg.norm(high - low)), 1e-9), axis=1)
    w = 1.0 / (0.04 + d) ** focus
    return p[rng.choice(len(p), count, replace=False, p=w / w.sum())]


def burst_paths(centres: np.ndarray, times: np.ndarray, impact: Sequence[float], *, direction: Sequence[float] = (0, 0, 0), speed: float = 4.0,
                crack_speed: float = 60.0, gravity: float = 9.8, floor: float | None = None, seed: int = 1) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Offsets (times, pieces, 3), spin axes (pieces, 3) and spin angles in radians (times, pieces).

    `times` is scene seconds since the hit. Pieces near the impact leave first and fastest, pushed outward and along `direction`.
    """
    rng, c, hit = np.random.default_rng(seed), np.asarray(centres, float), np.asarray(impact, float)
    away = c - hit
    dist = np.linalg.norm(away, axis=1)
    size = max(float(dist.max()), 1e-9)
    out = away / np.maximum(dist, 1e-9)[:, None] + np.asarray(direction, float) + rng.normal(0, 0.18, c.shape)
    vel = out * (speed * (0.25 + 0.75 * np.exp(-2.0 * dist / size)) * rng.uniform(0.75, 1.25, len(c)))[:, None]
    t = np.maximum(0.0, np.asarray(times, float)[:, None] - dist[None] / crack_speed)
    off = vel[None] * t[..., None]
    off[..., 2] -= 0.5 * gravity * t**2
    axis = rng.normal(size=c.shape)
    axis /= np.linalg.norm(axis, axis=1, keepdims=True)
    turn = rng.uniform(1.5, 7.0, len(c))[None] * t
    if floor is not None:   # a piece that lands stays where it landed
        z = c[None, :, 2] + off[..., 2]
        land = np.maximum(0.0, (vel[:, 2] + np.sqrt(vel[:, 2] ** 2 + 2 * gravity * np.maximum(0.0, c[:, 2] - floor))) / max(gravity, 1e-9))
        stop = np.minimum(t, land[None])
        off[..., :2] = vel[None, :, :2] * stop[..., None]
        off[..., 2] = np.maximum(z, floor) - c[None, :, 2]
        turn = turn * np.divide(stop, t, out=np.ones_like(t), where=t > 0)
    return off, axis, turn


def fracture(obj: Any, points: np.ndarray) -> list[Any]:
    """Cut `obj` into one closed piece per point (Voronoi cells). Its origin is moved to each piece's centre; `obj` is left as it was."""
    import bmesh
    import bpy
    from mathutils import Vector

    src = bmesh.new()
    src.from_object(obj, bpy.context.evaluated_depsgraph_get())
    src.transform(obj.matrix_world)
    if any(not e.link_faces or len(e.link_faces) % 2 for e in src.edges):
        src.free()
        raise ValueError(f"{obj.name!r} is not a closed solid; give it thickness before breaking it")
    pieces, pts = [], [Vector(p) for p in points]
    weld = 1e-5 * max((v.co - src.verts[:][0].co).length for v in src.verts)     # slivers thinner than this never show
    for i, p in enumerate(pts):
        b = src.copy()
        for q in sorted((q for j, q in enumerate(pts) if j != i), key=lambda q: (q - p).length_squared):
            if not b.verts:
                break
            if (q - p).length / 2 > max((v.co - p).length for v in b.verts):
                break       # every cut further out would miss this piece
            bmesh.ops.bisect_plane(b, geom=[*b.verts, *b.edges, *b.faces], dist=1e-7, plane_co=(p + q) / 2, plane_no=(q - p), clear_outer=True)
            bmesh.ops.remove_doubles(b, verts=b.verts, dist=weld)
            bmesh.ops.delete(b, geom=[e for e in b.edges if e.is_wire], context="EDGES")
            rim = [e for e in b.edges if e.is_boundary]
            if rim:
                bmesh.ops.triangle_fill(b, edges=rim, use_beauty=True)
            slits = [e for e in b.edges if e.is_boundary]
            if slits:
                bmesh.ops.holes_fill(b, edges=slits, sides=0)
        if len(b.faces) >= 4:
            bmesh.ops.recalc_face_normals(b, faces=b.faces)
            centre = sum((v.co for v in b.verts), Vector()) / len(b.verts)
            for v in b.verts:
                v.co -= centre
            me = bpy.data.meshes.new(f"{obj.name}_piece{i}")
            b.to_mesh(me)
            for m in obj.data.materials:
                me.materials.append(m)
            piece = bpy.data.objects.new(me.name, me)
            piece.location = centre
            bpy.context.scene.collection.objects.link(piece)
            pieces.append(piece)
        b.free()
    src.free()
    return pieces


def shatter(obj: Any, clock: Any, num_frames: int, *, hit_frame: int, impact: Sequence[float], count: int = 60, seed: int = 1, **burst: Any) -> list[Any]:
    """Show `obj` whole until `hit_frame`, then its flying pieces. Returns the pieces, so they can be tagged and given materials."""
    from mathutils import Quaternion

    box = np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
    pieces = fracture(obj, crack_points(box.min(0), box.max(0), impact, count, seed=seed))
    frames = range(hit_frame, num_frames + 1)
    centres = np.array([p.location for p in pieces])
    off, axis, turn = burst_paths(centres, np.array([clock.at(f) - clock.at(hit_frame) for f in frames]), impact, seed=seed, **burst)
    for o, hidden in [(obj, False), *((p, True) for p in pieces)]:
        for f, h in ((1, hidden), (hit_frame, not hidden)):
            o.hide_render = h
            o.keyframe_insert("hide_render", frame=f)
    for k, p in enumerate(pieces):
        p.rotation_mode = "QUATERNION"
        for i, f in enumerate(frames):
            p.location = centres[k] + off[i, k]
            p.rotation_quaternion = Quaternion(axis[k], float(turn[i, k]))
            p.keyframe_insert("location", frame=f)
            p.keyframe_insert("rotation_quaternion", frame=f)
    return pieces
