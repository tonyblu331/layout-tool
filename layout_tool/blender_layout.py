"""Create a separate Blender scene for static placements or a keyed extraction."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .core import Plan, plan


def preview_selection(objects: Sequence[Any], active: Any, **options: Any) -> Plan:
    """Use active first and sort remaining meshes by name for reproducible order."""
    import bpy
    from mathutils import Vector

    if not objects or active not in objects:
        raise ValueError("Select the meshes and make the fixed mesh active")
    bpy.context.view_layer.update()
    boxes = {}
    for obj in sorted(objects, key=lambda o: (o != active, o.name)):
        if (
            obj.type != "MESH"
            or obj.parent
            or obj.constraints
            or obj.animation_data
            or obj.modifiers
            or obj.data.shape_keys
            or obj.data.animation_data
            or not obj.data.vertices
            or obj.instance_type != "NONE"
        ):
            raise ValueError(
                f"Use independent static meshes with applied modifiers ({obj.name})"
            )
        coords = list(zip(*(obj.matrix_world @ Vector(v) for v in obj.bound_box)))
        boxes[obj.name] = [f(axis) for f in (min, max) for axis in coords]
    return plan(boxes, **options)


def _linear(obj: Any) -> None:
    import bpy

    anim = obj.animation_data
    if bpy.app.version >= (5, 0, 0):
        from bpy_extras.anim_utils import action_get_channelbag_for_slot

        curves = action_get_channelbag_for_slot(anim.action, anim.action_slot).fcurves
    else:
        curves = anim.action.fcurves
    for curve in curves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"


def output_scene(
    objects: Sequence[Any],
    active: Any,
    *,
    bake: bool = False,
    step_frames: int = 8,
    **options: Any,
) -> tuple[Any, Plan]:
    """Build from a fresh plan. Share geometry, never mutate the selected source objects."""
    import bpy
    from mathutils import Vector

    proposal = preview_selection(objects, active, **options)
    if proposal.get("blocked"):
        raise ValueError("Blocked route. Review mesh bounds and grouping")
    if bake and (
        not proposal.get("steps") or type(step_frames) is not int or step_frames < 1
    ):
        raise ValueError("Bake needs a disassembly with positive step duration")
    steps = proposal.get("steps", [])
    end = 1 + 2 * len(steps) * step_frames
    if bake and end > 1048574:
        raise ValueError("Animation exceeds Blender's frame range")
    lookup = {o.name: o for o in objects}
    scene = bpy.data.scenes.new("Layout Tool · " + proposal["mode"].title())
    created = []
    try:
        scene.render.fps = bpy.context.scene.render.fps
        scene.render.fps_base = bpy.context.scene.render.fps_base
        if bake:
            scene.frame_end = end
        copies = {}
        for move in proposal["moves"]:
            src = lookup[move["name"]]
            obj = bpy.data.objects.new("LT." + src.name, src.data)
            created.append(obj)
            scene.collection.objects.link(obj)
            obj.matrix_world = src.matrix_world.copy()
            obj["layout_source"] = src.name
            for source, target in zip(src.material_slots, obj.material_slots):
                if source.link == "OBJECT":
                    target.link = "OBJECT"
                    target.material = source.material
            copies[src.name] = obj
            if not bake:
                obj.location += Vector(move["delta"])
        if bake:
            for i, step in enumerate(steps):
                k = "XYZ".index(step["axis"][-1])
                for member in step["members"]:
                    obj = copies[member]
                    base = obj.location[k]
                    high = base + step["delta"][k]
                    for frame, value in sorted(
                        {
                            1 + i * step_frames: base,
                            1 + (i + 1) * step_frames: high,
                            end - (i + 1) * step_frames: high,
                            end - i * step_frames: base,
                        }.items()
                    ):
                        obj.location[k] = value
                        if not obj.keyframe_insert(
                            data_path="location", index=k, frame=frame
                        ):
                            raise RuntimeError("Could not key " + member)
                    _linear(obj)
        return scene, proposal
    except Exception:
        for obj in created:
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.scenes.remove(scene)
        raise
