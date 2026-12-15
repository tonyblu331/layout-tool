"""Check the original motor solids at sampled Blender positions, in CAD units."""

import hashlib
import json
import sys
from itertools import combinations
from pathlib import Path

import cadquery as cq
import numpy as np
from motor import SHA256


def audit(source: Path, samples: Path):
    if hashlib.sha256(source.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Expected the OCCT V7_8_1 motor")
    parts = cq.Shape.importBrep(str(source)).Solids()
    poses = np.array(json.loads(samples.read_text()), dtype=float)
    if (
        poses.shape != (481, 17, 3)
        or not np.isfinite(poses).all()
        or poses[0].any()
        or poses[-1].any()
    ):
        raise ValueError("Expected 481 complete samples, starting and ending at rest")
    if not np.any(poses[216]):
        raise ValueError("Missing open pose")
    cache = {}
    rest = {}
    violations = []
    boxes = [s.BoundingBox() for s in parts]
    lo = np.array([[b.xmin, b.ymin, b.zmin] for b in boxes])
    hi = np.array([[b.xmax, b.ymax, b.zmax] for b in boxes])
    for tick, pose in enumerate(poses):
        for i, j in combinations(range(17), 2):
            delta = (pose[i] - pose[j]).round(4)
            if (lo[i] + delta >= hi[j]).any() or (hi[i] + delta <= lo[j]).any():
                continue
            key = (i, j, *delta)
            if key not in cache:
                common = parts[i].translate(tuple(delta)).intersect(parts[j])
                if not common.isValid():
                    raise ValueError(f"Invalid intersection at {key}")
                cache[key] = sum(abs(s.Volume()) for s in common.Solids())
            volume = cache[key]
            if tick == 0 and volume > 1e-4:
                rest[f"{i}/{j}"] = volume
            if volume > rest.get(f"{i}/{j}", 0) + 1e-4:
                violations.append((1 + tick / 4, i, j, volume))
    print(
        "Samples",
        len(poses),
        "Boolean intersections",
        len(cache),
        "Existing overlaps",
        rest,
    )
    if violations:
        raise ValueError(
            f"{len(violations)} new or increased overlaps. First five {violations[:5]}"
        )
    print("PASS No new or increased sampled overlap")


if __name__ == "__main__":
    audit(Path(sys.argv[1]), Path(sys.argv[2]))
