# Every operator of Blender that works on data (object, curve, armature, pose, node, transform, sculpt, ...) in every
# context where its poll says yes, with each choice of its own properties one at a time; after it all data read through
# RNA, and the evaluated geometry of the active object
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from rna import everything
import bmesh

MODULES = ('object', 'curve', 'curves', 'surface', 'mball', 'lattice', 'font', 'armature', 'pose', 'anim', 'constraint',
    'material', 'texture', 'world', 'scene', 'collection', 'rigidbody', 'boid', 'dpaint', 'ptcache', 'particle',
    'geometry', 'mask', 'node', 'action', 'graph', 'nla', 'marker', 'transform', 'sculpt', 'sculpt_curves', 'paint',
    'palette', 'pointcloud', 'poselib', 'text', 'transform', 'uilist', 'cachefile', 'view3d', 'mesh')
# what opens files or programs, takes a mouse or runs for long, or stays on for the cases after it
# (geometry_randomization); mesh's own are in ops.py but for those of the object's data
OUT = ('open', 'save', 'export', 'import', 'external', 'bake', 'render', 'run_script', 'quicklook', 'jump', 'find',
    'reload', 'resolve', 'brush_stroke', 'image_paint', 'vertex_paint', 'weight_paint', 'grab_clone', 'sample', 'modal',
    'draw', 'pen', 'lasso', 'circle', 'box', 'select_pick', 'view_', 'navigate', 'fly', 'walk', 'zoom', 'dolly',
    'cursor3d', 'smoothview', 'ndof', 'edge_pan', 'view3d.view', 'view3d.select', 'mode_pie', 'localview',
    'multires_external', 'quadriflow', 'voxel_remesh', 'asset', 'screencast', 'gizmo', 'online', 'expand',
    'collection_drop', 'data_instance_add', 'drop_named', 'geometry_nodes_input', 'python',
    'geometry_randomization')
KINDS_READ = ['actions', 'armatures', 'cameras', 'collections', 'curves', 'grease_pencils', 'hair_curves', 'lattices',
    'lights', 'masks', 'materials', 'meshes', 'metaballs', 'node_groups', 'objects', 'palettes', 'particles',
    'pointclouds', 'scenes', 'shape_keys', 'speakers', 'texts', 'textures', 'worlds']


def cube_mesh(cuts=1):
    mesh = bpy.data.meshes.new('Cube')
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        f.select = f.index % 2 == 0
        f.material_index = f.index % 2
        for l in f.loops:
            l[uv].uv = (0.3 * l.vert.co.x + 0.5, 0.3 * l.vert.co.y + 0.1 * l.vert.co.z + 0.5)
    for v in bm.verts:
        v.co.x += 0.1 * v.co.z * v.co.y
    bm.to_mesh(mesh)
    bm.free()
    mesh.color_attributes.new('Color', 'FLOAT_COLOR', 'POINT')
    for i, c in enumerate(mesh.color_attributes[0].data):
        c.color = (i % 3 / 3, i % 4 / 4, i % 5 / 5, 1)
    return mesh


def make_active(o):
    bpy.context.view_layer.objects.active = o
    o.select_set(True)


def scene_of_objects():
    fresh()
    for k in range(2):
        m = bpy.data.materials.new('M%d' % k)
        m.diffuse_color = (0.2 + 0.5 * k, 0.4, 0.6, 1)
    a = add_object('A', cube_mesh())
    for m in bpy.data.materials:
        a.data.materials.append(m)
    b = add_object('B', cube_mesh(2))
    b.location, b.rotation_euler, b.scale = (1.2, 0.4, -0.3), (0.3, 0.2, 0.9), (0.7, 1.1, 0.9)
    e = add_object('E', None)
    e.location = (0.5, 2, 1)
    b.parent = e
    for o in (a, b):
        g = o.vertex_groups.new(name='G')
        g.add(list(range(0, len(o.data.vertices), 2)), 0.6, 'REPLACE')
        h = o.vertex_groups.new(name='H')
        h.add(list(range(0, len(o.data.vertices), 3)), 0.3, 'REPLACE')
    a.modifiers.new('Sub', 'SUBSURF').levels = 1
    a.modifiers.new('Bevel', 'BEVEL').width = 0.08
    c = b.constraints.new('COPY_ROTATION')
    c.target, c.influence = e, 0.5
    k = a.shape_key_add(name='Basis')
    k = a.shape_key_add(name='Key')
    for i, p in enumerate(k.data):
        p.co.z += 0.1 * (i % 3)
    k.value = 0.4
    for f, v in ((1, 0.0), (10, 2.0)):
        a.location.x = v
        a.keyframe_insert('location', frame=f)
    bpy.context.scene.frame_set(4)
    bpy.context.scene.cursor.location = (0.4, -0.2, 0.7)
    b.select_set(True)
    e.select_set(True)
    make_active(a)
    return a


