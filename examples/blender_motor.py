"""Make an editable preview from the two files written by motor.py."""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from layout_tool.blender import build_clip
from layout_tool.cli import execute

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.samples = 12
s.cycles.use_denoising = False
s.cycles.max_bounces = 3
s.cycles.sample_clamp_indirect = 2
s.render.resolution_x = 900
s.render.resolution_y = 900
s.render.resolution_percentage = 100
s.render.fps = 24
s.render.use_persistent_data = True
s.view_settings.look = "AgX - Medium High Contrast"
s.render.image_settings.file_format = "PNG"
s.world = bpy.data.worlds.new("Studio")
s.world.use_nodes = True
s.world.node_tree.nodes["Background"].inputs[0].default_value = (0.52, 0.57, 0.64, 1)
s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.45
s.render.film_transparent = True


def surface(label, rgb, metal, rough):
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    p = mat.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    mat.diffuse_color = (*rgb, 1)
    return mat


alloy = surface("Alloy", (0.69, 0.71, 0.75), 0.8, 0.26)
dark = surface("Graphite", (0.08, 0.098, 0.13), 0.72, 0.29)
amber = surface("Vermilion", (0.95, 0.084, 0.009), 0.39, 0.25)
shell = surface("Porcelain", (0.8, 0.76, 0.67), 0.37, 0.23)
brass = surface("Bronze", (0.69, 0.28, 0.07), 0.78, 0.24)
materials = [
    brass,
    shell,
    alloy,
    dark,
    dark,
    brass,
    amber,
    brass,
    amber,
    amber,
    alloy,
    alloy,
    brass,
    shell,
    shell,
    dark,
    dark,
]
originals = {}
for m, mat in zip(
    json.loads((out / "meshes.json").read_text()), materials, strict=True
):
    name = m["id"]
    data = bpy.data.meshes.new(name)
    data.from_pydata(m["vertices"], [], m["faces"])
    data.update()
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.000001)
    bm.normal_update()
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = e.calc_face_angle(math.pi) < 0.42
    bm.to_mesh(data)
    bm.free()
    data.materials.append(mat)
    obj = originals[name] = bpy.data.objects.new(name, data)
    s.collection.objects.link(obj)
    obj.hide_render = True
    obj.hide_set(True)
proposal = execute(json.loads((out / "motor.json").read_text()))["result"]
_, ctrl, copies, peak = build_clip(proposal, originals)
print("Matrix comparisons", len(copies) * len(proposal["frames"]), peak)
for o in ctrl.values():
    o.empty_display_size = 0.18
for o in copies.values():
    bevel = o.modifiers.new("Edge highlights", "BEVEL")
    bevel.width = 0.004
    bevel.segments = 3
    bevel.harden_normals = True
    bevel.use_clamp_overlap = False
    bevel.angle_limit = 0.5


def point(obj, at):
    obj.rotation_euler = (Vector(at) - obj.location).to_track_quat("-Z", "Y").to_euler()


for pos, power, sz, col in [
    ((3, 3, 5), 510, 4, (1, 0.91, 0.79)),
    ((-4, 1, 2), 315, 3, (0.78, 0.88, 1)),
    ((-1, -3, 4), 600, 3, (1, 1, 1)),
    ((3, 0, -3), 250, 2, (1, 0.78, 0.55)),
]:
    bpy.ops.object.light_add(type="AREA", location=pos)
    light = bpy.context.object
    light.data.energy = power
    light.data.color = col
    light.data.size = sz
    point(light, (0, 0, 0.5))
bpy.ops.object.camera_add()
cam = s.camera = bpy.context.object
cam.data.type = "ORTHO"


# Fit the projected assembly at every frame, then ease the framing over nearby frames.
def frame_bounds(f):
    s.frame_set(f)
    t = min(1, (min(f, 122 - f) - 1) / 54)
    t = t * t * (3 - 2 * t)
    eye = Vector((0.42 + 0.25 * t, 1, 0.38)).normalized()
    orientation = eye.to_track_quat("Z", "Y")
    inverse = orientation.inverted()
    pts = [
        inverse @ (o.matrix_world @ Vector(v))
        for o in copies.values()
        for v in o.bound_box
    ]
    x, y, _ = zip(*pts)
    center = Vector(((min(x) + max(x)) / 2, (min(y) + max(y)) / 2, 0))
    size = max(max(x) - min(x), max(y) - min(y))
    return eye, orientation, center, size


framing = [frame_bounds(f) for f in range(1, 122)]
for i, (eye, orientation, center, size) in enumerate(framing):
    f = i + 1
    local = [framing[min(max(i + k, 0), 120)] for k in range(-8, 9)]
    focus = sum((r[2] for r in local), Vector()) / len(local)
    smoothed = sum(r[3] for r in local) / len(local)
    cam.location = orientation @ focus + eye * 10
    cam.rotation_euler = orientation.to_euler()
    cam.data.ortho_scale = max(
        smoothed * 1.18, (size + 2 * (focus - center).length) * 1.09
    )
    for prop in ("location", "rotation_euler"):
        cam.keyframe_insert(data_path=prop, frame=f)
    cam.data.keyframe_insert(data_path="ortho_scale", frame=f)
s.frame_set(1)
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_perspective = "CAMERA"
        area.spaces.active.overlay.show_overlays = False
        area.spaces.active.shading.color_type = "MATERIAL"
s.render.filepath = "//renders/"
bpy.ops.wm.save_as_mainfile(filepath=str(out / "motor.blend"), compress=True)
