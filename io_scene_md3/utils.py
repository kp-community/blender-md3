'''
q3 utilities
'''

# pylint: disable=multiple-statements, fixme, invalid-name
#   locally-disabled,line-too-long

from struct import Struct
from collections import namedtuple
from io import BytesIO
from timeit import default_timer as timer
from math import exp, radians
import bpy
import re


ROTATE_0 = 'ROT_0'
ROTATE_90 = 'ROT_90'
ROTATE_180 = 'ROT_180'
ROTATE_270 = 'ROT_270'
STR_SPACER1 = '=========================='
STR_SPACER2 = '==============================================='



def check_version(major, minor, _):
    '''
    check_version(2, 80, 0) < 0:
    source 3.2.1 magic_uv/utils/compatibility.py
    Check blender version
    return:
    0: same version
    1: newer version
    -1:older version
    '''
    ver_id = tuple(bpy.app.version)
    cur_major, cur_minor = ver_id[0], ver_id[1]

    if cur_major == major: # matching major version
        if cur_minor == minor: # minor version identical
            return 0
        if cur_minor > minor: # minor version newer
            return 1
    if cur_major > major: # newer major ver
        return 1
    return -1 # older version


def set_quad_method(method):
    '''
    2.79 int
    enum in ['BEAUTY', 'FIXED', 'FIXED_ALTERNATE', 'SHORTEST_DIAGONAL']
    default 'BEAUTY'
    https://docs.blender.org/api/2.79/bpy.types.TriangulateModifier.html#bpy.types.TriangulateModifier
    https://docs.blender.org/api/2.79/bmesh.ops.html?highlight=triangulate#bmesh.ops.triangulate

    2.8+ string

    '''
    #B2.8
    m_array = ['BEAUTY', 'FIXED', 'ALTERNATE', 'FIXED_ALTERNATE', \
               'SHORTEST_DIAGONAL'] #B3.1, 'LONGEST_DIAGONAL']

    if check_version(2, 80, 0) >= 0:
        if method not in m_array:
            return 'BEAUTY'  # invalid
        return method

    #B2.79
    if method == 'BEAUTY':
        return 0
    if method == 'FIXED':
        return 1
    if method == 'ALTERNATE':
        return 2
    if method == 'FIXED_ALTERNATE':
        return 3
    if method == 'SHORTEST_DIAGONAL':
        return 4

    return 0  # invalid


def set_ngon_method(method):
    '''
    2.79 int
    enum in ['BEAUTY', 'CLIP'],
    default 'BEAUTY'

    2.8 string
    '''
    #B2.8+
    if check_version(2, 80, 0) >= 0:
        m_array = ['BEAUTY', 'EAR_CLIP']
        if method not in m_array:
            return 'BEAUTY'  # invalid
        return method
    else:
        #B2.79
        m_array = ['BEAUTY', 'CLIP'] #EAR_CLIP
        if method == m_array[0]:
            return 0
        if method == m_array[1]:
            return 1

        return 0  # invalid


def multiplyMatrix(v, mat):
    ''' matrix multiply
        is this needed, since obj is already multiplied?
    '''
    if check_version(2, 80, 0) >= 0:
        return mat @ v

    return mat * v


def get_index_of_tuples(ts, index, default):
    ''' get_index_of_tuples '''
    return tuple(default if len(t) <= index else t[index] for t in ts)


def noop(value):
    ''' noop '''
    return value


class AnyStruct:
    ''' AnyStruct '''
    def __init__(self, name, fields):
        self.ntuple_cls = namedtuple(name, [f[0] for f in fields])
        self.struct = Struct('<' + ''.join([f[1] for f in fields]))
        self.tupling = get_index_of_tuples(fields, 2, 1)
        self.frombin = get_index_of_tuples(fields, 3, noop)
        self.tobin = get_index_of_tuples(fields, 4, noop)

    @property
    def size(self):
        ''' size '''
        return self.struct.size

    def unpack(self, bs):
        ''' unpack '''
        pt = self.struct.unpack(bs)
        t = []
        pti = iter(pt)
        for sz, conv_func in zip(self.tupling, self.frombin):
            if sz == 1:
                value = next(pti)
            else:
                value = tuple(next(pti) for i in range(sz))
            t.append(conv_func(value))
        return self.ntuple_cls._make(t)

    def funpack(self, f):
        ''' funpack '''
        return self.unpack(f.read(self.size))

    def pack(self, *a, **kw):
        ''' pack '''
        t = self.ntuple_cls(*a, **kw)
        pt = []
        for value, sz, conv_func in zip(t, self.tupling, self.tobin):
            value = conv_func(value)
            if sz == 1:
                pt.append(value)
            else:
                assert len(value) == sz
                pt.extend(value)
        return self.struct.pack(*pt)

    def fpack(self, f, *a, **kw):
        ''' fpack '''
        return f.write(self.pack(*a, **kw))


