"""Capture or preview the current Blender selection. Run from the command line."""

import hashlib
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from layout_tool.blender import build_clip, build_preview
from layout_tool.cli import _reject, _unique, execute


def capture(objects):
    bpy.context.view_layer.update()
    if not objects:
        raise ValueError("Save a scene with static mesh objects selected")
    if not bpy.data.filepath or not bpy.app.background:
        raise ValueError("Load a saved scene in background mode")
    h = hashlib.sha256()
    with open(bpy.data.filepath, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    parts = []
    for name, obj in sorted(objects.items()):
        if (
            obj.type != "MESH"
            or obj.library
            or obj.data.library
            or obj.modifiers
            or obj.constraints
            or obj.animation_data
            or obj.data.shape_keys
        ):
            raise ValueError(f"Use local static meshes only: {name}")
        if not obj.data.vertices:
            raise ValueError(f"Empty mesh: {name}")
        points = [obj.matrix_world @ v.co for v in obj.data.vertices]
        bounds = [f(axis) for f in (min, max) for axis in zip(*points)]
        parts.append({"id": name, "bounds": bounds})
    return {
        "source_sha256": h.hexdigest(),
        "request": {"version": 1, "op": "inspect", "parts": parts},
    }


def main(args):
    objects = {o.name: o for o in bpy.context.selected_objects}
    evidence = capture(objects)
    if len(args) == 2 and args[0] == "capture":
        with open(args[1], "x", encoding="utf8") as stream:
            json.dump(evidence, stream, indent=2, allow_nan=False)
        return
    if len(args) != 3 or args[0] != "preview":
        raise ValueError("Use capture evidence.json or preview proposal.json new.blend")
    data = json.loads(
        Path(args[1]).read_bytes(), object_pairs_hook=_unique, parse_constant=_reject
    )
    req = data["request"]
    if (
        data["source_sha256"] != evidence["source_sha256"]
        or req["parts"] != evidence["request"]["parts"]
    ):
        raise ValueError("Stale evidence. Capture the selection again")
    if req["op"] not in ("rig", "clip"):
        raise ValueError("Expected a rig or clip request")
    response = execute(req)
    if response["status"] != "ok":
        raise ValueError("Resolve unassigned parts before preview")
    out = Path(args[2]).absolute()
    if out.suffix != ".blend" or out.exists() or out.is_symlink():
        raise ValueError("Choose a new .blend output file")
    if req["op"] == "clip":
        _, _, copies, peak = build_clip(response["result"], objects)
        print(
            "PASS", len(response["result"]["frames"]), "frames, max matrix error", peak
        )
    else:
        _, _, copies = build_preview(response["result"], objects)
    for obj in objects.values():
        obj.hide_set(True)
        obj.hide_render = True
    for obj in copies.values():
        obj.select_set(True)
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(out), copy=True):
        raise RuntimeError("Preview save failed")
    print("PASS built preview", len(copies), "meshes")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1 :])
