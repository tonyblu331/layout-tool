"""Small diagnostic operations for joint chains and skinning."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import TypedDict

from .core import _number, _vector


class Reach(TypedDict):
    reachable: bool
    middle: list[float] | None
    end: list[float] | None
    residual: float
    warnings: list[str]


def reach(
    root: Sequence[float],
    target: Sequence[float],
    pole: Sequence[float],
    lengths: Sequence[float],
) -> Reach:
    """Solve two links by circle intersection. Refuse to invent a bend direction."""
    start, goal, guide = map(_vector, (root, target, pole))
    a, b = _vector(lengths, 2)
    if min(a, b) <= 0:
        raise ValueError("Use two positive lengths")
    radius = _number(a + b)
    inner = abs(a - b)
    distance = _number(math.dist(start, goal))
    residual = max(0.0, distance - radius, inner - distance)
    out = Reach(
        reachable=residual == 0.0, middle=None, end=None, residual=residual, warnings=[]
    )
    issues = out["warnings"]
    if residual:
        issues.append("outside_reach")
    if distance < 1e-10 * radius or distance == 0:
        issues.append("target_at_root")
        return out
    direction = [(y - x) / distance for x, y in zip(start, goal)]
    length = max(inner, min(radius, distance))
    out["end"] = _vector([x + length * y for x, y in zip(start, direction)])
    # Normalize before squaring to avoid overflow in scene units.
    d = length / radius
    along = 0.5 * (d + ((a - b) / radius) / d)
    height = math.sqrt(max(0.0, (a / radius) ** 2 - along**2))
    to_pole = _vector([g - x for g, x in zip(guide, start)])
    dot = _number(math.fsum(u * v for u, v in zip(direction, to_pole)))
    cross = _vector([y - dot * x for x, y in zip(direction, to_pole)])
    mag = _number(math.hypot(*cross))
    if height < 1e-7 or length in (inner, radius):
        issues.append("singular")
        height = 0.0
    elif mag <= 1e-8 * max(radius, math.hypot(*to_pole)):
        issues.append("ambiguous_pole")
        return out
    out["middle"] = _vector(
        [
            x + radius * (along * y + height * (z / (mag or 1)))
            for x, y, z in zip(start, direction, cross)
        ]
    )
    return out


class Audit(TypedDict):
    vertices: int
    failed: int
    counts: dict[str, int]
    examples: dict[str, list[int]]


def audit_skin(
    joints: Sequence[str],
    weights: Sequence[Mapping[str, float]],
    max_influences: int = 4,
    tolerance: float = 1e-4,
) -> Audit:
    """Audit sparse vertex rows without sending dense weight data back to an agent."""
    if (
        not isinstance(joints, (list, tuple))
        or not joints
        or any(not isinstance(k, str) or not k.strip() for k in joints)
        or len(set(joints)) != len(joints)
    ):
        raise ValueError("Use distinct nonempty joint IDs")
    if (
        type(max_influences) is not int
        or max_influences < 1
        or not 0 <= _number(tolerance) < 1
    ):
        raise ValueError("Use a positive influence cap and tolerance in [0,1)")
    if not isinstance(weights, (list, tuple)) or not weights:
        raise ValueError("Expected sparse vertex rows")
    known = set(joints)
    report = Audit(vertices=len(weights), failed=0, counts={}, examples={})
    for index, row in enumerate(weights):
        if not isinstance(row, Mapping):
            raise ValueError(f"Invalid vertex {index}")
        values = [_number(v) for v in row.values()]
        n = sum(v > 0 for v in values)
        flags = {
            "unknown_joint": bool(set(row) - known),
            "negative": any(v < 0 for v in values),
            "unweighted": n == 0,
            "sum": abs(math.fsum(values) - 1) > tolerance,
            "influence_cap": n > max_influences,
        }
        if any(flags.values()):
            report["failed"] += 1
        for reason, flag in flags.items():
            if flag:
                report["counts"][reason] = report["counts"].get(reason, 0) + 1
                ids = report["examples"].setdefault(reason, [])
                if len(ids) < 5:
                    ids.append(index)
    return report
