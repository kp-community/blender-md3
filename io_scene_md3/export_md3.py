'''
md3 export

grouping to surfaces must done by UV maps also, not only normals
TODO: merge surfaces with same uv maps and texture
'''

# pylint: disable=multiple-statements, fixme, invalid-name
#   locally-disabled,line-too-long

# from collections import defaultdict
# from pickle import FALSE
from mathutils import Vector, Matrix
# from bpy_extras.io_utils import ExportHelper
# from bpy.types import Operator, PropertyGroup

# import os
import bpy
import bmesh

from . import fmt_md3 as fmt
from . import utils as util


# def gather_shader_info(mesh, texture_dir):
#     ''' Returning uvmap name, texture name list '''
#     uv_maps = {}
#     for material in mesh.materials:
#         nodes = material.node_tree.nodes
#         for node in nodes:
#             if ('Base Color' not in node.inputs or
#                     len(node.inputs['Base Color'].links) <= 0
#                ):
#                 continue

#             base_color = node.inputs['Base Color']
#             link = base_color.links[0]
#             link_node = link.from_node
#             uv_map_name = mesh.uv_layers.active.name
#             if uv_map_name not in uv_maps:
#                 uv_maps[uv_map_name] = []
#             uv_maps[uv_map_name].append(
#                 texture_dir + util.prepare_name(link_node.image.name))

#     uv_maps = [(k, v) for k, v in uv_maps.items()]
#     if len(uv_maps) <= 0:
#         print('Warning: No UV maps found, zero filling will be used')
#         return None, []
#     if len(uv_maps) == 1:
#         return uv_maps[0]

#     print('Warning: Multiple UV maps found, only one will be chosen')
#     return uv_maps[0]


def gather_vertex_info(mesh):
    ''' gather_vertex_info '''
    vertex_to_loop = [0] * len(mesh.vertices)

    for loop in mesh.loops:
        vertex_to_loop[loop.vertex_index] = loop.index

    return vertex_to_loop


def interp(a, b, t):
    ''' interp '''
    return (b - a) * t + a


def find_interval(vs, t):
    ''' find_interval '''
    a, b = 0, len(vs) - 1
    if t < vs[a]:
        return None, a
    if t > vs[b]:
        return b, None
    while b - a > 1:
        c = (a + b) // 2
        if vs[c] > t:
            b = c
        else:
            a = c
    assert vs[a] <= t <= vs[b]
    return a, b


# ########### #
# hypov8 new. #
def pack_tag_new(self, name, rotate):
    ''' pack tag. replacement '''
    tag = self.scene_objects[name]
    # m = tag.matrix_basis.transposed()
    # loc = [[tag.location.x, tag.location.y, tag.location.z]]
    m = tag.matrix_world.transposed()
    tagMat = Matrix.decompose(tag.matrix_world)[0]
    loc = [[tagMat.x, tagMat.y, tagMat.z]]

    rot = [tuple(m[j].xyz) for j in range(3)]
    # optional rotare
    if rotate:
        rotate_tags(self, loc, rot)

    return fmt.Tag.pack(
        name=util.prepare_name(tag.name),
        origin=tuple(loc[0]),
        axis=sum(rot, ()))


def pack_animated_tags_bin_new(self):
    ''' pack animated tag binary '''
    return b''.join(self.frameTagData)


def rotate90(data):
    ''' rotate vertex position  '''
    for i, v in enumerate(data):
        data[i] = v[1], -v[0], v[2]


def rotate180(data):
    ''' rotate vertex normal '''
    for i, v in enumerate(data):
        data[i] = -v[0], -v[1], v[2]


def rotate270(data):
    ''' rotate vertex normal '''
    for i, v in enumerate(data):
        data[i] = -v[1], v[0], v[2]


def rotate_objects(self, frData, frame):
    ''' rotate object '''
    for oIdx in range(len(frData[frame])):
        if self.ui_opt_rotate == util.ROTATE_90:
            rotate90(frData[frame][oIdx][IDX_XYZ_V])
            rotate90(frData[frame][oIdx][IDX_XYZ_VN])
        elif self.ui_opt_rotate == util.ROTATE_180:
            rotate180(frData[frame][oIdx][IDX_XYZ_V])
            rotate180(frData[frame][oIdx][IDX_XYZ_VN])
        else:
            rotate270(frData[frame][oIdx][IDX_XYZ_V])
            rotate270(frData[frame][oIdx][IDX_XYZ_VN])


