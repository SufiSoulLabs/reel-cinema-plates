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
