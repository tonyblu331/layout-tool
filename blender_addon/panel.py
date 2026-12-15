"""Layout Tool sidebar for Blender. Package with build.py."""

bl_info = {
    "name": "Layout Tool",
    "author": "Antonio Bonet",
    "version": (0, 3, 1),
    "blender": (4, 3, 0),
    "location": "3D View > Sidebar > Layout Tool",
    "category": "Object",
}

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
)

from .layout_tool.blender_layout import output_scene, preview_selection


class LT_Settings(bpy.types.PropertyGroup):
    mode: EnumProperty(
        name="Layout",
        items=[
            (n, n.title(), "")
            for n in ("disassemble", "grid", "stack", "radial", "spherical")
        ],
    )
    gap: FloatProperty(name="Gap", min=0.0001, default=0.5, precision=3)
    pairs: BoolProperty(name="Pair HP / LP", default=False)
    columns: IntProperty(name="Columns", min=1, default=3)
    layers: IntProperty(name="Y layers", min=1, default=1)
    axis: EnumProperty(
        name="Axis", items=[(n, n, "") for n in ("X", "Y", "Z", "-X", "-Y", "-Z")]
    )
    frames: IntProperty(name="Frames per step", min=1, max=120, default=8)

    def options(self):
        return dict(
            mode=self.mode,
            auto_pair=self.pairs,
            gap=self.gap,
            axis=self.axis,
            columns=self.columns,
            layers=self.layers,
            radius=0,
            spacing=[0, 0, 0],
        )


class LT_OT_build(bpy.types.Operator):
    bl_idname = "lt.build"
    bl_label = "Create layout"
    bl_options = {"REGISTER", "UNDO"}
    action: EnumProperty(
        items=[("CHECK", "Check", ""), ("PLACE", "Place", ""), ("BAKE", "Bake", "")]
    )

    def execute(self, context):
        st = context.scene.lt_settings
        try:
            selected = context.selected_objects
            active = context.active_object
            if self.action == "CHECK":
                result = preview_selection(selected, active, **st.options())
                if result.get("blocked"):
                    self.report({"ERROR"}, "Blocked: " + ", ".join(result["blocked"]))
                    return {"CANCELLED"}

                def draw(menu, _):
                    menu.layout.label(
                        text=f"{result['unit_count']} groups    {len(result['pairs'])} HP / LP pairs"
                    )
                    for move in result["moves"][:12]:
                        menu.layout.label(
                            text=move["name"]
                            + "    "
                            + ", ".join(f"{v:+.3f}" for v in move["delta"])
                        )

                context.window_manager.popup_menu(
                    draw, title="World offsets · first 12 meshes"
                )
            else:
                scene, _ = output_scene(
                    selected,
                    active,
                    bake=self.action == "BAKE",
                    step_frames=st.frames,
                    **st.options(),
                )
                context.window.scene = scene
                context.view_layer.update()
                scene.frame_set(1)
        except (RuntimeError, ValueError, OverflowError) as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


class LT_PT_layout(bpy.types.Panel):
    bl_label = "Layout Tool"
    bl_idname = "LT_PT_layout"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Layout Tool"

    def draw(self, context):
        st = context.scene.lt_settings
        ui = self.layout
        ui.use_property_split = True
        ui.label(text=f"{len(context.selected_objects)} selected")
        ui.prop(st, "mode")
        if st.mode in ("stack", "disassemble"):
            ui.label(
                text="Fixed: "
                + (
                    context.active_object.name
                    if context.active_object
                    else "select a mesh"
                )
            )
        if st.mode == "grid":
            ui.prop(st, "columns")
            ui.prop(st, "layers")
        if st.mode in ("stack", "radial"):
            ui.prop(st, "axis")
        ui.prop(st, "gap")
        ui.prop(st, "pairs")
        ui.operator("lt.build", text="Preview offsets").action = "CHECK"
        ui.operator("lt.build", text="Place in new scene").action = "PLACE"
        if st.mode == "disassemble":
            ui.prop(st, "frames")
            ui.operator("lt.build", text="Bake out and back").action = "BAKE"


classes = (LT_Settings, LT_OT_build, LT_PT_layout)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.lt_settings = PointerProperty(type=LT_Settings)


def unregister():
    del bpy.types.Scene.lt_settings
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
