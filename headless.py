"""Integration smoke tests. Run inside background Blender or Maya standalone."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explodeLayout as layout


def blender():
    import bpy
    from mathutils import Matrix

    def bounds(obj):
        points = [obj.matrix_world @ v.co for v in obj.data.vertices]
        return [f(axis) for f in (min, max) for axis in zip(*points)]

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    bpy.ops.object.empty_add()
    parent = bpy.context.object
    parent.rotation_euler.z = .52
    parent.scale = (1.5, .8, 1)
    objects = {}
    for i in range(12):
        bpy.ops.mesh.primitive_cube_add(size=1)
        obj = bpy.context.object
        obj.parent = parent
        obj.location = (i % 3, i // 3, .1 * i)
        obj.data.transform(Matrix.Translation((.33, -.12, .8)))
        obj.rotation_euler.y = i * .15
        obj.scale = (1, .2 + i / 10, 3)
        objects[obj.name] = obj
    bpy.context.view_layer.update()
    initial = {name: obj.matrix_world.copy() for name, obj in objects.items()}
    boxes = {name: bounds(obj) for name, obj in objects.items()}
    pair = list(objects)[1:3]
    for mode in ("grid", "radial", "spherical", "stack"):
        for axis in ("X", "-Y", "Z"):
            result = layout.plan(boxes, mode, gap=.5, axis=axis, groups=[pair], radius=0)
            for m in result["moves"]:
                objects[m["name"]].matrix_world = Matrix.Translation(m["delta"]) @ initial[m["name"]]
            bpy.context.view_layer.update()
            actual = {name: bounds(obj) for name, obj in objects.items()}
            for m in result["moves"]:
                name = m["name"]
                expected = [a+d for a, d in zip(boxes[name], m["delta"]*2)]
                assert math.dist(expected, actual[name]) < 1e-4, (mode, axis, name)
            for i, a in enumerate(objects):
                for b in list(objects)[:i]:
                    if {a, b} == set(pair):
                        continue
                    u, v = actual[a], actual[b]
                    gaps = [max(0, u[j]-v[j+3], v[j]-u[j+3]) for j in range(3)]
                    assert math.hypot(*gaps) >= .5-1e-4, (mode, axis, a, b)
            assert result["moves"][1]["delta"] == result["moves"][2]["delta"]
    print("PASS Blender: 12 layouts, 144 mesh bounds, 780 inter-unit distances")


    # A real keyed round trip with an outside cap obstructing a direct exit.
    for obj in objects.values():
        bpy.data.objects.remove(obj, do_unlink=True)
    assembly = {}
    for name, x in (("core", 0), ("rim_HP", 2), ("rim_LP", 2), ("cap", 4)):
        bpy.ops.mesh.primitive_cube_add(size=2, location=(x, 0, 0))
        obj = bpy.context.object
        obj.name = name
        assembly[name] = obj
    bpy.context.view_layer.update()
    source = {n: bounds(obj) for n, obj in assembly.items()}
    route = layout.plan(source, "disassemble", auto_pair=True, gap=.5)
    assert len(route["steps"]) == 2 and not route["blocked"]
    scene = bpy.context.scene
    starts = {n: obj.location.copy() for n, obj in assembly.items()}
    from mathutils import Vector
    for frame in range(0, 33, 8):
        pose = layout.sample(route, 1-abs(frame-16)/16)
        for n, obj in assembly.items():
            obj.location = starts[n] + Vector(pose[n])
            obj.keyframe_insert(data_path="location", frame=frame)
    for obj in assembly.values():
        animation = obj.animation_data
        if bpy.app.version >= (5, 0, 0):
            from bpy_extras.anim_utils import action_get_channelbag_for_slot

            bag = action_get_channelbag_for_slot(animation.action, animation.action_slot)
            curves = bag.fcurves
        else:
            curves = animation.action.fcurves
        assert len(curves) == 3
        for curve in curves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
    for frame in range(33):
        scene.frame_set(frame)
        pose = layout.sample(route, 1-abs(frame-16)/16)
        for n, obj in assembly.items():
            expected = [x+d for x,d in zip(source[n], pose[n]*2)]
            assert math.dist(bounds(obj), expected) < 1e-5
    print("PASS Blender: 33 frames, paired extraction and return")


def maya():
    import maya.standalone as host
    host.initialize(name="python")
    try:
        import maya.cmds as c
        c.undoInfo(state=True)
        nodes = [c.ls(c.polyCube(name=n)[0], long=True)[0] for n in ("core", "cap", "bolt")]
        c.move(.5, 0, 0, nodes[2], relative=True)
        c.xform(nodes[1], pivots=(.4, .3, 0))
        proposal = layout.preview(nodes, mode="stack", groups=[nodes[1:]], axis="-Y", gap=1)
        layout.apply(proposal)
        for node in nodes[1:]:
            assert math.isclose(c.getAttr(node + ".ty"), -2)
        c.undo()
        assert [c.exactWorldBoundingBox(n) for n in nodes] == list(proposal["bounds"].values())
        c.redo()
        assert math.isclose(c.getAttr(nodes[1] + ".ty"), -2)
        c.undo()
        route = layout.preview(nodes, mode="disassemble", groups=[nodes[1:]])
        # The original cubes overlap, so extraction must refuse them.
        assert route["blocked"]
        for n in nodes[1:]:
            c.move(2, 0, 0, n, relative=True)
        route = layout.preview(nodes, mode="disassemble", groups=[nodes[1:]])
        layout.apply(route, bake_start=1)
        for f, t in ((1,0), (9,1), (17,0)):
            c.currentTime(f)
            for n, delta in layout.sample(route,t).items():
                expected = [x+d for x,d in zip(route["bounds"][n], delta*2)]
                assert math.dist(c.exactWorldBoundingBox(n), expected) < 1e-5
        print("PASS Maya standalone: grouped apply, undo, redo")
    finally:
        host.uninitialize()


if __name__ == "__main__":
    if "bpy" in sys.modules or "blender" in os.path.basename(sys.executable).lower():
        blender()
    else:
        maya()
