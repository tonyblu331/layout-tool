"""One JSON request in, one response out. No host imports or scene writes."""

from __future__ import annotations

import json
import sys
from importlib.resources import files
from pathlib import Path
from typing import Any, Sequence

from .checks import audit_skin, reach
from .clip import clip
from .core import _number, plan, recognize, sample, validated_parts
from .rig import rig


def _unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate JSON field")
    return obj


def _reject(value: str) -> None:
    raise ValueError(f"Invalid JSON number {value}")


def _fields(obj: object, required: set[str], optional: set[str]) -> None:
    if not isinstance(obj, dict):
        raise ValueError("Expected a JSON object")
    if missing := required - obj.keys():
        raise ValueError("Missing fields: " + ", ".join(sorted(missing)))
    if extra := obj.keys() - required - optional:
        raise ValueError("Unknown fields: " + ", ".join(sorted(extra)))


def execute(request: dict[str, Any]) -> dict[str, Any]:
    """Validate the wire envelope and dispatch to the same typed Python API."""
    if (
        not isinstance(request, dict)
        or type(request.get("version")) is not int
        or request.get("version") != 1
    ):
        raise ValueError("Expected request version 1")
    op = request.get("op")
    if op == "reach":
        _fields(request, {"version", "op", "root", "target", "pole", "lengths"}, set())
        chain = reach(
            request["root"], request["target"], request["pole"], request["lengths"]
        )
        return dict(
            version=1,
            op=op,
            result=chain,
            status="review" if chain["warnings"] else "ok",
        )
    if op == "skin":
        _fields(
            request,
            {"version", "op", "joints", "weights"},
            {"max_influences", "tolerance"},
        )
        audit = audit_skin(
            request["joints"],
            request["weights"],
            request.get("max_influences", 4),
            request.get("tolerance", 1e-4),
        )
        return dict(
            version=1, op=op, result=audit, status="review" if audit["failed"] else "ok"
        )
    required = {"version", "op", "parts"}
    optional: set[str] = set()
    if op == "clip":
        required.update({"controls", "keys"})
        optional.add("easing")
    elif op == "rig":
        required.add("controls")
        optional.add("values")
    elif op in ("plan", "sample"):
        optional.add("options")
        if op == "sample":
            required.add("progress")
    elif op != "inspect":
        raise ValueError("Expected inspect, plan, sample, rig, clip, reach or skin")
    _fields(request, required, optional)
    if not isinstance(request["parts"], list):
        raise ValueError("Expected ordered parts")
    parts = {}
    for item in request["parts"]:
        _fields(item, {"id", "bounds"}, set())
        name = item["id"]
        if not isinstance(name, str) or name in parts:
            raise ValueError("Expected unique string part IDs")
        parts[name] = item["bounds"]
    boxes = validated_parts(parts)
    response: dict[str, Any] = {"version": 1, "status": "ok", "op": op}
    if op == "inspect":
        response["result"] = {"ids": list(boxes), "suggested_pairs": recognize(boxes)}
    elif op == "clip":
        response["result"] = clip(
            boxes, request["controls"], request["keys"], request.get("easing", "smooth")
        )
    elif op == "rig":
        if "values" in request and not isinstance(request["values"], dict):
            raise ValueError("Expected a control value map")
        result = rig(boxes, request["controls"], request.get("values"))
        if result["unassigned"]:
            response["status"] = "review"
        response["result"] = result
    else:
        options = request.get("options", {})
        _fields(
            options,
            set(),
            {
                "mode",
                "spacing",
                "columns",
                "layers",
                "axis",
                "radius",
                "origin",
                "gap",
                "limit",
                "groups",
                "auto_pair",
            },
        )
        if op == "sample":
            if options.get("mode", "disassemble") != "disassemble":
                raise ValueError("sample requires disassemble mode")
            options = {**options, "mode": "disassemble"}

            if not 0 <= _number(request["progress"]) <= 1:
                raise ValueError("Expected progress in [0,1]")
        proposal = plan(boxes, **options)
        if proposal.get("blocked"):
            response["status"] = "blocked"
        elif op == "sample":
            response["result"] = sample(proposal, request["progress"])
            return response
        response["result"] = proposal
    return response


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--schema"]:
        print(
            files("layout_tool")
            .joinpath("request.schema.json")
            .read_text(encoding="utf-8")
        )
        return 0
    if args in (["--help"], ["-h"]):
        print("layout-tool [request.json | - | --schema]   (default: stdin)")
        return 0
    try:
        if len(args) > 1 or (args and args[0].startswith("-") and args[0] != "-"):
            raise ValueError("Use a JSON file, stdin (-) or --schema")
        raw = (
            sys.stdin.buffer.read()
            if not args or args[0] == "-"
            else Path(args[0]).read_bytes()
        )
        response = execute(
            json.loads(raw, object_pairs_hook=_unique, parse_constant=_reject)
        )
        output = json.dumps(response, allow_nan=False, sort_keys=True)
    except (ValueError, TypeError, OverflowError, OSError, RecursionError) as exc:
        print(json.dumps({"version": 1, "status": "error", "message": str(exc)}))
        return 2
    print(output)
    return {"ok": 0, "blocked": 3, "review": 4}[response["status"]]
