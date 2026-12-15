"""Optional Maya adapter. Importing this module does not touch the scene."""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from typing import Any

from .core import plan

Preview = dict[str, Any]


def preview(nodes: Sequence[str] | None = None, **options: Any) -> Preview:
    from maya import cmds

    if nodes is None:
        nodes = cmds.ls(selection=True, long=True) or []
    if not isinstance(nodes, (list, tuple)) or not nodes:
        raise ValueError("Select transform roots")
    boxes, identities = {}, {}
    for node in nodes:
        if not isinstance(node, str) or not node.startswith("|") or node in boxes:
            raise ValueError("Expected unique full DAG paths")
        if cmds.ls(node, long=True) != [node] or cmds.nodeType(node) != "transform":
            raise ValueError("Expected one transform at " + node)
        from maya.api.OpenMaya import MSelectionList

        selection = MSelectionList()
        selection.add(node)
        if selection.getDagPath(0).isInstanced():
            raise ValueError("Instanced transform " + node)
        if (
            cmds.referenceQuery(node, isNodeReferenced=True)
            or cmds.lockNode(node, q=True, lock=True)[0]
        ):
            raise ValueError("Referenced or locked root " + node)
        for channel in (".tx", ".ty", ".tz"):
            plug = node + channel
            if not cmds.getAttr(plug, settable=True) or cmds.connectionInfo(
                plug, isDestination=True
            ):
                raise ValueError("Cannot translate " + plug)
        identities[node] = cmds.ls(node, uuid=True)[0]
        boxes[node] = cmds.exactWorldBoundingBox(node)
    for node in boxes:
        parent = node.rpartition("|")[0]
        while parent:
            if parent in boxes:
                raise ValueError("Select either parent or child " + node)
            parent = parent.rpartition("|")[0]
    return dict(
        nodes=list(nodes),
        options=options,
        identities=identities,
        bounds=boxes,
        **plan(boxes, **options),
    )


def _keys(
    proposal: Preview, first: int, duration: int
) -> Iterator[tuple[str, int, float]]:
    """Use up to four linear keys per active channel for out, hold and reverse."""
    from maya import cmds

    if proposal["mode"] != "disassemble" or not proposal["steps"]:
        raise ValueError("Preview a complete disassembly first")
    if type(first) is not int or type(duration) is not int or duration < 1:
        raise ValueError("Use an integer start frame and positive step length")
    if any(n.count("|") != 1 for n in proposal["nodes"]):
        raise ValueError("Key baking supports world roots only")
    for node in proposal["nodes"]:
        offset = node + ".offsetParentMatrix"
        if cmds.listConnections(offset, source=True, destination=False):
            raise ValueError("Connected offset matrix on " + node)
        if tuple(cmds.getAttr(offset)) != (
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            1,
        ):
            raise ValueError("Bake requires identity offset matrices")
    count = len(proposal["steps"])
    for i, step in enumerate(proposal["steps"]):
        axis = step["axis"][-1].lower()
        d = step["delta"]["xyz".index(axis)]
        for name in step["members"]:
            plug = name + ".t" + axis
            base = cmds.getAttr(plug)
            for index, value in sorted(
                {
                    i: base,
                    i + 1: base + d,
                    2 * count - i - 1: base + d,
                    2 * count - i: base,
                }.items()
            ):
                yield plug, first + index * duration, value


def apply(
    proposal: Preview, *, bake_start: int | None = None, step_frames: int = 8
) -> Preview:
    """Revalidate before editing. Use only outside other undo chunks."""
    from maya import cmds

    fresh = preview(proposal["nodes"], **proposal["options"])
    if fresh != proposal:
        raise ValueError("Stale or modified proposal. Preview again")
    if fresh.get("blocked"):
        raise ValueError("Blocked extraction. Inspect blockers before applying")
    if not cmds.undoInfo(q=True, state=True):
        raise RuntimeError("Enable Maya undo first")
    changed = False
    try:
        cmds.undoInfo(openChunk=True, chunkName="ExplodeLayout")
        try:
            if bake_start is not None:
                for plug, frame, value in _keys(fresh, bake_start, step_frames):
                    if not cmds.setKeyframe(
                        plug,
                        time=frame,
                        value=value,
                        inTangentType="linear",
                        outTangentType="linear",
                    ):
                        raise RuntimeError("Failed to key " + plug)
                    changed = True
            else:
                for move in fresh["moves"]:
                    if any(move["delta"]):
                        cmds.move(
                            *move["delta"], move["name"], relative=True, worldSpace=True
                        )
                        changed = True
                for move in fresh["moves"]:
                    box = cmds.exactWorldBoundingBox(move["name"])
                    for i, value in enumerate(box):
                        expected = (
                            fresh["bounds"][move["name"]][i] + move["delta"][i % 3]
                        )
                        if not math.isclose(
                            value, expected, abs_tol=1e-6, rel_tol=1e-12
                        ):
                            raise RuntimeError("Unexpected transform " + move["name"])
        finally:
            cmds.undoInfo(closeChunk=True)
    except Exception:
        if changed and cmds.undoInfo(q=True, undoName=True) == "ExplodeLayout":
            cmds.undo()
        raise
    return fresh


def apply_grid_explode(
    x_spacing: float, y_spacing: float, z_spacing: float, columns: int, layers: int
) -> Preview:
    return apply(
        preview(
            spacing=[x_spacing, y_spacing, z_spacing], columns=columns, layers=layers
        )
    )