def curve_object(kind='CURVE'):
    fresh()
    data = bpy.data.curves.new('Curve', kind)
    data.dimensions = '3D'
    if kind == 'SURFACE':
        s = data.splines.new('NURBS')
        s.points.add(3)
        for i, p in enumerate(s.points):
            p.co = (i - 1.5, 0.3 * i * i, 0.2 * i, 1)
            p.select = True
    else:
        s = data.splines.new('BEZIER')
        s.bezier_points.add(3)
        for i, p in enumerate(s.bezier_points):
            p.co = (i, math.sin(i * 1.3), 0.3 * i)
            p.handle_left_type = p.handle_right_type = 'AUTO'
            p.radius, p.tilt = 1 + 0.2 * i, 0.1 * i
            p.select_control_point = i in (1, 2)
        s = data.splines.new('NURBS')
        s.points.add(5)
        for i, p in enumerate(s.points):
            p.co = (i * 0.5, 2 + math.cos(i), 0.1 * i, 1 + 0.1 * i)
            p.select = i in (0, 1, 3)
        s = data.splines.new('POLY')
        s.points.add(3)
        for i, p in enumerate(s.points):
            p.co = (i, -1 - 0.2 * i, 0.5, 1)
            p.select = i > 1
        s.use_cyclic_u = True
    o = add_object('Curve', data)
    make_active(o)
    data.splines.active = data.splines[0]
    bpy.ops.object.mode_set(mode='EDIT')
    return o


def surface():
    o = curve_object('SURFACE')
    bpy.ops.curve.select_all(action='SELECT')
    bpy.ops.surface.primitive_nurbs_surface_torus_add(location=(1, 2, 0))
    return o


def font():
    fresh()
    data = bpy.data.curves.new('Text', 'FONT')
    data.body = 'Blender in kpp\nsecond line'
    o = add_object('Text', data)
    make_active(o)
    bpy.ops.object.mode_set(mode='EDIT')
    return o


def mball():
    fresh()
    data = bpy.data.metaballs.new('Meta')
    for i, kind in enumerate(('BALL', 'ELLIPSOID', 'CUBE')):
        e = data.elements.new(type=kind)
        e.co = (0.8 * i, 0.2 * i, 0)
    o = add_object('Meta', data)
    make_active(o)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mball.select_all(action='SELECT')
    return o


def lattice():
    fresh()
    data = bpy.data.lattices.new('Lattice')
    data.points_u, data.points_v, data.points_w = 3, 4, 2
    o = add_object('Lattice', data)
    make_active(o)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.lattice.select_random(ratio=0.5, seed=3)
    return o


def armature_object(mode):
    fresh()
    data = bpy.data.armatures.new('Armature')
    o = add_object('Armature', data)
    make_active(o)
    bpy.ops.object.mode_set(mode='EDIT')
    parent = None
    for i, n in enumerate(('Hip', 'Arm.L', 'Hand.L', 'Arm.R', 'Tail')):
        b = data.edit_bones.new(n)
        b.head, b.tail, b.roll = (0.3 * i, 0.1 * i * i, i), (0.3 * i + 0.4, 0.2 * i, i + 0.8), 0.2 * i
        b.parent = parent if i != 3 else data.edit_bones['Hip']
        b.use_connect = i == 2
        parent = b
    for b in data.edit_bones:
        b.select = b.select_head = b.select_tail = b.name != 'Tail'
    data.edit_bones.active = data.edit_bones['Arm.L']
    if mode == 'POSE':
        bpy.ops.object.mode_set(mode='POSE')
        for i, b in enumerate(o.pose.bones):
            b.rotation_mode = 'XYZ' if i % 2 else 'QUATERNION'
            b.location = (0.1 * i, 0.2, 0)
            b.rotation_euler = (0.2 * i, 0.1, 0.3)
            b.rotation_quaternion = (0.9, 0.1 * i, 0.2, 0.1)
            b.select = i != 4
            b.keyframe_insert('location', frame=1)
            b.location.x += 0.7
            b.keyframe_insert('location', frame=12)
        c = o.pose.bones['Hand.L'].constraints.new('LIMIT_ROTATION')
        c.use_limit_x, c.max_x = True, 0.3
        bpy.context.scene.frame_set(5)
    return o


