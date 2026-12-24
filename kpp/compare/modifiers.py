# Every modifier of a mesh with every value of its enumerations and booleans, its numbers changed; then curves, text and
# metaballs.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from math import radians

fresh()
scene = bpy.context.scene


def cube_data(name, cuts=3, noise=True):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.6, calc_uvs=False)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    if noise:
        for i, v in enumerate(bm.verts):
            v.co.x += ((i * 37) % 11) * 0.006
            v.co.y += ((i * 17) % 7) * 0.008
            v.co.z += ((i * 29) % 13) * 0.005
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        f.smooth = f.index % 3 == 0
        for l in f.loops:
            l[uv].uv = (l.vert.co.x * 0.4 + 0.5, l.vert.co.y * 0.4 + 0.5)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def grid_data(name, n=9):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x * 0.3 - 1.2, y * 0.3 - 1.2, ((x * 7 + y * 5) % 6) * 0.05) for y in range(n) for x in range(n)],
        [], [(y * n + x, y * n + x + 1, (y + 1) * n + x + 1, (y + 1) * n + x) for y in range(n - 1)
            for x in range(n - 1)])
    uv = mesh.uv_layers.new(name='UVMap')
    for i, loop in enumerate(mesh.loops):
        v = mesh.vertices[loop.vertex_index].co
        uv.data[i].uv = (v.x * 0.4 + 0.5, v.y * 0.4 + 0.5)
    return mesh


cube = add_object('cube', cube_data('cube'))
grid = add_object('grid', grid_data('grid'))
target = add_object('target', cube_data('target', 2))
target.location = (0.35, 0.2, 0.3)
target.rotation_euler = (0.3, 0.2, 0.1)
empty = add_object('empty', None)
empty.location = (0.4, -0.3, 0.2)
empty.rotation_euler = (0.2, 0.5, 0.1)
empty.scale = (1.2, 0.9, 1.1)
lattice = add_object('lattice', bpy.data.lattices.new('lattice'))
lattice.data.points_u = lattice.data.points_v = lattice.data.points_w = 3
lattice.scale = (2.4, 2.4, 2.4)
for i, p in enumerate(lattice.data.points):
    p.co_deform = (p.co_deform[0] + (i % 3) * 0.04, p.co_deform[1] - (i % 5) * 0.03, p.co_deform[2] + (i % 7) * 0.02)
path_data = bpy.data.curves.new('path', 'CURVE')
path_data.dimensions = '3D'
s = path_data.splines.new('BEZIER')
s.bezier_points.add(3)
for i, p in enumerate(s.bezier_points):
    p.co = (i * 0.8 - 1.2, (i % 2) * 0.6, i * 0.2)
    p.handle_left_type = p.handle_right_type = 'AUTO'
    p.radius = 1 + 0.2 * i
    p.tilt = 0.3 * i
path_object = add_object('path', path_data)
armature = bpy.data.armatures.new('armature')
rig = add_object('rig', armature)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
for i in range(3):
    b = armature.edit_bones.new('Bone%d' % i)
    b.head = (0, 0, -0.9 + i * 0.6)
    b.tail = (0, 0, -0.3 + i * 0.6)
    if i:
        b.parent = armature.edit_bones['Bone%d' % (i - 1)]
        b.use_connect = True
bpy.ops.object.mode_set(mode='OBJECT')
for i in range(3):
    rig.pose.bones[i].rotation_mode = 'XYZ'
    rig.pose.bones[i].rotation_euler = (0.2 * i, 0.15, 0.3 - 0.1 * i)
texture = bpy.data.textures.new('clouds', 'CLOUDS')
texture.noise_scale = 0.6
vertex_group = {}
for o in (cube, grid, target):
    for k in range(3):
        g = o.vertex_groups.new(name='Bone%d' % k)
        for v in o.data.vertices:
            w = max(0.0, 1 - abs(v.co.z + 0.6 - k * 0.6))
            if w > 0:
                g.add([v.index], w, 'REPLACE')
    g = o.vertex_groups.new(name='group')
    for v in o.data.vertices:
        g.add([v.index], (v.index * 13 % 17) / 16.0, 'REPLACE')

LEFT_OUT = {'NODES', 'FLUID', 'PARTICLE_SYSTEM', 'MESH_SEQUENCE_CACHE', 'VOLUME_TO_MESH', 'MESH_TO_VOLUME',
    'VOLUME_DISPLACE', 'EXPLODE', 'PARTICLE_INSTANCE', 'SOFT_BODY', 'CLOTH', 'COLLISION', 'DYNAMIC_PAINT'}
