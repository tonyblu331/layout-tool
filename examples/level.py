"""A level shade is a stronger requirement than reaching a valid end pose."""

import json
from pathlib import Path

from layout_tool import clip, gauge


def measure(tilt: float):
    lamp = json.loads(Path(__file__).with_name("lamp.json").read_bytes())
    parts = {p["id"]: p["bounds"] for p in lamp["parts"]}
    controls = lamp["controls"]
    controls[-1]["id"] = "傾き"
    parts["difusor"] = parts.pop("diffuser")
    controls[-1]["members"] = ["shade", "difusor"]
    motion = clip(
        parts,
        controls,
        [
            {"frame": 1, "values": {}},
            {"frame": 25, "values": {"lift": 35, "傾き": tilt}},
            {"frame": 49, "values": {}},
        ],
    )
    return gauge(
        motion,
        {"part": "difusor", "point": [1.68, 0, 1.46]},
        {"part": "difusor", "point": [2.32, 0, 1.46]},
        direction=[0, 0, 1],
        target=0,
        tolerance=0.001,
    )


if __name__ == "__main__":
    for degrees in (30, 35):
        print(degrees, measure(degrees))
