"""Breaking must work for any closed shape and on any clock."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.shatter import burst_paths, crack_points
from scripts.shot_kit import SceneClock


def test_cracks_gather_at_the_impact():
    near = crack_points((0, 0, 0), (1, 1, 1), (0, 0, 0), 80)
    even = crack_points((0, 0, 0), (1, 1, 1), (0, 0, 0), 80, focus=0)
    assert np.linalg.norm(near, axis=1).mean() < 0.8 * np.linalg.norm(even, axis=1).mean()
    assert near.min() >= 0 and near.max() <= 1


def test_burst_freezes_with_the_clock_and_starts_at_rest():
    c = np.random.default_rng(0).uniform(-1, 1, (40, 3))
    clock = SceneClock([(1, 1), (10, 1), (20, 0), (40, 0), (50, 1)], num_frames=60)
    off, axis, turn = burst_paths(c, np.array([clock.at(f) for f in range(1, 61)]), (0, 0, 0))
    assert np.allclose(off[0], 0) and np.allclose(turn[0], 0)
    assert np.allclose(off[22], off[37]) and np.abs(off[59] - off[37]).max() > 0.1
    assert np.allclose(np.linalg.norm(axis, axis=1), 1)


def test_pieces_land_and_stay():
    c = np.array([[0.2, 0, 1.0], [-0.3, 0.1, 2.0], [0.0, 0.4, 0.5]])
    off, _, turn = burst_paths(c, np.linspace(0, 5, 200), (0, 0, 1), floor=0.0)
    assert (c[None, :, 2] + off[..., 2]).min() >= -1e-9
    assert np.allclose(off[-1], off[-20]) and np.allclose(turn[-1], turn[-20])


@pytest.mark.parametrize("seed", range(1, 7))
@pytest.mark.parametrize("shape", ["cube", "ball", "ring", "cone"])
def test_pieces_are_solid_and_fill_the_original(shape, seed):
    bpy = pytest.importorskip("bpy")
    import bmesh

    from scripts.shatter import fracture

    bpy.ops.wm.read_factory_settings(use_empty=True)
    make = {"cube": lambda: bpy.ops.mesh.primitive_cube_add(size=2, rotation=(0.3, 0.2, 0.1)),
            "ball": lambda: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, location=(3, 0, 1)),
            "ring": lambda: bpy.ops.mesh.primitive_torus_add(major_segments=24, minor_segments=12),
            "cone": lambda: bpy.ops.mesh.primitive_cone_add(vertices=20, location=(0, 0, 5))}
    make[shape]()
    obj = bpy.context.object
    bpy.context.view_layer.update()

    def volume(o):
        b = bmesh.new()
        b.from_mesh(o.data)
        assert all(e.link_faces and len(e.link_faces) % 2 == 0 for e in b.edges), o.name   # sealed: no open edge
        v = b.calc_volume(signed=False)
        b.free()
        return v

    box = np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
    pieces = fracture(obj, crack_points(box.min(0), box.max(0), box.max(0), 25, seed=seed))
    assert len(pieces) > 10
    assert sum(map(volume, pieces)) == pytest.approx(volume(obj), rel=0.02)


def test_open_surfaces_are_refused():
    bpy = pytest.importorskip("bpy")
    from scripts.shatter import fracture

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_plane_add()
    with pytest.raises(ValueError, match="closed solid"):
        fracture(bpy.context.object, np.zeros((2, 3)))
