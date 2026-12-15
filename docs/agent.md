# From selected meshes to a rig preview

Ask an agent to work from evidence. For example, give it the desk lamp and this brief.

> Inspect the selected meshes. Keep the stand fixed and group the stripe with the arm. Keep the diffuser with the shade. Show me the pivot, axis and limits for each proposed hinge. Flag missing information. Once I confirm the controls, preview the lift with the shade level and verify the return to rest. Preserve the original scene.

## Data contract

Send one UTF-8 JSON object per invocation. Read one JSON object from stdout. Run `layout-tool --schema` for structural validation. The runtime also checks group ownership, finite numbers, parent references, cycles, limits and bounds. Use integer tokens for counts and version. Duplicate keys fail validation.

```json
{
  "version": 1,
  "op": "inspect",
  "parts": [
    {"id": "shade_HP", "bounds": [0,0,0,2,2,1]},
    {"id": "shade_LP", "bounds": [0,0,0,2,2,1]}
  ]
}
```

Bounds are world-space minima XYZ followed by maxima XYZ. Use one consistent linear unit. Part order determines layout order. The first unit anchors stack and disassembly. Inspect proposes pairs by name and overlap. Explicit groups take precedence when planning with auto_pair.

| Status | Exit | Agent action |
| --- | --- | --- |
| ok | 0 | Inspect result before passing to a host |
| error | 2 | Read message and correct the request |
| blocked | 3 | Inspect result.blocked. No partial moves are returned |
| review | 4 | Inspect unassigned parts, reach warnings or weight issues |

## Rig contract

Use [lamp.json](../examples/lamp.json) as a complete request. Each leaf control owns one or more part IDs. The optional parent is another control ID. A fixed child follows its parent. Hinges take degrees and slides take scene units. Supply an axis and two limits containing zero for every movable control. Unspecified values default to zero. The planner rejects out-of-range poses.

All pivots and axes are in world space at rest. With column vectors, multiply `node.world_delta @ original_world_matrix` once per member. The parent delta is already included. Always sample from rest. To reuse the groups in a layout, pass `rig_result["groups"]` to `plan`. A layout does not enforce parent constraints between groups.

## Blender file workflow

Save a working file with the intended local static meshes selected. Use a trusted scene and an isolated process. The example rejects modifiers, shape keys, constraints, linked inputs and animated mesh objects. Use static parents. The capture records the file SHA-256 and selected bounds in name order.

```sh
blender -b --factory-startup --disable-autoexec source.blend --python-exit-code 1 -P examples/blender_agent.py -- capture evidence.json
python -c "import json; print(json.dumps(json.load(open('evidence.json'))['request']))" | python -m layout_tool
```

Copy evidence.json to proposal.json. Preserve source_sha256 and request.parts. Change request.op to rig and add request.controls and request.values. Review ownership, units, axes and limits with the artist. If a parametric source supplies stable part IDs and joint frames, map them to the captured objects before planning. A changed source requires fresh capture.

```sh
python -c "import json; print(json.dumps(json.load(open('proposal.json'))['request']))" | python -m layout_tool
blender -b --factory-startup --disable-autoexec source.blend --python-exit-code 1 -P examples/blender_agent.py -- preview proposal.json preview.blend
```

Open preview.blend. The new collection contains linked mesh copies and empty controls. Rotate a hinge on local Z or translate a slide on local Z. Blender preview supports hinge ranges within ±180°. The preview hides the selected originals in the copy. Mesh edits affect linked duplicates in that file. The source stays untouched. The script refuses an existing destination. File digests detect stale evidence, they are not authentication.

The standalone lamp test keys a round trip. The file workflow builds a pose with editable controls. For a new asset, check the rest pose and both limits, compare the evaluated world transforms, then check for intersections visually. A successful matrix test verifies transform math only.

## Motion and deformation checks

Use [clip.json](../examples/clip.json) for the clip format. Keys contain increasing integer frames and absolute values. Omitted controls reset to rest at each key. Repeat a held pose explicitly. Easing is smoothstep between keys by default, or linear. Each request supports up to 240 inclusive frames and 2,048 frame-control combinations. An empty members list is allowed for intermediate controls with children. Leaf controls need at least one part.

For a Blender animation preview, change the captured request to clip, provide controls and keys, and remove values. The same preview command keys the new control objects on every integer frame, verifies the mesh matrices, and saves a copy. Blender subframes, contact and physical reachability require separate checks. The host adapter expects preview frames between 0 and 1,048,574.

Use [reach.json](../examples/reach.json) for two-link positional IK. The pole is a point in world space. The solver returns the middle joint, end point, residual and warnings. For a collinear pole it can withhold the middle point. Reachability only describes the length interval. Joint limits and orientation are separate.

Use [skin.json](../examples/skin.json) for sparse skin rows. Each row maps a joint name to a weight. The default influence budget is four and the default sum tolerance is 0.0001. The checker reports up to five example indices per issue. A row can fail more than one check.

Run the sleeve test with `blender -b --factory-startup --python-exit-code 1 -P examples/blender_skin.py`. It exercises two bones, 336 vertices, a deliberately unweighted vertex, elbow positions and changes in a single center-ring diameter. This measurement is specific to the fixture.
