"""Exercise the installable sidebar in Blender, including every baked position."""

import sys
import tempfile
import zipfile
from pathlib import Path

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
    with zipfile.ZipFile(root / "dist" / "Layout-Tool-Blender.zip") as archive:
        archive.extractall(d)
    sys.path.insert(0, d)
    import layout_tool_blender as addon

    addon.register()
    base = bpy.data.scenes["Mixer"]
    bpy.context.window.scene = base
    bpy.context.view_layer.update()

    def select(pairs):
        bpy.ops.object.select_all(action="DESELECT")
        for o in base.objects:
            if o.type == "MESH" and (pairs or o.name.endswith("_HP")):
                o.hide_set(False)
                o.select_set(True)
        bpy.context.view_layer.objects.active = base.objects["Display_HP"]
        bpy.context.view_layer.update()

    select(False)
    positions = {o.name: o.location.copy() for o in bpy.context.selected_objects}
    manual = {
        "A_Knobs_HP": (-1.44, 0, 0),
        "B_Faders_HP": (1.44, 0, 0),
        "C_Inputs_HP": (0, 1.15, 0),
        "D_Keys_HP": (0, -1.38, 0),
        "Display_HP": (0, 0, 0),
    }
    assert len(positions) == 5
    options = base.lt_settings
    options.mode = "disassemble"
    options.gap = 0.62
    options.frames = 10
    assert bpy.ops.lt.build(action="BAKE") == {"FINISHED"}
    scene = bpy.context.window.scene
    bpy.context.view_layer.update()
    assert scene.frame_end == 81 and len(scene.objects) == 5
    peak = 0
    for frame in range(1, 82):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        for o in scene.objects:
            name = o["layout_source"]
            i = list(manual).index(name)
            t = max(0, min(1, (min(frame - 1, 81 - frame) - 10 * i) / 10))
            actual = o.matrix_world.translation
            expected = positions[name] + Vector(manual[name]) * t
            peak = max(peak, (actual - expected).length)
    assert peak < 1e-5, peak
    print("PASS 405 positions against independent offsets. Peak", peak)
    for mode in ["grid", "stack", "radial", "spherical"]:
        bpy.context.window.scene = base
        select(True)
        options.mode = mode
        options.pairs = True
        options.layers = 2
        opts = options.options()
        result = addon.preview_selection(
            bpy.context.selected_objects, bpy.context.active_object, **opts
        )
        assert len(result["pairs"]) == 5
        assert bpy.ops.lt.build(action="PLACE") == {"FINISHED"}
        bpy.context.view_layer.update()
        scene = bpy.context.window.scene
        scene.frame_set(1)
        bpy.context.view_layer.update()
        assert len(scene.objects) == 10
        offsets = {
            o["layout_source"]: o.location - base.objects[o["layout_source"]].location
            for o in scene.objects
        }
        for a, b in result["pairs"]:
            assert (offsets[a] - offsets[b]).length < 1e-5
        print("PASS", mode, "5 pairs")
    for name, location in positions.items():
        assert base.objects[name].location == location
    addon.unregister()