def rotate_tags(self, pos, rot):
    ''' rotate tags'''
    if self.ui_opt_rotate == util.ROTATE_90:
        rotate90(pos)
        rotate90(rot)
    elif self.ui_opt_rotate == util.ROTATE_180:
        rotate180(pos)
        rotate180(rot)
    else:
        rotate270(pos)
        rotate270(rot)



# ==================================
# md2/mdx plugin scene data capture
# =================================

# self.frameData[frames][objects][idx]

IDX_IDC_FC = 0  # indices (face)
IDX_XYZ_V = 1   # xyz (pos vert)
IDX_XYZ_VN = 2  # xyz (pos vert normal)
IDX_XY_UV = 3   # XY (pos UV)
IDX_I_FACE = 4  # COUNT (face)
IDX_I_VERT = 5  # COUNT (vertex)


def getMeshArrays_fn(self, context,
                     obj_group_names=None,
                     getUV=False,
                     apply_modifyer=True,
                     global_cords=True):
    '''
    Return collapsed mesh data at current frame.

    :param obj_group_names: The object data to load.
    :type string:     object array.
    :param getUV:     get uv data?
    :type getUV:      bool
    :param apply_modifyer: apply modifier?
    :type apply_modifyer:  bool

    :rtype: array
    :return: obj_array(
        : IDX_IDC_FC = 0  # indices (vert)
        : IDX_XYZ_V = 1   # xyz (pos vert)
        : IDX_XYZ_VN = 2  # xyz (pos vert normal)
        : IDX_XY_UV = 3   # XY (pos UV)
        : IDX_I_FACE = 4  # COUNT (face)
        : IDX_I_VERT = 5  # COUNT (vertex)
    )
    '''

    # convert poly to tri
    def triangulateMesh_fn(context, obj, apply_modifyer, global_cords):
        ''' convert poly to triangles '''
        me = None
        if util.check_version(2, 80, 0) >= 0:  # B2.8
            try:
                me = obj.to_mesh()
            except RuntimeError:
                return None
        else:  # B2.79
            try:
                me = obj.to_mesh(
                    context.scene,
                    apply_modifyer,
                    calc_tessface=False,
                    settings='PREVIEW')  # 'RENDER' 'PREVIEW')
            except RuntimeError:
                return None  # return None
            # mesh.calc_tessface()
        if me is None:
            return None

        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(
            bm,
            quad_method=util.set_quad_method('FIXED'), # BEAUTY
            ngon_method=util.set_ngon_method('CLIP'), # BEAUTY
            faces=bm.faces)  # triaglulate
        bm.to_mesh(me)
        bm.free()
        if global_cords: # get vertex pos in global cords
            me.transform(obj.matrix_world)
        if obj.matrix_world.determinant() < 0.0:
            me.flip_normals()
            print("Note: transform is negative, normals fliped")

        return me
    # done triangulateMesh_fn()

    def gather_vertices_279(me, vn_loops, uvmap_data):
        ''' gather_vertices_279. use in old blender ver.
            build new faces with unique vert/uv.
            added calculating corner normals for proper spliting
        '''
        md3vert_to_loop = []
        loop_to_md3vert = []
        index = {}
        for i, loop in enumerate(me.loops):
            key = (
                int(loop.vertex_index),
                tuple(vn_loops[i]), #loop.normal),
                tuple(uvmap_data[i].uv), # TODO fixed?
            )
            md3id = index.get(key, None)
            if md3id is None:
                md3id = len(md3vert_to_loop)
                index[key] = md3id
                md3vert_to_loop.append(i)
            loop_to_md3vert.append(md3id)
        del index
        return md3vert_to_loop, loop_to_md3vert

    def veckey3d(v, nMatrix):
        '''  '''
        v = nMatrix @ v # B2.8
        v.normalize()
        return round(v.x, 4), round(v.y, 4), round(v.z, 4)

    def veckey3d_279(v, nMatrix):
        '''  '''
        v = nMatrix * v # B2.79
        v.normalize()
        return round(v.x, 4), round(v.y, 4), round(v.z, 4)

    def printNorms(loops):
        print('vn...')
        for v in loops:
            print(v.normal)

    def get_vertex_normal_loops(me, nMatrix):
        ''' vertex normal for loops '''
        if not hasattr(me, "calc_normals_split"):
            vn_loops = [veckey3d(vn.vector, nMatrix)
                        for vn in me.corner_normals]
        else:
            # me.calc_normals()
            # printNorms(me.loops)
            me.calc_normals_split()
            if util.check_version(2, 80, 0) >= 0:
                vn_loops = [veckey3d(vn.normal, nMatrix)
                            for vn in me.loops]
            else:
                vn_loops = [veckey3d_279(vn.normal, nMatrix)
                            for vn in me.loops]
            # me.free_normals_split() # mesh deleted anyway
            # printNorms(me.loops)
        return vn_loops

    def fillMeshArrays(me, get_uv, uv_layer, nMatrix, ob_idx):
        '''
        generate arrays
        '''
        loops = me.loops

        # TODO. split face by skin index...
        if get_uv:
            me.calc_loop_triangles()
            self.face_mat_id[ob_idx] = [f.material_index for f in me.polygons]
            # for f in me.polygons:
            #     print('face: {} matId: {} vn: {}'.format(f.index, f.material_index, f.normal))

        vn_loops = get_vertex_normal_loops(me, nMatrix)

        # new loop/vertex list from uv islands
        # if len(self.md3vert_to_loop) == 0:
        if get_uv:
            self.md3vert_to_loop[ob_idx], self.loop_to_md3vert[ob_idx] = \
                gather_vertices_279(me, vn_loops, uv_layer)

        # counters
        face_count = len(me.polygons)

        # Vertex position #
        tmp_XYZ_vert = [(v.co[:]) for v in [
                        me.vertices[loops[i].vertex_index]
                        for i in self.md3vert_to_loop[ob_idx]]]

        # UV list #
        tmp_XY_uv = []
        if get_uv:
            tmp_XY_uv = [(uv_layer[i].uv[:]) for i in self.md3vert_to_loop[ob_idx]]

        # Vertex normals #
        tmp_XYZ_norm = [(vn_loops[i]) for i in self.md3vert_to_loop[ob_idx]]

        # face indices #
        tmp_IDC_face = [(self.loop_to_md3vert[ob_idx][i+0],
                         self.loop_to_md3vert[ob_idx][i+1],
                         self.loop_to_md3vert[ob_idx][i+2])
                        for i in range(0, face_count*3, 3)]

        # cleanup
        # md3vert_to_loop, loop_to_md3vert,
        del  vn_loops # , me_verts

        return (tmp_IDC_face,  # IDX_IDC_FC = 0  # XYZ indices
                tmp_XYZ_vert,  # IDX_XYZ_V = 1   # XYZ pos
                tmp_XYZ_norm,  # IDX_XYZ_VN = 2  # XYZ vNorm
                tmp_XY_uv,     # IDX_XY_UV = 3   # XY uv
                face_count,    # IDX_I_FACE = 4  # COUNT FACE
                len(tmp_XYZ_vert)) # IDX_I_VERT = 5  # COUNT VERT
    # done fillMeshArrays() #
    # ##################### #

    def return_data_arrays(context, obj_group_names, apply_modifyer):
        out_data = []

        if len(obj_group_names) <= 0:
            raise Exception("No mesh in array")

        if util.check_version(2, 80, 0) >= 0:  # B2.80
            depsgraph = context.evaluated_depsgraph_get()
            for ob_idx, o_name in enumerate(obj_group_names):
                ob = bpy.data.objects[o_name]
                eval_obj = ob.evaluated_get(depsgraph) \
                    if apply_modifyer else ob.original
                me = triangulateMesh_fn(context, \
                    eval_obj, apply_modifyer, global_cords)
                if me is None:
                    continue #TODO fail export...
                if len(me.uv_layers) <= 0:
                    me.uv_layers.new()  # add uv map
                uv_layer = me.uv_layers.active.data[:]
                nMatrix = eval_obj.matrix_world.to_3x3().inverted().transposed()
                out_data.append(fillMeshArrays(me, getUV, uv_layer, nMatrix, ob_idx))
                # clean up
                eval_obj.to_mesh_clear()
                del uv_layer
        else:  # B2.79
            for o_name in obj_group_names:
                obj = bpy.data.objects[o_name]
                me = triangulateMesh_fn(context, \
                    obj, apply_modifyer, global_cords)
                if me is None:
                    continue
                if len(me.uv_layers) <= 0:
                    me.uv_textures.new()  # add uv map
                uv_layer = me.uv_layers.active.data[:]
                out_data.append(fillMeshArrays(me, getUV, uv_layer, None, ob_idx))
                # clean up
                bpy.data.meshes.remove(me)
                del uv_layer

        if len(out_data) <= 0:
            raise Exception("No mesh in array")
        return out_data
    # end return_data_arrays

    return return_data_arrays(context, obj_group_names, apply_modifyer=apply_modifyer)