def hair():
    fresh()
    surface_object = add_object('Surface', cube_mesh(3))
    curves = bpy.data.hair_curves.new('Hair')
    curves.add_curves([4, 6, 5, 8])
    n = 23
    curves.position_data.foreach_set('vector', [v for i in range(n)
            for v in (0.2 * (i % 7), 0.1 * (i // 5), 0.15 * (i % 4))])
    curves.surface = surface_object
    curves.surface_uv_map = 'UVMap'
    o = add_object('Hair', curves)
    make_active(o)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.curves.select_all(action='DESELECT')
    bpy.ops.curves.select_random(seed=2, probability=0.6)
    return o


def in_mode(mode):
    def run():
        a = scene_of_objects()
        a.shape_key_clear()
        for o in bpy.context.scene.objects:
            o.select_set(o == a)
        bpy.ops.object.mode_set(mode=mode)
        return a
    return run


def particles():
    a = scene_of_objects()
    a.shape_key_clear()
    a.modifiers.clear()
    a.modifiers.new('Hair', 'PARTICLE_SYSTEM')
    s = a.particle_systems[0].settings
    s.type, s.count, s.hair_length, s.hair_step = 'HAIR', 30, 0.7, 4
    make_active(a)
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='PARTICLE_EDIT')
    bpy.ops.particle.select_all(action='SELECT')
    return a


def nodes():
    a = scene_of_objects()
    m = bpy.data.materials['M0']
    t = m.node_tree
    if t is None:
        m.use_nodes = True
        t = m.node_tree
    n = t.nodes.new('ShaderNodeTexNoise')
    n.location = (-300, 100)
    mix = t.nodes.new('ShaderNodeMix')
    mix.location = (-100, 50)
    t.links.new(n.outputs[0], mix.inputs[2])
    principled = next((x for x in t.nodes if x.type == 'BSDF_PRINCIPLED'),
        None) or t.nodes.new('ShaderNodeBsdfPrincipled')
    t.links.new(mix.outputs[0], principled.inputs[0])
    for x in t.nodes:
        x.select = x in (n, mix)
    t.nodes.active = mix
    a.active_material_index = 0
    return a


CONTEXTS = {'objects': (scene_of_objects, 'VIEW_3D'), 'curve': (curve_object, 'VIEW_3D'),
    'surface': (surface, 'VIEW_3D'), 'font': (font, 'VIEW_3D'), 'mball': (mball, 'VIEW_3D'),
    'lattice': (lattice, 'VIEW_3D'), 'armature': (lambda: armature_object('EDIT'), 'VIEW_3D'),
    'pose': (lambda: armature_object('POSE'), 'VIEW_3D'), 'hair': (hair, 'VIEW_3D'),
    'mesh': (in_mode('EDIT'), 'VIEW_3D'), 'sculpt': (in_mode('SCULPT'), 'VIEW_3D'),
    'vertexpaint': (in_mode('VERTEX_PAINT'), 'VIEW_3D'), 'weightpaint': (in_mode('WEIGHT_PAINT'), 'VIEW_3D'),
    'particles': (particles, 'VIEW_3D'), 'nodes': (nodes, 'NODE_EDITOR'),
    'action': (lambda: armature_object('POSE'), 'DOPESHEET_EDITOR'),
    'graph': (lambda: armature_object('POSE'), 'GRAPH_EDITOR'), 'nla': (scene_of_objects, 'NLA_EDITOR'),}


def override(kind):
    window = bpy.context.window_manager.windows[0]
    area = window.screen.areas[0]
    area.type = kind
    space = area.spaces.active
    if kind == 'NODE_EDITOR':
        area.ui_type = 'ShaderNodeTree'
    region = next(r for r in area.regions if r.type == 'WINDOW')
    return bpy.context.temp_override(window=window, area=area, region=region)


def variations(op):
    yield {}
    for p in op.get_rna_type().properties:
        i = p.identifier
        if i == 'rna_type' or i in ('filepath', 'directory'):
            continue
        if p.type == 'ENUM' and not p.is_enum_flag:
            for v in [e.identifier for e in p.enum_items][:10]:
                if v != p.default:
                    yield {i: v}
        elif p.type == 'BOOLEAN' and not p.is_array:
            yield {i: not p.default}
        elif p.type == 'INT' and not p.is_array:
            v = max(p.hard_min, min(p.hard_max, 3))
            if v != p.default:
                yield {i: v}
        elif p.type == 'FLOAT' and not p.is_array:
            v = max(p.hard_min, min(p.hard_max, 0.35))
            if v != p.default:
                yield {i: v}
        elif p.type == 'FLOAT' and p.is_array and p.array_length <= 4 and i in ('value', 'location', 'rotation',
            'scale', 'delta'):
            yield {i: tuple((0.4, -0.3, 0.7, 1.1)[:p.array_length])}


def result():
    lines = everything(KINDS_READ)
    o = bpy.context.view_layer.objects.active
    lines.append('active %s mode %s' % (o.name if o else None, o.mode if o else None))
    if o and o.type in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'CURVES', 'META'):
        if o.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        if o.type == 'MESH':
            lines += mesh_lines(o.data, 'own')
        lines += geometry_lines(o)
    return lines


def called(where, module, name, settings):
    make, kind = CONTEXTS[where]
    make()
    if where == 'sculpt':
        # (without a window Blender has no undo stack until a script asks for one; most of these operators write in it)
        bpy.ops.ed.undo_push(message='before')
    with override(kind):
        r = getattr(getattr(bpy.ops, module), name)(**settings)
    return ['returned %s' % ' '.join(sorted(r))] + result()


def polled(where):
    make, kind = CONTEXTS[where]
    make()
    found = []
    with override(kind):
        for module in dict.fromkeys(MODULES):
            for name in sorted(dir(getattr(bpy.ops, module))):
                full = '%s.%s' % (module, name)
                if name.startswith('_') or any(w in full for w in OUT):
                    continue
                op = getattr(getattr(bpy.ops, module), name)
                try:
                    if op.poll():
                        found.append((module, name))
                except Exception:
                    pass
    return found


for where in CONTEXTS:
    if only and not any(where in o or o in where or '|' in o for o in only):
        continue
    found = polled(where)
    case('poll %s' % where, lambda: ['%s.%s' % f for f in found])
    for module, name in found:
        if where != 'objects' and module in ('object', 'mesh', 'scene', 'world', 'collection', 'rigidbody', 'material',
            'texture', 'marker', 'text', 'geometry', 'boid', 'dpaint', 'ptcache', 'cachefile', 'view3d',
            'anim') and not (where in ('mesh', 'weightpaint', 'pose', 'curve')
            and module in ('object', 'anim', 'view3d') and 'add' not in name):
            continue  # (the same as in the first context)
        if where == 'mesh' and module == 'mesh' or name.startswith('primitive_') and where != 'objects':
            continue
        if where in ('nodes', 'action', 'graph', 'nla') and (module == 'transform'
            or any(w in name for w in ('move', 'translate', 'join_named', 'duplicate_move'))):
            # (a transform in a 2D editor divides by its view's size, 0 without a window: an assertion of Blender's)
            continue
        try:
            choices = list(variations(getattr(getattr(bpy.ops, module), name)))
        except Exception:
            choices = [{}]
        for settings in choices:
            case('%s | %s.%s %s' % (where, module, name, ' '.join('%s=%s' % (k, v) for k, v in settings.items())),
                lambda: called(where, module, name, settings))
finish()
