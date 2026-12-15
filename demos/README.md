# Watch the rigs

[Phone walkthrough](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/phone.mp4) · [Landscape reel](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/layout-tool.mp4) · [Skinning comparison](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/sleeve.mp4)

The videos play without Blender. To edit a demo, download its scene and press Space in Blender. Tested with 4.3.2. The geometry, materials and animation are stored in each file.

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

For the three rigid demos, each Blender world matrix was compared against the calculated world delta multiplied by the original mesh matrix. All 1,010 comparisons passed at a tolerance of 0.00001. The largest absolute element difference was less than 0.0000005. These checks verify sampled motion. They cannot prove that an artist chose the right pivot or that meshes never intersect.