# end getMeshArrays_fn


# ##############################
def setupInternalArrays_fn(self, context):
    '''
    self.frameData[frames][objects][xyz]

    get selected mesh data and store
    also store all viewable mesh for player models
    '''
    start_time = util.printStart_fn()  # reset timmer
    obj_sel = self.sel_ob_names
    scene = context.scene
    start_frame = self.ui_opt_fr_start
    apply_modifyer = True # self.ui_opt_apply_modify
    frData = [] # self.frameData
    tagData = [] # self.frameTagData

    prefix = "Getting mesh data"
    for frame in range(self.num_fr):
        if self.num_fr < 50 or (frame % 20) == 0:
            util.printProgress_fn(frame, self.num_fr, prefix)  # print progress
        # --------------------------------------------------------
        if self.ui_opt_animated: # dont move frame unless animated
            frame_idx = start_frame + frame
            scene.frame_set(frame_idx) # slow
        # --------------------------------------------------------
        #frame data
        frData.append(
            getMeshArrays_fn(
                self, context,
                obj_sel,
                getUV=bool(frame == 0),  # ignore uv for animated frames
                apply_modifyer=apply_modifyer)
        )
        # tag data
        for name in self.sel_tag_names:
            tagData.append(
                pack_tag_new(
                    self,
                    name,
                    bool(self.ui_opt_rotate != util.ROTATE_0))
            )
        # rotate
        if self.ui_opt_rotate != util.ROTATE_0:
            rotate_objects(self, frData, frame)

    util.printDone_fn(start_time, prefix)  # Done.
    return frData, tagData
