# Every node type that a geometry node tree takes, each of its enumerations' values, its inputs fed with fields.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

fresh()


def tree_of(name):
    tree = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    tree.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    tree.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    return tree


probe = tree_of('probe')
types = []
for t in sorted(dir(bpy.types)):
    if not t.startswith(('GeometryNode', 'FunctionNode', 'ShaderNode')) or 'Tree' in t:
        continue
    try:
        n = probe.nodes.new(t)
    except Exception:
        continue
    types.append(n.bl_idname)
    probe.nodes.remove(n)
types = sorted(set(types))
bpy.data.node_groups.remove(probe)

LEFT_OUT = {'GeometryNodeImportCSV', 'GeometryNodeImportOBJ', 'GeometryNodeImportPLY', 'GeometryNodeImportSTL',
    'GeometryNodeImportText', 'GeometryNodeImportVDB', 'GeometryNodeInputSceneTime', 'GeometryNodeGroup',
    'GeometryNodeCustomGroup'}

mesh = bpy.data.meshes.new('grid')
size = 7
mesh.from_pydata([(x * 0.31 - 0.9, y * 0.27 - 0.7, ((x * 7 + y * 3) % 5) * 0.11) for y in range(size)
        for x in range(size)], [], [(y * size + x, y * size + x + 1, (y + 1) * size + x + 1, (y + 1) * size + x)
        for y in range(size - 1) for x in range(size - 1)])
uv = mesh.uv_layers.new(name='UVMap')
for i, loop in enumerate(mesh.loops):
    v = mesh.vertices[loop.vertex_index].co
    uv.data[i].uv = (v.x * 0.5 + 0.45, v.y * 0.5 + 0.35)
material = bpy.data.materials.new('material')
mesh.materials.append(material)
obj = add_object('object', mesh)
modifier = obj.modifiers.new('nodes', 'NODES')
other = bpy.data.collections.new('other')
STORED = {'VALUE': 'FLOAT', 'INT': 'INT', 'BOOLEAN': 'BOOLEAN', 'VECTOR': 'FLOAT_VECTOR', 'RGBA': 'FLOAT_COLOR',
    'ROTATION': 'QUATERNION', 'MATRIX': 'FLOAT4X4'}


def build(tree, idname, prop, value):
    nodes, links = tree.nodes, tree.links
    first, last = nodes.new('NodeGroupInput'), nodes.new('NodeGroupOutput')
    node = nodes.new(idname)
    if prop:
        setattr(node, prop, value)
    position, index = nodes.new('GeometryNodeInputPosition'), nodes.new('GeometryNodeInputIndex')
    separate = nodes.new('ShaderNodeSeparateXYZ')
    links.new(position.outputs[0], separate.inputs[0])
    rotation = nodes.new('FunctionNodeEulerToRotation')
    links.new(position.outputs[0], rotation.inputs[0])
    matrix = nodes.new('FunctionNodeCombineTransform')
    links.new(position.outputs[0], matrix.inputs[0])
    links.new(rotation.outputs[0], matrix.inputs[1])
    odd = nodes.new('ShaderNodeMath')
    odd.operation = 'MODULO'
    links.new(index.outputs[0], odd.inputs[0])
    odd.inputs[1].default_value = 2
    to_curve = nodes.new('GeometryNodeMeshToCurve')
    links.new(first.outputs[0], to_curve.inputs[0])
    to_points = nodes.new('GeometryNodeMeshToPoints')
    links.new(first.outputs[0], to_points.inputs[0])
    fields = {'VALUE': [separate.outputs[0], separate.outputs[1], separate.outputs[2]], 'INT': [index.outputs[0]],
        'BOOLEAN': [odd.outputs[0]], 'VECTOR': [position.outputs[0]], 'RGBA': [position.outputs[0]],
        'ROTATION': [rotation.outputs[0]], 'MATRIX': [matrix.outputs[0]]}
    used = {}
    for s in node.inputs:
        if not s.enabled or s.is_unavailable:
            continue
        if s.type == 'GEOMETRY':
            points = 'Point' in s.name and 'Instance' not in s.name
            source = to_curve if 'Curve' in s.name else to_points if points else first
            links.new(source.outputs[0], s)
        elif s.type in fields:
            k = used.get(s.type, 0)
            used[s.type] = k + 1
            link = links.new(fields[s.type][k % len(fields[s.type])], s)
            if link and not link.is_valid:
                links.remove(link)
        elif s.type == 'MATERIAL':
            s.default_value = material
        elif s.type == 'STRING':
            s.default_value = 'position' if 'Name' in s.name else 'a text 12'
        elif s.type == 'OBJECT':
            pass
    join = nodes.new('GeometryNodeJoinGeometry')
    store = first.outputs[0]
    for i, s in enumerate(node.outputs):
        if not s.enabled or s.is_unavailable:
            continue
        if s.type == 'GEOMETRY':
            real = nodes.new('GeometryNodeRealizeInstances')
            links.new(s, real.inputs[0])
            links.new(real.outputs[0], join.inputs[0])
        elif s.type in STORED:
            keep = nodes.new('GeometryNodeStoreNamedAttribute')
            keep.data_type = STORED[s.type]
            keep.inputs['Name'].default_value = 'out%d' % i
            links.new(store, keep.inputs['Geometry'])
            link = links.new(s, [x for x in keep.inputs if x.name == 'Value' and x.enabled and not x.is_unavailable][0])
            store = keep.outputs[0]
        elif s.type == 'STRING':
            keep = nodes.new('GeometryNodeStoreNamedAttribute')
            keep.data_type = 'INT'
            keep.inputs['Name'].default_value = 'length%d' % i
            length = nodes.new('FunctionNodeStringLength')
            links.new(s, length.inputs[0])
            links.new(store, keep.inputs['Geometry'])
            links.new(length.outputs[0], [x for x in keep.inputs if x.name == 'Value' and x.enabled
                    and not x.is_unavailable][0])
            store = keep.outputs[0]
    links.new(store, join.inputs[0])
    links.new(join.outputs[0], last.inputs[0])
    return node


def run(idname, prop, value):
    tree = tree_of('tree')
    try:
        node = build(tree, idname, prop, value)
        modifier.node_group = tree
        bpy.context.view_layer.update()
        lines = geometry_lines(obj)
        lines += ['warning %s %s' % (w.type, w.message) for w in modifier.node_warnings]
        return lines
    finally:
        modifier.node_group = None
        bpy.data.node_groups.remove(tree)


for idname in types:
    if idname in LEFT_OUT:
        continue
    tree = tree_of('choices')
    node = tree.nodes.new(idname)
    choices = list(enum_choices(node, bpy.types.Node))
    bpy.data.node_groups.remove(tree)
    for prop, value in choices:
        case('%s %s %s' % (idname, prop, value) if prop else idname, lambda: run(idname, prop, value))
finish()
