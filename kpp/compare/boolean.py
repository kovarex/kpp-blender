# The exact boolean solver, whose numbers are GMP's: the modifier, the geometry node and the mesh operators, on bodies
# that cross, touch, lie in one plane, hold one another or cross themselves.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from math import cos, pi, sin
import bmesh
from mathutils import Euler, Vector


def rings(bm, around, along, place):
    """A closed surface of quads: place(i, j) for i of around rings and j of along points."""
    points = [[bm.verts.new(place(i, j)) for j in range(along)] for i in range(around)]
    for i in range(around):
        for j in range(along):
            k, l = (i + 1) % around, (j + 1) % along
            bm.faces.new((points[i][j], points[k][j], points[k][l], points[i][l]))


def fill(bm, kind):
    if kind == 'cube':
        bmesh.ops.create_cube(bm, size=2)
    elif kind == 'ico':
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.1)
    elif kind == 'monkey':
        bmesh.ops.create_monkey(bm)
    elif kind == 'torus':
        rings(bm, 10, 6, lambda i, j: ((1 + 0.4 * cos(pi * j / 3)) * cos(pi * i / 5),
                (1 + 0.4 * cos(pi * j / 3)) * sin(pi * i / 5), 0.4 * sin(pi * j / 3)))
    elif kind == 'grid':  # (open: no volume)
        bmesh.ops.create_grid(bm, x_segments=4, y_segments=5, size=1.5)
        for i, v in enumerate(bm.verts):
            v.co.z = ((i * 7) % 5) * 0.07
    elif kind == 'crossed':  # (two cubes in one mesh)
        bmesh.ops.create_cube(bm, size=2)
        for v in bmesh.ops.create_cube(bm, size=1.6)['verts']:
            v.co = Euler((0.3, 0.4, 0.5)).to_matrix() @ v.co + Vector((0.9, 0.2, 0.1))
    elif kind == 'steps':  # (many faces in the planes of a cube's)
        for i in range(3):
            for v in bmesh.ops.create_cube(bm, size=1)['verts']:
                v.co += Vector((i * 0.5 - 0.5, 0.5, i - 0.5))


def body(kind, material=0):
    bm = bmesh.new()
    fill(bm, kind)
    uv, color = bm.loops.layers.uv.new('UVMap'), bm.loops.layers.float_color.new('Color')
    bm.verts.index_update()
    bm.faces.index_update()
    for f in bm.faces:
        f.smooth, f.material_index = f.index % 3 == 0, f.index % 2
        for l in f.loops:
            l[uv].uv = (l.vert.co.x * 0.4 + 0.5, l.vert.co.y * 0.4 + l.vert.co.z * 0.1 + 0.5)
            l[color] = (abs(l.vert.co.x), abs(l.vert.co.y), abs(l.vert.co.z), 1)
    mesh = bpy.data.meshes.new(kind)
    bm.to_mesh(mesh)
    bm.free()
    for i in range(2):
        mesh.materials.append(materials[material + i])
    return add_object(kind, mesh)


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


PLACES = {'crossing': ((0.7, 0.6, 0.5), (0, 0, 0), (1, 1, 1)), 'turned': ((0.4, 0.3, 0.9), (0.3, 0.5, 0.7), (1, 1, 1)),
    'one plane': ((0.5, 0, 0), (0, 0, 0), (1, 1, 1)), 'touching': ((2, 0, 0), (0, 0, 0), (1, 1, 1)),
    'inside': ((0.1, 0.05, 0.02), (0.2, 0.1, 0), (0.4, 0.4, 0.4)), 'the same': ((0, 0, 0), (0, 0, 0), (1, 1, 1)),
    'apart': ((5, 0, 0), (0, 0, 0), (1, 1, 1)), 'mirrored': ((0.6, 0.5, 0.3), (0, 0.4, 0), (-1, 0.7, 1.2))}


def placed(o, place):
    o.location, o.rotation_euler, o.scale = PLACES[place]
    return o


def modified(a, others, operation, **values):
    """The boolean modifier's result; more than one other body: a collection's."""
    clear()
    o = body(a)
    bodies = [placed(body(kind, 2), place) for kind, place in others]
    m = o.modifiers.new('boolean', 'BOOLEAN')
    m.solver, m.operation = 'EXACT', operation
    for k, v in values.items():
        setattr(m, k, v)
    if len(bodies) == 1:
        m.object = bodies[0]
    else:
        c = bpy.data.collections.new('others')
        for b in bodies:
            c.objects.link(b)
        m.operand_type, m.collection = 'COLLECTION', c
    bpy.context.view_layer.update()
    lines = geometry_lines(o)
    clear()
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    return lines


