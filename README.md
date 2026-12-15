# Layout Tool

Plan 3D layouts and test rigid animation rigs from Python, a terminal or an AI agent.

**The tray opens. The keyboard stays behind.** In this test we deliberately left one mesh out of the rig. Layout Tool named the missing mesh. Adding it to the tray control fixed the motion.

[![The synthesizer unfolds and the keyboard follows the tray. Play the demo.](demos/stills/open.gif)](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/phone.mp4)

[Watch on mobile](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/phone.mp4) · [Full reel](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/layout-tool.mp4) · [Scenes and stills](demos/) · [MCP setup](docs/mcp.md) · [SKILL.md](skills/layout-tool/SKILL.md)

## What the agent gets

You or the agent specify which parts move together, where they pivot and how far they can travel. Layout Tool checks the guide, calculates the poses and reports what needs attention. A separate Blender adapter can build an editable copy and compare the result against every sampled pose.

| During a revision | Sending the full rig | Reusing a validated rig |
| --- | --- | --- |
| Request | Repeat bounds and control definitions | Send a rig ID and new keys |
| Response | Read every transform | Check the motion range and return to rest |
| Input tokens | 623 | 161 |
| Result tokens | 19,866 | 71 |

Measured on the [76-frame synthesizer](examples/synth.json) with o200k_base. Counts cover compact JSON for a single follow-up call. The first guide, tool definitions and conversation are additional. [Reproduce the measurement](docs/mcp.md#reproduce-the-context-measurement).

## Try the agent workflow

From this checkout with Python 3.10 or later, run the following commands.

```sh
python -m pip install ".[mcp]"
python examples/mcp_demo.py examples/synth.json
```

The demo starts a local MCP server, checks an incomplete guide, restores the omitted member and requests the clip twice. To start the server from your client, use `layout-tool-mcp`. The [setup guide](docs/mcp.md) includes Cursor and OpenCode configurations.

## Use Python without a host

From a checkout, run the examples without installing anything.

```sh
python -m layout_tool examples/layout.json
python -m layout_tool examples/lamp.json
python -m layout_tool --schema
```

Run `python -m pip install .` to install the `layout-tool` command. It accepts a JSON file or stdin. The CLI never writes to a scene.

```python
from layout_tool import plan

parts = {
    "body": [-1, -1, -1, 1, 1, 1],
    "cover": [-1, -1, 1, 1, 1, 1.2],
    "label": [-1, -1, 1.2, 1, 1, 1.3],
}
result = plan(parts, "stack", axis="Z", gap=0.5, groups=[["cover", "label"]])
assert result["moves"][1]["delta"] == result["moves"][2]["delta"] == [0, 0, 0.5]
```

## Choose an operation

| Operation | Input | Result |
| --- | --- | --- |
| `inspect` | Ordered part IDs and world bounds | Suggested high/low mesh pairs for review |
| `plan` | Parts, layout options and optional groups | World translations, skipped counts and any blockers |
| `sample` | Parts, disassembly options and progress from 0 to 1 | Absolute offsets from the original pose |
| `rig` | Parts, named controls and optional values | Parent-first controls, world delta matrices and unassigned parts |
| `clip` | Controls and keyed poses | Sampled matrices and a return-to-rest check |
| `reach` | Root, target, pole and two lengths | Two-link solution and singularity warnings |
| `skin` | Joint IDs and sparse weights | Issue counts and example vertices |

Grid, radial, spherical and stack layouts use group bounds. Disassembly tests straight paths against the supplied boxes. A group shares motion. A control adds a pivot and a relationship to its parent. The same group can serve both workflows.

**Scope.** Start with separate meshes and known movement intent. A single image cannot supply trustworthy geometry, pivots or motion limits. The rig planner handles rigid transforms only. The separate reach and weight diagnostics do not build a skeleton, bind skin, infer mechanisms or verify collisions during posing.

## Work with a host

- [Agent workflow](docs/agent.md) covers read-only inspection, the proposal format, Blender capture and a separate preview file.
- [Layout and Maya](docs/layout.md) covers placement, clearance, pairing and animation baking. Use the package alongside the original shelf import.
- [CAD experiments](docs/cad.md) covers optional CadQuery and VTK analysis. Treat geometric matches as suggestions.
- [Contributing](CONTRIBUTING.md) includes the headless checks. The [request schema](layout_tool/request.schema.json) ships in the wheel.

MIT © Antonio Bonet. See [LICENSE](LICENSE).
