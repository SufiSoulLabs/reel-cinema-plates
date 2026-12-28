"""Stage kit pieces build in real Blender (skipped where bpy is missing)."""
import random

import pytest

bpy = pytest.importorskip("bpy")
import scripts.stage_kit as stage  # noqa: E402


def test_pieces_build_and_are_tagged():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    seen = []
    old, stage.tag = stage.tag, lambda o, role, tint=None: seen.append((o.name, role))
    try:
        g = stage.grid("Cloth", lambda u, v: (u, v, 0), 4, 3, "hero", 0.01)
        r = stage.rod((0, 0, 0), (0, 0, 2), 0.05, "mid")
        stage.box(1, 1, 1, 2, 2, 2, "bg")
        stage.clod((0, 0, 1), 0.1, random.Random(1))
        stage.shoot((0, -5, 1), (0, 0, 1), 35)
    finally:
        stage.tag = old
    assert len(g.data.polygons) == 12 and abs(r.dimensions.z - 2) < 1e-3
    assert [role for _, role in seen] == ["hero", "mid", "bg", "mid"] and bpy.context.scene.camera


def test_spray_makes_separate_closed_bits():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = stage.spray("Sand", (((k * 0.1, 0, 0), 0.01, (0, 0, 1), 1 + k) for k in range(6)))
    assert len(o.data.vertices) == 6 * 40 and abs(o.dimensions.z - 2 * 0.01 * 6 * 0.866) < 2e-3


def cube(size, at=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    bpy.context.object.scale = size
    bpy.ops.object.transform_apply(location=False)
    return bpy.context.object


@pytest.mark.parametrize("big", [0.04, 1.8, 30.0])
def test_edge_light_fits_any_subject(big):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lamp = stage.edge_light([(0, -9 * big, 0)] * 2, [(0, 0, 0)] * 2, [cube((big, big, big))])
    away = lamp.location.length / big
    assert lamp["rcp_extra"] and 1.5 < away < 2.5 and lamp.location.y > 0                                 # behind it, at a distance that suits its size
    assert 20 < lamp.data.energy / (lamp.location.length ** 2) < 70                 # so it lands equally bright on a watch and a whale


@pytest.mark.parametrize("size", [0.03, 0.24, 5.0])
def test_face_light_stays_on_the_camera_s_side(size):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    eyes = [(0, -30 * size, 0), (30 * size, 0, 0)]
    lamp = stage.face_light(eyes, [(0, 0, 0)] * 2, [cube((size, size, size))], size=size)
    for f, eye in enumerate(eyes, 1):
        bpy.context.scene.frame_set(f)
        at = lamp.matrix_world.translation
        toward = sum(a * e for a, e in zip(at, eye)) / (at.length * 30 * size)
        assert .5 < toward < .9 and at.z > 0                    # beside the lens and above it, never behind the subject
    assert lamp.light_linking.receiver_collection and not lamp.visible_camera


@pytest.mark.parametrize("long", [0.03, 0.22, 4.0])
def test_streaks_follow_the_size_of_the_thing(long):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    old, stage.tag = stage.tag, lambda *a, **k: None
    try:
        o = cube((long, long / 3, long / 3))
        w, = stage.streaks([o], [(0, -999, 0), (0, -long, 0)])
    finally:
        stage.tag = old
    assert abs(w.dimensions.x / long - 11.4) < .5 and w.dimensions.y < long / 6
    hide = w.animation_data.action.fcurves.find("hide_render")
    assert hide.evaluate(1) == 0 and hide.evaluate(2) == 1                          # hidden only when the lens is close
