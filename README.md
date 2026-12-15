# Layout Tool

Arrange 3D parts, rig rigid assemblies and catch motion errors before export. Use typed Python, JSON or an MCP client. The core runs without Blender or Maya.

[Blender add-on](docs/blender.md) · [Manual vs automatic](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/mixer.mp4) · [Watch the 14-second reel](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/reel.mp4) · [Editable scenes](demos/) · [Español](docs/es.md) · [日本語](docs/ja.md)

| What you can check | Example result |
| --- | --- |
| [Agent input](docs/mcp.md#reproduce-the-context-measurement) | **50.2% fewer tokens** on a repeat motor request. Same keys and identical result, 2,424 → 1,207 input tokens. |
| [Blender precision](docs/verification.md) | **2,057 motor transforms** checked after reopening. Largest absolute matrix entry difference was 5.71 × 10⁻⁷. |
| [Rigging knowledge](docs/verification.md#test-the-motion-you-actually-want) | Check ownership, hierarchy, motion limits and the distance between two points. A rig can return to rest and still miss its target. |

<a href="https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/reel.mp4"><img alt="Assembled motor" src="demos/stills/assembled.jpg" width="33%"><img alt="Wireframe mid-motion" src="demos/stills/wire.jpg" width="33%"><img alt="Exploded view" src="demos/stills/motor.jpg" width="33%"></a>

The [motor](demos/#motor-cutaway) uses 13 rigid groups. Authored waypoints clear the housings before the axial stack lifts. A separate CAD test found no new or increased overlap at 481 sampled poses. [Read the measurement limits](demos/#motor-cutaway).

## Work directly in Blender

Select the meshes and make the fixed part active. Open **Layout Tool**, choose **Disassemble** and preview the offsets. Place the result in a new scene or bake an editable round trip. No agent or server is required.

[![Five aligned high and low detail pairs](demos/stills/mixer.jpg)](docs/blender.md)

[Install the sidebar](docs/blender.md) · [Compare manual offsets with the bake](demos/#mixer) · [Use Maya](docs/layout.md)

## Give an agent a smaller job

1. Send part bounds and controls once. Resolve any unassigned mesh.
2. Keep the returned `rig_id`. Send it with new keys to change the timing.
3. Read the motion range and rest check. Keep matrices in the host until a frame needs inspection.

On the motor, requesting the summary instead of every transform reduced the **result** from 157,112 to 231 tokens. The summary omits matrices. Counts use compact JSON and exclude setup, tool definitions and conversation. [See setup costs and reproduce the run](docs/mcp.md#reproduce-the-context-measurement).

## Quick start

From a checkout with Python 3.11+ and uv, start either server over stdio.

```sh
uvx --from ".[code]" layout-tool-code
```

[Code Mode](docs/code-mode.md) lets an agent discover one schema at a time and combine checks in a bounded Python sandbox. The [standard server](docs/mcp.md) exposes seven individual tools.

```sh
uvx --from ".[mcp]" layout-tool-mcp
```

To try the demos without configuring a client, run these commands in a virtual environment.

```sh
python -m pip install ".[code]"
python examples/code_demo.py
python examples/mcp_demo.py examples/motor.json
python examples/level.py
```

[Install the agent skill](docs/code-mode.md#install-the-skill) · [Cursor and OpenCode setup](docs/mcp.md) · [Rigging checks](skills/layout-tool/references/rigging.md)

## Catch a missing part

The tray opens empty. The validator names the unassigned keyboard. Adding it to the tray control makes both meshes move together.

[![The corrected synthesizer unfolds](demos/stills/open.gif)](demos/#pulse-08)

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
- [Layout and Maya](docs/layout.md) covers placement, clearance, pairing and animation baking. Includes the Maya shelf entry point.
- [CAD experiments](docs/cad.md) covers optional CadQuery and VTK analysis. Treat geometric matches as suggestions.
- [Contributing](CONTRIBUTING.md) includes the headless checks. The [request schema](layout_tool/request.schema.json) ships in the wheel.

Code © Antonio Bonet, [MIT](LICENSE). The [Open CASCADE motor](demos/#motor-source-and-license) has separate terms.
