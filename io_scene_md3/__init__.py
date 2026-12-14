
'''
hypov8
==========
impliment md3 importer to suit kingpin conversion
backward compatable

based on https://github.com/laurirasanen/blender-md3

change log:
===========
v0.4.4.1
- removed creating new scene for import. moved to collections (2.8)
- added node setup for skin
- added assemble of mesh to tags (option)
- blender 2.79 support (importer only done)
- multiple selected file import. implemented
- append md3 source names in tags (to help kingpin converter)


change log:
===========
v0.4.4.2
- generate mesh from any state. no longer need shapekeys for exporting(now slower)
- updated splitting mesh at vertex using corner/loop cunstom normals
    This fixes export shading looking differnt to viewport.
- fixed tag export using local cords(not animated if its a child)
- added simple rotate for exporter(90/180/270)



todo:
=====
- (finish?) KingpinQ3 HD export option. stops wobble by using dynamic bbox/scale.
    model will load in other programs but scale will be wrong/distorted.
- exporter. finish backward compatable
- read .skin file
- radius (get_frame_data)
- surface split face for differnt materials?
- combine mesh using same material
- import with cust normls (me.create_normals_split())
- warning if model is flat shaded (vert_count=poly*3)
- vertex normal modifier applied to flat shade causes bad normals(bug/feature?)

'''

# pylint: disable=multiple-statements, fixme, invalid-name
#   locally-disabled,line-too-long


bl_info = {
    "name": "Quake 3 Model (.md3) -hy-",
    "author": "hypov8 & Contributors",
    "version": (0, 4, 4, 2),
    "blender": (2, 80, 0),
    "location": "File > Import-Export > Quake 3 Model",
    "description": "Quake 3 Model format (.md3)",
    "warning": "",
    "wiki_url": "",
    "tracker_url": "https://github.com/hypov8/blender-md3_2.7-3.2/issues",
    "category": "Import-Export",
}


import sys

if "bpy" in locals():
    prefix = __package__ + '.'
    for name in list(sys.modules):
        if name.startswith(prefix):
            del sys.modules[name]

from . import import_md3, export_md3, fmt_md3, utils

import bpy
import os
import struct
from bpy.props import (
    StringProperty,
    BoolProperty,
    CollectionProperty,
    IntProperty,
    EnumProperty
)
from bpy.types import (
    Operator, PropertyGroup
)
from bpy_extras.io_utils import ImportHelper, ExportHelper
from . import import_md3 as in_md3
from . import export_md3 as ex_md3


if bpy.app.version < (2, 80):  # remove nag
    bl_info["blender"] = (2, 79, 0)


class Import_MD3_KPQ3(Operator, ImportHelper):
    '''Import a Quake 3 Model MD3 file'''
    bl_idname = "import_scene.md3"
    bl_label = 'Import MD3'
    filename_ext = ".md3"

    # filters
    filter_glob = StringProperty(default="*.md3", options={'HIDDEN'})
    ui_attach = BoolProperty(
        name="Assemble Model",  # Attach mesh to tag",
        description=("Place each body part on its parent tag\n"
                     "Can be used with multi selection imports or individual\n"
                     "Note: Make sure no duplicate tags are in scene. (eg loaded upper.md3 twice)"),
        default=True,
    )
    # Selected files
    files = CollectionProperty(
        type=bpy.types.OperatorFileListElement,
        options={'HIDDEN', 'SKIP_SAVE'},
    )
    ui_readSkins = BoolProperty(
        name="Read .skins file",
        description=("Look in model directory for modelname*.skin.\n"
                     "eg head.md3 and head_red.skin. The first found skin will be used.\n"
                     "Material name will become the name listed in .skin\n"
                     "Disabled: load from .md3 surface name (use in non player models)"),
        default=True,
    )

    def execute(self, context):
        """ import md3 """
        if bpy.context.mode != 'OBJECT':  # force mode
            bpy.ops.object.mode_set(mode='OBJECT')
        for ob in bpy.data.objects:  # deselect any objects
            utils.set_select_state(context=ob, opt=False)

        # hy: multi model reader
        folder = os.path.dirname(os.path.abspath(self.properties.filepath))
        names = [f.name for f in self.files if f and f.name]
        if not names:  # scripted call / drag-drop: only filepath is set
            names = [os.path.basename(self.properties.filepath)]
        for name in names:
            fPath = os.path.join(folder, name)
            if os.path.exists(fPath):
                importer = in_md3.MD3_Importer_KPQ3(
                    fPath,
                    self.properties.ui_attach,
                    self.properties.ui_readSkins)
                importer.run()
            else:
                self.report({'WARNING'}, "Warning: File Invalid")

        # attach to legs
        if self.properties.ui_attach:
            in_md3.MD3_Combine_KPQ3(context)()
        return {'FINISHED'}


