"""Compare independent host observations with a rigid clip in world space."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import TypedDict

from .clip import Clip
from .core import _number, _vector
from .rig import Matrix, _compose


class Difference(TypedDict):
    frame: int
    part: str
    control: str
    error: float


class Review(TypedDict):
    passed: bool
    comparisons: int
    failed: int
    tolerance: float
    peak: float
    worst_frames: list[Difference]


def _matrix(rows: Matrix) -> Matrix:
    if not isinstance(rows, (list, tuple)) or len(rows) != 4:
        raise ValueError("Expected four matrix rows")
    return [_vector(row, 4) for row in rows]


def review_clip(
    proposal: Clip,
    bind: Mapping[str, Matrix],
    observed: Mapping[int, Mapping[str, Matrix]],
    tolerance: float = 1e-5,
) -> Review:
    """Compare every part at every frame. Rank the worst failing part per frame."""
    if _number(tolerance) <= 0:
        raise ValueError("Expected positive tolerance")
    owners = {
        part: node["id"]
        for node in proposal["bind"]["nodes"]
        for part in node["members"]
    }
    frames = proposal["frames"]
    if set(bind) != set(owners) or not owners:
        raise ValueError("Bind IDs must match clip members")
    if any(type(f) is not int for f in observed) or set(observed) != {
        r["frame"] for r in frames
    }:
        raise ValueError("Observed frames must match the clip")
    rest = {k: _matrix(v) for k, v in bind.items()}
    worst: list[Difference] = []
    peak = 0.0
    failed = 0
    for row in frames:
        frame = row["frame"]
        pose = observed[frame]
        if set(pose) != set(owners):
            raise ValueError(f"Member mismatch at frame {frame}")
        offender: Difference | None = None
        for part, control in owners.items():
            target = _compose(row["deltas"][control], rest[part])
            actual = _matrix(pose[part])
            error = max(
                abs(a - b) for x, y in zip(target, actual) for a, b in zip(x, y)
            )
            if not math.isfinite(error):
                raise ValueError("Matrix difference overflow")
            peak = max(peak, error)
            if error > tolerance:
                failed += 1
                if offender is None or error > offender["error"]:
                    offender = Difference(
                        frame=frame, part=part, control=control, error=error
                    )
        if offender:
            worst.append(offender)
    worst.sort(key=lambda item: -item["error"])
    return Review(
        passed=not failed,
        comparisons=len(owners) * len(frames),
        failed=failed,
        tolerance=tolerance,
        peak=peak,
        worst_frames=worst[:5],
    )
