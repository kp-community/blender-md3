"""
 TODO: different normals for shape keys
 TODO: merge vertices near sharp edges (there is a disconnected surface now)
 TODO: use_smooth=False for flat faces (all vertex normal equal)
"""

# pylint: disable=multiple-statements, fixme, invalid-name
#   locally-disabled,line-too-long

# from ctypes import util
import os.path
import bpy
# import bmesh
from mathutils import Vector, Matrix
from bpy_extras.image_utils import load_image  # hy:
from . import fmt_md3 as fmt
from . import utils as util  # hy: backward compatable


# def guess_texture_filepath(modelpath, imagepath):
#     fileexts = ('', '.png', '.tga', '.jpg', '.jpeg')
#     modelpath = os.path.normpath(os.path.normcase(modelpath))
#     modeldir, _ = os.path.split(modelpath)
#     imagedir, imagename = os.path.split(os.path.normpath(os.path.normcase(imagepath)))  # todo strip extension
#     previp = None
#     ip = imagedir
#     while ip != previp:
#         if ip in modeldir:
#             pos = modeldir.rfind(ip)
#             nameguess = os.path.join(modeldir[:pos + len(ip)], imagedir[len(ip):], imagename)
#             for ext in fileexts:
#                 yield nameguess + ext
#         previp = ip
#         ip, _ = os.path.split(ip)
#     nameguess = os.path.join(modeldir, imagename)
#     for ext in fileexts:
#         yield nameguess + ext


def get_tag_matrix_basis(data):
    basis = Matrix.Identity(4)
    for j in range(3):
        basis[j].xyz = data.axis[j::3]
    basis.translation = Vector(data.origin)
    return basis


class MD3_Combine_KPQ3:
    '''combin model parts'''
    def __init__(self, context):
        self.context = context
        self.tag_body_nodeID = None
        self.tag_head_nodeID = None
        self.tag_wep_nodeID = None
        self.tag_flash_nodeID = None
        self.objects = []

    def __call__(self):
        ''' __call__ '''
        array_legs = []
        array_body = []
        array_head = []
        array_wep = []
        # tag_legs_nodeID = None

        def setupObjectsAsGroups_fn(self):

            def move_tagToTop(array_, tag_name):
                sLen = len(tag_name)
                # for x in range(0, len(array_))/:
                #     tmpStr = array_[x].name[:sLen]
                #     if tmpStr == tag_name:
                #         array_[0], array_[x] = array_[x], array_[0]  # swap
                #         break  # exit  # found
                # return array_
                for x, data in enumerate(array_):
                    tmpStr = data.name[:sLen]
                    if tmpStr == tag_name:
                        array_[0], array_[x] = array_[x], array_[0]  # swap
                        break  # exit  # found
                return array_
            # end move_tagToTop

            for obj in self.objects:
                if obj.type not in ('MESH', 'EMPTY'):
                    continue

                firstletter = obj.name[0:2]  # substring obj.name 1 2 as name
                tagname = obj.name[0:4]  # substring obj.name 1 4 as name
                objectsName = obj.name  # string

                # asigne each part to a group. eg.. tag_torso to group_body
                discard = True
                if tagname == "tag_":
                    if objectsName[:9] == "tag_torso":
                        if objectsName[9:13] == ".low":
                            self.tag_body_nodeID = obj
                            array_legs.append(obj)
                            discard = False
                    elif objectsName[:8] == "tag_head":
                        if objectsName[8:12] == ".upp":
                            self.tag_head_nodeID = obj
                            array_head.append(obj)
                            discard = False
                    elif objectsName[:10] == "tag_weapon":
                        if objectsName[10:14] == ".upp":
                            self.tag_wep_nodeID = obj
                            array_body.append(obj)
                            discard = False
                    elif objectsName[:9] == "tag_flash":
                        # if objectsName[9:13] == ".sho":  # note only 1
                        self.tag_flash_nodeID = obj
                        array_wep.append(obj)
                        discard = False
                    if discard:
                        # print("%-16s %s" % ("Discard tag:", objectsName))
                        continue
                #  end tag asigments
                elif firstletter == "l_":
                    array_legs.append(obj)
                elif firstletter == "u_":
                    array_body.append(obj)
                elif firstletter == "w_":
                    array_wep.append(obj)
                elif firstletter == "h_":
                    array_head.append(obj)
                else:
                    # print("%-16s %s" % ("Unused object:", obj.name))
                    continue

                # print("%-16s %s" % ("added object:", obj.name))
            #  end adding each mesh object to array

            # sort list
            move_tagToTop(array_legs, "tag_torso")
            move_tagToTop(array_body, "tag_weapon")
            move_tagToTop(array_head, "tag_head")
            move_tagToTop(array_wep, "tag_flash")

        # end function set model groups

        def moveChild_tag_fn(child_f, parent_f):
            if parent_f is None or child_f is None:
                return

            child_f.parent = parent_f

        def moveChild_mesh_fn(grouped_md3_f, parent_f):
            if parent_f is None:
                return
            for child in grouped_md3_f:
                if (child.name[:4] == "tag_" or child.parent):
                    continue
                child.parent = parent_f
                child.location = (0, 0, 0)
                child.rotation_quaternion = (1, 0, 0, 0)
        # end moveChild_mesh_fn

        print("---- Start Assembling Model -----")
        self.objects = bpy.context.visible_objects
        setupObjectsAsGroups_fn(self)
        moveChild_mesh_fn(array_wep, self.tag_wep_nodeID)  # self.obj_out
        moveChild_mesh_fn(array_head, self.tag_head_nodeID)
        moveChild_mesh_fn(array_body, self.tag_body_nodeID)

        # move tag to tag/parent then link
        moveChild_tag_fn(self.tag_flash_nodeID, self.tag_wep_nodeID)  # move tag_flash to tag_wep
        moveChild_tag_fn(self.tag_wep_nodeID, self.tag_body_nodeID)  # move tag_wep to tag_body
        moveChild_tag_fn(self.tag_head_nodeID, self.tag_body_nodeID)  # move tag_head to tag_body
        print("---- Finished Assembling Model -----")


