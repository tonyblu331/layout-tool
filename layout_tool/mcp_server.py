"""Local MCP transport for the same read-only JSON operations as the CLI."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from .catalog import ABOUT, definitions
from .cli import execute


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


Dispatch = Callable[[str, dict[str, Any]], dict[str, Any]]


async def serve(
    catalog: Callable[[], list[types.Tool]] = definitions,
    dispatch: Dispatch | None = None,
) -> None:
    handler = dispatch or Session().dispatch
    server: Server[Any, Any] = Server(
        "layout-tool",
        version="0.3.0",
        instructions="Read-only. Inspect ordered world bounds, then rig and reuse rig_id. A summary verifies numeric constraints only.",
    )

    @server.list_tools()  # type: ignore[no-untyped-call, untyped-decorator]
    async def list_tools() -> list[types.Tool]:
        return catalog()

    @server.call_tool()  # type: ignore[untyped-decorator]
    async def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return handler(name, arguments)

    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


def main() -> None:
    asyncio.run(serve())


if __name__ == "__main__":
    main()
