"""Batch two animation checks using the official MCP client and Code Mode."""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PROGRAM = """rig = call('rig', data['guide'])
checks = []
for keys in data['takes']:
    clip = call('clip', {'rig_id':rig['rig_id'], 'keys':keys})['result']
    checks.append([clip['frames'], clip['returns_to_rest']])
checks"""


async def run():
    raw = json.loads(Path(__file__).with_name("motor.json").read_bytes())
    data = {
        "guide": {k: raw[k] for k in ("parts", "controls")},
        "takes": [raw["keys"], [key for key in raw["keys"] if key["frame"] <= 67]],
    }
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "layout_tool.code_mode"]
    )
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        catalog = (await session.list_tools()).tools
        assert {t.name for t in catalog} == {"layout_search", "layout_execute"}
        search = await session.call_tool("layout_search", {"query": "rig"})
        assert search.structuredContent and "input" in search.structuredContent
        answer = await session.call_tool(
            "layout_execute", {"code": PROGRAM, "data": data}
        )
        expected = {"calls": 3, "issues": [], "result": [[121, True], [67, False]]}
        assert answer.structuredContent == expected, answer.content
        print(answer.structuredContent)
        try:
            import tiktoken
        except ImportError:
            return
        enc = tiktoken.get_encoding("o200k_base")

        def count(obj):
            return len(
                enc.encode_ordinary(
                    json.dumps(obj, sort_keys=True, separators=(",", ":"))
                )
            )

        print(
            "Catalog tokens",
            count([t.model_dump(mode="json", exclude_none=True) for t in catalog]),
        )
        print("One schema lookup, result", count(search.structuredContent))
        print(
            "Batch input and result",
            count({"code": PROGRAM, "data": data}),
            count(answer.structuredContent),
        )


if __name__ == "__main__":
    asyncio.run(run())
