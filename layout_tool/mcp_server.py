"""Local MCP transport for the same read-only JSON operations as the CLI."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections import OrderedDict
from importlib.resources import files
from typing import Any

from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from .cli import execute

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


class Session:
    """A small, process-local cache of validated input descriptions. No files or code."""

    def __init__(self) -> None:
        self.guides: OrderedDict[str, dict[str, Any]] = OrderedDict()

    def dispatch(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        op = name.removeprefix("layout_")
        if (
            not name.startswith("layout_")
            or op not in ABOUT
            or {"op", "version"} & arguments.keys()
        ):
            raise ValueError("Unknown tool or reserved fields")
        args = arguments.copy()
        if len(json.dumps(args, allow_nan=False)) > 1000000:
            raise ValueError("Reduce input to 1 MB or use the local CLI")
        detail = "full"
        if op in ("clip", "rig"):
            detail = args.pop("detail", "summary")
            handle = args.pop("rig_id", None)
            if handle is not None:
                if "parts" in args or "controls" in args:
                    raise ValueError("Choose rig_id or explicit parts and controls")
                if handle not in self.guides:
                    raise ValueError(
                        "Unknown or expired rig_id. Resend parts and controls"
                    )
                args.update(self.guides[handle])
        parts = args.get("parts", [])
        if len(parts) > 1024 or (
            args.get("options", {}).get("mode", "disassemble" if op == "sample" else "")
            == "disassemble"
            and len(parts) > 128
        ):
            raise ValueError("MCP accepts up to 1024 parts or 128 for route planning")
        response = execute({"version": 1, "op": op, **args})
        json.dumps(response, allow_nan=False)
        if op not in ("rig", "clip"):
            return response
        source = json.dumps(
            {k: args[k] for k in ("parts", "controls")},
            sort_keys=True,
            separators=(",", ":"),
        )
        handle = hashlib.sha256(source.encode()).hexdigest()[:20]
        if response["status"] == "ok":
            self.guides[handle] = json.loads(source)
            self.guides.move_to_end(handle)
            if len(self.guides) > 8:
                self.guides.popitem(last=False)
            response["rig_id"] = handle
        if detail == "summary":
            result = response["result"]
            if op == "rig":
                response["result"] = {
                    "parts": len(parts),
                    "controls": {n["id"]: n["value"] for n in result["nodes"]},
                    "unassigned": result["unassigned"],
                }
            else:
                rows = result["frames"]
                response["result"] = {
                    "frames": len(rows),
                    "range": [rows[0]["frame"], rows[-1]["frame"]],
                    "returns_to_rest": result["returns_to_rest"],
                    "extrema": {
                        k: [
                            min(f["values"][k] for f in rows),
                            max(f["values"][k] for f in rows),
                        ]
                        for k in rows[0]["values"]
                    },
                }
        return response


async def serve() -> None:
    session = Session()
    server: Server[Any, Any] = Server(
        "layout-tool",
        version="0.2.0",
        instructions="Read-only. Inspect ordered world bounds, then rig and reuse rig_id. A summary verifies numeric constraints only.",
    )

    @server.list_tools()  # type: ignore[no-untyped-call, untyped-decorator]
    async def list_tools() -> list[types.Tool]:
        return definitions()

    @server.call_tool()  # type: ignore[untyped-decorator]
    async def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return session.dispatch(name, arguments)

    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


def main() -> None:
    asyncio.run(serve())


if __name__ == "__main__":
    main()
