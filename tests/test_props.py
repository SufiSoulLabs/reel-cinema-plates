"""The prop check catches things a painter would have to guess at (real Blender; skipped where bpy is missing)."""
import pytest

bpy = pytest.importorskip("bpy")
from mathutils import Vector  # noqa: E402

import scripts.blender_worker as B  # noqa: E402


def _peg(name, at, along=(1, 0, 0), length=0.2):
    bpy.ops.mesh.primitive_cylinder_add(radius=length / 8, depth=length, location=at)
    o = bpy.context.object
    o.name, o.rotation_euler = name, Vector(along).to_track_quat("Z", "Y").to_euler()
    return o


def test_buried_tiny_and_end_on_props_are_caught():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 768, 1344
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    cam.location, cam.rotation_euler = (0, -3, 0), (1.5707963, 0, 0)
    sc.camera = cam
    clear, end_on = _peg("Clear", (0, 0, 0.5)), _peg("EndOn", (0, 0, -0.5), along=(0, 1, 0))
    tiny, buried = _peg("Tiny", (0.4, 0, 0), length=0.01), _peg("Buried", (-0.4, 0, 0))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(-0.36, 0, 0))
    check = B._make_rcp_blender_helpers(bpy)["check_props"]
    r = check({"good": [clear], "bad": [end_on, tiny, buried], "missing": []}, 1)
    assert r["groups"]["good"]["ok"] and not r["ok"] and not r["groups"]["missing"]["ok"]
    assert set(r["groups"]["bad"]["bad"]) == {"EndOn", "Tiny", "Buried"}
    by = {o["name"]: o for o in r["groups"]["bad"]["objects"]}
    near = check({"good": [clear]}, 1, beside=bpy.context.scene.camera.location.lerp(clear.location, 3.0))
    assert near["groups"]["good"]["bad"] == [clear.name] and 2.8 < near["groups"]["good"]["objects"][0]["zoom"] < 3.2   # three times too big beside the hero
    assert by["EndOn"]["side"] < 0.2 and by["Tiny"]["px"] < 12 and by["Buried"]["seen"] < 0.6


def test_tint_can_be_switched_off(monkeypatch):
    tag = B._make_rcp_blender_helpers(bpy)["tag_clay_role"]
    o = bpy.data.objects.new("Bit", None)
    assert tag(o, "hero", (0.8, 0.4, 0.2)) == 4 and abs(o.color[0] - 0.8) < 1e-5
    monkeypatch.setenv("RCP_CLAY_TINT", "0")
    assert tag(o, "hero", (0.8, 0.4, 0.2)) == 1
