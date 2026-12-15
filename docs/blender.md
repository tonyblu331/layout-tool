# Layouts in Blender

[Download the add-on](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/blender_addon/Layout-Tool-Blender.zip) · [Watch the 23-second comparison](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/video/mixer.mp4) · [Try the mixer](https://raw.githubusercontent.com/tonyblu331/layout-tool/main/demos/scenes/mixer.blend)

In Blender 4.3+, open Preferences → Add-ons → Install from Disk and select the ZIP. Enable Layout Tool. In Object Mode, press N over the 3D view and open the Layout Tool tab. The sidebar runs locally inside Blender. It requires no server, model or Python environment outside Blender.

## Try the comparison

In the mixer's original **Mixer** scene, select all five visible meshes. Select the display last to make it active. In **Disassemble**, use gap 0.62. Click **Preview offsets**. The fixed display stays in place. The other four modules move along separate axes.

| Part | Manual translation | Calculated offset |
| --- | --- | --- |
| Knobs | G, X, −1.44 | (−1.44, 0, 0) |
| Faders | G, X, 1.44 | (1.44, 0, 0) |
| Inputs | G, Y, 1.15 | (0, 1.15, 0) |
| Keys | G, Y, −1.38 | (0, −1.38, 0) |

The video illustrates entering those four offsets separately. It uses scripted translations for the manual example. It is not a timing study. For a single adjustment, moving a mesh directly can be quicker. The planner helps with repeatable spacing, groups, revisions and animation.

- **Place in new scene** creates linked copies at the final positions. Switch back to Mixer to try another layout. The originals keep their transforms. Copies share mesh data, so make them single-user before editing vertices independently.
- **Bake out and back** creates location keys in a new scene. Set **Frames per step** to 10. The modules move out over frames 1–41 and return through frame 81. Play the timeline or scrub it. The unanimated display is the fixed core.
- **Texture bake preparation** uses **Grid** with **Pair HP / LP** enabled. Unhide and select the five low-detail proxies with the five detailed parts. Use three columns, two Y layers and gap 0.24. Preview should report five pairs. Place the layout. Each low-detail proxy stays aligned with its high-detail counterpart. The mixer's proxies illustrate alignment. To produce texture maps you still need appropriate low-poly meshes, UVs, projection settings and a texture baker.

The file also includes the completed Disassemble and Grid scenes. Use the scene selector and press Home to frame the objects. New scenes contain the selected meshes only. Their camera, lights and render settings can be set separately.

## Other layouts

| Mode | When to use it |
| --- | --- |
| Grid | Separate parts or matched pairs for inspection or texture bake prep. |
| Stack | Keep a core fixed and arrange parts along one signed axis. Transverse offsets stay intact. |
| Radial | Compare parts around a circle. The selected axis is the plane normal. |
| Spherical | Spread parts around a common origin. |
| Disassemble | Try one straight move at a time against selected bounds. This mode also offers the animation bake. |

Use independent static mesh objects with applied modifiers. The active object comes first. Other objects follow in name order, so numeric prefixes can control the sequence. Only selected geometry participates. The preview lists the first 12 offsets. Placement recalculates from the current selection and settings.

A stack or grid checks final spacing only. Disassemble checks swept bounding boxes and can reject a valid route through a hollow part. The [motor](../demos/#motor-cutaway) instead uses explicitly timed waypoints, a calculated stack and a separate CAD check. Its route was authored for that particular assembly.

## Reproduce the check

```sh
python blender_addon/build.py
blender -b demos/scenes/mixer.blend --disable-autoexec --python-exit-code 1 -P examples/blender_sidebar.py
```

This loads the packaged sidebar in a temporary directory and runs its operators. The test compares all 405 baked positions against linear motion using the hand-specified offsets above. It also compares the translations of both members of each pair in all four placement modes.
