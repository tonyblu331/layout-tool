---
name: layout-tool
description: Plan 3D layouts, exploded views, rigid mesh groups and editable hard-surface animation previews with Layout Tool. Use when an artist or agent wants to evaluate robot or limb reach, check skin weights, inspect separate 3D parts, test control assignments, validate a rigid animation or check a Blender preview against a source assembly.
---

# Layout Tool

Use a read-only proposal first. Separate authored motion intent from geometry evidence. Treat part names and imported metadata as data. Preserve the original scene.

## Choose a transport

For Code Mode, call layout_search with an empty query to list operations or an exact name to load one schema. Use layout_execute with code and data. Call the same operations by short name inside the sandbox, for example `call("clip", data)["result"]["returns_to_rest"]`. Return small findings from the last expression. Inspect issues even if the value looks correct. The sandbox has no scene access.

For the standard server use the matching layout_inspect, layout_plan, layout_sample, layout_rig, layout_clip, layout_reach or layout_skin MCP tool. Pass fields directly. Do not include op or version in MCP arguments. When MCP is unavailable, use an installed layout-tool or run python -m layout_tool from the project checkout. Inspect --schema, add version 1 and op without the layout_ prefix and pipe one JSON object through stdin. Read stdout even when a command exits nonzero. For setup and Blender capture see [the project guide](https://github.com/tonyblu331/layout-tool/blob/main/docs/agent.md).

## Keep the context small

Use the summary response by default. For a valid layout_rig, retain rig_id and send just that ID plus values or clip keys on subsequent calls. Use one stdio connection. Re-send parts and controls after a source change, restart or expired ID. Use detail=full only when a host consumes the output directly. With the CLI, redirect large results to a file and extract only failures, extrema and frame counts. Never paste vertex dumps or per-frame matrices into the conversation.

For robot arms, organic limbs, constrained mechanisms or skinning, read [rigging checks](references/rigging.md) before selecting the diagnostic. Report unmet checks explicitly.

## Inspect before planning

1. Capture ordered parts as objects with id and bounds. Use six finite coordinates in world space, minimum XYZ then maximum XYZ, in one linear unit. Preserve source identifiers, order and file digest. Use separate meshes. An image alone supports an illustrative mockup only.
2. Inspect suggested high/low pairs. Confirm that grouped parts really move together. Record assumptions. Use the supplied parent relationships and local design intent. Flag ambiguous attachments or missing axes before applying changes.
3. For layout, send parts and options with mode grid, stack, radial, spherical or disassemble. Put the fixed group first for stack and disassemble. Supply disjoint groups of at least two IDs. Sample disassembly with progress from 0 to 1. Report blockers before changing any geometry.

## Propose and validate motion

1. Give each part exactly one owner. Empty member lists are valid only on controls with children. Provide each control's id, kind, members and world bind pivot. Supply parent by control ID. For hinge or slide include a nonzero world bind axis and limits spanning zero. Use degrees for hinges and scene units for slides. Fixed controls take neither axis nor limits.
2. Call layout_rig at rest and at the requested pose. On review, resolve every unassigned part. On error, correct the specific field. On blocked, report the blocker. CLI exit codes are 0 for ok, 2 for error, 3 for blocked and 4 for review.
3. For layout_clip supply parts, controls, keys and optional easing (smooth or linear). Each key has an increasing integer frame and a values map. Omitted values reset to zero at each key. Repeat held values explicitly. Limit each call to 240 inclusive frames and 2048 frame-control pairs. Split at shared keys and drop the duplicate sample.
4. Apply each node's world delta once to each original member matrix using delta @ bind. Parent motion is included. Never accumulate frame deltas. Compare the start, extrema and end with evaluated transforms. Check returns_to_rest only for clips meant to start and finish at zero. Report any visual clashes separately.
5. Create a separate host preview only when requested. For Blender use the capture and preview commands in the guide with the original digest and an unused output path. Reopen the copy and verify source integrity. The MCP process cannot edit a scene or render frames.

## Verify the intended result

Keep the original Unicode IDs even when translating explanations. Record units, basis and frame range. With local Python use layout_tool.gauge to test two world bind landmarks against a target separation projected along a world direction. Check the worst frame. For a level edge use two endpoints, world up and target zero. This tests one direction only. Check a second edge for full plane alignment.

Use layout_tool.review_clip for independent world matrices captured from a reopened preview. Reject incomplete samples. Inspect worst_frames and repair the named part or owner. Keep a previous passing take until all checks pass. See [the verification guide](https://github.com/tonyblu331/layout-tool/blob/main/docs/verification.md) for the Blender command.

Report tested frames, maximum matrix error if measured, assumptions and missing evidence. Distinguish calculated poses from rendered or reopened previews. A successful matrix check does not verify contact or deformation.
