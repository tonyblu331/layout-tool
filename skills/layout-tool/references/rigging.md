# Rigging checks

## Start with motion intent

Identify the controller an animator wants to touch, the resulting movement, what must stay fixed, and how to verify the result. Keep the source guide independent of generated host nodes. Preserve names, parent order, bind space, axes, units, side conventions and the artist's existing keys. Separate controls used by animators from helpers and deformation joints. Rebuild on a copy and compare before and after at the same poses.

## Rigid objects and mechanisms

- Assign decorative detail to the moving owner. Use empty parents for multiaxis control stacks. Check a parent-only pose first, then a child-only pose and finally the combined pose. A wrong pivot can pass self-consistency checks, so inspect a witness point on the intended hinge.
- Compare marker distances through the motion to catch accidental scale or shear. Check both ends of sliding motion, mechanical clearance and contact at intermediate samples. Box overlap is only a possible contact. Sampled clearance cannot prove a swept path.
- Treat closed loops, coupled controls, cables, springs and nonlinear drivers as additional constraints. A parent tree cannot express every constraint. Measure the missing closure or coupling residual independently and route to a host solver. Do not force a cycle into the hierarchy.

## Robot arms and character limbs

Use layout_reach with three world points root, target and pole, and two positive lengths. Interpret middle and end as positions only. Report residual in input units. The reach interval is the absolute length difference through their sum. Check the bend side over time.

- On outside_reach, show the nearest endpoint and residual. Avoid stretching unless requested.
- On ambiguous_pole, use the previous bend plane or a guide to choose a new pole. On target_at_root, obtain a direction. On singular, check neighboring poses for flips. A target can be reachable while the solution remains ambiguous.
- For robot motion check joint limits, orientation, obstacles and velocity separately. For animated limbs check continuity, plant drift, twist distribution and IK/FK switching in both directions. Compare matched world poses before and after each switch. The reach tool does not perform these host checks.

## Deformation and organic motion

Use layout_skin with joints and weights, one sparse joint-to-weight map per vertex. Set the influence cap from the destination asset contract. Run large audits locally with the CLI. Keep counts and sample indices, preserving the source index mapping. Flag unknown joints, negatives, empty rows, sums outside tolerance and excess influences. Preserve locked influences when editing. Never normalize blindly across seams or opposing surfaces.

Test silhouette and volume at neutral, flexion, twist and combined extremes. Compare against the rest mesh and watch for collapsing joints, pinching, intersections, sliding attachments and discontinuities. Check normals, mirrored transforms, corrective shapes and export round trips separately. Weight arithmetic cannot establish visual quality. For an organic auto-rig request, report which stages still need a skeleton generator, binder, corrective pass or host evaluation.