# end setupInternalArrays_fn #
# ########################## #


def setup_data_fn(self, context):
    ''' build mesh data '''

    # TODO
    def getSkins_fn(obj_sel):
        ''' return skin array '''

        def append_unique_skin(skins, texname):
            ''' check for dupes '''
            if texname and len(texname) > 0:
                if texname not in skins and len(skins) <= fmt.MD3_MAX_SHADERS:
                    skins.append(texname)
                    return 1
            return 0
        # end appendSkins

        # start skins
        start_time = util.printStart_fn()  # reset timmer
        prefix = "Getting Skins"
        util.printProgress_fn(0, 1, prefix)  # print progress
        obSkins = []
        skinCount = 0

        for o_name in obj_sel:
            obj = bpy.data.objects[o_name]
            skins = []
            for mat in obj.data.materials[:]:
                if not mat:
                    continue
                skinCount += append_unique_skin(skins, mat.name)
            obSkins.append(skins)

        util.printDone_fn(start_time, prefix)  # Done.
        return obSkins, skinCount
    #end getSkins_fn

    def buildFrameNames_fn(self, context):
        '''
        sort the markers.
        The marker with the frame number closest to 0 will be the first marker in the list.
        The marker with the biggest frame number will be the last marker in the list
        '''
        prefix = "Getting frame names"
        start_time = util.printStart_fn()  # reset timmer

        name = []
        timeLineMarkers = []
        for marker in context.scene.timeline_markers:
            timeLineMarkers.append(marker)

        timeLineMarkers.sort(key=lambda marker: marker.frame)
        markerIdx = 0
        # delete markers at same frame positions
        if len(timeLineMarkers) > 1:
            markerFrame = timeLineMarkers[len(timeLineMarkers) - 1].frame
            for i in range(len(timeLineMarkers) - 2, -1, -1):
                if timeLineMarkers[i].frame == markerFrame:
                    del timeLineMarkers[i]
                else:
                    markerFrame = timeLineMarkers[i].frame
        for frame in range(self.num_fr):
            frame_idx = frame - self.ui_opt_fr_start + 1

            if self.num_fr < 50 or (frame % 20) == 0:
                util.printProgress_fn(frame, self.num_fr, prefix)

            # build frame names
            if len(timeLineMarkers) != 0:
                fNameIdx = 1
                if markerIdx + 1 != len(timeLineMarkers):
                    if frame >= timeLineMarkers[markerIdx + 1].frame:
                        markerIdx += 1
                        fNameIdx = 1
                    else:
                        fNameIdx += 1
                name.append(timeLineMarkers[markerIdx].name + ('%02d' % fNameIdx))
            else:
                name.append("frame_" + str(frame_idx))

        util.printDone_fn(start_time, prefix)  # Done.
        return name
    # end buildFrameNames_fn

    def calcSharedBBox_fn(self):
        ''' option to make bbox size across all frames the same
            this fixes vertex wobble in parts of mesh that dont move
        '''
        prefix = "Getting bbox data"
        start_time = util.printStart_fn()  # reset timmer

        self.bbox_min = []
        self.bbox_max = []  # clear bbox

        for frame in range(self.num_fr):
            if self.num_fr < 50 or (frame % 20) == 0:
                util.printProgress_fn(frame, self.num_fr, prefix)

            # reset bounding box
            min_ = [9999.0, 9999.0, 9999.0]
            max_ = [-9999.0, -9999.0, -9999.0]
            meshes = self.frameData[frame]
            for tmp_mesh in meshes:
                for vert in tmp_mesh[IDX_XYZ_V]:
                    for i in range(3):
                        min_[i] = min(min_[i], vert[i])
                        max_[i] = max(max_[i], vert[i])
            # add new bbox for each frame
            self.bbox_min.append(min_)
            self.bbox_max.append(max_)

        util.printDone_fn(start_time, prefix)  # Done.
    # end  calcSharedBBox_fn

    self.skinData, self.numSkins = getSkins_fn(self.sel_ob_names)  # get texture names
    self.frameNames = buildFrameNames_fn(self, context)  # setup frame names
    self.frameData, self.frameTagData = setupInternalArrays_fn(self, context)

    calcSharedBBox_fn(self)       # get min/max dimensions

    print(util.STR_SPACER2)