kinds = [i.identifier for i in bpy.types.Modifier.bl_rna.properties['type'].enum_items if i.identifier not in LEFT_OUT
    and not i.identifier.startswith(('GREASE', 'LINEART'))]


def prepare(m, o):
    """The objects and names that a modifier asks for."""
    t = m.type
    for p in m.bl_rna.properties:
        if p.is_readonly:
            continue
        if p.type == 'POINTER' and p.fixed_type.identifier == 'Object':
            value = {'LATTICE': lattice, 'ARMATURE': rig, 'CURVE': path_object, 'HOOK': empty, 'CAST': empty,
                'WARP': empty, 'WAVE': empty, 'SIMPLE_DEFORM': empty, 'SCREW': None, 'MIRROR': empty, 'UV_WARP': empty,
                'NORMAL_EDIT': empty, 'DISPLACE': empty}.get(t, target)
            if t == 'ARRAY':
                value = path_object if 'curve' in p.identifier else empty if 'offset' in p.identifier else None
            if t == 'WARP' and p.identifier == 'object_to':
                value = target
            try:
                setattr(m, p.identifier, value)
            except Exception:
                pass
        elif p.type == 'POINTER' and p.fixed_type.identifier == 'Texture':
            setattr(m, p.identifier, texture)
        elif p.type == 'STRING' and p.identifier.startswith('vertex_group'):
            setattr(m, p.identifier, 'group' if p.identifier == 'vertex_group' and t.startswith('VERTEX_WEIGHT')
                else '')
    if t == 'MASK':
        m.vertex_group = 'group'
    if t == 'HOOK':
        m.vertex_indices_set([0, 1, 5, 9, 20])
        m.strength = 0.7
    if t == 'ARMATURE':
        m.use_vertex_groups = True
    if t == 'UV_PROJECT':
        m.projector_count = 1
        m.projectors[0].object = empty
        m.uv_layer = 'UVMap'
    if t == 'DISPLACE':
        m.strength = 0.4
    if t == 'DATA_TRANSFER':
        m.use_vert_data = m.use_loop_data = True
        m.data_types_verts = {'VGROUP_WEIGHTS'}
        m.data_types_loops = {'UV', 'CUSTOM_NORMAL'}
    if t == 'LAPLACIANDEFORM':
        m.vertex_group = 'group'
    if t == 'REMESH':
        m.voxel_size = 0.2
    if t == 'DECIMATE':
        m.ratio = 0.5
    if t == 'OCEAN':
        m.resolution = m.viewport_resolution = 4
        m.repeat_x = 1
    if t == 'BUILD':
        m.frame_start, m.frame_duration = 0, 3
    if t == 'WAVE':
        m.time_offset = -20
    if t == 'SIMPLE_DEFORM':
        m.angle = radians(50)
    if t == 'WARP':
        m.falloff_radius = 1.4
    if t in ('SURFACE_DEFORM', 'MESH_DEFORM'):
        with bpy.context.temp_override(object=o, active_object=o):
            if t == 'SURFACE_DEFORM':
                bpy.ops.object.surfacedeform_bind(modifier=m.name)
            else:
                m.precision = 3
                bpy.ops.object.meshdeform_bind(modifier=m.name)
    if t == 'LAPLACIANDEFORM':
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.laplaciandeform_bind(modifier=m.name)


def run(o, kind, prop, value):
    m = o.modifiers.new(kind.lower(), kind)
    try:
        if prop:
            setattr(m, prop, value)
        prepare(m, o)
        if prop:
            setattr(m, prop, value)
        bpy.context.view_layer.update()
        return geometry_lines(o)
    finally:
        o.modifiers.remove(m)


def with_numbers(o, kind):
    """All of a modifier's numbers moved by a little, within their soft limits."""
    m = o.modifiers.new(kind.lower(), kind)
    try:
        prepare(m, o)
        for k, p in enumerate(m.bl_rna.properties):
            if p.is_readonly or p.type != 'FLOAT':
                continue
            low, high = max(p.soft_min, -10), min(p.soft_max, 10)
            step = min(0.13 + 0.01 * k, (high - low) / 4)
            if p.is_array:
                setattr(m, p.identifier, [min(max(v + step * (i + 1) * 0.5, low), high) for i,
                        v in enumerate(getattr(m, p.identifier))] if p.array_length <= 3 else getattr(m, p.identifier))
            else:
                setattr(m, p.identifier, min(max(getattr(m, p.identifier) + step, low), high))
        bpy.context.view_layer.update()
        return geometry_lines(o)
    finally:
        o.modifiers.remove(m)


