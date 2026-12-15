"""Replay a repair and compare the same guide through a real stdio MCP client."""

import asyncio
import copy
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def run(path: Path) -> None:
    raw = json.loads(path.read_text())
    spec = {key: raw[key] for key in ("parts", "controls")}
    keys = {k: raw[k] for k in ("keys", "easing") if k in raw}
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "layout_tool.mcp_server"]
    )
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        tools = await session.list_tools()
        print("Connected", ", ".join(t.name for t in tools.tools))

        async def call(tool, body):
            reply = await session.call_tool("layout_" + tool, body)
            if reply.isError or reply.structuredContent is None:
                raise ValueError(str(reply.content))
            return reply.structuredContent

        broken = copy.deepcopy(spec)
        group = next(c for c in broken["controls"] if len(c["members"]) > 1)
        lost = group["members"].pop()
        bad = await call("rig", broken)
        assert bad["status"] == "review" and bad["result"]["unassigned"] == [lost]
        print("Review", bad["result"]["unassigned"])
        good = await call("rig", spec)
        assert good["status"] == "ok"
        handle = {"rig_id": good["rig_id"]}
        explicit = await call("clip", {**spec, **keys})
        short = await call("clip", {**handle, **keys})
        assert explicit == short
        full = await call("clip", {**handle, **keys, "detail": "full"})
        assert short["rig_id"] == full["rig_id"]
        assert short["result"]["frames"] == len(full["result"]["frames"])
        print("Repaired", json.dumps(short))
        try:
            import tiktoken
        except ImportError:
            return
        enc = tiktoken.get_encoding("o200k_base")

        def count(value):
            return len(
                enc.encode_ordinary(
                    json.dumps(value, sort_keys=True, separators=(",", ":"))
                )
            )

        print("o200k_base, compact JSON. Excludes protocol, tools and prompt.")
        print("Guide input and result", count(spec), count(good))
        print("Clip result tokens, full / summary", count(full), count(short))
        print(
            "Clip input tokens, explicit / cached",
            count({**spec, **keys}),
            count({**handle, **keys}),
        )
        print(
            "Seven tool descriptions and schemas",
            count([t.model_dump(mode="json", exclude_none=True) for t in tools.tools]),
        )


if __name__ == "__main__":
    asyncio.run(
        run(
            Path(sys.argv[1])
            if len(sys.argv) > 1
            else Path(__file__).with_name("clip.json")
        )
    )
