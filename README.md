# Layout Tool

Arrange 3D parts, keep rigid groups together and preview simple animation controls. Run it from Python, a terminal or an agent. The core uses the Python 3.10+ standard library.

A desk lamp has six meshes. Move the arm and its stripe together. Parent the shade to the arm, then counter-rotate it to keep the light level. [The example](examples/lamp.json) describes those three groups and two hinges in JSON. [The Blender test](examples/blender_lamp.py) compares every mesh against the calculated pose for 49 frames.

![Blender desk lamp test with live control angles and 294 transform checks](docs/lamp.gif)

## Use with an agent

Install the optional server with `python -m pip install ".[mcp]"`. Run `python examples/mcp_demo.py` to see a missing assignment caught and repaired over stdio. Use the [MCP setup and measurements](docs/mcp.md) or the [rigging skill](skills/layout-tool/SKILL.md).

## Try it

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