class MD3_Importer_KPQ3:
    """ _ """
    def __init__(self, filename, ui_attach, ui_readSkins):
        self.context = bpy.context
        # self._tris = [] #temp
        # self._verts = [] #temp
        self.mesh = None
        self.verts = []
        self.tris = []

        self.mesh_name = ""
        self.material = None
        self.filename = filename
        self.ui_attach = ui_attach
        self.ui_readSkins = ui_readSkins
        self.skinsArray = []
        self.file = None
        self.header = []
        self.is_kpq3_hd = False
        self.fNameMD3 = ""
        self.mesh_collect = None
        self.frames = []
        self.tags = []

    @property
    def scene(self):
        return self.context.scene

    def readHDModel(self):
        ''' check for KPQ3 in model name'''
        self.file.seek(8+59)
        hdStr = self.unpack(fmt.ModelHD)
        if hdStr.name == b'KPQ3':
            return True
        return False

    def read_n_items(self, n, offset, func):
        self.file.seek(offset)
        return [func(i) for i in range(n)]

    def unpack(self, rtype):
        return rtype.funpack(self.file)

    def read_frame(self, i):
        return self.unpack(fmt.Frame)

    def create_tag(self, i):
        data = self.unpack(fmt.Tag)
        print("tag  ID:%d  name:%s" % (i, data.name))
        bpy.ops.object.add(type='EMPTY') # tag = bpy.data.objects.new("empty", None)
        tag = bpy.context.object
        tag.name = data.name
        tag.name += '.' + self.fNameMD3  # hy: append group name it belongs to
        util.set_empty_draw_type(tag, 'ARROWS')  # tag.empty_draw_type = 'ARROWS'
        tag.rotation_mode = 'QUATERNION'
        tag.matrix_basis = get_tag_matrix_basis(data)
        util.set_select_state(context=tag, opt=False)  # hy: de-select
        return tag

    def read_tag_frame(self, i):
        tag = self.tags[i % self.header.nTags]
        data = self.unpack(fmt.Tag)
        tag.matrix_basis = get_tag_matrix_basis(data)
        frame = i # self.header.nTags
        tag.keyframe_insert('location', frame=frame, group='LocRot')
        tag.keyframe_insert('rotation_quaternion', frame=frame, group='LocRot')

    def read_surface_triangle(self, i):
        """ read triangle indices """
        data = self.unpack(fmt.Triangle)
        self.tris[i] =((data.a, data.c, data.b))

    def read_surface_vert(self, i):
        """ read vertex positions """
        if self.is_kpq3_hd:
            data = self.unpack(fmt.VertexHD) # dont scale vertex yet
            self.verts[i] = ((data.x, data.y, data.z)) # set shapekey data. TODO
        else:
            data = self.unpack(fmt.Vertex)
            self.verts[i] = ((data.x, data.y, data.z))# set shapekey data
        # ignoring data.normal here

    def finish_surface_triangle(self):
        """ create mesh from tri faces """
        self.mesh = bpy.data.meshes.new(self.mesh_name)
        self.mesh.from_pydata(self.verts, [], self.tris)
        self.mesh.update()
        # smooth
        for p in self.mesh.polygons:
            p.use_smooth = True
        util.set_auto_smooth(self.mesh, 180)
        self.mesh.validate()
        if hasattr(self.mesh, 'calc_normals'):
            self.mesh.calc_normals()

    # TODO unused
    def read_surface_normals(self, i):
        """ _ """
        data = self.unpack(fmt.Vertex)
        self.mesh.vertices[i].normal = Vector(data.normal)

    def scaleHDVertex(self, frame):
        """ _ """
        fr = self.frames[frame]
        # scX = fr.localOrigin[0] - fr.minBounds[0]
        # scY = fr.localOrigin[1] - fr.minBounds[1]
        # scZ = fr.localOrigin[2] - fr.minBounds[2]
        scX = fr.maxBounds[0] - fr.minBounds[0]
        scY = fr.maxBounds[1] - fr.minBounds[1]
        scZ = fr.maxBounds[2] - fr.minBounds[2]

        # keep orig position(faulty model, cant /0)
        # scX = 1.0 if scX == 0.0 else (fmt.SHORT_SIZE+1) / scX
        # scY = 1.0 if scY == 0.0 else (fmt.SHORT_SIZE+1) / scY
        # scZ = 1.0 if scZ == 0.0 else (fmt.SHORT_SIZE+1) / scZ
        scX = scX / (fmt.SHORT_SIZE)
        scY = scY / (fmt.SHORT_SIZE)
        scZ = scZ / (fmt.SHORT_SIZE)

        for v in self.verts:
            posX = v.co.x + fmt.SHORT_HALF
            posY = v.co.y + fmt.SHORT_HALF
            posZ = v.co.z + fmt.SHORT_HALF
            scX_ = posX*scX + fr.minBounds[0]
            scY_ = posY*scY + fr.minBounds[1]
            scZ_ = posZ*scZ + fr.minBounds[2]
            v.co = Vector((scX_, scY_, scZ_))

    def read_mesh_animation(self, obj, data, start_pos):
        ''' mesh has animations. apply to shape keys
            dont use base frame for animations. it get into a corupted state with re-anim...
            TODO: ensure MD3 has linear frame interpolation
        '''
         # adding first frame, which is already loaded
        obj.shape_key_add(name="Basis") #self.frames[0].name)  #base
        self.mesh.shape_keys.use_relative = False

        # hypov8 TODO choice: vertex animation
        pos = start_pos + data.offVerts
        for fr_idx in range(0, data.nFrames):
            # use shape keys for every animation(dont use base)
            shape_key = obj.shape_key_add(name="Frame_%03d" % (fr_idx)) #self.frames[fr_idx].name)
            sk_data = shape_key.data
            #read file
            self.read_n_items(
                data.nVerts, pos + fr_idx * fmt.Vertex.size * data.nVerts, self.read_surface_vert)
            flat = [c for p in self.verts for c in p]
            sk_data.foreach_set("co", flat)

            #scale HD vertex positions
            if self.is_kpq3_hd:
                self.scaleHDVertex(fr_idx)

        # set_object_active(bpy.context, obj)
        # self.context.object.active_shape_key_index = 0
        obj.active_shape_key_index = 0

        # bpy.ops.object.shape_key_retime()  # hy: causes key 0 to shift to 10.0 in 2.79
        # ofs = 1 if bpy.app.version < (2, 80) else 0
        for fr_idx in range(data.nFrames):
            self.mesh.shape_keys.eval_time = 10.0 * (fr_idx+1)  # starts at 1
            self.mesh.shape_keys.keyframe_insert('eval_time', frame=fr_idx)

       # add new HD

        # hy: fix for q3toKP using non integer frame placement. this will help Q3 editing too
        for sk in self.mesh.shape_keys.key_blocks:
            sk.interpolation = 'KEY_LINEAR'  # 'KEY_CARDINAL', 'KEY_CATMULL_ROM', 'KEY_BSPLINE')

    def read_surface_ST(self, i):
        ''' read_surface_ST '''
        data = self.unpack(fmt.TexCoord)
        return (data.s, data.t)

    def make_surface_UV_map(self, uv, uvdata):
        ''' make_surface_UV_map '''
        for poly in self.mesh.polygons:
            for i in range(poly.loop_start, poly.loop_start + poly.loop_total):
                vidx = self.mesh.loops[i].vertex_index
                uvdata[i].uv = uv[vidx]
            # uvdata[i].image

    def read_surface_shader(self, i):
        ''' read_surface_shader '''
        def setupMatNodes():
            # hy:
            # get materal node/links
            self.material.use_nodes = True
            mat_nodes = self.material.node_tree.nodes
            mat_links = self.material.node_tree.links
            # delete existing nodes
            while mat_nodes:
                mat_nodes.remove(mat_nodes[0])

            # create diffuse/texture/output nodes
            node_tex = mat_nodes.new("ShaderNodeTexImage")  # image texture
            node_diff = mat_nodes.new(type='ShaderNodeBsdfDiffuse')  # simple shader
            node_out_mat = mat_nodes.new(type='ShaderNodeOutputMaterial')  # output Cycles
            # move nodes
            node_tex.location = Vector((-350, -80))
            node_out_mat.location = Vector((250, 0))
            # create links
            mat_links.new(node_diff.outputs['BSDF'], node_out_mat.inputs['Surface'])
            mat_links.new(node_tex.outputs['Color'], node_diff.inputs['Color'])

            if bpy.app.version < (2, 80):  # output blender render v2.79
                node_output = mat_nodes.new(type='ShaderNodeOutput')
                mat_links.new(node_tex.outputs['Color'], node_output.inputs['Color'])
                node_output.location = Vector((250, -120))

            return node_tex

        def loadImage(mdlPath, filePath):
            file_ext = ('.tga', '.jpg', '.jpeg', '.png')
            dirname = os.path.dirname(filePath)
            mdlDir = os.path.dirname(mdlPath)
            fileName = os.path.basename(mdlPath)
            fName, _ = os.path.splitext(fileName)

            # check model folder first
            for ext in file_ext:
                image = load_image(fName + ext, dirname=dirname,
                    check_existing=True, force_reload=True)
                if image:
                    return image

            # merge md3 path with shader path. trim at keyword
            strFolder = ("models", "players", "textures")
            for rootDir in strFolder:
                idxPath = filePath.find(rootDir + os.sep)
                if idxPath >= 1:
                    dirname = os.path.normpath(filePath[0:idxPath] + mdlDir)
                    for ext in file_ext:
                        image = load_image(fName + ext, dirname=dirname,
                            check_existing=True, force_reload=True)
                        if image:
                            return image
            return None

        ###############
        # assign shader
        node_tex = setupMatNodes()
        read = self.unpack(fmt.Shader)
        shaderName = util.str_ascii(read.name)
        if len(shaderName) == 0:  # catch invalid shader name(player models)
            shaderName = self.mesh_name

        # read .skins if selected in UI
        if self.ui_readSkins:
            for skin in self.skinsArray:
                arr = skin.split(',', 2)
                if arr[0] == self.mesh_name:
                    shaderName = arr[1]
                    break

        self.material.name = shaderName
        node_tex.image = loadImage(shaderName, self.filename)

        # missing image
        if node_tex.image is None:
            print("Missing texture for %s" % (shaderName))
            node_tex.image = bpy.data.images.get(shaderName)
            if node_tex.image is None:
                node_tex.image = bpy.data.images.new(
                    name=shaderName, width=2, height=2)
                node_tex.image.pixels = [0.0, 1.0, 1.0, 1.0] * 4  # 2x2 RGBA
                node_tex.image.update()

        # apply image to UV. #B2.79
        if bpy.app.version < (2, 80, 0):
            for face in self.mesh.uv_textures[0].data:
                face.image = node_tex.image

    def read_surface(self, i):
        start_pos = self.file.tell()
        data = self.unpack(fmt.Surface)
        print("mesh ID:%d  name:%s" % (i, data.name))
        assert data.magic == fmt.MAGIC # b'IDP3'
        assert data.nFrames == self.header.nFrames
        assert data.nShaders <= fmt.MD3_MAX_SHADERS
        if data.nVerts > fmt.MD3_MAX_VERTS:
            print('Warning: md3 surface contains too many vertices')
        if data.nTris > fmt.MD3_MAX_TRIANGLES:
            print('Warning: md3 surface contains too many triangles')

        self.mesh_name = data.name
        self.tris = [None] * data.nTris
        self.verts = [None] * data.nVerts

        # get vert/faces
        self.read_n_items(data.nTris, start_pos + data.offTris, self.read_surface_triangle)
        self.read_n_items(data.nVerts, start_pos + data.offVerts, self.read_surface_vert)
        self.finish_surface_triangle() # data.nTris)

        if self.is_kpq3_hd: # base mesh. TODO vert animation...
            self.scaleHDVertex(0)

        self.material = bpy.data.materials.new(self.mesh_name)  # 'Main' TODO dupe
        self.mesh.materials.append(self.material)

        # uv data
        uv_data = util.get_uv_data(self.mesh) # b2.8+ TODO 2.79?
        UVMap = uv_data.new(name='UVMap%d' %(i))
        uv_surf = self.read_n_items(data.nVerts, start_pos + data.offST, self.read_surface_ST)
        self.make_surface_UV_map(uv_surf, uv_data[UVMap.name].data)

        # shader
        self.read_n_items(data.nShaders, start_pos + data.offShaders, self.read_surface_shader)

        # create new object in scene
        obj = bpy.data.objects.new(data.name, self.mesh)
        self.mesh_collect.objects.link(obj)

        # add shape key animations
        if data.nFrames > 1:
            self.read_mesh_animation(obj, data, start_pos)

        # goto next surface
        self.file.seek(start_pos + data.offEnd)

    def readSkinFiles(self):
        folder = os.path.dirname(self.filename)
        file = os.path.basename(self.filename)
        file = os.path.splitext(file)
        fList = os.listdir(folder)

        for s in fList:
            sLen = len(s)
            sSkin = s[sLen - 5:]
            if not sSkin == '.skin':
                continue
            fLen = len(file[0])
            sSkin = s[:fLen]
            if not sSkin == file[0]:
                continue
            lId = 0
            try:
                filename = os.path.join(folder, s)
                with open(filename, 'r', encoding="latin-1") as file:
                    texList = file.read().splitlines()
                    for line in texList:
                        lId += 1
                        if line[0:4] == 'tag_':
                            continue
                        self.skinsArray.append(line)
            except Exception:
                print("ERROR: reading %s (line:%i)" % (s, lId))
            break  # found. exit file loop

        # fList2 = os.scandir(folder + os.sep)
        # for i in fList2:
        #     print(i)

    def run(self):
        """ run """


        print("\n" + util.STR_SPACER2 +
            "\nImporting: {}".format(self.filename))
        print(util.STR_SPACER2)

        if self.ui_readSkins:
            self.readSkinFiles()

        with open(self.filename, 'rb') as file:
            self.file = file

            self.header = self.unpack(fmt.Header)
            assert self.header.magic == fmt.MAGIC
            assert self.header.version == fmt.VERSION

            # check HD
            self.is_kpq3_hd = self.readHDModel()

            name = os.path.split(self.filename)[1].replace('.md3', '')
            self.fNameMD3 = name
            if bpy.app.version < (2, 80): # TODO use utils
                # group model into 1 scene.
                if not self.scene.name == 'Quake3_models':
                    bpy.ops.scene.new()
                    self.scene.name = 'Quake3_models'  # self.header.modelname
                # self.mesh_collect = bpy.context.scene.layers
                self.mesh_collect = self.scene
            else:
                # make a mesh group
                self.mesh_collect = bpy.data.collections.new(name)
                bpy.context.scene.collection.children.link(self.mesh_collect)
                col = bpy.context.view_layer.layer_collection.children[self.mesh_collect.name]
                bpy.context.view_layer.active_layer_collection = col

            self.scene.frame_start = 0
            # hy: only set if above frame_end (set range to mesh with most)
            if self.scene.frame_end < self.header.nFrames:
                self.scene.frame_end = self.header.nFrames - 1

            # read frame header
            self.frames = self.read_n_items(
                self.header.nFrames, self.header.offFrames, self.read_frame)
            # read mesh data
            self.read_n_items(
                self.header.nSurfaces, self.header.offSurfaces, self.read_surface)

            # tags
            self.tags = self.read_n_items(
                self.header.nTags, self.header.offTags, self.create_tag)
            # animated tag
            if self.header.nFrames > 1:
                self.read_n_items(
                    self.header.nTags * self.header.nFrames,
                    self.header.offTags, self.read_tag_frame)

        self.scene.frame_set(0)

        print(util.STR_SPACER2)