def by_nodes(a, others, operation, itself, tolerant):
    """The geometry node's, with the edges where the bodies met."""
    clear()
    o = body(a)
    t = bpy.data.node_groups.new('t', 'GeometryNodeTree')
    t.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    first, last = t.nodes.new('NodeGroupInput'), t.nodes.new('NodeGroupOutput')
    n = t.nodes.new('GeometryNodeMeshBoolean')
    n.solver, n.operation = 'EXACT', operation
    n.inputs['Self Intersection'].default_value = itself
    n.inputs['Hole Tolerant'].default_value = tolerant
    meshes = [s for s in n.inputs if s.type == 'GEOMETRY' and s.enabled and not s.is_unavailable]
    t.links.new(first.outputs[0], meshes[0])
    for kind, place in others:
        info = t.nodes.new('GeometryNodeObjectInfo')
        info.transform_space = 'RELATIVE'
        info.inputs['Object'].default_value = placed(body(kind, 2), place)
        t.links.new(info.outputs['Geometry'], meshes[-1])
    keep = t.nodes.new('GeometryNodeStoreNamedAttribute')
    keep.data_type, keep.domain = 'BOOLEAN', 'EDGE'
    keep.inputs['Name'].default_value = 'met'
    t.links.new(n.outputs[0], keep.inputs['Geometry'])
    t.links.new(n.outputs['Intersecting Edges'],
        [s for s in keep.inputs if s.name == 'Value' and s.enabled and not s.is_unavailable][0])
    t.links.new(keep.outputs[0], last.inputs[0])
    m = o.modifiers.new('nodes', 'NODES')
    m.node_group = t
    bpy.context.view_layer.update()
    lines = geometry_lines(o) + ['warning %s %s' % (w.type, w.message) for w in m.node_warnings]
    clear()
    bpy.data.node_groups.remove(t)
    return lines


def edited(kinds, operator):
    """An operator of the edit mode on a mesh of two bodies, the second one selected."""
    clear()
    o = body(kinds[0])
    p = placed(body(kinds[1], 2), kinds[2])
    bpy.context.view_layer.update()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    n = len(bm.faces)
    other = p.data.copy()
    other.transform(p.matrix_world)
    bm.from_mesh(other)
    for i, f in enumerate(bm.faces):
        f.select_set(i >= n)
    bm.to_mesh(o.data)
    bm.free()
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode='EDIT')
        result = operator()
        bpy.ops.object.mode_set(mode='OBJECT')
    lines = ['%s' % sorted(result)] + mesh_lines(o.data)
    clear()
    return lines


fresh()
materials = [bpy.data.materials.new('m%d' % i) for i in range(4)]
OPERATIONS = ('UNION', 'DIFFERENCE', 'INTERSECT')
for a, b in (('cube', 'cube'), ('cube', 'ico'), ('ico', 'cube'), ('torus', 'cube'), ('monkey', 'cube'), ('cube', 'steps'),
    ('torus', 'monkey'), ('cube', 'grid'), ('crossed', 'cube')):
    for place in PLACES:
        for operation in OPERATIONS:
            case('%s %s %s %s' % (a, b, place, operation), lambda: modified(a, [(b, place)], operation))
for values in (dict(use_self=True), dict(use_hole_tolerant=True), dict(use_self=True, use_hole_tolerant=True),
    dict(material_mode='TRANSFER')):
    for a, b in (('crossed', 'cube'), ('cube', 'crossed'), ('grid', 'cube'), ('monkey', 'torus'), ('steps', 'cube')):
        for operation in OPERATIONS:
            case('%s %s %s %s' % (a, b, ' '.join('%s=%s' % v for v in values.items()), operation),
                lambda: modified(a, [(b, 'crossing')], operation, **values))
MANY = [('ico', 'crossing'), ('cube', 'turned'), ('torus', 'inside'), ('steps', 'one plane'), ('cube', 'apart')]
for operation in OPERATIONS:
    for itself in (False, True):
        case('many use_self=%s %s' % (itself, operation), lambda: modified('cube', MANY, operation, use_self=itself))
for others in ([('cube', 'crossing')], [('ico', 'turned')], [('crossed', 'one plane')], [('grid', 'crossing')], MANY):
    for operation in OPERATIONS:
        for itself, tolerant in ((False, False), (True, False), (False, True), (True, True)):
            case('node %d %s %s %s %s' % (len(others), others[0][0], operation, itself, tolerant),
                lambda: by_nodes('cube', others, operation, itself, tolerant))
for kinds in (('cube', 'cube', 'crossing'), ('cube', 'ico', 'turned'), ('torus', 'cube', 'crossing'),
    ('cube', 'grid', 'crossing'), ('cube', 'steps', 'one plane'), ('monkey', 'crossed', 'crossing')):
    for operation in OPERATIONS:
        for values in ({}, dict(use_self=True), dict(use_swap=True)):
            case('intersect_boolean %s %s %s' % (' '.join(kinds), operation, ' '.join(values)),
                lambda: edited(kinds, lambda: bpy.ops.mesh.intersect_boolean(operation=operation, solver='EXACT', **values)))
    for mode in ('SELECT', 'SELECT_UNSELECT'):
        for separate in ('ALL', 'CUT', 'NONE'):
            case('intersect %s %s %s' % (' '.join(kinds), mode, separate),
                lambda: edited(kinds, lambda: bpy.ops.mesh.intersect(mode=mode, separate_mode=separate, solver='EXACT')))
finish()
