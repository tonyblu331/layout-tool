"""Data-only MCP tool definitions derived from the CLI schema."""

import json
from importlib.resources import files
from typing import Any

from mcp import types

ABOUT = {
    "reach": "Check two-link reach with a world pole point. Report singularities and unreachable targets without stretching.",
    "skin": "Audit sparse vertex weights. Each row maps joint IDs to weights. Return issue counts and sample row indices.",
    "inspect": "Find candidate high/low mesh pairs in ordered parts. Use world bounds [minX,minY,minZ,maxX,maxY,maxZ].",
    "plan": "Arrange rigid groups and return world translations. A blocked route has no partial moves.",
    "sample": "Evaluate absolute offsets along a disassembly route at progress 0 to 1.",
    "rig": "Validate explicit memberships and parent links. Supply world bind pivots, axes and limits. Hinges use degrees, slides use scene units. Returns rig_id for reuse. detail=full includes matrices.",
    "clip": "Sample absolute rig key poses, including both endpoints. Each omitted movable value defaults to zero. Up to 240 frames or 2048 control samples. Reuse rig_id instead of parts and controls. Set detail=full only to export matrices.",
}


def definitions() -> list[types.Tool]:
    spec = json.loads(
        files("layout_tool").joinpath("request.schema.json").read_text(encoding="utf-8")
    )
    tools = []
    for variant in spec["oneOf"]:
        fields = variant["properties"]
        op = fields.pop("op")["const"]
        fields.pop("version")
        variant["required"] = [k for k in variant["required"] if k in fields]
        if op in ("clip", "rig"):
            fields["detail"] = {"enum": ["summary", "full"], "default": "summary"}
            fields["rig_id"] = {
                "type": "string",
                "description": "Session handle. Omit parts and controls when reusing it.",
            }
            variant["required"] = [
                f for f in variant["required"] if f not in ("parts", "controls")
            ]
            variant["oneOf"] = [
                {"required": ["rig_id"]},
                {"required": ["parts", "controls"]},
            ]
        # Only advertise definitions reachable from this tool.
        needed: dict[str, Any] = {}
        while True:
            packed = json.dumps([fields, needed])
            more = {
                key: v
                for key, v in spec["$defs"].items()
                if "#/$defs/" + key in packed and key not in needed
            }
            if not more:
                break
            needed.update(more)
        if needed:
            variant["$defs"] = needed
        variant["$schema"] = spec["$schema"]
        tools.append(
            types.Tool(
                name="layout_" + op,
                description=ABOUT[op],
                inputSchema=variant,
                annotations=types.ToolAnnotations(
                    readOnlyHint=True,
                    destructiveHint=False,
                    idempotentHint=True,
                    openWorldHint=False,
                ),
            )
        )
    return tools
