"""Exercise two-link reach, skin audit and independent deformation checks in Blender."""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from layout_tool import audit_skin, reach

# A synthetic two-bone sleeve with a smooth transition across the middle ring.
scene = bpy.context.scene
bones = bpy.data.armatures.new("Sleeve guides")
arm = bpy.data.objects.new("Sleeve rig", bones)
scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
upper = bones.edit_bones.new("upper")
upper.head = (0, 0, 0)
upper.tail = (0, 1, 0)
lower = bones.edit_bones.new("lower")
lower.head = upper.tail
lower.tail = (0, 2, 0)
lower.parent = upper
lower.use_connect = True
bpy.ops.object.mode_set(mode="OBJECT")

sides = 16
rings = 21
points = [
    (
        0.15 * math.cos(i * math.tau / sides),
        j / 10,
        0.15 * math.sin(i * math.tau / sides),
    )
    for j in range(rings)
    for i in range(sides)
]
faces = []
for j in range(rings - 1):
    for i in range(sides):
        a = j * sides + i
        b = j * sides + (i + 1) % sides
        faces.append((a, a + sides, b + sides, b))
mesh = bpy.data.meshes.new("Sleeve")
mesh.from_pydata(points, [], faces)
mesh.update()
sleeve = bpy.data.objects.new("Sleeve", mesh)
scene.collection.objects.link(sleeve)
a = sleeve.vertex_groups.new(name="upper")
b = sleeve.vertex_groups.new(name="lower")
for v in mesh.vertices:
    mix = max(0, min(1, (v.co.y - 0.7) / 0.6))
    if mix < 1:
        a.add([v.index], 1 - mix, "REPLACE")
    if mix > 0:
        b.add([v.index], mix, "REPLACE")
mod = sleeve.modifiers.new("Skin", "ARMATURE")
mod.object = arm


def audit():
    return audit_skin(
        [bone.name for bone in bones.bones if bone.use_deform],
        [
            {sleeve.vertex_groups[g.group].name: g.weight for g in v.groups}
            for v in mesh.vertices
        ],
        2,
    )


a.remove([0])
assert audit()["examples"]["unweighted"] == [0]
a.add([0], 1.0, "REPLACE")
assert audit()["failed"] == 0
print("PASS", len(points), "weights, detected missing vertex and verified repair")


def evaluate(angle, preserve):
    mod.use_deform_preserve_volume = preserve
    joint = arm.pose.bones["lower"]
    joint.rotation_mode = "XYZ"
    joint.rotation_euler.z = math.radians(angle)
    bpy.context.view_layer.update()
    data = sleeve.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    coords = [v.co.copy() for v in data.vertices]
    end = sum(coords[-sides:], Vector()) / sides
    assert (end - joint.tail).length < 1e-5
    if angle:
        solved = reach([0, 0, 0], list(end), [0, 1, 0], [1, 1])
        assert (Vector(solved["middle"]) - joint.head).length < 1e-5
    else:
        assert max((a - Vector(b)).length for a, b in zip(coords, points)) < 1e-5
    return (coords[10 * sides] - coords[10 * sides + sides // 2]).length / 0.3


for angle in [0, 30, 60, 90, 120, 0]:
    linear = evaluate(angle, False)
    preserved = evaluate(angle, True)
    assert abs(linear - math.cos(math.radians(angle / 2))) < 1e-5
    assert abs(preserved - 1) < 1e-5
    print(
        f"Bend {angle} degrees, center diameter ratio {linear:.4f} linear, {preserved:.4f} preserve volume"
    )
print("PASS two-link IK witness, sleeve width and return to rest")
