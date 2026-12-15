"""Opt-in Blender preview. The caller retains ownership of source geometry."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from .clip import Clip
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


def build_clip(
    proposal: "Clip", objects: Mapping[str, Any], tolerance: float = 1e-5
) -> tuple[Any, dict[str, Any], dict[str, Any], float]:
    """Key a fresh preview collection and compare each evaluated pose to the bind matrices."""
    import bpy
    from mathutils import Matrix

    scene = bpy.context.scene
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Use a positive finite tolerance")
    frames = proposal["frames"]
    first, last = frames[0]["frame"], frames[-1]["frame"]
    if first < 0 or last > 1048574:
        raise ValueError("Use Blender preview frames from 0 through 1048574")
    bpy.context.view_layer.update()
    bind = {k: v.matrix_world.copy() for k, v in objects.items()}
    original = (scene.frame_start, scene.frame_end, scene.frame_current)
    collection, controls, copies = build_preview(proposal["bind"], objects)
    try:
        scene.frame_end = max(last, scene.frame_start)
        scene.frame_start = first
        scene.frame_end = last
        lookup = {n["id"]: n for n in proposal["bind"]["nodes"]}
        for row in frames:
            for key, value in row["values"].items():
                obj = controls[key]
                attr = (
                    "rotation_euler" if lookup[key]["kind"] == "hinge" else "location"
                )
                getattr(obj, attr).z = (
                    math.radians(value) if attr == "rotation_euler" else value
                )
                if not obj.keyframe_insert(data_path=attr, index=2, frame=row["frame"]):
                    raise RuntimeError(f"Key insertion failed for {key}")
        peak = 0.0
        for row in frames:
            scene.frame_set(row["frame"])
            for key, delta in row["deltas"].items():
                for name in lookup[key]["members"]:
                    expected = Matrix(delta) @ bind[name]
                    actual = copies[name].matrix_world
                    error = max(
                        abs(a - b)
                        for r, s in zip(expected, actual)
                        for a, b in zip(r, s)
                    )
                    if (
                        not math.isfinite(error)
                        or error > tolerance
                        or objects[name].matrix_world != bind[name]
                    ):
                        raise RuntimeError(
                            f"Check {name} at frame {row['frame']}: error {error} or animated source"
                        )
                    peak = max(error, peak)
        scene.frame_set(first)
        return collection, controls, copies, peak
    except Exception:
        for item in list(collection.objects):
            bpy.data.objects.remove(item, do_unlink=True)
        bpy.data.collections.remove(collection)
        scene.frame_start, scene.frame_end = original[:2]
        scene.frame_set(original[2])
        raise
