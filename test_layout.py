import itertools
import json
import math
import random
import sys
import unittest
from unittest.mock import Mock, patch

from explodeLayout import apply, plan, preview


class Geometry(unittest.TestCase):
    def setUp(self):
        self.parts = {"|a": [-1]*3 + [1]*3, "|b": [-2]*3 + [2]*3}

    def test_single_and_limit(self):
        result = plan(self.parts, "spherical", limit=1, radius=4)
        self.assertEqual(result["moves"][0]["target"], [4, 0, 0])
        self.assertEqual(result["skipped"], 1)

    def test_invalid(self):
        for opts in [dict(columns=0), dict(layers=-1), dict(limit=True),
                     dict(radius=math.nan), dict(gap=-1), dict(axis="XY"),
                     dict(spacing=[0, 0, math.inf]), dict(mode="guess")]:
            with self.assertRaises(ValueError):
                plan(self.parts, **opts)
        with self.assertRaises(ValueError):
            plan({"a": [1]*3 + [0]*3})

    def test_stack(self):
        self.parts["|c"] = [10, 0, -21, 12, 2, -19]
        result = plan(self.parts, "stack", axis="-Z", gap=.5)
        self.assertEqual([m["delta"] for m in result["moves"]],
                         [[0]*3, [0, 0, -3.5], [0]*3])

    def test_grid_layers(self):
        parts = {str(i): [0]*6 for i in range(7)}
        moves = plan(parts, columns=2, layers=2, spacing=[-1, 3, 2])["moves"]
        self.assertEqual(moves[3]["target"], [-1, 0, 2])
        self.assertEqual(moves[6]["target"], [0, 3, 2])

    def test_gap_against_pairwise_oracle(self):
        rng = random.Random(42)
        for n in [2, 3, 19, 127]:
            parts = {str(i): [0]*3 + [rng.random()*10 for _ in range(3)] for i in range(n)}
            for mode in ("radial", "spherical", "grid", "stack"):
                for axis in ("X", "-Y", "Z"):
                    result = plan(parts, mode, axis=axis, radius=0, gap=.75)
                    self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
                    if "radius" in result:
                        for m in result["moves"]:
                            self.assertAlmostEqual(math.hypot(*m["target"]), result["radius"])
                    for a, b in itertools.combinations(result["moves"], 2):
                        gaps = [max(0, abs(x-y) - (s+t)/2) for x, y, s, t in
                                zip(a["target"], b["target"], parts[a["name"]][3:], parts[b["name"]][3:])]
                        self.assertGreaterEqual(math.hypot(*gaps), .75 - 1e-10)


