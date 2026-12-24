# Geometry nodes baked, to files and into the .blend file, and read back: each kind of geometry and of socket, still and
# animated, and a simulation; the files (their JSON and the arrays beside it) and what the modifier makes of them after
# the .blend file is read again.
import json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

work = path + '.files'
os.makedirs(work, exist_ok=True)
SOCKETS = {'FLOAT': 'NodeSocketFloat', 'INT': 'NodeSocketInt', 'BOOLEAN': 'NodeSocketBool',
    'VECTOR': 'NodeSocketVector', 'RGBA': 'NodeSocketColor', 'ROTATION': 'NodeSocketRotation',
    'MATRIX': 'NodeSocketMatrix', 'STRING': 'NodeSocketString'}


def group(name='Baked'):
    tree = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    for way in ('INPUT', 'OUTPUT'):
        tree.interface.new_socket('Geometry', in_out=way, socket_type='NodeSocketGeometry')
    return tree, tree.nodes.new('NodeGroupInput'), tree.nodes.new('NodeGroupOutput')


def node(tree, kind, **values):
    n = tree.nodes.new(kind)
    for name, value in values.items():
        setattr(n, name, value)
    return n


def link(tree, a, b):
    tree.links.new(a, b)


def socket(sockets, name):
    return next(s for s in sockets if s.name == name and s.enabled)


def mesh_of(tree, first):
    """A grid with an attribute of each type."""
    grid = node(tree, 'GeometryNodeMeshGrid')
    grid.inputs['Vertices X'].default_value, grid.inputs['Vertices Y'].default_value = 5, 4
    last, index = grid.outputs['Mesh'], node(tree, 'GeometryNodeInputIndex')
    for kind in ('FLOAT', 'INT', 'BOOLEAN', 'FLOAT_VECTOR', 'FLOAT_COLOR', 'BYTE_COLOR', 'FLOAT2', 'QUATERNION',
        'FLOAT4X4', 'INT8'):
        for domain in ('POINT', 'EDGE', 'FACE', 'CORNER') if kind in ('FLOAT', 'INT') else ('POINT',):
            store = tree.nodes.new('GeometryNodeStoreNamedAttribute')
            try:
                store.data_type, store.domain = kind, domain
            except TypeError:
                continue
            store.inputs['Name'].default_value = '%s %s' % (kind.lower(), domain.lower())
            link(tree, last, store.inputs['Geometry'])
            link(tree, index.outputs[0], socket(store.inputs, 'Value'))
            last = store.outputs['Geometry']
    return last


def curves_of(tree, first):
    line = node(tree, 'GeometryNodeCurveSpiral')
    line.inputs['Resolution'].default_value = 9
    kind = node(tree, 'GeometryNodeCurveSplineType', spline_type='NURBS')
    link(tree, line.outputs['Curve'], kind.inputs['Curve'])
    both = node(tree, 'GeometryNodeJoinGeometry')
    link(tree, kind.outputs['Curve'], both.inputs[0])
    star = node(tree, 'GeometryNodeCurveStar')
    link(tree, star.outputs['Curve'], both.inputs[0])
    return both.outputs[0]


def points_of(tree, first):
    points = node(tree, 'GeometryNodePoints')
    points.inputs['Count'].default_value = 17
    index = node(tree, 'GeometryNodeInputIndex')
    link(tree, index.outputs[0], points.inputs['Position'])
    return points.outputs[0]


def instances_of(tree, first):
    """Instances of instances, with a material."""
    cube, points = node(tree, 'GeometryNodeMeshCube'), points_of(tree, first)
    paint = node(tree, 'GeometryNodeSetMaterial')
    paint.inputs['Material'].default_value = bpy.data.materials.new('red')
    link(tree, cube.outputs['Mesh'], paint.inputs['Geometry'])
    inner = node(tree, 'GeometryNodeInstanceOnPoints')
    link(tree, points, inner.inputs['Points'])
    link(tree, paint.outputs[0], inner.inputs['Instance'])
    outer, few = node(tree, 'GeometryNodeInstanceOnPoints'), node(tree, 'GeometryNodePoints')
    few.inputs['Count'].default_value = 3
    link(tree, few.outputs[0], outer.inputs['Points'])
    link(tree, inner.outputs[0], outer.inputs['Instance'])
    return outer.outputs[0]


def strokes_of(tree, first):
    strokes = node(tree, 'GeometryNodeCurvesToGreasePencil')
    link(tree, curves_of(tree, first), strokes.inputs['Curves'])
    return strokes.outputs[0]


def all_of(tree, first):
    both = node(tree, 'GeometryNodeJoinGeometry')
    for made in (mesh_of, curves_of, points_of, instances_of):
        link(tree, made(tree, first), both.inputs[0])
    return both.outputs[0]


GEOMETRIES = {'none': lambda tree, first: first, 'mesh': mesh_of, 'curves': curves_of, 'points': points_of,
    'instances': instances_of, 'strokes': strokes_of, 'all': all_of}


def folder_lines(folder):
    lines = []
    for where, folders, names in os.walk(folder):
        folders.sort()
        for name in sorted(names):
            with open(os.path.join(where, name), 'rb') as f:
                data = f.read()
            # (without the bake's number, a random one)
            place = os.path.relpath(os.path.join(where, name), folder).split(os.sep, 1)[-1]
            lines.append('%s %d bytes %s' % (place, len(data), hashlib.md5(data).hexdigest()[:12]))
            if name.endswith('.json'):
                json.loads(data)
                lines += ['  ' + data.decode()[i:i + 200] for i in range(0, min(len(data), 1200), 200)]
    return lines