# end setup_data_fn #
# ################# #


class MD3_Exporter_Data:
    """ _ """
    def __init__(
            self,
            filename,
            ui_opt_animated=False,
            ui_opt_fr_start=0,
            ui_opt_fr_end=40,
            ui_opt_rotate=0,
            ui_opt_kpq3_hd=False
        ):
        self.filename = filename
        self.ui_opt_animated = ui_opt_animated
        self.ui_opt_fr_start = ui_opt_fr_start
        self.ui_opt_fr_end = ui_opt_fr_end
        self.ui_opt_rotate = ui_opt_rotate
        self.ui_opt_kpq3_hd = ui_opt_kpq3_hd

        self.sel_ob_names = []
        self.sel_tag_names = []
        self.scene_objects = bpy.context.scene.objects
        self.mdl_name = ""
        self.md3vert_to_loop = []
        self.loop_to_md3vert = []
        self.face_mat_id = []

        self.mesh = None
        self.mesh_uvmap_name = None
        self.mesh_shader_list = None
        self.num_fr = 0
        # self.surf_names = []
        self.frameData = []
        self.frameNames = []
        self.frameDataBBox = []
        self.skinData = []
        self.tag_names = []
        self.ob_sel_names = []
        self.mesh_vco = None
        self.mesh_matrix = None
        self.mesh_sk_rel = None
        self.mesh_sk_abs = None



