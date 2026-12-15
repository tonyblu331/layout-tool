# Code Mode

Use the official MCP Python SDK over stdio. This optional server implements the [code execution pattern](https://www.anthropic.com/engineering/code-execution-with-mcp) using [Monty](https://github.com/pydantic/monty). The two tool names belong to Layout Tool. Clients need ordinary MCP tool support.

## Install

With uv and Python 3.11+ available, add this entry to the MCP client. For reproducible deployments replace `main` with a reviewed commit hash.

```json
{
  "mcpServers": {
    "layout": {
      "command": "uvx",
      "args": ["--python", "3.12", "--from", "layout-tool[code] @ git+https://github.com/tonyblu331/layout-tool.git@main", "layout-tool-code"]
    }
  }
}
```

From a local checkout, use `uvx --from ".[code]" layout-tool-code`. For a virtual environment run `python -m pip install ".[code]"` and use its `layout-tool-code` executable. Choose the [regular server](mcp.md) for direct calls, Python 3.10, or clients that prohibit code execution.

## Install the skill

From the checkout, copy the whole [layout-tool directory](../skills/layout-tool/) into your client's skills directory. For a project with Codex, use a fresh destination under `.agents/skills/`.

```sh
mkdir -p .agents/skills
cp -R skills/layout-tool .agents/skills/
```

The skill describes when to inspect meshes, how to assign controls and how to verify a preview. Install the server separately.

## Compare two takes

Run `python examples/code_demo.py`. It submits the motor guide once and compares two sets of keys. The first take returns to rest after 121 frames. The second stops at frame 67 while the motor is open.

1. Send `{"query":""}` to `layout_search` for names or `{"query":"clip"}` for a single schema.
2. Pass `code` and a JSON object named `data` to `layout_execute`. The last expression becomes the result. Keep scene IDs in data, outside the code string.

```python
rig = call("rig", data["guide"])
checks = []
for keys in data["takes"]:
    clip = call("clip", {"rig_id": rig["rig_id"], "keys": keys})["result"]
    checks.append([clip["frames"], clip["returns_to_rest"]])
checks
```

```json
{"calls":3,"issues":[],"result":[[121,true],[67,false]]}
```

Always inspect `issues` for review or blocked states. A false return-to-rest value may be intentional. Handles live in the server process. Python variables expire after each request.

## Costs and limits

With MCP SDK 1.29.0 and o200k_base, the two tool definitions used **204 tokens** versus **2,580** for the seven standard tools. Fetching the rig schema added 539 result tokens. The example batch used 3,225 input and 18 result tokens. Discovery and code have a cost. Prefer a standard call for one simple check. Install tiktoken to reproduce the counts.

The sandbox receives JSON and a single callback to validated numeric operations. It has no host file mounts, scene API or network callbacks. Limits include 8,192 code characters, 12 operation calls, a 32 MB interpreter budget, a three-second interpreter budget and a 16,384-character serialized result limit. These are interpreter limits. System-wide CPU and memory use can differ. Large exports belong in the local CLI. Keep the server on local stdio.
