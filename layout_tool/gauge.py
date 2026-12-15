"""Compare two rigid landmarks along a chosen world direction."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TypedDict

from .clip import Clip
from .core import _number, _vector
from .rig import Matrix


class Landmark(TypedDict):
    part: str
    point: Sequence[float]


class Gauge(TypedDict):
    passed: bool
    peak: float
    frame: int
    signed_distance: float
    failed_frames: int


def _point(delta: Matrix, point: list[float]) -> list[float]:
    return _vector(
        [sum(a * b for a, b in zip(row, [*point, 1.0])) for row in delta[:3]]
    )


def gauge(
    proposal: Clip,
    start: Landmark,
    end: Landmark,
    *,
    direction: Sequence[float] = (0, 0, 1),
    target: float = 0,
    tolerance: float = 1e-5,
) -> Gauge:
    """Measure projected end minus start at every frame. Use world bind points."""
    owners = {part: n["id"] for n in proposal["bind"]["nodes"] for part in n["members"]}
    if start["part"] not in owners or end["part"] not in owners:
        raise ValueError("Use assigned part IDs")
    a, b = _vector(start["point"]), _vector(end["point"])
    axis = _vector(direction)
    length = _number(math.hypot(*axis))
    if not length or _number(tolerance) < 0:
        raise ValueError("Use a nonzero direction and nonnegative tolerance")
    normal = [v / length for v in axis]
    expected = _number(target)
    peak = -1.0
    failed = 0
    worst = 0
    signed = 0.0
    for row in proposal["frames"]:
        left = _point(row["deltas"][owners[start["part"]]], a)
        right = _point(row["deltas"][owners[end["part"]]], b)
        distance = _number(sum((y - x) * d for x, y, d in zip(left, right, normal)))
        error = _number(abs(distance - expected))
        failed += int(error > tolerance)
        if error > peak:
            peak, worst, signed = error, row["frame"], distance
    if peak < 0:
        raise ValueError("Expected sampled frames")
    return Gauge(
        passed=not failed,
        peak=peak,
        frame=worst,
        signed_distance=signed,
        failed_frames=failed,
    )