class Host(unittest.TestCase):
    def setUp(self):
        maya = Mock()
        c = self.c = maya.cmds
        api = Mock()
        api.MSelectionList.return_value.getDagPath.return_value.isInstanced.return_value = False
        self.api = api
        modules = patch.dict(sys.modules, {"maya": maya, "maya.cmds": c, "maya.api": Mock(),
                                           "maya.api.OpenMaya": api})
        modules.start()
        self.addCleanup(modules.stop)
        c.ls.side_effect = lambda node, **kw: [node]
        c.nodeType.return_value = "transform"
        c.referenceQuery.return_value = c.connectionInfo.return_value = False
        c.lockNode.return_value = [False]
        c.getAttr.return_value = True
        c.undoInfo.return_value = "ExplodeLayout"
        self.boxes = {n: [0]*3 + [2]*3 for n in ("|a", "|b", "|a|b")}
        c.exactWorldBoundingBox.side_effect = self.boxes.__getitem__
        self.nodes = ["|a", "|b"]

    def test_reject(self):
        for nodes in [["|a", "|a|b"], ["|a", "|a"], ["a"]]:
            with self.assertRaises(ValueError):
                preview(nodes)
        self.c.connectionInfo.return_value = True
        with self.assertRaises(ValueError):
            preview(self.nodes)
        self.c.move.assert_not_called()

    def test_stale(self):
        p = preview(self.nodes)
        self.boxes["|a"] = [0]*6
        with self.assertRaises(ValueError):
            apply(p)
        self.c.move.assert_not_called()

    def test_failure(self):
        self.c.move.side_effect = [None, RuntimeError("failed")]
        with self.assertRaises(RuntimeError):
            apply(preview(self.nodes))
        self.c.undo.assert_called_once()

    def test_success(self):
        def translate(x, y, z, node, **kwargs):
            self.boxes[node] = [v+d for v, d in zip(self.boxes[node], [x,y,z]*2)]
        self.c.move.side_effect = translate
        apply(json.loads(json.dumps(preview(self.nodes))))
        self.assertEqual(self.boxes["|b"], [0,-1,-1,2,1,1])
        self.c.undo.assert_not_called()

    def test_replaced_root(self):
        proposal = preview(self.nodes)
        self.c.ls.side_effect = lambda node, **kw: ["replacement" if kw.get("uuid") else node]
        with self.assertRaises(ValueError):
            apply(proposal)
        self.c.move.assert_not_called()


    def test_maya_shelf_timing(self):
        from explodeLayout import create_ui
        c = self.c
        c.optionMenu.side_effect = lambda *a, **kw: "Disassemble"
        c.intFieldGrp.side_effect = lambda *a, **kw: kw.get("label") or (
            duration if a[0] == "Frames per step" else 0)
        c.checkBox.return_value = False
        c.floatFieldGrp.return_value = 0.5
        c.ls.side_effect = lambda node=None, **kw: self.nodes if node is None else [node]
        self.boxes["|b"] = [2,0,0,4,2,2]
        create_ui()
        buttons = {b.kwargs["label"]: b.kwargs["command"] for b in c.button.call_args_list}
        with patch("layout_tool.maya.apply") as write:
            for start, duration in [(1.5, 8), (1, 0), (1, 121), (10, 5)]:
                c.currentTime.return_value = start
                buttons["Preview targets"]()
                buttons["Bake out and back"]()
                if start != 10:
                    write.assert_not_called()
            write.assert_called_once()
            self.assertEqual(write.call_args.kwargs, dict(bake_start=10, step_frames=5))
            self.assertEqual(c.scrollField.call_args.kwargs["text"], "Round trip keyed through frame 20")

    def test_bake(self):
        self.boxes["|b"] = [2,0,0,4,2,2]
        self.c.getAttr.side_effect = lambda plug, **kw: (self.c.xform.return_value if plug.endswith("Matrix") else True if kw else 0.0)
        self.c.setKeyframe.return_value = 1
        self.c.listConnections.return_value = []
        self.c.xform.return_value = [1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
        p = preview(self.nodes, mode="disassemble")
        apply(p, bake_start=10, step_frames=5)
        self.assertEqual([(call.kwargs["time"],call.kwargs["value"])
                          for call in self.c.setKeyframe.call_args_list], [(10,0),(15,3),(20,0)])
        self.c.move.assert_not_called()


class Assembly(unittest.TestCase):
    def test_nearest_against_exhaustive(self):
        from explodeLayout import _nearest
        rng = random.Random(7)
        for n in (2, 3, 8, 27, 155, 513):
            points = [tuple(rng.uniform(-1, 1) for _ in range(3)) for _ in range(n)]
            expected = min(math.dist(a, b) for a, b in itertools.combinations(points, 2))
            self.assertEqual(_nearest(points), expected)

    def test_rigid_limit(self):
        parts = {str(i): [i,0,0,i+1,1,1] for i in range(5)}
        result = plan(parts, "stack", groups=[["3","1"]], limit=2, gap=1)
        self.assertEqual(result["unit_count"], 2)
        self.assertEqual(result["skipped"], 2)
        self.assertEqual([m["name"] for m in result["moves"]], ["0","1","3"])
        self.assertEqual([m["delta"][0] for m in result["moves"]], [0,1,1])

    def test_bad_groups(self):
        for groups in [[["a"]], [["a","b"],["b","c"]], [["z","a"]], [["a","a"]]]:
            with self.assertRaises(ValueError):
                plan({n: [0]*6 for n in "abc"}, groups=groups)

    def test_projected_radius(self):
        parts = {"a": [0,0,0,1000,3,4], "b": [0,0,0,1000,6,8]}
        result = plan(parts, "radial", axis="X", radius=0, gap=.5)
        self.assertAlmostEqual(result["radius"], 4)


class Disassembly(unittest.TestCase):
    def setUp(self):
        self.parts = {"core": [-1]*3+[1]*3, "rim_HP": [1,-1,-1,2,1,1],
                      "rim_low": [1,-.9,-.9,2,.9,.9], "cap": [2,-1,-1,3,1,1]}

    def test_pair_and_sweep(self):
        from explodeLayout import sample
        p = plan(self.parts, "disassemble", auto_pair=True)
        self.assertEqual(p["pairs"], [["rim_HP","rim_low"]])
        self.assertFalse(p["blocked"])
        self.assertEqual(len(p["steps"]), 2)
        self.assertNotEqual(p["steps"][0]["axis"], "X")  # would pass through cap
        for i in range(101):
            offsets = sample(p, i/100)
            self.assertEqual(offsets["rim_HP"], offsets["rim_low"])
            self.assertEqual(offsets["core"], [0]*3)
            boxes = {n: [v+d for v,d in zip(b, offsets[n]*2)] for n,b in self.parts.items()}
            for a,b in itertools.combinations(boxes,2):
                if {a,b} == {"rim_HP","rim_low"}:
                    continue
                u,v = boxes[a], boxes[b]
                self.assertTrue(any(u[j+3] <= v[j] or v[j+3] <= u[j] for j in range(3)))
        self.assertEqual(sample(p,1), {m["name"]:m["delta"] for m in p["moves"]})

    def test_no_partial_plan(self):
        from explodeLayout import sample
        p = plan({"core":[-2]*3+[2]*3, "free":[3]*3+[4]*3,
                  "inside":[-1]*3+[1]*3}, "disassemble")
        self.assertEqual(len(p["blocked"]["inside"]),6)
        self.assertEqual((p["steps"],p["moves"]),([],[]))
        with self.assertRaises(ValueError):
            sample(p,.5)

    def test_ambiguous(self):
        from explodeLayout import recognize
        self.parts["rim_lp"] = self.parts["rim_low"]
        self.assertFalse(recognize(self.parts))
        with self.assertRaises(ValueError):
            plan(self.parts, "disassemble", limit=1)

    def test_cage(self):
        parts = {"center":[0]*3+[1]*3}
        for k in range(3):
            for sign in (-1,1):
                b = [-2]*3+[3]*3
                b[k], b[k+3] = (1,2) if sign > 0 else (-1,0)
                parts[str((k,sign))] = b
        walls = list(parts)[1:]
        boxes = {n:parts[n] for n in walls+["center"]}
        p = plan(boxes, "disassemble", groups=[walls])
        self.assertEqual(set(p["blocked"]["center"].values()),set(walls))
