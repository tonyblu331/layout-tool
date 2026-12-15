import copy
import json
import unittest
from pathlib import Path

from examples.level import measure
from layout_tool import gauge, review_clip
from layout_tool.cli import execute

ROOT = Path(__file__).parent / "examples"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.clip = execute(json.loads((ROOT / "clip.json").read_bytes()))["result"]
        owners = {k: c["id"] for c in self.clip["bind"]["nodes"] for k in c["members"]}
        self.observed = copy.deepcopy(
            {
                row["frame"]: {
                    k: copy.deepcopy(row["deltas"][v]) for k, v in owners.items()
                }
                for row in self.clip["frames"]
            }
        )
        self.bind = copy.deepcopy(self.observed[1])

    def test_middle(self):
        self.assertTrue(review_clip(self.clip, self.bind, self.observed)["passed"])
        self.observed[18]["keys"][0][3] += 0.125
        self.observed[19]["keys"][1][3] += 0.01
        report = review_clip(self.clip, self.bind, self.observed)
        self.assertFalse(report["passed"])
        self.assertEqual(report["failed"], 2)
        self.assertEqual(
            report["worst_frames"][0],
            dict(frame=18, control="tray", part="keys", error=0.125),
        )

    def test_bad_samples(self):
        for missing in [18, 1, 35]:
            with self.assertRaises(ValueError):
                review_clip(
                    self.clip,
                    self.bind,
                    {k: v for k, v in self.observed.items() if k != missing},
                )
        self.observed[10]["keys"][1][0] = float("nan")
        with self.assertRaises(ValueError):
            review_clip(self.clip, self.bind, self.observed)
        del self.observed[10]["keys"]
        with self.assertRaises(ValueError):
            review_clip(self.clip, self.bind, self.observed)

    def test_direction(self):
        a = dict(part="case", point=[0, 0, 0])
        b = dict(part="keys", point=[0, 0, 0])
        self.assertEqual(
            gauge(self.clip, a, b, direction=[0, 9, 0])["signed_distance"], -0.5
        )
        self.assertTrue(gauge(self.clip, a, b, direction=[0, 0, 1])["passed"])
        for axis in [[0, 0, 0], [0, float("inf"), 0]]:
            with self.assertRaises(ValueError):
                gauge(self.clip, a, b, direction=axis)

    def test_level(self):
        self.assertEqual(measure(30)["frame"], 25)
        self.assertEqual(measure(30)["failed_frames"], 45)
        self.assertTrue(measure(35)["passed"])

    def test_motor(self):
        from examples.motor import guide

        sample = json.loads((ROOT / "motor.json").read_bytes())
        self.assertEqual(sample, guide({r["id"]: r["bounds"] for r in sample["parts"]}))
        self.assertTrue(execute(sample)["result"]["returns_to_rest"])