def apply_radial_explode(radius: float, axis: str = "X") -> Preview:
    return apply(preview(mode="radial", radius=radius, axis=axis))


def apply_spherical_explode(radius: float, distribution: int) -> Preview:
    return apply(preview(mode="spherical", radius=radius, limit=distribution))


def create_ui() -> None:
    import maya.cmds as c

    window = "explodeLayout"
    if c.window(window, exists=True):
        c.deleteUI(window)
    c.window(window, title="Layout Tool", sizeable=True)
    c.columnLayout(adjustableColumn=True, rowSpacing=6)
    menu = c.optionMenu(label="Layout", changeCommand=lambda *_: refresh())
    for name in ("Grid", "Radial", "Spherical", "Stack", "Disassemble"):
        c.menuItem(label=name)
    spacing = c.floatFieldGrp(
        label="Pitch XYZ", numberOfFields=3, value1=1, value2=1, value3=1
    )
    grid = c.intFieldGrp(
        label="Columns / layers", numberOfFields=2, value1=10, value2=1
    )
    axis = c.optionMenu(label="Axis")
    for name in ("X", "Y", "Z", "-X", "-Y", "-Z"):
        c.menuItem(label=name)
    radius = c.floatFieldGrp(label="Radius", value1=100)
    safe = c.checkBox(label="Expand for clearance", value=True)
    gap = c.floatFieldGrp(label="Minimum gap", value1=1)
    limit = c.intFieldGrp(label="Limit (0 = all)", value1=0)
    pair = c.checkBox(label="Pair overlapping HP / LP roots", value=False)
    frames = c.intFieldGrp(label="Frames per step", value1=8)
    output = c.scrollField(editable=False, height=140, wordWrap=False)
    pending: Preview | None = None

    def refresh() -> None:
        mode = c.optionMenu(menu, q=True, value=True)
        c.control(frames, edit=True, manage=mode == "Disassemble")
        c.control(bake, edit=True, manage=mode == "Disassemble")
        c.control(limit, edit=True, manage=mode != "Disassemble")
        for control, modes in (
            (spacing, ("Grid",)),
            (grid, ("Grid",)),
            (radius, ("Radial", "Spherical")),
            (axis, ("Stack", "Radial")),
            (safe, ("Grid", "Radial", "Spherical")),
        ):
            c.control(control, edit=True, manage=mode in modes)

    def run(commit: bool | str) -> None:
        nonlocal pending
        mode = c.optionMenu(menu, q=True, value=True).lower()
        opts = dict(mode=mode, limit=c.intFieldGrp(limit, q=True, value1=True))
        opts["auto_pair"] = c.checkBox(pair, q=True, value=True)
        if mode == "disassemble":
            opts["limit"] = 0
        if mode in ("stack", "disassemble") or c.checkBox(safe, q=True, value=True):
            opts["gap"] = c.floatFieldGrp(gap, q=True, value1=True)
        if mode == "grid":
            opts["spacing"] = c.floatFieldGrp(spacing, q=True, value=True)
            opts["columns"], opts["layers"] = c.intFieldGrp(grid, q=True, value=True)
        if mode in ("stack", "radial"):
            opts["axis"] = c.optionMenu(axis, q=True, value=True)
        if mode in ("radial", "spherical"):
            opts["radius"] = c.floatFieldGrp(radius, q=True, value1=True)
        try:
            if commit:
                if (
                    not pending
                    or pending["options"] != opts
                    or pending["nodes"] != c.ls(selection=True, long=True)
                ):
                    raise ValueError("Preview the current selection and settings first")
                if commit == "bake":
                    current = c.currentTime(q=True)
                    if not float(current).is_integer():
                        raise ValueError("Move to a whole frame before baking")
                    start = int(current)
                    duration = c.intFieldGrp(frames, q=True, value1=True)
                    if not 1 <= duration <= 120:
                        raise ValueError("Choose 1 to 120 frames per step")
                    apply(pending, bake_start=start, step_frames=duration)
                    message = "Round trip keyed through frame %d" % (
                        start + 2 * duration * len(pending["steps"])
                    )
                else:
                    apply(pending)
                    message = "Applied. Undo once to restore."
                pending = None
            else:
                pending = preview(**opts)
                lines = [
                    "%d placed, %d skipped"
                    % (len(pending["moves"]), pending["skipped"])
                ]
                if mode == "disassemble":
                    lines = ["Fixed: " + ", ".join(pending["core"])]
                    for root, reasons in pending["blocked"].items():
                        lines.append(
                            "Blocked %s by %s"
                            % (root, ", ".join(sorted(set(reasons.values()))))
                        )
                    for step in pending["steps"][:100]:
                        lines.append(step["axis"] + "  " + ", ".join(step["members"]))
                for a, b in pending["pairs"][:100]:
                    lines.append("Pair: %s + %s" % (a, b))
                for move in pending["moves"][:100]:
                    lines.append(
                        "%s  →  %.5g  %.5g  %.5g" % (move["name"], *move["target"])
                    )
                message = "\n".join(lines)
        except (ValueError, RuntimeError, OverflowError) as error:
            pending = None
            message = str(error)
            c.warning(message)
        c.scrollField(output, edit=True, text=message)

    c.button(label="Preview targets", command=lambda *_: run(False))
    c.button(label="Apply preview", command=lambda *_: run(True))
    bake = c.button(label="Bake out and back", command=lambda *_: run("bake"))
    refresh()
    c.showWindow(window)


if __name__ == "__main__":
    create_ui()
