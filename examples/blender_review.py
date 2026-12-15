"""Reopen a trusted LT preview in Blender and check its world transform samples."""

import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from layout_tool import review_clip
from layout_tool.cli import execute


def world(obj):
    return [list(row) for row in obj.matrix_world]


def check(path: Path):
    raw = json.loads(path.read_bytes())
    request = raw.get("request", raw)
    if request["op"] != "clip":
        raise ValueError("Expected a clip")
    proposal = execute(request)["result"]
    scene = bpy.context.scene
    start = scene.frame_current
    try:
        scene.frame_set(proposal["frames"][0]["frame"])
        bind = {p["id"]: world(scene.objects[p["id"]]) for p in request["parts"]}
        observed = {}
        for row in proposal["frames"]:
            f = row["frame"]
            scene.frame_set(f)
            observed[f] = {}
            for part in bind:
                if world(scene.objects[part]) != bind[part]:
                    raise ValueError(f"Animated source {part} at {f}")
                obj = scene.objects["LT." + part]
                if obj.type != "MESH" or obj.data != scene.objects[part].data:
                    raise ValueError(f"Ambiguous or detached preview {part}")
                observed[f][part] = world(obj)
        return review_clip(proposal, bind, observed)
    finally:
        scene.frame_set(start)


if __name__ == "__main__":
    report = check(Path(sys.argv[sys.argv.index("--") + 1]))
    print(json.dumps(report, allow_nan=False))
    if not report["passed"]:
        raise RuntimeError("Review failing frames")