def object_with(tree, folder, target):
    obj = add_object('object', bpy.data.meshes.new('mesh'))
    obj.data.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    modifier = obj.modifiers.new('Nodes', 'NODES')
    modifier.node_group = tree
    shutil.rmtree(folder, ignore_errors=True)
    modifier.bake_directory, modifier.bake_target = folder, target
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    return obj, modifier


def read_again(folder, frame):
    """The .blend file written and read: what is baked is all that is there."""
    file = folder + '.blend'
    bpy.ops.wm.save_as_mainfile(filepath=file, check_existing=False)
    bpy.ops.wm.open_mainfile(filepath=file)
    bpy.context.scene.frame_set(frame)
    os.remove(file)
    return ['after reading'] + geometry_lines(bpy.data.objects['object'])


def baked(name, target, mode, build):
    fresh()
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 4
    tree, first, last = group()
    bake = tree.nodes.new('GeometryNodeBake')
    build(tree, first, bake, last)
    folder = os.path.join(work, name)
    obj, modifier = object_with(tree, folder, target)
    one = modifier.bakes[0]
    one.bake_mode = mode
    done = bpy.ops.object.geometry_node_bake_single(session_uid=obj.session_uid, modifier_name='Nodes',
        bake_id=one.bake_id)
    lines = [str(done)] + folder_lines(folder)
    lines += read_again(folder, 3)
    shutil.rmtree(folder, ignore_errors=True)
    return lines


def geometry(kind):

    def build(tree, first, bake, last):
        bake.bake_items.clear()
        bake.bake_items.new('GEOMETRY', 'Geometry')
        move, time = node(tree, 'GeometryNodeTransform'), node(tree, 'GeometryNodeInputSceneTime')
        link(tree, GEOMETRIES[kind](tree, first.outputs[0]), move.inputs['Geometry'])
        link(tree, time.outputs['Frame'], move.inputs['Translation'])
        link(tree, move.outputs[0], bake.inputs[0])
        link(tree, bake.outputs[0], last.inputs[0])

    return build


def value(kind):
    """A value of a socket's type baked beside a mesh, then written to an attribute of it (a text: its length)."""

    def build(tree, first, bake, last):
        tree.interface.new_socket('Value', in_out='INPUT', socket_type=SOCKETS[kind])
        bake.bake_items.clear()
        bake.bake_items.new('GEOMETRY', 'Geometry')
        bake.bake_items.new(kind, 'Value')
        link(tree, mesh_of(tree, None), bake.inputs[0])
        index = node(tree, 'GeometryNodeInputIndex')
        if kind == 'STRING':
            text = node(tree, 'FunctionNodeInputString', string='T\u00e4xt "with" \\ marks\n and lines')
            link(tree, text.outputs[0], bake.inputs[1])
            length = node(tree, 'FunctionNodeStringLength')
            link(tree, bake.outputs[1], length.inputs[0])
            result, data_type = length.outputs[0], 'INT'
        else:
            link(tree, index.outputs[0], bake.inputs[1])
            result = bake.outputs[1]
            data_type = {'VECTOR': 'FLOAT_VECTOR', 'RGBA': 'FLOAT_COLOR', 'ROTATION': 'QUATERNION',
                'MATRIX': 'FLOAT4X4'}.get(kind, kind)
        store = node(tree, 'GeometryNodeStoreNamedAttribute', data_type=data_type)
        store.inputs['Name'].default_value = 'baked value'
        link(tree, bake.outputs[0], store.inputs['Geometry'])
        link(tree, result, socket(store.inputs, 'Value'))
        link(tree, store.outputs[0], last.inputs[0])

    return build


def simulation(target):
    fresh()
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 5
    tree, first, last = group()
    start, end = tree.nodes.new('GeometryNodeSimulationInput'), tree.nodes.new('GeometryNodeSimulationOutput')
    start.pair_with_output(end)
    end.state_items.new('FLOAT', 'Sum')
    move, add = node(tree, 'GeometryNodeTransform'), node(tree, 'ShaderNodeMath')
    link(tree, mesh_of(tree, None), start.inputs['Geometry'])
    link(tree, start.outputs['Geometry'], move.inputs['Geometry'])
    add.inputs[1].default_value = 0.1
    link(tree, start.outputs['Sum'], add.inputs[0])
    link(tree, add.outputs[0], end.inputs['Sum'])
    link(tree, add.outputs[0], move.inputs['Translation'])
    link(tree, move.outputs[0], end.inputs['Geometry'])
    link(tree, end.outputs['Geometry'], last.inputs[0])
    folder = os.path.join(work, 'simulation ' + target)
    object_with(tree, folder, target)
    lines = [str(bpy.ops.object.simulation_nodes_cache_bake(selected=True))] + folder_lines(folder)
    lines += read_again(folder, 4)
    shutil.rmtree(folder, ignore_errors=True)
    return lines


for target in ('DISK', 'PACKED'):
    for kind in GEOMETRIES:
        for mode in ('STILL', 'ANIMATION'):
            name = 'bake %s %s %s' % (kind, target, mode)
            case(name, lambda: baked(name, target, mode, geometry(kind)))
    for kind in SOCKETS:
        name = 'bake %s %s' % (kind, target)
        case(name, lambda: baked(name, target, 'STILL', value(kind)))
    case('simulation ' + target, lambda: simulation(target))
finish()
