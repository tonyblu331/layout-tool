"""Bounded, deterministic sampling for a fully assigned rigid assembly."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, TypedDict

from .core import Parts
from .rig import Control, Matrix, Rig, rig


class Key(TypedDict):
    frame: int
    values: dict[str, float]


class Frame(Key):
    deltas: dict[str, Matrix]


class Clip(TypedDict):
    bind: Rig
    frames: list[Frame]
    returns_to_rest: bool


def clip(
    parts: Parts,
    controls: Sequence[Control],
    keys: Sequence[Key],
    easing: Literal["linear", "smooth"] = "smooth",
) -> Clip:
    """Evaluate a sequence of absolute poses. Omitted movable controls default to rest."""
    if not isinstance(keys, (list, tuple)) or not 2 <= len(keys) <= 240:
        raise ValueError("Supply 2 to 240 keys")
    if easing not in ("linear", "smooth"):
        raise ValueError("Use linear or smooth easing")
    bind = rig(parts, controls)
    if bind["unassigned"]:
        raise ValueError(
            "Assign every part before sampling: " + ", ".join(bind["unassigned"])
        )
    names = [n["id"] for n in bind["nodes"] if n["kind"] != "fixed"]
    prev = None
    for key in keys:
        if (
            not isinstance(key, dict)
            or set(key) != {"frame", "values"}
            or not isinstance(key["values"], dict)
        ):
            raise ValueError("Each key requires a frame and values object")
        frame = key["frame"]
        if type(frame) is not int or (prev is not None and frame <= prev):
            raise ValueError("Use strictly increasing integer frames")
        prev = frame
    count = keys[-1]["frame"] - keys[0]["frame"] + 1
    if count > 240 or count * len(controls) > 2048:
        raise ValueError(
            "Split the clip into at most 240 frames and 2048 control samples"
        )
    for key in keys:
        rig(parts, controls, key["values"])
    frames: list[Frame] = []
    for i, (left, right) in enumerate(zip(keys, keys[1:])):
        a, b = left["frame"], right["frame"]
        for f in range(a + int(i > 0), b + 1):
            t = (f - a) / (b - a)
            if easing == "smooth":
                t = t * t * (3 - 2 * t)
            values = {}
            for name in names:
                x = left["values"].get(name, 0.0)
                y = right["values"].get(name, 0.0)
                # A weighted sum at a held limit can round one ulp past it.
                value = (1 - t) * x + t * y
                values[name] = max(min(x, y), min(max(x, y), value))
            pose = rig(parts, controls, values)
            frames.append(
                Frame(
                    frame=f,
                    values=values,
                    deltas={n["id"]: n["world_delta"] for n in pose["nodes"]},
                )
            )
    return Clip(
        bind=bind,
        frames=frames,
        returns_to_rest=all(
            not any(row["values"].values()) for row in (frames[0], frames[-1])
        ),
    )
