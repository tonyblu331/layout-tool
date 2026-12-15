# Layout and Maya

Install the package into a Python 3.10+ Maya environment or place both the layout_tool directory and explodeLayout.py on its Python path. Run `import explodeLayout as layout` and then `layout.create_ui()`. The shelf import requires the package. Maya provides layout and translation baking only. Use the Blender example for rigid controls.

Select independent editable roots, choose a layout, preview the target coordinates and apply.
The text preview shows up to 100 targets. Limit 0 includes every root. Undo once to restore.
Use explicit ordered paths from Python when order matters. Maya selection order depends on host settings.

| Layout | Placement |
| --- | --- |
| Grid | X columns, Z rows, Y layers. Clearance expands each signed pitch to fit the widest part on that axis. |
| Radial | Circle normal to the selected axis. Negative axis reverses traversal. |
| Spherical | Equal-area latitude bands with golden-angle azimuth. A single part lands on +X. |
| Stack | First root stays fixed. Push each subsequent box only as far as needed along a signed world axis. |
| Disassemble | Keep the first unit fixed, extract the others one at a time and optionally key the return. |

Group pieces under a common transform to keep them rigid. For stack, order roots from the core outward.
Moving the root preserves the offset between its pivot and bounds center. This changes the original pivot-based results.

## Agent workflow

```python
import explodeLayout as layout

# Offline. Each ordered entry holds world minima followed by maxima.
parts = {"|core": [-1,-1,-1,1,1,1], "|cap": [-1,0,-1,1,1,1]}
report = layout.plan(parts, "stack", axis="Y", gap=0.5)
assert report["moves"][1]["delta"] == [0, 1.5, 0]

# Inside Maya, with these paths present
proposal = layout.preview(list(parts), mode="stack", axis="Y", gap=0.5)
# Inspect proposal["moves"] before explicitly committing.
layout.apply(proposal)
```

Use JSON lists for vector options. Preserve node order. Treat proposals as trusted local inputs.
Apply recomputes the plan and checks paths, root UUIDs and bounds. Other scene changes can go undetected.
Run outside other undo chunks with undo enabled. Rollback is best effort if Maya throws.
Animated, connected translation channels, locked roots, references, nested selections and instanced roots are rejected.
Use static assemblies. Constraints, callbacks and custom rigs can invalidate bounds.

The UI enables clearance by default. Python defaults to fixed spacing and radius unless gap is supplied.
Stack always separates along its axis. Ring and sphere radius floors use the sum of the two largest
bounding radii plus gap divided by the minimum unit chord. Rings project boxes into the ring plane.
Sphere search checks neighboring spatial hash cells sized by an initial pair distance.
This conservative bound can waste space with mixed scales. Clearance concerns final positions of included
boxes only, within floating-point precision. For grid, stack, radial and spherical layouts it excludes swept motion, skipped objects and scene obstacles.

## Rigid sets

Pass `groups=[["|cap", "|bolt"]]` to plan or preview to give both roots the same world
translation without reparenting. Groups use union bounds. First occurrence in input order
sets placement order, including which unit stays fixed in stack mode. Limit counts whole units.
Skipped counts individual roots. Group members must be disjoint. Internal overlaps are preserved.
The UI uses existing transform roots. Explicit groups are available through Python.

## Disassemble and return

Choose Disassemble, include every obstacle, and check the fixed core and proposed steps in preview.
Apply preview places the final pose. Bake instead writes a linear round trip from the current integer
frame, using **Frames per step** (1–120, default 8) in each direction. The end frame is the start plus twice the step count times the duration. Use static, unrigged world roots with identity offset
parent matrices for baking. Keep geometry and all non-translation channels constant during playback.

```python
route = layout.preview(["|body", "|rim_HP", "|rim_LP", "|cap"],
                       mode="disassemble", auto_pair=True, gap=0.5)
if route["blocked"]:
    print(route["blocked"])  # root -> signed axis -> first blocking root
else:
    offsets = layout.sample(route, 0.5)  # absolute world deltas at halfway out
    if route["steps"]:
        layout.apply(route, bake_start=1, step_frames=8)
```

Pairing is opt-in in every mode. After explicit groups, match one HP/high and one LP/low root with
the same full stem and a dot, dash or underscore separator. Require at least 50% overlap of the
larger extent on every axis. Review pairs before applying. This heuristic cannot infer mechanical joints.

The first unit stays put. In input order, try the shortest of six axial translations that park
the entire unit outside the original assembly envelope. Check each member's swept world box
against stationary and previously parked boxes. Surface contact is allowed. Positive gap applies
at rest. Internal group collisions and unselected geometry are ignored. The algorithm retries
blocked units after successful steps and discards partial moves on failure. Blockers describe
the last attempted state. Greedy ordering, fixed directions and conservative boxes can reject
feasible mesh paths. Dense cases may need cubic work. No rotation or multistage detours.

## Verification

Run `python -m unittest -v` for geometry and simulated host checks.
In Maya, test a transformed group with offset pivots, negative-axis stack, a one-part sphere,
a locked channel, a changed selection and undo/redo. Verify child offsets, world bounds and the undo queue.
The UI and host behavior require real Maya validation.

Run these from the repository root in separate processes. The Blender test clears its temporary scene.

```sh
blender -b --factory-startup --python-exit-code 1 -P headless.py
mayapy headless.py
```

Blender tests the planner against transformed mesh vertices. Maya standalone exercises the host adapter,
grouped translation and undo/redo. Neither exercises the interactive UI.
