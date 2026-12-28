bl_info = {
    "name": "Industrial Light AOV Splitter",
    "author": "Roland Vyens",
    "version": (1, 0, 2),  # bump doc_url as well!
    "blender": (4, 1, 0),
    "location": "Viewlayer tab in properties panel.",
    "description": "Auto create better light aovs (diffuse_key, specular_key...)",
    "category": "Render",
    "doc_url": "https://github.com/RolandVyens/Industrial-Light-AOV-Splitter",
    "tracker_url": "https://github.com/RolandVyens/Industrial-Light-AOV-Splitter",
}

import bpy
from bpy.types import Operator, AddonPreferences
from bpy.props import BoolProperty
from .auto_lightgroup import (
    make_light_aovs,
    auto_assign_world,
    assign_missing_object,
    auto_clean_lightaov,
    toggle_test_mode,
)



"""配置"""


class LAS_AddonPrefs(AddonPreferences):
    # this must match the add-on name, use '__package__'
    # when defining this in a submodule of a python package.
    bl_idname = __package__

    UI_Show_In_Comp: BoolProperty(
        name="Show UI In N Panel",
        description="If enabled, show UI in N panel in addition to the property panel",
        default=False,
    )  # type: ignore

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "UI_Show_In_Comp")


class LAS_LightGroupItem(bpy.types.PropertyGroup):
    name: bpy.props.StringProperty(name="Light Group Name")  # type: ignore


class LAS_TestItem(bpy.types.PropertyGroup):
    """Store visibility backup for test mode restore."""
    name: bpy.props.StringProperty(name="Object Name")  # type: ignore
    hide_viewport: bpy.props.BoolProperty(default=False)  # type: ignore
    hide_eye: bpy.props.BoolProperty(default=False)  # type: ignore


"""操作符"""


class LAS_LayerScope:
    all_view_layers: BoolProperty(
        name="All View Layers",
        description="Process every View Layer in the current scene, including disabled layers",
        default=False,
        options={"SKIP_SAVE"},
    )

    def target_layers(self, context):
        if self.all_view_layers:
            return list(context.scene.view_layers)
        return [context.view_layer]

    @classmethod
    def description(cls, context, properties):
        scope = "All View Layers (including disabled layers)" if properties.all_view_layers else "Current Layer"
        return f"{scope}\n{cls.bl_description}"

    def make_aovs(self, context, advanced):
        layers = self.target_layers(context)
        count, skipped = make_light_aovs(context.scene, layers, advanced=advanced)
        message = f"{count} light(s) across {len(layers)} View Layer(s)"
        if skipped:
            self.report({"WARNING"}, f"{message} • Skipped {skipped} read-only light(s)")
        else:
            self.report({"INFO"}, message)
        return {"FINISHED"}


class LAS_OT_InitAOVSimple(LAS_LayerScope, Operator):
    bl_idname = "object.initlightsimple"
    bl_label = "Make Simple Light AOVs"
    bl_description = 'Assign light groups to lights in included "lgt_" collections'
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return self.make_aovs(context, advanced=False)


class LAS_OT_InitAOV(LAS_LayerScope, Operator):
    bl_idname = "object.initlightaov"
    bl_label = "Make Advanced Light AOVs"
    bl_description = 'Split lights in included "lgt_" collections and create per-channel light groups'
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return self.make_aovs(context, advanced=True)


class LAS_OT_AssignMissing(LAS_LayerScope, Operator):
    bl_idname = "object.assignmissing"
    bl_label = "Auto Assign Emission Objects"
    bl_description = "Assign missing World and emissive object groups"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        layers = self.target_layers(context)
        world = auto_assign_world(context.scene, layers)
        objects = assign_missing_object(layers)
        self.report({"INFO"}, f"Assigned {world} world(s), {objects} object(s) • {len(layers)} View Layer(s)")
        return {"FINISHED"}


class LAS_OT_CleanAOV(LAS_LayerScope, Operator):
    bl_idname = "object.cleanlightaov"
    bl_label = "Restore / Clean AOVs"
    bl_description = "Remove generated groups and restore lights no longer split in other layers"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        layers = self.target_layers(context)
        auto_clean_lightaov(context.scene, layers)
        self.report({"INFO"}, f"Cleaned {len(layers)} View Layer(s)")
        return {"FINISHED"}