class OffsetBytesIO:
    ''' OffsetBytesIO '''
    def __init__(self, start_offset=0):
        self.shift = start_offset
        self.file = BytesIO(b'')
        self.offsets = {}

    def mark(self, name):
        ''' mark '''
        self.offsets[name] = self.file.tell() + self.shift

    def write(self, data):
        ''' write '''
        self.file.write(data)

    def getvalue(self):
        ''' getvalue '''
        return self.file.getvalue()

    def getoffsets(self):
        ''' getoffsets '''
        return self.offsets.copy()


# =========================== #
# blender backward compatable
def get_preferences(context=None):
    '''
    2.80: <context.preferences>
    2.79: <context.user_preferences>
    Multi version compatibility for getting preferences
    https://theduckcow.com/2019/update-addons-both-blender-28-and-27-support/#synved-sections-1-7
    '''
    if not context:
        context = bpy.context
    if hasattr(context, "user_preferences"):  # B2.7
        return context.user_preferences
    elif hasattr(context, "preferences"):   # B2.8
        return context.preferences

    raise Exception("Could not fetch user preferences")


def get_coll_group(context):
    ''' get_coll_group '''
    if hasattr(context, "collection"):
        return context.collection  # B2.8
    else:
        return context.groups


def get_contex_obj(context):
    ''' get_contex_obj '''
    if hasattr(context, "collection"):
        return context.collection.objects  # B2.8
    else:
        return context.scene.objects


def get_objects(context):
    ''' get_objects '''
    if hasattr(context, "view_layer"):
        return context.view_layer.objects  # B2.8
    else:
        return context.scene.objects


def get_objects_all(context):
    '''
    2.80: <context.view_layer.objects>
    2.79: <context.scene.objects>
    '''
    if hasattr(context, "view_layer"):
        return context.view_layer.objects  # B2.8
    # else:
    return context.scene.objects


def get_objects_active(context):
    '''
    2.80: <context.view_layer.objects.active>
    2.79: <context.scene.objects.active>
    '''
    if hasattr(context, "view_layer"):
        return context.view_layer.objects.active  # B2.8
    return context.scene.objects.active


def get_layers(context):
    '''
    2.80: <context.view_layer>
    2.79: <context.scene>
    '''
    if hasattr(context, "view_layer"):
        return context.view_layer  # B2.8
    return context.scene


def get_menu_import():
    '''
    2.80: <TOPBAR_MT_file_import>
    2.79: <INFO_MT_file_import>
     '''
    if hasattr(bpy.types, "TOPBAR_MT_file_import"):
        return bpy.types.TOPBAR_MT_file_import
    elif hasattr(bpy.types, "INFO_MT_file_import"):
        return bpy.types.INFO_MT_file_import
    # failed
    raise Exception("Could not fetch menu")


def get_menu_export():
    '''
    2.80: <>
    2.79: <>
    '''
    if hasattr(bpy.types, "TOPBAR_MT_file_export"):
        return bpy.types.TOPBAR_MT_file_export
    elif hasattr(bpy.types, "INFO_MT_file_export"):
        return bpy.types.INFO_MT_file_export
    else:
        raise Exception("Could not fetch menu")


def get_groups():
    '''
    2.80: <bpy.data.collections.get("MyGroup")>
    2.79: <bpy.data.groups.get("MyGroup")>
    '''
    if hasattr(bpy.data, "collections"):
        return bpy.data.collections.get("MyGroup")
    # else:
    return bpy.data.groups.get("MyGroup")


def get_uv_data_new(context, uv_name=""):
    '''
    2.80: <context.uv_layers.new()>
    2.79: <context.uv_textures.new()>
    '''
    ret = (0, None)
    if hasattr(context, "uv_textures"):
        # tessface_uv_textures
        ret = (1, context.uv_textures.new(name=uv_name))
        context.uv_textures.active = ret[1]
    else:
        ret = (2, context.uv_layers.new(name=uv_name))
        context.uv_layers.active = ret[1]
    return ret


def get_uv_data(context):
    '''
    2.80: <context.uv_textures>
    2.79: <context.uv_layers>
    '''
    if hasattr(context, "uv_textures"):
        return context.uv_textures
    # else:
    return context.uv_layers  # B2.8


def get_hide(context):
    '''
    2.80: <context.hide_viewport>
    2.79: <context.hide>
    '''
    if hasattr(context, "hide_viewport"):
        return context.hide_viewport  # B2.8
    return context.hide


def get_empty_draw_type(context):
    ''' get_empty_draw_type '''
    if hasattr(context, "empty_draw_type"):
        return context.empty_draw_type  # B3.0
    else:
        return context.empty_display_type


def set_auto_smooth(mesh, angle):
    """ _ """
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = radians(angle)
    # else: auto_smooth_angle


def set_empty_draw_type(context, view_type):
    '''
    2.80: <context.empty_draw_type>
    2.79: <context.empty_display_type>
     '''
    if hasattr(context, "empty_draw_type"):
        context.empty_draw_type = view_type  # B3.0
    else:
        context.empty_display_type = view_type


