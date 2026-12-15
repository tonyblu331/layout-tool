"""Opt-in Blender preview. The caller retains ownership of source geometry."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from .rig import Rig


def build_preview(
    proposal: Rig, objects: Mapping[str, Any]
) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    """Build linked mesh copies under local Z controls from a trusted rig() result."""
    import bpy
    from mathutils import Matrix, Vector

    if any(
        n["kind"] == "hinge" and (n["limits"][0] < -180 or n["limits"][1] > 180)
        for n in proposal["nodes"]
    ):
        raise ValueError(
            "Blender preview requires hinge limits within -180 to 180 degrees"
        )
    if proposal["unassigned"]:
        raise ValueError("Assign all parts before building the rig")
    names = [part for node in proposal["nodes"] for part in node["members"]]
    if (
        not names
        or set(names) != set(objects)
        or len(set(map(id, objects.values()))) != len(names)
    ):
        raise ValueError("Expected one source per assigned part")
    if any(
        o.type != "MESH"
        or o.modifiers
        or o.data.shape_keys
        or o.animation_data
        or o.constraints
        for o in objects.values()
    ):
        raise ValueError(
            "Use static meshes without modifiers, constraints or shape keys"
        )
    bpy.context.view_layer.update()
    collection = bpy.data.collections.new("Layout Tool preview")
    created = []

    def add(name: str, data: Any = None) -> Any:
        obj = bpy.data.objects.new(name, data)
        created.append(obj)
        collection.objects.link(obj)
        return obj

    controls: dict[str, Any] = {}
    copies: dict[str, Any] = {}
    try:
        bpy.context.scene.collection.children.link(collection)
        root = add("LT.Root")
        root.empty_display_size = 0.1
        frames: dict[str | None, Any] = {None: Matrix.Identity(4)}
        for node in proposal["nodes"]:
            key, parent = node["id"], node["parent"]
            basis = Vector(node["axis"]).to_track_quat("Z", "Y").to_matrix().to_4x4()
            basis.translation = Vector(node["pivot"])
            frames[key] = basis
            ctrl = controls[key] = add("LT." + key)
            ctrl.parent = root if parent is None else controls[parent]
            ctrl.matrix_parent_inverse = frames[parent].inverted() @ basis
            ctrl.empty_display_type = "CIRCLE" if node["kind"] == "hinge" else "ARROWS"
            ctrl.empty_display_size = 0.4
            ctrl.lock_scale = (True,) * 3
            ctrl.lock_rotation = (True, True, node["kind"] != "hinge")
            ctrl.lock_location = (True, True, node["kind"] != "slide")
            low, high = node["limits"]
            if node["kind"] == "hinge":
                limit = ctrl.constraints.new("LIMIT_ROTATION")
                limit.owner_space = "LOCAL"
                limit.use_limit_z = True
                limit.min_z, limit.max_z = math.radians(low), math.radians(high)
                ctrl.rotation_euler.z = math.radians(node["value"])
            elif node["kind"] == "slide":
                limit = ctrl.constraints.new("LIMIT_LOCATION")
                limit.owner_space = "LOCAL"
                limit.use_min_z = limit.use_max_z = True
                limit.min_z, limit.max_z = low, high
                ctrl.location.z = node["value"]
            for name in node["members"]:
                source = objects[name]
                obj = copies[name] = add("LT." + name, source.data)
                obj.parent = ctrl
                obj.matrix_parent_inverse = basis.inverted() @ source.matrix_world
        bpy.context.view_layer.update()
        return collection, controls, copies
    except Exception:
        for item in reversed(created):
            bpy.data.objects.remove(item, do_unlink=True)
        bpy.data.collections.remove(collection)
        raise
