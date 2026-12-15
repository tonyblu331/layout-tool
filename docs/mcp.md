# Layout Tool for agents

Work in a checkout of the project with Python 3.10+. The standard MCP server speaks stdio. For sandboxed batches see [Code Mode](code-mode.md). It accepts data only. It has no scene, file access tools, script evaluation or network listener.

## Install and verify

```sh
python -m venv .venv
.venv/bin/python -m pip install ".[mcp]"
.venv/bin/python examples/mcp_demo.py
```

On Windows use `.venv/Scripts/python.exe`. The demo starts the server, discovers seven tools, omits a mesh, checks the review response, restores the assignment and submits the same clip with explicit and cached inputs. It compares the summaries and requests full matrices separately.

For Cursor or another client that accepts mcpServers, add this entry with the actual absolute path of your virtual environment. Keep existing servers.

```json
{
  "mcpServers": {
    "layout-tool": {
      "command": "/absolute/path/to/layout-tool/.venv/bin/python",
      "args": ["-m", "layout_tool.mcp_server"]
    }
  }
}
```

For OpenCode merge this local entry into your configuration.

```json
{
  "mcp": {
    "layout-tool": {
      "type": "local",
      "command": ["/absolute/path/to/layout-tool/.venv/bin/python", "-m", "layout_tool.mcp_server"]
    }
  }
}
```

Use [the skill](../skills/layout-tool/SKILL.md) with the whole skills/layout-tool directory so the extended checks remain available. For CLI use, the [agent guide](agent.md) describes the source capture and separate preview file.

## Keep the agent focused on decisions

Start with a concrete invariant, such as keeping a lamp shade level. Keep its rest pose, parent hierarchy, pivot and limits in a guide. Test first with one moving control, then a combined pose. A pose that closes correctly can still be wrong midway.

MCP tool names are layout_ followed by the operation. Omit version and op from MCP arguments. The CLI uses both fields. The agent can call layout_rig once with parts and controls, then pass the returned rig_id with new values to layout_rig or keys to layout_clip. Keep a single connection open. Handles identify the last eight validated guides in this process. Never treat a handle as a live scene identifier. Re-submit after source edits or expiration.

| Tool | Decision |
| --- | --- |
| layout_inspect | Check IDs and high/low mesh pair suggestions. |
| layout_plan | Plan groups and placement or inspect blocked exits. |
| layout_sample | Check one progress value along the planned route. |
| layout_rig | Check assignment, parents, pivot axes and limits. |
| layout_clip | Check motion range and return to rest. |
| layout_reach | Check two-link reach, residual and pole singularities. |
| layout_skin | Find unweighted vertices, unknown joints and excess influences. |

Use summary mode for rig and clip. Use detail set to full only when a host needs matrices. The host can also evaluate the original JSON through the local CLI. MCP input budgets are 1,000,000 serialized characters, 1,024 parts and 128 for disassembly. Use the CLI locally for large arrays. Run a local skin audit where the mesh lives and send the agent the report.

Malformed calls are MCP tool errors. Review and blocked are valid tool results requiring action. Never treat a successful protocol round trip as a verified animation.

## Reproduce the context measurement

Install tiktoken into the test environment and run all three fixtures.

```sh
python -m pip install tiktoken
python examples/mcp_demo.py
python examples/mcp_demo.py examples/synth.json
python examples/mcp_demo.py examples/motor.json
```

| Clip | Explicit input | Cached input | Full result | Summary |
| --- | ---: | ---: | ---: | ---: |
| 35 frames | 279 | 75 | 9,543 | 70 |
| 76 frames | 623 | 161 | 19,866 | 71 |
| [Motor, 121 frames](../examples/motor.json) | 2,424 | 1,207 | 157,112 | 231 |

Measured with o200k_base on sorted compact JSON after the server accepted a valid guide. The summary omits transforms and retains the frame interval, control extrema and rest status. Both calls evaluate all frames. These counts exclude the original guide submission, prompt, client formatting, protocol and tool catalog. The seven definitions measured 2,580 tokens separately with MCP SDK 1.29. Client billing and latency may differ.

### When does caching pay off?

The motor guide costs 1,234 input and 168 result tokens to register with `layout_rig`. The first clip can also register its own handle. The 50.2% measurement compares the two follow-up argument objects with the same keys. The demo asserts their summaries are equal. For a one-off request, send the explicit clip directly.

| Motor requests, always returning summaries | Repeat explicit clips | Register once, then reuse |
| --- | ---: | ---: |
| One | 2,655 | 2,840 |
| Two | 5,310 | 4,278 |
| Five | 13,275 | 8,592 |

The registration column is 1,402 + 1,438 per clip. Counts omit any retries. Saving result tokens by omitting matrices is separate from caching the input. If your host already filters data locally, the additional benefit can be small. Neither figure estimates a whole session's cost.

## Design references and scope

- [Baku](https://github.com/anomalyco/baku) keeps a Blender environment available across requests. Layout Tool keeps numeric guides in memory. The host owns its scene and recovery.
- [mGear Shifter](https://mgear4.readthedocs.io/en/master/shifterUserDocumentation.html) and [Houdini APEX](https://www.sidefx.com/docs/houdini/character/kinefx/rig_components/fktransform.html) inform the split between authoring guides and generated rig nodes.
- [Articulate-Anything](https://arxiv.org/abs/2410.13882) explores recovering motion from observations. The current planner requires explicit controls.
- [RigAnything](https://arxiv.org/abs/2502.09615) tackles joint prediction and skinning. This package audits existing weights and tests one simple IK chain. It does not generate character rigs.
- [Efficient agent tools](https://www.anthropic.com/engineering/writing-tools-for-agents) informed the compact responses. Check the actual target client before budgeting tokens.
