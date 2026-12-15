# Watch the rigs

[Phone walkthrough](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/phone.mp4) · [Landscape reel](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/layout-tool.mp4) · [Skinning comparison](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/sleeve.mp4)

The videos play without Blender. To edit a demo, download its scene and press Space in Blender. Tested with 4.3.2. The geometry, materials and animation are stored in each file.

## Mixer

[Watch manual placement and the Blender bake](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/mixer.mp4) · [Editable mixer](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/scenes/mixer.blend) · [Install and try it](../docs/blender.md)

[![Five sets of detailed modules and wireframe proxies](stills/mixer.jpg)](../docs/blender.md)

Four explicit translations and one calculated layout reach the same final positions. The Blender add-on also bakes the outward motion and its reverse. The test checks five objects across 81 frames. The separate grid example keeps five high/low pairs together for texture bake preparation.

## Motor cutaway

[Watch the reel](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/reel.mp4) · [Play the motor](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/motor.mp4) · [Edit the motor](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/scenes/motor.blend) · [Motion guide](../examples/motor.json)

| Assembled | Wireframe | Exploded |
| --- | --- | --- |
| ![Assembled](stills/assembled.jpg) | ![Wireframe](stills/wire.jpg) | ![Exploded](stills/motor.jpg) |

The 17 solids form 13 rigid groups. A fixed core and 15 slide controls let some groups change direction. The base and fasteners clear first. The covers withdraw before the upper parts lift. The model opens over frames 1–55, holds through 67 and returns at 121. The reel changes shading and playback speed for presentation.

The [reopened scene test](../docs/verification.md) checks transforms. A separate geometric check uses all 136 part pairs at 481 quarter-frame samples. The original CAD file contains two intersections at rest, m04/m13 and m07/m14. The new motion introduced no additional intersecting pair or increased overlap volume above the rest baseline at those samples. The earlier simultaneous animation introduced 16 new pairs at whole frames. The check uses source solids with sampled translations rounded to 0.0001 CAD units and a volume tolerance of 0.0001 cubic CAD units. It excludes render bevels and does not prove continuous clearance or physical disassembly.

### Rebuild the scene

Download the [original BREP](https://raw.githubusercontent.com/Open-Cascade-SAS/OCCT/V7_8_1/data/occ/Motor-c.brep) to the checkout root. With Python 3.12 and Blender 4.3.2, run the following in a fresh environment. Use an unused output folder.

```sh
python -m pip install ".[cad]"
python examples/motor.py Motor-c.brep motor-output
blender -b --factory-startup --python-exit-code 1 -P examples/blender_motor.py -- motor-output
blender -b motor-output/motor.blend --disable-autoexec --python-exit-code 1 -P examples/blender_review.py -- motor-output/motor.json
blender -b motor-output/motor.blend --disable-autoexec --python-exit-code 1 -P examples/motor_capture.py -- motor-output/poses.json
python examples/motor_clearance.py Motor-c.brep motor-output/poses.json
```

The importer checks the file digest, tessellates each solid and scales the coordinates by 0.01. Edit the stack order and gaps in [motor.py](../examples/motor.py) to make a different illustration. The JSON fixture can run without CadQuery or Blender.

### Motor source and license

[Motor-c.brep](https://github.com/Open-Cascade-SAS/OCCT/blob/V7_8_1/data/occ/Motor-c.brep) comes from Open CASCADE Technology V7_8_1. Copyright © Matra Datavision and Open CASCADE SAS. The motor geometry and its adapted mesh retain the upstream [LGPL 2.1](licenses/LICENSE_LGPL_21.txt) and [Open CASCADE exception](licenses/OCCT_LGPL_EXCEPTION.txt). The Blender adaptation adds tessellation, scale, materials, lighting and keyframed groups. The repository's MIT license covers the Layout Tool code.

## Pulse 08

The left render simulates an omitted assignment. The right render shows the corrected guide at the same frame. Only the keyboard's owner changed. The validator flags unassigned parts and stops the preview. The deliberately broken render bypasses that guard for comparison.

| Keyboard omitted | Keyboard assigned to the tray |
| --- | --- |
| ![An empty tray](stills/missed.jpg) | ![A tray with its keyboard](stills/synth.jpg) |

[Edit the synth](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/scenes/synth.blend) · [Read the motion guide](../examples/synth.json)

The display rotates on a hinge while the tray slides forward. Six meshes, 76 frames and 456 transform comparisons. The test rig returned to rest. Motion timing, ownership and limits were authored for the demo.

## Desk lamp

[![The shade stays level as the arm lifts](stills/lamp.jpg)](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/layout-tool.mp4)

[Edit the lamp](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/scenes/lamp.blend) · [Run the Blender test](../examples/blender_lamp.py)

One hinge turns the arm. The other cancels that rotation at the shade. Six meshes across 49 frames produced 294 transform comparisons.

## Arc 09

[![An arcade energy prop rolls under the light](stills/arcade.jpg)](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/layout-tool.mp4)

[Edit the arcade scene](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/scenes/arcade.blend)

Two empty parents move the assembly. Child controls bank the prop and rotate two illuminated elements. Five meshes across 52 frames produced 260 transform comparisons. Camera movement and lighting are authored separately. The pose returns to rest while the light color changes.

## Two-bone sleeve

[![Comparing a linear blend with Preserve Volume at 120 degrees](stills/sleeve.jpg)](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/sleeve.mp4)

[Edit the sleeve](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/scenes/sleeve.blend) · [Run the deformation test](../examples/blender_skin.py)

In this synthetic 336-vertex sleeve, the center ring has equal weights on two bones. At 120 degrees the measured diameter falls to 50% under linear blending. Blender's Preserve Volume option retains that diameter. Both pass the same weight audit. This single measurement says nothing about the volume of the entire mesh.

## What was checked

For the synth, lamp and arcade demos, each Blender world matrix was compared against the calculated world delta multiplied by the original mesh matrix. All 1,010 comparisons passed at a tolerance of 0.00001. The largest absolute element difference was less than 0.0000005. These checks verify sampled motion. They cannot prove that an artist chose the right pivot or that meshes never intersect.