def set_object_active(context, obj):
    '''
    2.80: <context.view_layer.objects.active>
    2.79: <context.scene.objects.active>
    '''
    if hasattr(context, "view_layer"):
        context.view_layer.objects.active = obj  # B2.8
    context.scene.objects.active = obj


def set_select_state(context, opt):
    '''
    2.80: <context.select_set(state=opt)>
    2.79: <context.select = opt>

    Multi version compatibility for setting object selection
    https://theduckcow.com/2019/update-addons-both-blender-28-and-27-support/#synved-sections-1-11
    '''
    if hasattr(context, "select_set"):
        context.select_set(state=opt)  # B2.8
    else:
        context.select = opt


def set_mode_state(context, opt):
    '''
    2.80: <>
    2.79: <>

    Multi version compatibility for setting object selection
    https://theduckcow.com/2019/update-addons-both-blender-28-and-27-support/#synved-sections-1-11
    '''
    if hasattr(context, "mode_set"):
        context.mode_set(state=opt)  # B2.8
    else:
        context.mode = opt


def set_uv_data_active(context, obj):
    '''
    2.80: <context.uv_layers.active = obj>
    2.79: <context.tessface_uv_textures.active = obj>
    '''
    if hasattr(context, "uv_layers"):
        context.uv_layers.active = obj  # B2.8
    else:
        context.tessface_uv_textures.active = obj


def set_mode_get_obj(context):
    '''set object mode=OBJECT, get active.object and selected.objects
    : return(
        : current object mode,
        : active object
        : selected objects (array)
    )
    '''
    edit_mode = context.mode
    if edit_mode == 'EDIT_MESH':
        edit_mode = 'EDIT'
    # TODO add extra modes

    act_obj = get_objects_active(context)
    if edit_mode != 'OBJECT':
        sel_obj = [act_obj]
        bpy.ops.object.mode_set(mode='OBJECT')
    else:
        sel_obj = get_objects_selected(context)[:]

    return edit_mode, act_obj, sel_obj


def make_annotations(cls):
    """Add annotation attribute to fields to avoid Blender 2.8+ warnings
    https://github.com/OpenNaja/cobra-tools/blob/master/addon_updater_ops.py"""
    if not hasattr(bpy.app, "version") or bpy.app.version < (2, 80):
        return cls
    if bpy.app.version < (2, 93, 0):
        bl_props = {k: v for k, v in cls.__dict__.items()
                    if isinstance(v, tuple)}
    else:
        bl_props = {k: v for k, v in cls.__dict__.items()
                    if isinstance(v, bpy.props._PropertyDeferred)}
    if bl_props:
        if '__annotations__' not in cls.__dict__:
            setattr(cls, '__annotations__', {})
        annotations = cls.__dict__['__annotations__']
        for k, v in bl_props.items():
            annotations[k] = v
            delattr(cls, k)
    return cls


# def get_addon_preferences(context=None):
def get_user_preferences(context=None):

    """
    2.80: <context.preferences.addons.get>
    2.79: <context.user_preferences.addons.get>
    Intermediate method for pre and post blender 2.8 grabbing preferences
    https://github.com/OpenNaja/cobra-tools/blob/master/addon_updater_ops.py"""
    if not context:
        context = bpy.context
    prefs = None
    if hasattr(context, "user_preferences"):
        prefs = context.user_preferences.addons.get(__package__, None)
    elif hasattr(context, "preferences"):
        prefs = context.preferences.addons.get(__package__, None)
    if prefs:
        return prefs.preferences
    # To make the addon stable and non-exception prone, return None
    # raise Exception("Could not fetch user preferences")
    return None


def get_objects_selected(context):
    '''
    2.80: <context.view_layer.objects.selected>
    2.79: <context.selected_objects>
    '''
    # .selected:  # bpy.data.objects:
    if hasattr(context, "view_layer"):
        return context.view_layer.objects.selected  # B2.8
    return context.selected_objects


def str_ascii(s):
    '''search hex null'''
    for i, c in enumerate(s):
        if ord(c) == 0:
            return s[:i]
    return s


def prepare_name(name):
    ''' prepare_name '''
    nums = re.compile(r'\.\d{3}$')
    if nums.findall(name):
        return name[:-4]  # cut off blender's .001 .002 etc
    return name


#########
# print #
def printStart_fn():
    '''
    get current time
    start_time = printStart_fn()
    '''
    return timer()


def printProgress_fn(current, max_count, prefix):
    ''' Display the progress status in console
    input: <frame><total><prefix>  '''
    progress = float(current / max_count) * 100
    print("%-25s: %6.2f%%\r" % (prefix, progress), end='')


def printDone_fn(st_time, prefix):
    ''' Display the progress status in console
    '''
    print("%-25s 100%% Done. (%.2f sec)" % (prefix + ":", timer() - st_time))