def MD3_Exporter_KPQ3(
    filepath,
    *,
    ui_opt_animated=False,
    ui_opt_fr_start=0,
    ui_opt_fr_end=40,
    ui_opt_rotate=0,
    ui_opt_kpq3_hd=False,
    obj_selected=None
):
    """ export md3 """

    def pack_surface_shader(self, i):
        ''' pack_surface_shader '''

        return fmt.Shader.pack(
            name=util.prepare_name(self.mesh_shader_list[i]),
            index=i,
        )

    def pack_surface_triangle(self, objIdx, i):
        ''' pack_surface_triangle '''
        a = self.frameData[0][objIdx][IDX_IDC_FC][i][0]
        b = self.frameData[0][objIdx][IDX_IDC_FC][i][1]
        c = self.frameData[0][objIdx][IDX_IDC_FC][i][2]
        return fmt.Triangle.pack(a, c, b)

    def pack_surface_vert(self, frame, objIdx, vIdx, bBoxSc):
        ''' pack_surface_vert '''
        # v = vIdx*3
        v1 = self.frameData[frame][objIdx][IDX_XYZ_V][vIdx][0]
        v2 = self.frameData[frame][objIdx][IDX_XYZ_V][vIdx][1]
        v3 = self.frameData[frame][objIdx][IDX_XYZ_V][vIdx][2]
        norm = self.frameData[frame][objIdx][IDX_XYZ_VN][vIdx]

        # self.frameDataBBox[fr][ [min],[max],[centre],[scale] ]
        if self.ui_opt_kpq3_hd:
            # round to nearest grid. less wooble (SHORT_SIZE)
            # range -32768 -> +32767
            v1 = round((v1 - bBoxSc[0][0]) * bBoxSc[3][0]) - 32768 #shift to short
            v2 = round((v2 - bBoxSc[0][1]) * bBoxSc[3][1]) - 32768 #shift to short
            v3 = round((v3 - bBoxSc[0][2]) * bBoxSc[3][2]) - 32768 #shift to short #32767

        return fmt.Vertex.pack(v1, v2, v3, norm)

    def pack_surface_st(self, objIdx, vIdx):
        ''' pack_surface_st '''
        s, t = self.frameData[0][objIdx][IDX_XY_UV][vIdx]
        return fmt.TexCoord.pack(s, t)

    def pack_surface(self, surf_name, obIdx):
        ''' pack_surface
            no vertex pos data
        '''
        obj = self.scene_objects[surf_name]
        self.mesh_shader_list = self.skinData[obIdx]
        # gather_shader_info(self.mesh, self.texture_dir)

        nShade = len(self.mesh_shader_list)
        nTris = self.frameData[0][obIdx][IDX_I_FACE]
        nVerts = self.frameData[0][obIdx][IDX_I_VERT]

        # new surface
        f = util.OffsetBytesIO(start_offset=fmt.Surface.size)
        f.mark('offShaders')
        f.write(b''.join([pack_surface_shader(self, i) for i in range(nShade)]))

        f.mark('offTris')
        f.write(b''.join([pack_surface_triangle(self, obIdx, i) for i in range(nTris)]))

        f.mark('offST')
        f.write(b''.join([pack_surface_st(self, obIdx, i) for i in range(nVerts)]))

        f.mark('offVerts')
        for frame in range(self.num_fr):
            minMaxOrigin = self.frameDataBBox[frame] # [[min.xyz][max.xyz][origin.xyz]]
            f.write(b''.join([pack_surface_vert(self, frame, obIdx, i, minMaxOrigin)
                              for i in range(nVerts)]))

        f.mark('offEnd')

        if obIdx > 0:
            print(util.STR_SPACER1)
        print(
            '{:16s}{}{}\n'.format('Surface name:', surf_name, '')  +
            '{:16s}{}{}\n'.format('Num triangle:', nTris, ' (Too many!)' if nTris > 8192 else '') +
            '{:16s}{}{}\n'.format('Num vertex:', nVerts, ' (Too many!)' if nVerts > 4096 else '') +
            '{:16s}{}{}  '.format('Num shader:', nShade, ' (Too many!)' if nShade > 256 else '')
        )
        # print('Shader info:')
        print(self.mesh_shader_list)

        return fmt.Surface.pack(
            magic=fmt.MAGIC,
            name=util.prepare_name(obj.name),
            flags=0,  # ignored
            nFrames=self.num_fr,
            nShaders=nShade,
            nVerts=nVerts,
            nTris=nTris,
            **f.getoffsets()
        ) + f.getvalue()
    # end pack_surface #
    # ################ #

    def get_frame_data(self, fr):
        '''
        TODO option from 0,0,0 or centre?
        return
            min-XYZ,
            max-XYZ,
            radius # cull from centre origin to radius (distance)
        '''
        xyz_min = Vector((999999999.0, 999999999.0, 999999999.0))
        xyz_max = Vector((-999999999.0, -999999999.0, -999999999.0))

        for ob in self.frameData[fr]:
            for co in ob[IDX_XYZ_V]:
                xyz_min = Vector(
                    (min(co[0], xyz_min.x), min(co[1], xyz_min.y), min(co[2], xyz_min.z)))
                xyz_max = Vector(
                    (max(co[0], xyz_max.x), max(co[1], xyz_max.y), max(co[2], xyz_max.z)))

        x, y, z = xyz_max.x-xyz_min.x, \
                  xyz_max.y-xyz_min.y, \
                  xyz_max.z-xyz_min.z
        center = Vector((
            xyz_min.x+(x*0.5),
            xyz_min.y+(y*0.5),
            xyz_min.z+(z*0.5)))

        rad = max(Vector(center - xyz_min).length, Vector(xyz_max - center).length)
        xMax = xyz_max.x - xyz_min.x  # bbox size
        yMax = xyz_max.y - xyz_min.y  # bbox size
        zMax = xyz_max.z - xyz_min.z  # bbox size
        scaleX = 1.0 if xMax == 0.0 else float(fmt.SHORT_SIZE/xMax)
        scaleY = 1.0 if yMax == 0.0 else float(fmt.SHORT_SIZE/yMax)
        scaleZ = 1.0 if zMax == 0.0 else float(fmt.SHORT_SIZE/zMax)
        ##########################
        ######## HD scale ########
        self.frameDataBBox[fr] = (
            (xyz_min.x, xyz_min.y, xyz_min.z),
            (xyz_max.x, xyz_max.y, xyz_max.z),
            (center.x, center.y, center.z),
            (scaleX, scaleY, scaleZ))
        ######## HD scale #######
        #########################
        return {
            'minBounds': (xyz_min.x, xyz_min.y, xyz_min.z),
            'maxBounds': (xyz_max.x, xyz_max.y, xyz_max.z),
            'localOrigin': (center.x, center.y, center.z),
            'radius': rad, # quick cull of objects in mesh
        }
    # end get_frame_data

    def pack_frame(self, fr):
        ''' build header data for each frame '''
        return fmt.Frame.pack(
            #localOrigin=(0.0, 0.0, 0.0),
            name=self.frameNames[fr],
            **get_frame_data(self, fr)
        )

    if obj_selected is None:
        raise ValueError("No target objects found")

    md3Data = MD3_Exporter_Data(
        filepath, ui_opt_animated, ui_opt_fr_start,
        ui_opt_fr_end, ui_opt_rotate, ui_opt_kpq3_hd)

    context = bpy.context

    # obj_sel = util.get_objects_selected(context)
    for o in obj_selected:
        if util.get_hide(o):  # skip hidden objects
            continue
        if o.type == 'MESH':
            md3Data.sel_ob_names.append(o.name) # store selected mesh obj's
        elif o.type == 'EMPTY':
            md3Data.sel_tag_names.append(o.name)

    # TODO model-only/tag-only?
    if len(md3Data.sel_ob_names) == 0 and len(md3Data.sel_tag_names) == 0:
        raise Exception("No valid mesh/tag avalible")

    start_time = util.printStart_fn()
    print("\n" + util.STR_SPACER2 +
          "\nExporting: {}".format(md3Data.filename))
    print(util.STR_SPACER2)

    # get from first frame only
    obj_count = len(md3Data.sel_ob_names)
    md3Data.md3vert_to_loop = [None] * obj_count
    md3Data.loop_to_md3vert = [None] * obj_count
    md3Data.face_mat_id = [None] * obj_count

    def get_frame_count(self):
        ''' get frame count '''
        retFrames = 0
        if self.ui_opt_animated:
            retFrames = 1 + self.ui_opt_fr_end - self.ui_opt_fr_start
            if retFrames > fmt.MD3_MAX_FRAMES:
                retFrames = fmt.MD3_MAX_FRAMES
                print("Warning: max frames hit (%i)" % (fmt.MD3_MAX_FRAMES))
        else:
            retFrames = 1
        return retFrames

    def get_bin_data(self):
        frames_bin = [pack_frame(self, fr) for fr in range(self.num_fr)] # calc bbox first
        tags_bin = pack_animated_tags_bin_new(self) # self.pack_animated_tags()
        surfaces_bin = [pack_surface(self, n, i) for i, n in enumerate(self.sel_ob_names)]
        return frames_bin, tags_bin, surfaces_bin

    md3Data.num_fr = get_frame_count(md3Data)
    md3Data.frameDataBBox = [None] * md3Data.num_fr
    setup_data_fn(md3Data, context) # get mesh current data and place in array
    frames_bin, tags_bin, surfaces_bin = \
        get_bin_data(md3Data)


    def set_model_name(self, sc_name):
        '''fixed string size. dont overfow'''
        st_empty = '\0' * 64
        l = min(len(sc_name), 58)
        if self.ui_opt_kpq3_hd:
            return sc_name[0:l] + st_empty[l:59] + 'KPQ3'+'\0'
        return sc_name[0:l] + st_empty[l:63]

    md3Data.mdl_name = set_model_name(md3Data, context.scene.name)
    # end new

    def write_model_file(self, frames_bin, tags_bin, surfaces_bin):
        ''' write md3 file  '''
        num_surf = len(surfaces_bin)
        num_tag = len(self.sel_tag_names)
        num_fr = self.num_fr

        if num_surf == 0:
            print("WARNING: There're no visible surfaces to export")

        f = util.OffsetBytesIO(start_offset=fmt.Header.size)
        f.mark('offFrames')
        f.write(b''.join(frames_bin))
        f.mark('offTags')
        f.write(tags_bin)
        f.mark('offSurfaces')
        f.write(b''.join(surfaces_bin))
        f.mark('offEnd')

        with open(self.filename, 'wb') as file:
            file.write(fmt.Header.pack(
                magic=fmt.MAGIC,
                version=fmt.VERSION,
                modelname=self.mdl_name, #self.scene.name,
                flags=0,  # ignored
                nFrames=num_fr,
                nTags=num_tag,
                nSurfaces=num_surf,
                nSkins=0,  # count of skins, ignored
                **f.getoffsets()
            ))
            file.write(f.getvalue())

        # print output details
        print(util.STR_SPACER2)
        print(
            '{:26s}{}{}\n'.format('Model name:', self.mdl_name, '')  +
            '{:26s}{}{}\n'.format('Num frames:', num_fr, ' (Too many!)' if num_fr > 1024 else '') +
            '{:26s}{}{}\n'.format('Num surface:', num_surf, ' (Too many!)' if num_surf > 32 else '') +
            '{:26s}{}{}  '.format('Num tag:', num_tag, ' (Too many!)' if num_tag > 16 else '')
        )

    write_model_file(md3Data, frames_bin, tags_bin, surfaces_bin)

        # print('nFrames={} nSurfaces={}'.format(self.num_fr, len(surfaces_bin)))
    util.printDone_fn(start_time, "Model Export")  # Done.
    # self.report({'INFO'}, "Export Model: Done")
    print(util.STR_SPACER2)
