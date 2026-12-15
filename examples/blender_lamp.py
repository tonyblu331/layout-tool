"""Run in an isolated Blender process. Build and verify a keyed desk lamp."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from layout_tool import rig
from layout_tool.blender import build_preview

request = json.loads((here / "lamp.json").read_text())
parts = {p["id"]: p["bounds"] for p in request["parts"]}
controls = request["controls"]
scene = bpy.context.scene
for existing in list(scene.objects):
    if existing.name == "Cube":
        existing.hide_set(True)
        existing.hide_render = True
sources = {}
for name, box in parts.items():
    low, high = Vector(box[:3]), Vector(box[3:])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(high + low) / 2)
    obj = sources[name] = bpy.context.object
    obj.name = name
    obj.scale = high - low
    obj.hide_render = True
    obj.hide_set(True)
bpy.context.view_layer.update()
initial = {n: o.matrix_world.copy() for n, o in sources.items()}
collection, handles, copies = build_preview(rig(parts, controls), sources)
for frame, angle in [(1, 0), (25, 35), (49, 0)]:
    for key in ("lift", "tilt"):
        ctrl = handles[key]
        ctrl.rotation_euler.z = math.radians(angle)
        ctrl.keyframe_insert(data_path="rotation_euler", index=2, frame=frame)
scene.frame_start, scene.frame_end = 1, 49


def check(pose, meshes):
    for node in pose["nodes"]:
        for name in node["members"]:
            expected = Matrix(node["world_delta"]) @ initial[name]
            actual = meshes[name].matrix_world
            assert (
                max(abs(a - b) for r, s in zip(expected, actual) for a, b in zip(r, s))
                < 1e-5
            ), (name, expected, actual)
            assert sources[name].matrix_world == initial[name]


for frame in range(1, 50):
    scene.frame_set(frame)
    values = {
        key: math.degrees(handles[key].rotation_euler.z) for key in ("lift", "tilt")
    }
    if frame in (1, 25, 49):
        assert all(
            abs(value - (35 if frame == 25 else 0)) < 1e-4 for value in values.values()
        )
    check(rig(parts, controls, values), copies)
print("PASS Blender: 49 frames, 294 mesh transforms, unmodified sources")
scene.frame_set(25)
if "--test-slide" in sys.argv:
    controls[2].update(kind="slide", axis=[1, 2, 3], limits=[-1, 2])
    pose = rig(parts, controls, {"lift": 20, "tilt": 1.5})
    _, ctrls, meshes = build_preview(pose, sources)
    check(pose, meshes)
    ctrls["tilt"].location.z = 3
    bpy.context.view_layer.update()
    check(rig(parts, controls, {"lift": 20, "tilt": 2}), meshes)
    print("PASS Blender: nested off-axis slide and limit")
