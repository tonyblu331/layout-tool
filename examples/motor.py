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
    # Four axial pieces clear the spindle in order. Give the first a smaller gap.
    axial = ["m16", "m09", "m00", "m10", "m06", "m03"]
    first = plan({k: parts[k] for k in axial[:2]}, "stack", axis="Z", gap=0.081)
    lower = first["moves"][1]["delta"][2]
    stack = plan(
        {k: parts[k] for k in axial[1:]},
        "stack",
        axis="Z",
        gap=0.17,
        groups=[["m00", "m10"]],
    )
    travel = {
        m["name"]: round(100 * (lower + m["delta"][2]), 5) for m in stack["moves"]
    }
    # Ordered waypoints for the cutaway. Distances in original CAD units.
    lanes = [
        ([4], [("z", -96, 1, 15)]),
        ([5], [("z", 76, 1, 8), ("x", 219, 8, 15)]),
        ([13], [("y", -213, 8, 22)]),
        ([7], [("x", -100, 1, 8)]),
        ([14], [("y", -160, 22, 38), ("z", 110, 22, 38)]),
        ([1], [("y", -68, 22, 33), ("x", -316, 33, 51)]),
        ([11, 12, 15], [("z", -71, 22, 33)]),
        ([2, 8], [("x", -111, 38, 51)]),
        ([3], [("z", travel["m03"], 33, 55)]),
        ([6], [("z", travel["m06"], 33, 55)]),
        ([0, 10], [("z", travel["m00"], 33, 55)]),
        ([9], [("z", travel["m09"], 33, 55)]),
    ]
    controls = [dict(id="core", kind="fixed", pivot=[0, 0, 0], members=["m16"])]
    events = {}
    for group, paths in lanes:
        parent = None
        for i, (axis, d, lo, hi) in enumerate(paths):
            vec = [0, 0, 0]
            vec["xyz".index(axis)] = 1 if d > 0 else -1
            key = f"c{group[0]}{axis}"
            node = dict(
                id=key,
                kind="slide",
                pivot=[0, 0, 0],
                axis=vec,
                limits=[0, abs(d) / 100],
                members=[f"m{m:02d}" for m in group] if i == len(paths) - 1 else [],
            )
            if parent:
                node["parent"] = parent
            parent = key
            controls.append(node)
            events[key] = (lo, hi, abs(d) / 100)
    frames = sorted({1, 55} | {f for lo, hi, d in events.values() for f in (lo, hi)})
    fmax = 121

    keys = []
    for f in frames:
        values = {
            k: round(d * min(1, (f - a) / (b - a)), 6)
            for k, (a, b, d) in events.items()
            if f > a
        }
        keys.append(dict(frame=f, values=values))
    keys.extend(
        [dict(frame=fmax + 1 - e["frame"], values=e["values"]) for e in keys[::-1]]
    )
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