class LAS_OT_TestToggle(LAS_LayerScope, Operator):
    bl_idname = "object.testtoggle"
    bl_label = "Test Split Lights"
    bl_description = "Preview split lights or restore previous visibility in the selected layers"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        layers = self.target_layers(context)
        if not toggle_test_mode(context.scene, layers):
            self.report({"WARNING"}, "No split lights to preview")
            return {"CANCELLED"}
        status = "Testing" if any(layer.LAS_test_active for layer in layers) else "Restored"
        self.report({"INFO"}, f"{status} • {len(layers)} View Layer(s)")
        return {"FINISHED"}


"""面板"""


class LAS_PT_oPanel_Base:
    @staticmethod
    def show_in_sidebar(context):
        addon = context.preferences.addons.get(__package__)
        return bool(addon and addon.preferences.UI_Show_In_Comp)

    def draw(self, context):
        layout = self.layout
        layers = context.scene.view_layers
        grid = layout.split(factor=0.5)
        for all_layers in (False, True):
            col = grid.column(align=True)
            col.label(text="All View Layers" if all_layers else "Current Layer",
                      icon="RENDERLAYERS" if all_layers else "RESTRICT_SELECT_OFF")

            def button(operator, text, icon):
                col.operator(operator.bl_idname, text=text, icon=icon).all_view_layers = all_layers

            col.scale_y = 1.6
            button(LAS_OT_InitAOVSimple, "Simple AOVs", "LIGHT")
            button(LAS_OT_InitAOV, "Advanced AOVs", "OUTLINER_OB_LIGHT")
            col.separator()
            button(LAS_OT_AssignMissing, "Assign Emission", "APPEND_BLEND")
            active = any(v.LAS_test_active for v in layers) if all_layers else context.view_layer.LAS_test_active
            if active:
                button(LAS_OT_TestToggle, "Restore Test", "HIDE_OFF")
            else:
                button(LAS_OT_TestToggle, "Test Lights", "HIDE_ON")
            col.separator()
            button(LAS_OT_CleanAOV, "Restore / Clean", "TRASH")

        layout.prop(context.scene, "LAS_fixMissingLight")


class LAS_PT_oPanel(bpy.types.Panel, LAS_PT_oPanel_Base):
    bl_label = "Industrial Light AOV Splitter"
    bl_idname = "RENDER_PT_industrialsplitter"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "view_layer"


class LAS_PT_oPanel_COMP(bpy.types.Panel, LAS_PT_oPanel_Base):
    bl_label = "Industrial Light AOV Splitter"
    bl_idname = "COMP_PT_industrialsplitter"
    bl_space_type = "NODE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Industrial"

    @classmethod
    def poll(cls, context):
        return (
            context.space_data.tree_type == "CompositorNodeTree"
            and cls.show_in_sidebar(context)
        )


class LAS_PT_oPanel_N(bpy.types.Panel, LAS_PT_oPanel_Base):
    bl_label = "Industrial Light AOV Splitter"
    bl_idname = "VIEW3D_PT_industrialsplitter"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Industrial"

    @classmethod
    def poll(cls, context):
        return context.space_data.type == "VIEW_3D" and cls.show_in_sidebar(context)


"""以下为注册函数"""
reg_clss = [
    LAS_AddonPrefs,
    LAS_LightGroupItem,
    LAS_TestItem,
    LAS_OT_InitAOVSimple,
    LAS_OT_InitAOV,
    LAS_OT_CleanAOV,
    LAS_OT_AssignMissing,
    LAS_OT_TestToggle,
    LAS_PT_oPanel,
    LAS_PT_oPanel_COMP,
    LAS_PT_oPanel_N,
]


def register():
    for i in reg_clss:
        bpy.utils.register_class(i)

    bpy.types.Scene.LAS_fixMissingLight = BoolProperty(
        name="Large Scale Mode",
        description="Offset split lights slightly for extremely large scenes",
        default=False,
    )
    bpy.types.ViewLayer.las_created_lightgroups = bpy.props.CollectionProperty(type=LAS_LightGroupItem)
    # Test backup list and active flag for the Test AOV feature
    bpy.types.ViewLayer.las_test_backup = bpy.props.CollectionProperty(type=LAS_TestItem)
    bpy.types.ViewLayer.LAS_test_active = bpy.props.BoolProperty(default=False)


def unregister():
    del bpy.types.Scene.LAS_fixMissingLight
    del bpy.types.ViewLayer.las_created_lightgroups
    del bpy.types.ViewLayer.las_test_backup
    del bpy.types.ViewLayer.LAS_test_active
    for cls in reversed(reg_clss):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
