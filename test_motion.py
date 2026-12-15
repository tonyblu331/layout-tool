import copy
import json
import math
import random
import sys
import unittest
from pathlib import Path

from layout_tool import audit_skin, reach
from layout_tool.cli import execute

ROOT = Path(__file__).parent
CLIP = json.loads((ROOT / "examples/clip.json").read_text())


class MotionTests(unittest.TestCase):
    def test_hold_at_fractional_limit(self):
        req = copy.deepcopy(CLIP)
        req["controls"][-1]["limits"] = [0, 0.34]
        req["keys"] = [{"frame": f, "values": {"tray": 0.34}} for f in (1, 8)]
        rows = execute(req)["result"]["frames"]
        self.assertTrue(all(row["values"]["tray"] == 0.34 for row in rows))

    def test_rest_hold_and_limits(self):
        src = copy.deepcopy(CLIP)
        rows = execute(src)["result"]
        self.assertEqual(len(rows["frames"]), 35)
        self.assertTrue(rows["returns_to_rest"])
        self.assertEqual(rows["frames"][17]["values"], {"lid": 105, "tray": 0.5})
        self.assertEqual(rows["frames"][13]["deltas"]["tray"][1][3], -0.25)
        self.assertEqual(rows["frames"][-1]["deltas"], rows["frames"][0]["deltas"])
        self.assertEqual(src, CLIP)
        src["keys"][1]["values"]["lid"] = 116
        with self.assertRaises(ValueError):
            execute(src)

    def test_virtual_control(self):
        src = copy.deepcopy(CLIP)
        src["controls"][0]["members"] = []
        src["controls"][1]["members"].append("case")
        self.assertEqual(execute(src)["status"], "ok")
        src["controls"][-1]["members"] = []
        with self.assertRaisesRegex(ValueError, "Empty control"):
            execute(src)

    def test_bad_clips(self):
        for f in [True, 0, 26, 241]:
            src = copy.deepcopy(CLIP)
            src["keys"][-1]["frame"] = f
            with self.assertRaises(ValueError):
                execute(src)

    def test_skin(self):
        rows = [
            {},
            {"arm": 0.6},
            {"other": 1},
            {"arm": 1.2, "tip": -0.2},
            {"arm": 0.4, "tip": 0.6},
        ]
        report = audit_skin(["arm", "tip"], rows, max_influences=1)
        self.assertEqual(report["failed"], 5)
        self.assertEqual(
            report["counts"],
            {
                "sum": 2,
                "unknown_joint": 1,
                "negative": 1,
                "influence_cap": 1,
                "unweighted": 1,
            },
        )
        self.assertEqual(
            audit_skin(["a"], [{}] * 300)["examples"]["unweighted"], list(range(5))
        )
        with self.assertRaises(ValueError):
            audit_skin(["a"], [{"a": math.nan}])

    def test_reach(self):
        rng = random.Random(7)
        for _ in range(500):
            a, b = rng.uniform(0.1, 9), rng.uniform(0.1, 9)
            d = rng.uniform(abs(a - b) + 0.0001, a + b - 0.0001)
            result = reach([1, 2, 0], [1 + d, 2, 0], [1, 3, 1], [a, b])
            self.assertFalse(result["warnings"])
            self.assertAlmostEqual(math.dist(result["middle"], [1, 2, 0]), a)
            self.assertAlmostEqual(math.dist(result["middle"], result["end"]), b)
            self.assertGreater(result["middle"][2], 0)
        self.assertEqual(
            reach([0] * 3, [1, 0, 0], [2, 0, 0], [1, 1])["warnings"], ["ambiguous_pole"]
        )
        self.assertEqual(
            reach([0] * 3, [0] * 3, [0, 1, 0], [2, 1])["warnings"],
            ["outside_reach", "target_at_root"],
        )
        self.assertEqual(reach([0] * 3, [6, 0, 0], [0, 1, 0], [2, 1])["residual"], 3)
        self.assertEqual(
            reach([0] * 3, [0.5, 0, 0], [0, 1, 0], [2, 1])["end"], [1, 0, 0]
        )

    def test_schema_examples(self):
        try:
            from jsonschema import Draft202012Validator
        except ImportError:
            self.skipTest("Optional validator")
        validator = Draft202012Validator(
            json.loads((ROOT / "layout_tool/request.schema.json").read_text())
        )
        for f in (ROOT / "examples").glob("*.json"):
            req = json.loads(f.read_text())
            validator.validate(req)
            self.assertEqual(execute(req)["status"], "ok")


try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:
    ClientSession = None


@unittest.skipIf(ClientSession is None, "Install MCP extra")
class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "layout_tool.mcp_server"]
        )
        async with (
            stdio_client(params) as (reader, writer),
            ClientSession(reader, writer) as session,
        ):
            await session.initialize()
            tools = (await session.list_tools()).tools
            self.assertEqual(len(tools), 7)
            for t in tools:
                self.assertTrue(t.annotations.readOnlyHint)
            for op, file in [
                ("reach", "reach"),
                ("skin", "skin"),
                ("plan", "layout"),
                ("inspect", "layout"),
                ("sample", "layout"),
                ("rig", "lamp"),
            ]:
                d = json.loads((ROOT / f"examples/{file}.json").read_text())
                del d["version"], d["op"]
                if op in ("inspect", "sample"):
                    del d["options"]
                if op == "sample":
                    d.update(progress=0.5, options={"auto_pair": True})
                resp = await session.call_tool("layout_" + op, d)
                self.assertFalse(resp.isError, resp.content)
                self.assertEqual(resp.structuredContent["status"], "ok")
            spec = {k: CLIP[k] for k in ("parts", "controls")}
            rid = (await session.call_tool("layout_rig", spec)).structuredContent[
                "rig_id"
            ]
            clip = {"rig_id": rid, "keys": CLIP["keys"]}
            small = (await session.call_tool("layout_clip", clip)).structuredContent
            self.assertEqual(small["result"]["frames"], 35)
            self.assertNotIn("deltas", json.dumps(small))
            full = (
                await session.call_tool("layout_clip", dict(clip, detail="full"))
            ).structuredContent
            self.assertEqual(full["result"], execute(CLIP)["result"])
            for args in [
                dict(clip, rig_id="expired"),
                dict(clip, **spec),
                dict(clip, typo=True),
                dict(clip, keys=[]),
            ]:
                self.assertTrue((await session.call_tool("layout_clip", args)).isError)
            self.assertTrue(
                (
                    await session.call_tool(
                        "layout_rig", dict(rig_id=rid, values={"tray": 999})
                    )
                ).isError
            )
            self.assertFalse(
                (await session.call_tool("layout_rig", dict(rig_id=rid))).isError
            )
