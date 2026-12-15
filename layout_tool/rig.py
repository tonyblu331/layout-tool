"""Compile explicit rigid controls into bind-relative transforms for a host."""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Mapping, Sequence
from typing import Literal, TypedDict

from .core import Parts, _number, _vector, validated_parts

Kind = Literal["fixed", "hinge", "slide"]
Matrix = list[list[float]]


class _Options(TypedDict, total=False):
    parent: str | None
    axis: Sequence[float]
    limits: Sequence[float]


class Control(_Options):
    id: str
    members: Sequence[str]
    kind: Kind
    pivot: Sequence[float]


class Node(TypedDict):
    id: str
    parent: str | None
    members: list[str]
    kind: Kind
    pivot: list[float]
    axis: list[float]
    limits: list[float]
    value: float
    world_delta: Matrix


class Rig(TypedDict):
    nodes: list[Node]
    groups: list[list[str]]
    unassigned: list[str]


def _compose(a: Matrix, b: Matrix) -> Matrix:
    return [
        _vector([sum(x * y for x, y in zip(row, col)) for col in zip(*b)], 4)
        for row in a
    ]


def _motion(kind: Kind, pivot: list[float], axis: list[float], value: float) -> Matrix:
    # Rodrigues rotation about the world bind pivot. Translation is p - R*p.
    angle = math.radians(value) if kind == "hinge" else 0.0
    c, s = math.cos(angle), math.sin(angle)
    x, y, z = axis
    skew = [[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]]
    rows = []
    for i in range(3):
        row = [
            c * (i == j) + (1 - c) * axis[i] * axis[j] + s * skew[i][j]
            for j in range(3)
        ]
        t = (
            axis[i] * value
            if kind == "slide"
            else pivot[i] - sum(a * b for a, b in zip(row, pivot))
        )
        rows.append(_vector([*row, t], 4))
    return [*rows, [0.0, 0.0, 0.0, 1.0]]


def rig(
    parts: Parts, controls: Sequence[Control], values: Mapping[str, float] | None = None
) -> Rig:
    """Return a parent-first forest. Part matrices are world_delta @ world_bind."""
    boxes = validated_parts(parts)
    if not isinstance(controls, (list, tuple)) or not controls:
        raise ValueError("Supply a nonempty control list")
    if values is None:
        values = {}
    if not isinstance(values, Mapping):
        raise ValueError("Expected a control value map")
    nodes: dict[str, Node] = {}
    children: dict[str | None, list[str]] = {}
    used: set[str] = set()
    for spec in controls:
        if (
            not isinstance(spec, dict)
            or not {"id", "kind", "pivot", "members"} <= spec.keys()
            or set(spec) - Control.__annotations__.keys()
        ):
            raise ValueError("Invalid control fields")
        name = spec["id"]
        parent = spec.get("parent")
        kind = spec["kind"]
        if not isinstance(name, str) or not name.strip() or name in nodes:
            raise ValueError("Expected unique nonempty control IDs")
        if parent is not None and not isinstance(parent, str):
            raise ValueError("Expected a parent ID or null")
        if kind not in ("fixed", "hinge", "slide"):
            raise ValueError(f"Unknown control kind for {name}")
        members = spec["members"]
        if not isinstance(members, (list, tuple)):
            raise ValueError(f"Expected members for {name}")
        for part in members:
            if not isinstance(part, str) or part not in boxes or part in used:
                raise ValueError(f"Unknown or repeated part in {name}")
            used.add(part)
        pivot = _vector(spec["pivot"])
        if kind == "fixed":
            if "axis" in spec or "limits" in spec or name in values:
                raise ValueError(f"Fixed control {name} cannot be driven")
            axis, limits = [0.0, 0.0, 1.0], [0.0, 0.0]
        else:
            axis = _vector(spec.get("axis"))
            length = _number(math.hypot(*axis))
            if not length:
                raise ValueError(f"Zero axis for {name}")
            axis = [v / length for v in axis]
            limits = _vector(spec.get("limits"), 2)
            if not limits[0] <= 0 <= limits[1] or limits[0] == limits[1]:
                raise ValueError(f"Limits for {name} must span rest and permit motion")
        value = _number(values.get(name, 0.0))
        if not limits[0] <= value <= limits[1]:
            raise ValueError(f"Value outside limits for {name}")
        children.setdefault(parent, []).append(name)
        nodes[name] = Node(
            id=name,
            parent=parent,
            members=list(members),
            kind=kind,
            pivot=pivot,
            axis=axis,
            limits=limits,
            value=value,
            world_delta=_motion(kind, pivot, axis, value),
        )
    for key, node in nodes.items():
        if not node["members"] and key not in children:
            raise ValueError(f"Empty control {key} needs a child")
    if set(values) - nodes.keys():
        raise ValueError("Unknown control value")
    if set(children) - nodes.keys() - {None}:
        raise ValueError("Unknown parent")
    queue = deque(children.get(None, []))
    ordered = []
    while queue:
        key = queue.popleft()
        node = nodes[key]
        parent = node["parent"]
        if parent is not None:
            node["world_delta"] = _compose(
                nodes[parent]["world_delta"], node["world_delta"]
            )
        ordered.append(node)
        queue.extend(children.get(key, []))
    if len(ordered) != len(nodes):
        raise ValueError("Control cycle")
    return Rig(
        nodes=ordered,
        groups=[n["members"].copy() for n in ordered if len(n["members"]) > 1],
        unassigned=[part for part in boxes if part not in used],
    )
