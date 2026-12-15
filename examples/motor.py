"""Build the motion guide and Blender input for OCCT's Motor-c sample."""

import hashlib
import json
import sys
from pathlib import Path

from layout_tool import plan

SHA256 = "6a381db39565ddf78d1ae7162c2f839bc5886931d510dd0789a72be12a0b2d0b"


def geometry(source: Path):
    import cadquery as cq

    if hashlib.sha256(source.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Expected the OCCT V7_8_1 Motor-c.brep sample")
    for i, solid in enumerate(cq.Shape.importBrep(str(source)).Solids()):
        points, faces = solid.tessellate(0.04, 0.14)
        vertices = [[x / 100 for x in p.toTuple()] for p in points]
        axes = list(zip(*vertices))
        bounds = [round(op(v), 6) for op in (min, max) for v in axes]
        yield dict(id=f"m{i:02}", bounds=bounds, vertices=vertices, faces=faces)


def guide(parts: dict[str, list[float]]) -> dict:
    # The order is a visual choice for this cutaway. Each lane keeps its anchor.
    lanes = [
        ("-X", 0.24, [2, 8, 1]),
        ("X", 0.32, [13, (14, 5, 7)]),
        ("Z", 0.18, [16, 9, (0, 10), 6, 3]),
        ("-Z", 0.32, [13, 4]),
        ("Y", 1.12, [13, (11, 12, 15)]),
    ]
    controls = [
        dict(id="base", kind="fixed", members=["m02", "m13", "m16"], pivot=[0, 0, 0])
    ]
    values = {}
    for axis, gap, items in lanes:
        groups = [
            [f"m{i:02}" for i in (unit if isinstance(unit, tuple) else [unit])]
            for unit in items
        ]
        boxes = {k: parts[k] for group in groups for k in group}
        result = plan(
            boxes, "stack", axis=axis, gap=gap, groups=[g for g in groups if len(g) > 1]
        )
        moves = {m["name"]: m["delta"] for m in result["moves"]}
        for members in groups[1:]:
            key = members[0]
            delta = moves[key]
            length = round(max(map(abs, delta)), 6)
            values["slide" + key[1:]] = length
            pivot = [
                round((a + b) / 2, 6) for a, b in zip(parts[key][:3], parts[key][3:])
            ]
            controls.append(
                dict(
                    id="slide" + key[1:],
                    kind="slide",
                    members=members,
                    pivot=pivot,
                    axis=[round(x / length) for x in delta],
                    limits=[0, length],
                )
            )
    keys = [
        dict(frame=1, values={}),
        dict(frame=55, values=values),
        dict(frame=67, values=values),
        dict(frame=121, values={}),
    ]
    return dict(
        version=1,
        op="clip",
        parts=[dict(id=k, bounds=v) for k, v in parts.items()],
        controls=controls,
        keys=keys,
    )


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.mkdir(parents=True, exist_ok=True)
    meshes = list(geometry(source))
    request = guide({m["id"]: m["bounds"] for m in meshes})
    (output / "meshes.json").write_text(json.dumps(meshes))
    (output / "motor.json").write_text(json.dumps(request, indent=2) + "\n")
