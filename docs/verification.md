# Verify a rigid take

Ask three separate questions. Does every part have a valid owner? Does the motion meet the brief? Did the host save what the planner computed?

## Test the motion you actually want

The lamp has two hinges. The first lifts the arm by 35°. The second turns on the opposite axis. Both takes below start and end at rest, respect limits and assign every mesh to one control.

| Compensation | Frames outside tolerance | Peak height difference | Verdict |
| --- | ---: | ---: | --- |
| 30° | 45 of 49 | 0.05578 at frame 25 | Tilted |
| 35° | 0 of 49 | 0 | Level along the measured edge |

Run `python examples/level.py` after installation. The [test](../examples/level.py) uses two points on the diffuser, 0.64 scene units apart. It preserves the Spanish mesh ID and Japanese control ID. The numbers describe the sampled Python clips. The rendered lamp uses the corrected angles.

```python
from layout_tool import gauge

check = gauge(
    motion,
    {"part": "difusor", "point": [1.68, 0, 1.46]},
    {"part": "difusor", "point": [2.32, 0, 1.46]},
    direction=[0, 0, 1], target=0, tolerance=0.001,
)
```

Use world points at bind time. For every frame, transform each point by its owner's composed delta. Subtract the start from the end and project onto the normalized world direction. Compare that signed distance with the target in scene units. The report records peak absolute deviation, its earliest frame and the number of failed frames.

One pair checks one direction. Use a second nonparallel edge to check a plane. For a camera carriage, measure cross-track drift relative to a fixed marker. For a stage lift, compare opposite corners throughout the cue. The caller supplies the points, units and tolerance. The tool cannot tell whether a point lies on a mesh.

## Reopen the file

From the checkout, run a fresh Blender process for each named scene.

```sh
blender -b demos/scenes/motor.blend --disable-autoexec --python-exit-code 1 -P examples/blender_review.py -- examples/motor.json
blender -b demos/scenes/synth.blend --disable-autoexec --python-exit-code 1 -P examples/blender_review.py -- examples/synth.json
```

| Blender 4.3.2 | Parts × frames | Checks | Largest absolute entry error |
| --- | ---: | ---: | ---: |
| Motor | 17 × 121 | 2,057 | 3.03 × 10⁻⁷ |
| Synth | 6 × 76 | 456 | 2.93 × 10⁻⁷ |

Each check compares all 16 entries of the evaluated world matrix against `world_delta @ bind`. Tolerance is 0.00001 per entry. A translation entry has scene units. Rotation entries are dimensionless. These are numerical agreement tests, with no claim about physical fit, clearance, vertex deformation or subframe motion.

The [Blender reader](../examples/blender_review.py) expects linked mesh copies named `LT.<part>` and static original meshes named by part ID. Use unique names that fit Blender's name limit. It checks the bind matrices in the reopened scene. Retain the original capture digest separately to detect changes to the source. For other hosts, call `review_clip(proposal, bind, observed)` with row-major 4×4 world matrices, indexed by part for bind and by integer frame then part for observations.

Missing samples and nonfinite entries raise an error. Failed comparisons return up to five worst frames and the largest offending part and control in each. Preserve the last passing file and rerun all checks after a correction. Run `python -m unittest test_review -v` to see a deliberate offset on the keys at frame 18 caught between two good endpoints.

## Where the checks come from

| Reference | What to apply |
| --- | --- |
| [Houdini KineFX Rig Doctor, 日本語](https://www.sidefx.com/ja/docs/houdini/nodes/sop/kinefx--rigdoctor.html) and [APEX joint data](https://www.sidefx.com/docs/houdini/nodes/apex/skel--JointData.html) | Keep joint identity, hierarchy and rest space explicit. Revalidate after a topology change. |
| [ROS tf2](https://docs.ros.org/en/rolling/Concepts/Intermediate/About-Tf2.html) | Compare points in one frame of reference at the same time sample. |
| [Mitutoyo, 幾何公差の検証方法](https://www.mitutoyo.co.jp/public/cms-assets/about-metrology/standard/pdf/circularity_without_2.pdf) | Choose a reference and a tolerance before judging motion. The two-point test is a simple animation check. |
| [Reverse Animate Anything](https://github.com/GameFXAI/reverse-animate-anything) | Reopen the output, rank failures and check the worst frame again after editing. |
| [Articulate-Anything](https://arxiv.org/abs/2410.13882) and [Where2Act](https://arxiv.org/abs/2101.02692) | Treat a candidate articulation as a hypothesis. Specify a point whose motion would reveal the wrong owner or axis. |
| [RigNet](https://arxiv.org/abs/2005.00559) | Skeleton prediction and skinning require additional evidence. Use the [sleeve comparison](../demos/#two-bone-sleeve) to see why weight totals alone cannot validate deformation. |

These are design references. The package contains no learned model or Houdini connector.
