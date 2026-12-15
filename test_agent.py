import copy
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

from layout_tool import plan, rig
from layout_tool.cli import execute

ROOT = Path(__file__).parent
LAMP = json.loads((ROOT / "examples/lamp.json").read_text())
LAYOUT = json.loads((ROOT / "examples/layout.json").read_text())


def transform(m, p):
    return [sum(a * b for a, b in zip(row, [*p, 1])) for row in m[:3]]


class RigTests(unittest.TestCase):
    def setUp(self):
        self.parts = {p["id"]: p["bounds"] for p in LAMP["parts"]}
        self.controls = copy.deepcopy(LAMP["controls"])

    def test_rest_and_groups(self):
        proposal = rig(self.parts, self.controls[::-1])
        self.assertEqual(
            [n["id"] for n in proposal["nodes"]], ["stand", "lift", "tilt"]
        )
        for n in proposal["nodes"]:
            self.assertEqual(transform(n["world_delta"], [4, 5, 6]), [4, 5, 6])
        self.assertEqual(
            plan(self.parts, "grid", groups=proposal["groups"])["unit_count"], 3
        )

    def test_nested(self):
        result = rig(self.parts, self.controls, {"lift": 45, "tilt": 45})
        m = result["nodes"][2]["world_delta"]
        for p in [[2, 0, 2], [1, 1, 1], [3, 4, 5]]:
            expected = [p[0] - 2 + math.sqrt(2), p[1], p[2] + math.sqrt(2)]
            self.assertLess(math.dist(transform(m, p), expected), 1e-12)

    def test_slide(self):
        self.controls[2].update(kind="slide", axis=[3, 4, 0])
        n = rig(self.parts, self.controls, {"tilt": 5})["nodes"][2]
        self.assertEqual(transform(n["world_delta"], [1, 2, 3]), [4, 6, 3])

    def test_invalid(self):
        for change in [
            dict(id="stand"),
            dict(parent="tilt"),
            dict(parent="missing"),
            dict(axis=[0] * 3),
            dict(kind="ball"),
            dict(members=["arm", "base"]),
            dict(members=["missing"]),
            dict(limits=[5, 10]),
            dict(limits=[0, 0]),
            dict(limits=[0, math.inf]),
            dict(pivot=[2]),
            dict(typo=1),
        ]:
            controls = copy.deepcopy(self.controls)
            controls[1].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                rig(self.parts, controls)

    def test_bad_values(self):
        for values in [
            {"stand": 0},
            {"foo": 1},
            {"lift": 81},
            {"lift": True},
            {"lift": math.nan},
        ]:
            with self.assertRaises(ValueError):
                rig(self.parts, self.controls, values)


class WireTests(unittest.TestCase):
    def run_cli(self, raw, expected):
        proc = subprocess.run(
            [sys.executable, "-m", "layout_tool", "-"],
            input=raw,
            text=True,
            capture_output=True,
            cwd=ROOT,
        )
        self.assertEqual(proc.returncode, expected, proc.stderr)
        self.assertEqual(proc.stderr, "")
        return json.loads(proc.stdout)

    def test_determinism(self):
        one = self.run_cli(json.dumps(LAMP), 0)
        self.assertEqual(one, execute(LAMP))
        self.assertEqual(one, self.run_cli(json.dumps(LAMP, sort_keys=True), 0))

    def test_review(self):
        req = copy.deepcopy(LAMP)
        req["parts"].append({"id": "cable", "bounds": [0] * 6})
        self.assertEqual(
            self.run_cli(json.dumps(req), 4)["result"]["unassigned"], ["cable"]
        )

    def test_blocked(self):
        req = {
            "version": 1,
            "op": "sample",
            "parts": [
                {"id": "core", "bounds": [-1] * 3 + [1] * 3},
                {"id": "inside", "bounds": [-0.5] * 3 + [0.5] * 3},
            ],
            "progress": 0.3,
        }
        self.assertEqual(self.run_cli(json.dumps(req), 3)["result"]["moves"], [])
        req["parts"][1]["bounds"] = [1, 0, 0, 2, 1, 1]
        self.assertEqual(execute(req)["result"]["core"], [0, 0, 0])

    def test_validation(self):
        valid = json.dumps(LAYOUT)
        for raw in [
            '{"version": 1, "version": 1}',
            valid.replace("0.5", "NaN"),
            valid.replace("0.5", "1e999"),
            valid.replace("gap", "gpa"),
            valid.replace("cover_LP", "cover_HP"),
            valid.replace('"version": 1', '"version": true'),
        ]:
            self.assertEqual(self.run_cli(raw, 2)["status"], "error")

    def test_inspect(self):
        req = {"version": 1, "op": "inspect", "parts": LAYOUT["parts"]}
        self.assertEqual(
            execute(req)["result"]["suggested_pairs"], [["cover_HP", "cover_LP"]]
        )

    def test_schema(self):
        try:
            from jsonschema import Draft202012Validator
        except ImportError:
            self.skipTest("Install dev extras to check the JSON Schema")
        schema = json.loads((ROOT / "layout_tool/request.schema.json").read_text())
        Draft202012Validator.check_schema(schema)
        for request in [LAMP, LAYOUT]:
            Draft202012Validator(schema).validate(request)
