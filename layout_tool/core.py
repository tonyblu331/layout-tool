"""World-space layout planning. All coordinates use the caller's linear unit."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from heapq import nlargest
from typing import Literal, TypedDict

Mode = Literal["grid", "stack", "radial", "spherical", "disassemble"]
Axis = Literal["X", "Y", "Z", "-X", "-Y", "-Z"]
Parts = Mapping[str, Sequence[float]]
Groups = Sequence[Sequence[str]]
Blockers = dict[str, dict[str, str]]


class Move(TypedDict):
    name: str
    center: list[float]
    target: list[float]
    delta: list[float]


class Step(TypedDict):
    members: list[str]
    axis: str
    delta: list[float]


class _Details(TypedDict, total=False):
    spacing: list[float]
    radius: float
    steps: list[Step]
    blocked: Blockers
    core: list[str]


class Plan(_Details):
    mode: Mode
    pairs: list[list[str]]
    moves: list[Move]
    skipped: int
    unit_count: int


def _number(x: object) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError("Expected a finite number")
    return float(x)


def _vector(values: object, size: int = 3) -> list[float]:
    if not isinstance(values, (list, tuple)) or len(values) != size:
        raise ValueError("Expected %d coordinates" % size)
    return [_number(x) for x in values]


def validated_parts(parts: Parts) -> dict[str, list[float]]:
    if not isinstance(parts, Mapping) or not parts:
        raise ValueError("Supply at least one part")
    result = {}
    for name, bounds in parts.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Expected a nonempty part ID")
        box = _vector(bounds, 6)
        if any(a > b for a, b in zip(box, box[3:])):
            raise ValueError("Inverted bounds for " + name)
        result[name] = box
    return result


def _nearest(points: Sequence[Sequence[float]]) -> float:
    """Exact minimum chord. A closer pair must occupy neighboring cells."""
    width = best = math.dist(points[0], points[1])
    if not width:
        return 0.0
    cells: dict[tuple[int, int, int], list[Sequence[float]]] = {}
    for p in points:
        x, y, z = (math.floor(v / width) for v in p)
        for i in (x - 1, x, x + 1):
            for j in (y - 1, y, y + 1):
                for k in (z - 1, z, z + 1):
                    for q in cells.get((i, j, k), ()):
                        best = min(best, math.dist(p, q))
        cells.setdefault((x, y, z), []).append(p)
    return best


def _units(names: Iterable[str], groups: Groups) -> list[list[str]]:
    """Keep selection order by first occurrence. Never split a rigid group."""
    if not isinstance(groups, (list, tuple)):
        raise ValueError("Expected a list of groups")
    ordered = list(names)
    known = set(ordered)
    owners: dict[str, str] = {}
    for group in groups:
        if not isinstance(group, (list, tuple)) or len(group) < 2:
            raise ValueError("A group requires at least two roots")
        for name in group:
            if not isinstance(name, str) or name not in known or name in owners:
                raise ValueError("Unknown or repeated group member")
            owners[name] = group[0]
    units: dict[str, list[str]] = {}
    for name in ordered:
        units.setdefault(owners.get(name, name), []).append(name)
    return list(units.values())


def recognize(parts: Parts) -> list[list[str]]:
    """Pair colocated high/low bake roots within one parent and namespace."""
    import re

    buckets: dict[str, list[tuple[str, str]]] = {}
    for name in parts:
        match = re.fullmatch(r"(.+)[_.-](hp|lp|high|low)", name, re.IGNORECASE)
        if match:
            key, role = match.groups()
            buckets.setdefault(key, []).append((name, role.lower()[0]))
    pairs: list[list[str]] = []
    for entries in buckets.values():
        if len(entries) != 2 or entries[0][1] == entries[1][1]:
            continue
        a, b = (item[0] for item in entries)
        u, v = parts[a], parts[b]
        # At least half of the larger extent on every axis.
        if all(
            2 * (min(u[k + 3], v[k + 3]) - max(u[k], v[k]))
            >= max(u[k + 3] - u[k], v[k + 3] - v[k])
            for k in range(3)
        ):
            pairs.append([a, b])
    return pairs


def _intersects(a: Sequence[float], b: Sequence[float]) -> bool:
    return all(a[i] < b[i + 3] and b[i] < a[i + 3] for i in range(3))


def _shift(box: Sequence[float], delta: list[float]) -> list[float]:
    return _vector([x + d for x, d in zip(box, delta * 2)], 6)


def _route(
    parts: Parts, units: list[list[str]], gap: float
) -> tuple[list[Step], Blockers]:
    """Serial, straight extraction. Sweeping an AABB on one axis is exact."""
    if gap <= 0:
        raise ValueError("Disassembly requires a positive gap")
    boxes = {name: list(box) for name, box in parts.items()}
    envelope = list(zip(*boxes.values()))
    outer = list(map(min, envelope[:3])) + list(map(max, envelope[3:]))
    pending = units[1:]
    steps: list[Step] = []
    parked: set[str] = set()
    while pending:
        blocked = {}
        for unit in pending:
            members = set(unit)
            candidates = []
            for k in range(3):
                for sign in (1, -1):
                    edge = min(sign * boxes[n][k if sign > 0 else k + 3] for n in unit)
                    distance = sign * outer[k + 3 if sign > 0 else k] - edge + gap
                    candidates.append((distance, k, sign))
            reasons = {}
            for distance, k, sign in sorted(candidates):
                delta = [0.0, 0.0, 0.0]
                delta[k] = _number(sign * distance)
                axis = ("-" if sign < 0 else "") + "XYZ"[k]
                ends = {}
                for name in unit:
                    start = boxes[name]
                    end = ends[name] = _shift(start, delta)
                    sweep = start.copy()
                    side = k + 3 if sign > 0 else k
                    sweep[side] = end[side]
                    if end[k if sign > 0 else k + 3] == outer[side]:
                        raise ValueError("Gap below coordinate precision")
                    for other, box in boxes.items():
                        if other in members:
                            continue
                        if _intersects(sweep, box) or (
                            other in parked
                            and max(
                                max(end[j] - box[j + 3], box[j] - end[j + 3])
                                for j in range(3)
                            )
                            < gap
                        ):
                            reasons[axis] = other
                            break
                    if axis in reasons:
                        break
                if axis not in reasons:
                    boxes.update(ends)
                    parked.update(unit)
                    steps.append(Step(members=unit, axis=axis, delta=delta))
                    pending.remove(unit)
                    break
            else:
                blocked[unit[0]] = reasons
                continue
            break
        else:
            return [], blocked
    return steps, {}


def sample(proposal: Plan, progress: float) -> dict[str, list[float]]:
    """Absolute world offsets from the assembled pose. Reverse by decreasing time."""
    t = _number(progress)
    if proposal["mode"] != "disassemble" or proposal["blocked"] or not 0 <= t <= 1:
        raise ValueError("Expected a complete disassembly and progress in [0,1]")
    steps = proposal["steps"]
    offsets = {m["name"]: [0.0, 0.0, 0.0] for m in proposal["moves"]}
    for i, step in enumerate(steps):
        u = min(1.0, max(0.0, t * len(steps) - i))
        for name in step["members"]:
            offsets[name] = [d * u for d in step["delta"]]
    return offsets


def plan(
    parts: Parts,
    mode: Mode = "grid",
    *,
    spacing: Sequence[float] = (1, 1, 1),
    columns: int = 10,
    layers: int = 1,
    axis: Axis = "X",
    radius: float = 100,
    origin: Sequence[float] = (0, 0, 0),
    gap: float | None = None,
    limit: int = 0,
    groups: Groups = (),
    auto_pair: bool = False,
) -> Plan:
    """Ordered name -> world AABB. gap=None keeps fixed pitch/radius."""
    if mode not in ("grid", "radial", "spherical", "stack", "disassemble"):
        raise ValueError("Unknown layout")
    if axis not in ("X", "Y", "Z", "-X", "-Y", "-Z"):
        raise ValueError("Invalid axis")
    if (
        any(type(x) is not int or x < 1 for x in (columns, layers))
        or type(limit) is not int
        or limit < 0
    ):
        raise ValueError(
            "Columns and layers must be positive integers, limit nonnegative"
        )
    pitch, origin = _vector(spacing), _vector(origin)
    radius = _number(radius)
    if radius < 0 or (gap is not None and _number(gap) < 0):
        raise ValueError("Negative radius or gap")
    if mode == "disassemble" and limit:
        raise ValueError("Include all obstacles for disassembly")
    if type(auto_pair) is not bool:
        raise ValueError("Expected boolean auto_pair")
    parts = validated_parts(parts)
    units = _units(parts, groups)
    pairs: list[list[str]] = []
    if auto_pair:
        singles = {u[0]: _vector(parts[u[0]], 6) for u in units if len(u) == 1}
        pairs = recognize(singles)
        units = _units(parts, [*groups, *pairs])
    units = units[: limit or None]
    centers: list[list[float]] = []
    sizes: list[list[float]] = []
    starts: dict[str, list[float]] = {}
    for unit in units:
        boxes = []
        for name in unit:
            box = list(parts[name])
            starts[name] = [a + (b - a) / 2 for a, b in zip(box, box[3:])]
            boxes.append(box)
        if len(unit) == 1:
            lo, hi = box[:3], box[3:]
        else:
            coords = list(zip(*boxes))
            lo, hi = list(map(min, coords[:3])), list(map(max, coords[3:]))
        size = _vector([b - a for a, b in zip(lo, hi)])
        centers.append([a + s / 2 for a, s in zip(lo, size)])
        sizes.append(size)

    n = len(units)
    k = "XYZ".index(axis[-1])
    sign = -1 if axis.startswith("-") else 1
    targets: list[list[float]] = []
    if mode == "disassemble":
        steps, blocked = _route(parts, units, 1 if gap is None else gap)
        moves: list[Move] = []
        for step in steps:
            for name in step["members"]:
                delta = step["delta"]
                target = _vector([x + d for x, d in zip(starts[name], delta)])
                moves.append(
                    Move(
                        name=name,
                        center=starts[name],
                        target=target,
                        delta=delta.copy(),
                    )
                )
        for name in units[0]:
            moves.append(
                Move(name=name, center=starts[name], target=starts[name], delta=[0] * 3)
            )
        return dict(
            mode=mode,
            steps=steps,
            blocked=blocked,
            core=units[0],
            pairs=pairs,
            moves=[] if blocked else moves,
            skipped=0,
            unit_count=n,
        )
    if mode == "grid":
        if gap is not None:
            pitch = [
                math.copysign(max(abs(p), max(widths) + gap), p)
                for p, widths in zip(pitch, zip(*sizes))
            ]
        rows = 1 + (n - 1) // (columns * layers)
        for i in range(n):
            layer, row = divmod(i // columns, rows)
            targets.append(
                [o + p * t for o, p, t in zip(origin, pitch, (i % columns, layer, row))]
            )
    elif mode == "stack":
        # Preserve the core and all transverse offsets. Never pull parts inward.
        edge = sign * centers[0][k] + sizes[0][k] / 2
        for i, center in enumerate(centers):
            target = center.copy()
            half = sizes[i][k] / 2
            if i:
                target[k] = sign * max(sign * center[k], edge + (gap or 0) + half)
            edge = sign * target[k] + half
            targets.append(target)
    else:
        directions: list[list[float]] = []
        for i in range(n):
            if mode == "radial":
                angle = sign * math.tau * i / n
                v = [math.cos(angle), math.sin(angle)]
                v.insert(k, 0.0)
            else:
                y = 1 - (2 * i + 1) / n
                r = math.sqrt(max(0, 1 - y * y))
                angle = i * math.pi * (3 - math.sqrt(5))
                v = [r * math.cos(angle), y, r * math.sin(angle)]
            directions.append(v)
        if gap is not None and n > 1:
            chord = (
                2 * math.sin(math.pi / n) if mode == "radial" else _nearest(directions)
            )
            # Any two distinct units fit inside the two largest bounding balls.
            # A ring only needs disks in the plane normal to its axis.
            projected = (
                (s[:k] + s[k + 1 :] for s in sizes) if mode == "radial" else sizes
            )
            reach = sum(nlargest(2, (math.hypot(*s) / 2 for s in projected)))
            radius = max(radius, (reach + gap) / chord)
        targets = [[o + radius * x for o, x in zip(origin, v)] for v in directions]

    moves = []
    for unit, center, end in zip(units, centers, targets):
        delta = _vector([b - a for a, b in zip(center, end)])
        for name in unit:
            start = starts[name]
            target = end if len(unit) == 1 else [a + d for a, d in zip(start, delta)]
            moves.append(
                Move(
                    name=name, center=start, target=_vector(target), delta=delta.copy()
                )
            )
    result: Plan = Plan(
        mode=mode,
        pairs=pairs,
        moves=moves,
        skipped=len(parts) - len(moves),
        unit_count=n,
    )
    if mode in ("radial", "spherical"):
        result["radius"] = _number(radius)
    if mode == "grid":
        result["spacing"] = _vector(pitch)
    return result
