'''
md3 format

'''

# pylint: disable=multiple-statements, fixme, invalid-name
#   locally-disabled,line-too-long

from math import pi, sin, cos, atan2, acos
from .utils import AnyStruct

# hypov8
MD3_MAX_FRAMES = 1024
MD3_MAX_SURFACES = 3
MD3_MAX_TAGS = 16
MD3_MAX_QPATH = 64
MD3_MAX_VERTS = 4096
MD3_MAX_TRIANGLES = 8192
MD3_MAX_SHADERS = 256
# =========

VERTEX_SCALE = 64.0 # causing wobble
# SHORT_SIZE = 65536.0/2.0
# sizeof(short)-1
SHORT_SIZE = 65535.0 #-1
# SHORT_SIZE = 65280.0/2.0 # 32640 (255*256)
SHORT_HALF = 32768


def string_from_bytes(b):
    ''' string_from_bytes '''
    return b.split(b'\0')[0].decode('latin-1')


def string_to_bytes(s):
    ''' string_to_bytes '''
    b = s.encode('latin-1')
    if len(b) >= 64:
        b = b[:63]  # truncate, leave room for null
    return b.ljust(64, b'\0')  # pad with nulls to fill 64


def decode_normal(b):
    ''' decode_normal '''
    lat = b[0] / 255.0 * 2 * pi
    lon = b[1] / 255.0 * 2 * pi
    x = cos(lat) * sin(lon)
    y = sin(lat) * sin(lon)
    z = cos(lon)
    return (x, y, z)


def encode_normal(n):
    ''' encode_normal '''
    x, y, z = n
    if x == 0 and y == 0:
        return bytes((0, 0)) if z > 0 else bytes((128, 0))
    lon = int(atan2(y, x) * 255 / (2 * pi)) & 255
    lat = int(acos(z) * 255 / (2 * pi)) & 255
    return bytes((lat, lon))


def decode_vertex(v):
    ''' decode_vertex '''
    return v / VERTEX_SCALE


def encode_vertex(v):
    '''
    add rounding to reduce wobble
    note:
        min/max bounds -512/+512 (unsigned int)
    '''
    return int(round(v * VERTEX_SCALE))


def texcoord_inverted(v):
    ''' texcoord_inverted '''
    return 1.0 - v


Header = AnyStruct('Header', (
    ('magic', '4s'),
    ('version', 'i'),
    ('modelname', '64s', 1, string_from_bytes, string_to_bytes),
    ('flags', 'i'),
    ('nFrames', 'i'),
    ('nTags', 'i'),
    ('nSurfaces', 'i'),
    ('nSkins', 'i'),
    ('offFrames', 'i'),
    ('offTags', 'i'),
    ('offSurfaces', 'i'),
    ('offEnd', 'i'),
))

Surface = AnyStruct('Surface', (
    ('magic', '4s'),
    ('name', '64s', 1, string_from_bytes, string_to_bytes),
    ('flags', 'i'),
    ('nFrames', 'i'),
    ('nShaders', 'i'),
    ('nVerts', 'i'),
    ('nTris', 'i'),
    ('offTris', 'i'),
    ('offShaders', 'i'),
    ('offST', 'i'),
    ('offVerts', 'i'),
    ('offEnd', 'i'),
))

Frame = AnyStruct('Frame', (
    ('minBounds', '3f', 3),
    ('maxBounds', '3f', 3),
    ('localOrigin', '3f', 3),
    ('radius', 'f'),
    ('name', '16s', 1, string_from_bytes, string_to_bytes),
))

Tag = AnyStruct('Tag', (
    ('name', '64s', 1, string_from_bytes, string_to_bytes),
    ('origin', '3f', 3),
    ('axis', '9f', 9),
))

Shader = AnyStruct('Shader', (
    ('name', '64s', 1, string_from_bytes, string_to_bytes),
    ('index', 'i'),
))

Triangle = AnyStruct('Triangle', (
    ('a', 'i'),
    ('b', 'i'),
    ('c', 'i'),
))

TexCoord = AnyStruct('TexCoord', (
    ('s', 'f'),
    ('t', 'f', 1, texcoord_inverted, texcoord_inverted),
))

Vertex = AnyStruct('Vertex', (
    ('x', 'h', 1, decode_vertex, encode_vertex),
    ('y', 'h', 1, decode_vertex, encode_vertex),
    ('z', 'h', 1, decode_vertex, encode_vertex),
    ('normal', '2s', 1, decode_normal, encode_normal),
))

VertexHD = AnyStruct('Vertex', (
    ('x', 'h'),
    ('y', 'h'),
    ('z', 'h'),
    ('normal', '2s', 1, decode_normal, encode_normal),
))

ModelHD = AnyStruct('ModelHD', (
    ('name', '4s'),
))

MAGIC = b'IDP3'
VERSION = 15