scene.frame_set(7)
for o in (cube, grid):
    case('base %s' % o.name, lambda: geometry_lines(o))
    for kind in kinds:
        m = o.modifiers.new('probe', kind)
        if m is None:
            continue
        choices = list(enum_choices(m, bpy.types.Modifier))
        o.modifiers.remove(m)
        for prop, value in choices:
            case('%s %s %s %s' % (o.name, kind, prop, value), lambda: run(o, kind, prop, value))
        case('%s %s numbers' % (o.name, kind), lambda: with_numbers(o, kind))


def curve_case(settings):
    for k, v in settings.items():
        if hasattr(path_data, k):
            setattr(path_data, k, v)
        else:
            setattr(path_data.splines[0], k, v)
    bpy.context.view_layer.update()
    m = path_object.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    lines = mesh_lines(m) if m else ['no mesh']
    path_object.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
    return lines


for depth in (0.0, 0.1):
    for resolution in (0, 3):
        for cyclic in (False, True):
            for mode in ('FULL', 'BACK', 'FRONT', 'HALF'):
                for twist in ('Z_UP', 'MINIMUM', 'TANGENT'):
                    case('curve %s %s %s %s %s' % (depth, resolution, cyclic, mode, twist),
                        lambda: curve_case(dict(bevel_depth=depth, bevel_resolution=resolution, use_cyclic_u=cyclic,
                                fill_mode=mode, twist_mode=twist, extrude=0.05, use_fill_caps=not cyclic)))
for kind in ('POLY', 'NURBS', 'BEZIER'):
    for order in (3, 4, 5):
        def nurbs():
            data = bpy.data.curves.new('nurbs', 'CURVE')
            data.dimensions = '3D'
            data.bevel_depth = 0.05
            s = data.splines.new(kind)
            if kind == 'BEZIER':
                s.bezier_points.add(5)
                for i, p in enumerate(s.bezier_points):
                    p.co = (i * 0.5, (i % 3) * 0.4, (i % 2) * 0.3)
                    p.handle_left_type = p.handle_right_type = ('AUTO', 'VECTOR', 'ALIGNED')[order - 3]
            else:
                s.points.add(6)
                for i, p in enumerate(s.points):
                    p.co = (i * 0.5, (i % 3) * 0.4, (i % 2) * 0.3, 1 + 0.2 * (i % 2))
                if kind == 'NURBS':
                    s.order_u = order
                    s.use_endpoint_u = order != 4
            o = add_object('nurbs', data)
            bpy.context.view_layer.update()
            lines = mesh_lines(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
            bpy.data.objects.remove(o)
            return lines
        case('spline %s %d' % (kind, order), nurbs)


def text_case(body, align, extrude, bevel):
    data = bpy.data.curves.new('text', 'FONT')
    data.body = body
    data.align_x = align
    data.extrude = extrude
    data.bevel_depth = bevel
    o = add_object('text', data)
    bpy.context.view_layer.update()
    lines = mesh_lines(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
    bpy.data.objects.remove(o)
    return lines


for body in ('Hello, kpp!', 'two\nlines & (more) 0189 @#%', 'Příliš žluťoučký kůň'):
    for align in ('LEFT', 'CENTER', 'JUSTIFY'):
        for extrude, bevel in ((0, 0), (0.1, 0), (0.1, 0.02)):
            case('text %s %s %s %s' % (body, align, extrude, bevel), lambda: text_case(body, align, extrude, bevel))


def metaballs(kinds):
    data = bpy.data.metaballs.new('balls')
    data.resolution = 0.25
    for i, kind in enumerate(kinds):
        e = data.elements.new(type=kind)
        e.co = (i * 0.9, (i % 2) * 0.5, 0.1 * i)
        e.radius = 1.1 + 0.1 * i
        e.use_negative = i == 2
    o = add_object('balls', data)
    bpy.context.view_layer.update()
    lines = mesh_lines(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
    bpy.data.objects.remove(o)
    return lines


for kinds_of in (['BALL'], ['BALL', 'BALL', 'BALL'], ['CAPSULE', 'BALL'], ['PLANE', 'ELLIPSOID'],
    ['CUBE', 'BALL', 'CAPSULE']):
    case('metaballs %s' % ' '.join(kinds_of), lambda: metaballs(kinds_of))
finish()
