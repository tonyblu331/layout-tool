"""Read the evaluated translation of every motor mesh at quarter frames."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

scene = bpy.context.scene
samples = []
for tick in range((scene.frame_end - scene.frame_start) * 4 + 1):
    scene.frame_set(scene.frame_start + tick // 4, subframe=(tick % 4) / 4)
    pose = []
    for i in range(17):
        obj = scene.objects[f"LT.m{i:02d}"]
        delta = obj.matrix_world @ scene.objects[f"m{i:02d}"].matrix_world.inverted()
        if any(
            abs(x - y) > 1e-5
            for row, ref in zip(delta.to_3x3(), Matrix.Identity(3))
            for x, y in zip(row, ref)
        ):
            raise ValueError("This check requires translations")
        pose.append([round(x * 100, 4) for x in delta.translation])
    samples.append(pose)
Path(sys.argv[-1]).write_text(json.dumps(samples))