class Export_MD3_KPQ3(Operator, ExportHelper):
    '''Export a Quake 3 Model MD3 file'''
    bl_idname = "export_scene.md3"
    bl_label = 'Export MD3'
    filename_ext = ".md3"
    # filters
    filter_glob = StringProperty(default="*.md3", options={'HIDDEN'})
    #texture_dir = StringProperty(default="textures/", name="Texture base path") # TODO remove

    # animation group
    ui_opt_animated = BoolProperty(
        name="Export animation",
        description=("Export all animation frames.\n" +
                     "Note: Start/End frame initially comes from timeline range."),
        default=False
    )
    ui_opt_fr_start = IntProperty(
        name="Start Frame",
        description="Animated model start frame",
        min=0, max=fmt_md3.MD3_MAX_FRAMES - 1,
        default=0
    )
    ui_opt_fr_end = IntProperty(
        name="End Frame",
        description="Animated model end frame",
        min=0, max=fmt_md3.MD3_MAX_FRAMES - 1,
        default=40
    )
    ui_opt_rotate = EnumProperty(
        name="Rotate",
        description="Rotate model to face a differnt direction",
        items=(
            (utils.ROTATE_0, "None", "No rotation", 1),
            (utils.ROTATE_90, "Rotate 90", "rotate 90 degrese clockwise", 2),
            (utils.ROTATE_180, "Rotate 180", "rotate 180 degrese clockwise", 3),
            (utils.ROTATE_270, "Rotate 270", "rotate 270 degrese clockwise", 4)
        ),
        default='ROT_0'
    )

    # HD
    ui_opt_kpq3_hd = BoolProperty(
        name="KingpinQ3 HD",
        description=("Export model in KingpinQ3 spec. reduce wobble by using scale in md3.\n" +
                     "Note: adds 'KPQ3' 0x004b50513300 to end of name.\n" +
                     " will load but  im all apps but will be incorrectly scaled"),
        default=False
    )

    def draw(self, context):
        layout = self.layout
        # misc options box
        box = layout.box()
        miscBox = box.column_flow(columns=1, align=True)
        # miscBox.prop(self, "texture_dir")   # custom vertex normals
        # miscBox.prop(self, "ui_opt_kpq3_hd")   # custom vertex normals
        miscBox.prop(self, "ui_opt_rotate")

        # animation box
        box = layout.box()
        animBox = box.column_flow(columns=1, align=True)
        animBox.prop(self, "ui_opt_animated")   # export animation
        sub = animBox.column_flow(columns=1, align=True)
        sub.prop(self, "ui_opt_fr_start")           # frame start number
        sub.prop(self, "ui_opt_fr_end")             # frame end number
        sub.enabled = self.ui_opt_animated

    def invoke(self, context, event):
        ''' invoke '''
        self.ui_opt_fr_start = context.scene.frame_start
        self.ui_opt_fr_end = context.scene.frame_end
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        ''' - '''
        # store current frame and get objects #
        cur_frame = bpy.context.scene.frame_current
        cur_mode, obj_act, obj_sel = utils.set_mode_get_obj(context)

        # deselect objects #
        for obj in obj_sel:
            utils.set_select_state(context=obj, opt=False)
        if obj_act:
            utils.set_select_state(context=obj_act, opt=False)

        keywords = self.as_keywords(ignore=("check_existing", "filter_glob"))
        keywords["obj_selected"] = obj_sel

        try:
            ex_md3.MD3_Exporter_KPQ3(**keywords)
            self.report({'INFO'}, "Export Model: Done")
        except struct.error:
            self.report({'ERROR'}, "Mesh does not fit within the MD3 model space." +
                        "Vertex axies locations must be within -512 to +512 blender grid.")
        except ValueError as e:
            self.report({'ERROR'}, str(e))
        except Exception as e:
            print(e)
            self.report({'ERROR'}, 'other error({})'.format(e))
        ##### export done #####
        finally:
            # set current frame, selection and mode #
            bpy.context.scene.frame_set(cur_frame)
            for obj in obj_sel:
                utils.set_select_state(context=obj, opt=True)
            if obj_act:
                utils.get_objects_all(bpy.context).active = obj_act
                bpy.ops.object.mode_set(mode=cur_mode)


        return {'FINISHED'}
        # return {'CANCELLED'}


def menu_func_import(self, _):
    ''' menu_func_import '''
    self.layout.operator(Import_MD3_KPQ3.bl_idname,
        text="Quake 3 Model (.md3)-hy-")


def menu_func_export(self, _):
    ''' menu_func_export '''
    self.layout.operator(Export_MD3_KPQ3.bl_idname,
        text="Quake 3 Model (.md3)-hy-")


classes = (
    Export_MD3_KPQ3,
    Import_MD3_KPQ3
)


def register():
    ''' register '''
    for cls in classes:
        utils.make_annotations(cls)  # make backward compatable
        bpy.utils.register_class(cls)
    utils.get_menu_import().append(menu_func_import)
    utils.get_menu_export().append(menu_func_export)


def unregister():
    ''' unregister '''
    utils.get_menu_export().remove(menu_func_export)
    utils.get_menu_import().remove(menu_func_import)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
