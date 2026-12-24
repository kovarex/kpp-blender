# Files of other programs: OBJ, PLY, STL, FBX, glTF, SVG, PDF, BVH written with each option and read again; the bytes
# and what the reader makes.
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

work = path + '.files'
os.makedirs(work, exist_ok=True)


def file_line(where, text=False):
    with open(where, 'rb') as f:
        data = f.read()
    first = ''
    if text:
        lines = [l for l in data.decode(errors='replace').splitlines() if l and not l.startswith('#')]
        first = ' %d lines, %s' % (len(lines), ' | '.join(lines[len(lines) // 2:][:2]))[:160]
    return '%s %d bytes %s%s' % (os.path.basename(where), len(data), hashlib.md5(data).hexdigest()[:12], first)


def folder_lines(folder, text=False):
    return [file_line(os.path.join(folder, n), text) for n in sorted(os.listdir(folder))
        if os.path.isfile(os.path.join(folder, n))]


def material(name, color, metallic, textured=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes['Principled BSDF']
    n.inputs['Base Color'].default_value = color
    n.inputs['Metallic'].default_value = metallic
    n.inputs['Roughness'].default_value = 0.35
    if textured:
        t = m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image = textured
        m.node_tree.links.new(t.outputs['Color'], n.inputs['Base Color'])
    m.diffuse_color = color
    m.metallic = metallic
    return m


def world():
    """Meshes with groups, materials, colours, shape keys; a skinned one; a hierarchy; curves; a camera; lights."""
    import bmesh
    from mathutils import Matrix, Vector
    fresh()
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 12
    image = bpy.data.images.new('checks', 8, 8)
    image.pixels[:] = [((i * 37) % 101) / 100.0 if i % 4 != 3 else 1.0 for i in range(8 * 8 * 4)]
    image.filepath_raw = os.path.join(work, 'checks.png')
    image.file_format = 'PNG'
    image.save()
    red, blue = material('red', (0.8, 0.1, 0.1, 1), 0.0, image), material('blue', (0.1, 0.2, 0.9, 1), 0.7)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=7, radius=1)
    def number(parts, base):
        total = 0
        for part in parts:
            total = total * base + part
        return total
    # (its order comes from a hash of addresses)
    bm.verts.sort(key=lambda v: number((round(c * 100) + 100 for c in v.co), 256))
    bm.verts.index_update()
    for ring in (bm.edges, bm.faces):
        ring.sort(key=lambda e: number(sorted(v.index for v in e.verts), 64))
        ring.index_update()
    uv = bm.loops.layers.uv.new('UVMap')
    color = bm.loops.layers.color.new('Color')
    deform = bm.verts.layers.deform.verify()
    for i, v in enumerate(bm.verts):
        v[deform][0 if v.co.z < 0.1 else 1] = 0.25 + (i % 4) * 0.25
    for i, f in enumerate(bm.faces):
        f.smooth = i % 3 != 0
        f.material_index = i % 2
        for l in f.loops:
            l[uv].uv = (l.vert.co.x * 0.5 + 0.5, l.vert.co.z * 0.5 + 0.5)
            l[color] = (abs(l.vert.co.x), abs(l.vert.co.y), 0.3, 1)
    for i, e in enumerate(bm.edges):
        e.smooth = i % 5 != 0
    mesh = bpy.data.meshes.new('ball')
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(red)
    mesh.materials.append(blue)
    ball = add_object('ball', mesh)
    ball.vertex_groups.new(name='lower')
    ball.vertex_groups.new(name='upper')
    ball['number'] = 3
    ball['words'] = 'some text'
    ball.shape_key_add(name='Basis')
    wide = ball.shape_key_add(name='wide')
    for i, p in enumerate(wide.data):
        p.co.x *= 1.5
    wide.value = 0.25
    wide.keyframe_insert('value', frame=1)
    wide.value = 0.75
    wide.keyframe_insert('value', frame=10)

    arm = bpy.data.armatures.new('rig')
    rig = add_object('rig', arm)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    lower = arm.edit_bones.new('lower')
    lower.head, lower.tail = (0, 0, -1), (0, 0, 0)
    upper = arm.edit_bones.new('upper')
    upper.head, upper.tail, upper.parent, upper.use_connect = (0, 0, 0), (0, 0.2, 1), lower, True
    bpy.ops.object.mode_set(mode='OBJECT')
    ball.parent = rig
    ball.modifiers.new('Armature', 'ARMATURE').object = rig
    bone = rig.pose.bones['upper']
    bone.rotation_mode = 'XYZ'
    for frame, x in ((1, 0.0), (6, 0.6), (12, -0.3)):
        bone.rotation_euler = (x, 0.1 * x, 0)
        bone.keyframe_insert('rotation_euler', frame=frame)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.inset_individual(bm, faces=list(bm.faces), thickness=0.1, depth=0.1)
    mesh = bpy.data.meshes.new('box')
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(blue)
    value = mesh.attributes.new('weight', 'FLOAT', 'POINT')
    for i, v in enumerate(value.data):
        v.value = i * 0.125
    box = add_object('box', mesh)
    box.location, box.rotation_euler, box.scale = (3, 0.5, 0), (0.3, 0.2, 0.7), (1, 0.8, 1.2)
    box.keyframe_insert('location', frame=1)
    box.location.x = 5
    box.keyframe_insert('location', frame=12)
    child = add_object('child', mesh)
    child.parent = box
    child.location = (0, 0, 1.5)
    child.modifiers.new('Subsurf', 'SUBSURF').levels = 1
    empty = add_object('empty', None)
    empty.location = (-3, 0, 0)
    for k in range(3):
        o = add_object('copy%d' % k, mesh)
        o.parent = empty
        o.matrix_world = Matrix.Translation((-3, k * 1.5, 0)) @ Matrix.Rotation(0.4 * k, 4, 'Z')

    for name, kind in (('bezier', 'BEZIER'), ('nurbs', 'NURBS'), ('poly', 'POLY')):
        c = bpy.data.curves.new(name, 'CURVE')
        c.dimensions = '3D'
        s = c.splines.new(kind)
        points = [(0, 0, 0), (1, 0.5, 0), (2, 0, 0.5), (3, 1, 0), (4, 0, 0)]
        if kind == 'BEZIER':
            s.bezier_points.add(4)
            for p, at in zip(s.bezier_points, points):
                p.co, p.handle_left_type, p.handle_right_type = at, 'AUTO', 'AUTO'
        else:
            s.points.add(4)
            for p, at in zip(s.points, points):
                p.co = (*at, 1)
            s.order_u = 4
            s.use_endpoint_u = True
        if name == 'bezier':
            c.bevel_depth = 0.1
        o = add_object(name, c)
        o.location = (0, 4 + len(name) * 0.2, 0)
    camera = add_object('camera', bpy.data.cameras.new('camera'))
    camera.location = (7, -7, 5)
    camera.rotation_euler = (Vector() - Vector((7, -7, 5))).to_track_quat('-Z', 'Y').to_euler()
    camera.data.lens = 40
    scene.camera = camera
    for kind in ('POINT', 'SUN', 'SPOT', 'AREA'):
        l = bpy.data.lights.new(kind.lower(), kind)
        l.energy = 25
        l.color = (1, 0.8, 0.6)
        o = add_object(kind.lower(), l)
        o.location = (2, 2, 6)
    bpy.context.view_layer.update()
    scene.frame_set(3)


def scene_lines():
    lines = []
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        m = np.array([v for r in o.matrix_world for v in r], dtype=np.float32)
        lines.append('object %s %s parent %s %s' % (o.name, o.type, o.parent.name if o.parent else '-', numbers(m, 4)))
        lines += ['%s modifier %s %s' % (o.name, x.name, x.type) for x in o.modifiers]
        lines += ['%s property %s %s' % (o.name, k, str(o[k])[:80]) for k in sorted(o.keys())]
        lines += ['%s group %s' % (o.name, g.name) for g in o.vertex_groups]
    for m in sorted(bpy.data.meshes, key=lambda m: m.name):
        lines += mesh_lines(m, 'mesh ' + m.name)
        lines.append('mesh %s materials %s' % (m.name, ' '.join(x.name if x else '-' for x in m.materials)))
        if m.shape_keys:
            for k in m.shape_keys.key_blocks:
                a = np.empty(len(k.data) * 3, dtype=np.float32)
                k.data.foreach_get('co', a)
                lines.append('mesh %s key %s %s' % (m.name, k.name, numbers(a)))
    for c in sorted(bpy.data.curves, key=lambda c: c.name):
        for s in c.splines:
            points = [v for p in s.bezier_points for w in (p.handle_left, p.co, p.handle_right) for v in w] or [v
                for p in s.points for v in p.co]
            lines.append('curve %s %s cyclic %s %s' % (c.name, s.type, s.use_cyclic_u,
                    numbers(np.array(points, dtype=np.float32))))
    for m in sorted(bpy.data.materials, key=lambda m: m.name):
        lines.append('material %s %s' % (m.name, numbers(np.array(list(m.diffuse_color) + [m.metallic, m.roughness],
                        dtype=np.float32))))
        if m.node_tree:
            lines.append('material %s nodes %s' % (m.name, ' '.join('%s(%s)' % (n.bl_idname,
                            numbers(np.array([v for i in n.inputs if hasattr(i, 'default_value')
                            and i.type in ('VALUE', 'RGBA', 'VECTOR') for v in (i.default_value if i.type != 'VALUE'
                            else [i.default_value])], dtype=np.float32), 2)) for n in m.node_tree.nodes)))
    for a in sorted(bpy.data.armatures, key=lambda a: a.name):
        for b in a.bones:
            lines.append('bone %s %s parent %s %s' % (a.name, b.name, b.parent.name if b.parent else '-',
                    numbers(np.array([v for r in b.matrix_local for v in r] + [b.length], dtype=np.float32))))
    for a in sorted(bpy.data.actions, key=lambda a: a.name):
        for layer in a.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for f in bag.fcurves:
                        lines.append('action %s %s[%d] %d keys %s' % (a.name, f.data_path, f.array_index,
                                len(f.keyframe_points), numbers(np.array([v for k in f.keyframe_points for v in k.co],
                                        dtype=np.float32))))
    for c in sorted(bpy.data.cameras, key=lambda c: c.name):
        lines.append('camera %s %s' % (c.name, numbers(np.array([c.lens, c.sensor_width, c.clip_start, c.clip_end],
                        dtype=np.float32))))
    for l in sorted(bpy.data.lights, key=lambda l: l.name):
        lines.append('light %s %s %s' % (l.name, l.type, numbers(np.array([l.energy, *l.color], dtype=np.float32))))
    for g in sorted(bpy.data.grease_pencils, key=lambda g: g.name):
        for layer in g.layers:
            for frame in layer.frames:
                lines += attributes(frame.drawing, 'strokes %s' % layer.name)
    lines.append('images %s' % ' '.join('%s %dx%d' % (i.name, i.size[0], i.size[1])
            for i in sorted(bpy.data.images, key=lambda i: i.name)))
    return lines


def operator(name):
    a, b = name.split('.')
    return getattr(getattr(bpy.ops, a), b)


def options(name, skip=()):
    """One property's other values at a time."""
    yield '', {}
    for p in operator(name).get_rna_type().properties:
        i = p.identifier
        if i in skip or i in ('rna_type', 'filepath', 'files', 'directory', 'collection', 'path_mode', 'check_existing',
            'filemode', 'display_type', 'sort_method', 'filter_glob',
            'ui_tab') or i.startswith(('filter_', 'hide_props')):
            continue
        if p.type == 'BOOLEAN' and not p.is_array:
            yield '%s %s' % (i, not p.default), {i: not p.default}
        elif p.type == 'ENUM' and not p.is_enum_flag:
            for e in p.enum_items:
                if e.identifier != p.default:
                    yield '%s %s' % (i, e.identifier), {i: e.identifier}
        elif p.type == 'FLOAT' and 'scale' in i:
            yield '%s 2.5' % i, {i: 2.5}


kept = {}


def export(name, extension, extra=None, text=False, select=None):
    def run(label, given):
        folder = os.path.join(work, '%s %s' % (name, label))
        os.makedirs(folder, exist_ok=True)
        for old in os.listdir(folder):
            os.remove(os.path.join(folder, old))
        world()
        if select:
            for o in bpy.data.objects:
                o.select_set(o.name in select)
            bpy.context.view_layer.objects.active = bpy.data.objects[select[0]]
        if 'NEGATIVE' in str(given.values()) or 'forward_axis' in given or 'up_axis' in given:
            f, u = given.get('forward_axis'), given.get('up_axis')
            if f and f[-1] == 'Z':
                given = dict(given, up_axis='Y')
            elif f and f[-1] == 'Y':
                given = dict(given, up_axis='Z')
            elif u and u[-1] == 'Z':
                given = dict(given, forward_axis='Y')
            elif u:
                given = dict(given, forward_axis='Z')
        operator(name)(filepath=os.path.join(folder, 'file' + extension), **dict(extra or {}, **given))
        return folder_lines(folder, text)
    for label, given in options(name):
        case('%s %s' % (name, label), lambda label=label, given=given: run(label, given))


def read(name, source, options_of=True, skip=()):
    """What the reader makes of a file, with each of its options."""
    def run(given):
        fresh()
        operator(name)(filepath=source, **given)
        return scene_lines()
    if not os.path.exists(source):
        case('%s of %s' % (name, os.path.basename(source)), lambda: ['no file'])
        return
    for label, given in options(name, skip) if options_of else [('', {})]:
        case('%s of %s %s' % (name, os.path.relpath(source, work), label), lambda given=given: run(given))


export('wm.obj_export', '.obj', {'start_frame': 1, 'end_frame': 3}, text=True)
case('wm.obj_export all groups', lambda: (world(), bpy.ops.wm.obj_export(filepath=os.path.join(work, 'groups.obj'),
            export_object_groups=True, export_material_groups=True, export_vertex_groups=True,
            export_smooth_groups=True, export_colors=True, export_pbr_extensions=True, export_curves_as_nurbs=True),
        [file_line(os.path.join(work, 'groups.obj'), True), file_line(os.path.join(work, 'groups.mtl'), True)])[-1])
read('wm.obj_import', os.path.join(work, 'groups.obj'))
# (several objects of which only some have a UV map end the C++ program: an assertion in ply's write_vertices)
export('wm.ply_export', '.ply', {'export_selected_objects': True}, select=['ball'])
case('wm.ply_export text', lambda: (world(), [o.select_set(o.name == 'ball') for o in bpy.data.objects],
        bpy.ops.wm.ply_export(filepath=os.path.join(work, 'text.ply'), ascii_format=True, export_normals=True,
            export_selected_objects=True), [file_line(os.path.join(work, 'text.ply'), True)])[-1])
read('wm.ply_import', os.path.join(work, 'wm.ply_export ', 'file.ply'))
read('wm.ply_import', os.path.join(work, 'text.ply'), False)
export('wm.stl_export', '.stl')
read('wm.stl_import', os.path.join(work, 'wm.stl_export ', 'file.stl'))
read('wm.stl_import', os.path.join(work, 'wm.stl_export ascii_format True', 'file.stl'), False)


# --- FBX and glTF: their exporters are Python, with the time in the FBX file
def quiet_time():
    import io_scene_fbx.export_fbx_bin as e
    import io_scene_fbx.fbx_utils as u

    class Fixed(e.datetime.datetime if hasattr(e.datetime, 'datetime') else e.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 2, 3, 4, 5, 678)
    if hasattr(e.datetime, 'datetime'):
        e.datetime.datetime = Fixed
    else:
        e.datetime = Fixed


for addon in ('io_scene_fbx', 'io_scene_gltf2', 'io_anim_bvh', 'io_curve_svg'):
    try:
        import addon_utils
        addon_utils.enable(addon, default_set=True)
    except Exception as e:
        print(addon, e)


def fbx(given, name):
    def run():
        world()
        for addon in ('io_scene_fbx',):
            addon_utils.enable(addon)
        where = os.path.join(work, name)
        bpy.ops.export_scene.fbx(filepath=where, use_metadata=False, **given)
        return [file_line(where).split(' bytes ')[0]]
    return run


for k, given in enumerate(({}, {'bake_space_transform': True},
        {'mesh_smooth_type': 'FACE', 'use_tspace': True, 'colors_type': 'LINEAR'},
        {'use_triangles': True, 'add_leaf_bones': False, 'use_custom_props': True},
        {'mesh_smooth_type': 'EDGE', 'axis_forward': 'X', 'axis_up': 'Z', 'bake_anim_use_all_actions': False})):
    case('export_scene.fbx %d' % k, fbx(given, 'x%d.fbx' % k))
    read('wm.fbx_import', os.path.join(work, 'x%d.fbx' % k), k == 0)
    case('import_scene.fbx %d' % k, lambda k=k: (fresh(), addon_utils.enable('io_scene_fbx'),
            bpy.ops.import_scene.fbx(filepath=os.path.join(work, 'x%d.fbx' % k)), scene_lines())[-1])


def gltf(given, name):
    def run():
        world()
        addon_utils.enable('io_scene_gltf2')
        where = os.path.join(work, name)
        bpy.ops.export_scene.gltf(filepath=where, **given)
        return [file_line(where)]
    return run


for k, given in enumerate(({}, {'export_format': 'GLTF_SEPARATE'},
        {'export_tangents': True, 'export_attributes': True, 'export_cameras': True, 'export_lights': True,
            'export_extras': True}, {'export_apply': True, 'export_yup': False}, {'export_animation_mode': 'SCENE'},
        {'export_image_format': 'JPEG'}, {'export_gn_mesh': True, 'export_vertex_color': 'ACTIVE'})):
    name = 'g%d%s' % (k, '.gltf' if given.get('export_format') else '.glb')
    case('export_scene.gltf %d' % k, gltf(given, name))
    case('import_scene.gltf %d' % k, lambda name=name: (fresh(), addon_utils.enable('io_scene_gltf2'),
            bpy.ops.import_scene.gltf(filepath=os.path.join(work, name)), scene_lines())[-1])


# --- motion, vector pictures, strokes
def bvh():
    world()
    addon_utils.enable('io_anim_bvh')
    for o in bpy.data.objects:
        o.select_set(o.name == 'rig')
    bpy.context.view_layer.objects.active = bpy.data.objects['rig']
    where = os.path.join(work, 'rig.bvh')
    bpy.ops.export_anim.bvh(filepath=where, frame_start=1, frame_end=12)
    lines = [file_line(where, True)]
    fresh()
    addon_utils.enable('io_anim_bvh')
    bpy.ops.import_anim.bvh(filepath=where)
    return lines + scene_lines()


case('bvh', bvh)
svg = os.path.join(work, 'drawing.svg')
with open(svg, 'w') as f:
    f.write('''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="120mm" viewBox="0 0 200 120">
<defs><linearGradient id="g"><stop offset="0" stop-color="#f00"/><stop offset="1" stop-color="#00f"/>
</linearGradient></defs>
<rect x="10" y="10" width="40" height="25" rx="5" ry="3" fill="#a06020" stroke="black" stroke-width="2"/>
<circle cx="80" cy="30" r="15" fill="rgb(20,200,100)" opacity="0.5"/>
<ellipse cx="120" cy="30" rx="20" ry="9" fill="none" stroke="#33f" stroke-width="1.5" transform="rotate(20 120 30)"/>
<line x1="10" y1="60" x2="60" y2="80" stroke="red"/>
<polyline points="70,60 80,80 90,62 100,80" fill="none" stroke="green" stroke-linecap="round"/>
<polygon points="120,60 140,60 150,80 110,80" fill="orange"/>
<g transform="translate(5,90) scale(1.2,0.8)" id="group">
<path d="M10 10 C 20 20, 40 20, 50 10 S 80 0 90 10 Q 100 25 110 10 T 130 10
  A 10 5 30 0 1 150 15 L 150 25 H 100 V 20 Z" fill="url(#g)"/>
<path d="m 5 5 l 3 4 h 4 v -4 z m 20 0 c 1 1 2 2 5 0" fill="purple" fill-rule="evenodd"/></g></svg>
''')
read('wm.grease_pencil_import_svg', svg)
case('import_curve.svg', lambda: (fresh(), addon_utils.enable('io_curve_svg'), bpy.ops.import_curve.svg(filepath=svg),
        scene_lines())[-1])


def strokes(name, extension, given):
    def run():
        fresh()
        scene = bpy.context.scene
        scene.render.resolution_x, scene.render.resolution_y = 320, 200
        camera = add_object('camera', bpy.data.cameras.new('camera'))
        camera.location = (0, -12, 0)
        camera.rotation_euler = (math.pi / 2, 0, 0)
        scene.camera = camera
        bpy.ops.object.grease_pencil_add(type='MONKEY')
        where = os.path.join(work, 'strokes' + extension)
        if os.path.exists(where):
            os.remove(where)
        operator(name)(filepath=where, **given)
        lines = folder_lines(os.path.dirname(where), False)
        return [file_line(where, extension == '.svg')] if os.path.exists(where) else ['no file']
    return run


for label, given in options('wm.grease_pencil_export_svg'):
    case('strokes svg %s' % label, strokes('wm.grease_pencil_export_svg', '.svg', given))
case('strokes pdf', strokes('wm.grease_pencil_export_pdf', '.pdf', {}))
finish()
