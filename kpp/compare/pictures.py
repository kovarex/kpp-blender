# The small scenes that shaders.py renders with Cycles, and eevee.py with EEVEE and Workbench; their pictures' floats.
from common import *
from mathutils import Vector

work = path + '.pictures'
os.makedirs(work, exist_ok=True)
engine = 'CYCLES'  # (eevee.py sets another one)


def settings(size=16, samples=1):
    s = bpy.context.scene
    s.render.engine = engine
    if engine == 'CYCLES':
        s.cycles.device = 'CPU'
        s.cycles.samples = samples
        s.cycles.use_denoising = False
        s.cycles.use_adaptive_sampling = False
        s.cycles.seed = 3
    elif engine == 'BLENDER_EEVEE':
        s.eevee.taa_render_samples = samples
    s.render.resolution_x = s.render.resolution_y = size
    s.render.resolution_percentage = 100
    s.view_settings.view_transform = 'Raw'
    s.render.image_settings.file_format = 'OPEN_EXR'
    s.render.image_settings.color_depth = '32'
    s.render.film_transparent = True


def rendered(count=[0]):
    """The picture's floats, all four channels."""
    s = bpy.context.scene
    count[0] += 1
    s.render.filepath = os.path.join(work, 'p.exr')
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(s.render.filepath)
    image.colorspace_settings.name = 'Non-Color'
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    n = image.size[0]
    lines = ['%dx%d %s middle %s' % (image.size[0], image.size[1], numbers(pixels, 4),
            ' '.join(number(v) for v in pixels[(n * (n // 2) + n // 2) * 4:][:4]))]
    bpy.data.images.remove(image)
    return lines


def layers():
    """Every channel of the render's file of layers (OpenEXR's, uncompressed: read without a library)."""
    import struct
    s = bpy.context.scene
    settings = s.render.image_settings
    if hasattr(settings, 'media_type'):
        settings.media_type = 'MULTI_LAYER_IMAGE'
    settings.file_format, settings.color_depth, settings.exr_codec = 'OPEN_EXR_MULTILAYER', '32', 'NONE'
    s.render.filepath = os.path.join(work, 'layers.exr')
    bpy.ops.render.render(write_still=True)
    with open(s.render.filepath, 'rb') as f:
        data = f.read()
    parts, at = [], 8
    many = struct.unpack_from('<i', data, 4)[0] & 0x1000

    def text():
        nonlocal at
        end = data.index(0, at)
        word, at = data[at:end].decode(), end + 1
        return word

    while data[at]:
        part = {}
        while data[at]:
            name, kind = text(), text()
            size = struct.unpack_from('<i', data, at)[0]
            part[name] = data[at + 4:at + 4 + size]
            at += 4 + size
        at += 1
        parts.append(part)
        if not many:
            break
    at += 1 if many else 0
    lines = []
    for part in parts:
        left, bottom, right, top = struct.unpack('<4i', part['dataWindow'])
        width, height = right - left + 1, top - bottom + 1
        channels, c, i = [], part['channels'], 0
        while c[i]:
            end = c.index(0, i)
            channels.append((c[i:end].decode(), ('<u4', '<f2', '<f4')[struct.unpack_from('<i', c, end + 1)[0]]))
            i = end + 17
        rows = np.frombuffer(data, '<u8', height, at)
        at += 8 * height
        found = {name: [] for name, _ in channels}
        for row in rows:
            row = int(row) + (12 if many else 8)
            for name, kind in channels:
                values = np.frombuffer(data, kind, width, row)
                found[name].append(values.astype(np.float32))
                row += values.nbytes
        lines += ['%s %s' % (name, numbers(np.concatenate(found[name]), 4)) for name, _ in channels]
    return lines


def camera(at=(0, 0, 3), look=(0, 0, 0)):
    data = bpy.data.cameras.new('camera')
    o = add_object('camera', data)
    o.location = at
    o.rotation_euler = (Vector(look) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = o
    return o


def surface(kind='bumpy'):
    import bmesh
    bm = bmesh.new()
    if kind == 'bumpy':
        bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=1.4)
        for i, v in enumerate(bm.verts):
            v.co.z = ((i * 7) % 5) * 0.05
    else:
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1)
    uv = bm.loops.layers.uv.new('UVMap')
    color = bm.loops.layers.float_color.new('Color')
    for f in bm.faces:
        f.smooth = True
        for l in f.loops:
            l[uv].uv = (l.vert.co.x * 0.4 + 0.5, l.vert.co.y * 0.4 + 0.5)
            l[color] = (abs(l.vert.co.x), abs(l.vert.co.y), 0.3, 1)
    mesh = bpy.data.meshes.new('surface')
    bm.to_mesh(mesh)
    bm.free()
    return add_object('surface', mesh)


def shade(tree, image, idname, prop, value):
    """The picture of each output of a node whose inputs vary over the surface."""
    tree.nodes.clear()
    out_node = tree.nodes.new('ShaderNodeOutputMaterial')
    node = tree.nodes.new(idname)
    if prop:
        setattr(node, prop, value)
    if idname in ('ShaderNodeTexImage', 'ShaderNodeTexEnvironment'):
        node.image = image
    if idname == 'ShaderNodeUVMap' or idname == 'ShaderNodeNormalMap' or idname == 'ShaderNodeTangent':
        node.uv_map = 'UVMap'
    if idname in ('ShaderNodeAttribute', ):
        node.attribute_name = 'Color'
    if idname == 'ShaderNodeVertexColor':
        node.layer_name = 'Color'
    geometry = tree.nodes.new('ShaderNodeNewGeometry')
    coordinate = tree.nodes.new('ShaderNodeTexCoord')
    split = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(coordinate.outputs['Object'], split.inputs[0])
    used = {}
    for s in node.inputs:
        if not s.enabled or s.is_unavailable or s.hide_value and s.type != 'VECTOR':
            continue
        k = used.get(s.type, 0)
        used[s.type] = k + 1
        if s.type == 'VALUE' and k < 3:
            m = tree.nodes.new('ShaderNodeMath')
            m.operation = 'MULTIPLY_ADD'
            m.inputs[1].default_value, m.inputs[2].default_value = 0.4, 0.55
            tree.links.new(split.outputs[k], m.inputs[0])
            tree.links.new(m.outputs[0], s)
        elif s.type == 'VECTOR' and s.name != 'Normal' and 'Tangent' not in s.name:
            tree.links.new(coordinate.outputs['Object'], s)
        elif s.type == 'RGBA':
            m = tree.nodes.new('ShaderNodeVectorMath')
            m.operation = 'MULTIPLY_ADD'
            m.inputs[1].default_value, m.inputs[2].default_value = (0.3, 0.3 + 0.1 * k, 0.2), (0.5, 0.45, 0.4)
            tree.links.new(coordinate.outputs['Object'], m.inputs[0])
            tree.links.new(m.outputs[0], s)
    outputs = [s for s in node.outputs if s.enabled and not s.is_unavailable]
    lines = []
    for i, s in enumerate(outputs):
        for l in list(out_node.inputs[0].links) + list(out_node.inputs[1].links) + list(out_node.inputs[2].links):
            tree.links.remove(l)
        if s.type == 'SHADER':
            tree.links.new(s, out_node.inputs[1 if 'Volume' in idname or s.name == 'Volume' else 0])
        elif idname in ('ShaderNodeDisplacement', 'ShaderNodeVectorDisplacement'):
            d = tree.nodes.new('ShaderNodeBsdfDiffuse')
            tree.links.new(d.outputs[0], out_node.inputs[0])
            tree.links.new(s, out_node.inputs[2])
        else:
            e = tree.nodes.new('ShaderNodeEmission')
            tree.links.new(s, e.inputs[0])
            tree.links.new(e.outputs[0], out_node.inputs[0])
        lines += ['%s %s' % (s.name, l) for l in rendered()]
    return lines


NO_NODES_OF_A_SURFACE = {'ShaderNodeOutputMaterial', 'ShaderNodeOutputAOV', 'ShaderNodeOutputLight',
    'ShaderNodeOutputWorld', 'ShaderNodeOutputLineStyle', 'ShaderNodeGroup', 'ShaderNodeCustomGroup',
    'ShaderNodeScript', 'ShaderNodeUVAlongStroke'}


def shader_nodes(left_out):
    """A case for each shader node with each of its enumerations' values: a bumpy surface that the node colours. LEFT_OUT
    names nodes, and as (node, value) single values."""
    fresh()
    settings()
    camera()
    ground = surface()
    image = bpy.data.images.new('image', 16, 16, float_buffer=True)
    image.pixels[:] = [((i * 37) % 101) / 100.0 for i in range(16 * 16 * 4)]
    image.pack()
    material = bpy.data.materials.new('material')
    ground.data.materials.append(material)
    light = add_object('light', bpy.data.lights.new('light', 'POINT'))
    light.location, light.data.energy = (1.5, -1, 2), 120
    material.use_nodes = True
    tree = material.node_tree
    types = set()
    for t in dir(bpy.types):
        if t.startswith('ShaderNode') and 'Tree' not in t:
            try:
                n = tree.nodes.new(t)
            except Exception:
                continue
            types.add(n.bl_idname)
            tree.nodes.remove(n)
    for idname in sorted(types - left_out):
        n = tree.nodes.new(idname)
        choices = list(enum_choices(n, bpy.types.Node))
        tree.nodes.remove(n)
        for prop, value in choices:
            if prop in ('show_texture', 'use_custom_color', 'target') or (idname, value) in left_out:
                continue
            case('%s %s %s' % (idname, prop, value) if prop else idname,
                lambda: shade(tree, image, idname, prop, value))


def scene_of(kind='sphere', samples=4, size=24):
    fresh()
    settings(size, samples)
    camera((0, -4, 1.5))
    o = surface(kind)
    m = bpy.data.materials.new('m')
    m.use_nodes = True
    o.data.materials.append(m)
    floor = surface('bumpy')
    floor.location, floor.scale = (0, 0, -1), (2, 2, 1)
    l = add_object('light', bpy.data.lights.new('light', 'POINT'))
    l.location, l.data.energy = (2, -2, 3), 300
    return bpy.context.scene, o, m, l


def lit(kind, change):
    s, o, m, l = scene_of()
    l.data.type = kind
    change(l.data)
    l.rotation_euler = (Vector((0, 0, 0)) - l.location).to_track_quat('-Z', 'Y').to_euler()
    return rendered()


LIGHTS = (('point', 'POINT', lambda d: setattr(d, 'shadow_soft_size', 0.4)),
    ('point sharp', 'POINT', lambda d: setattr(d, 'shadow_soft_size', 0)),
    ('sun', 'SUN', lambda d: (setattr(d, 'energy', 3), setattr(d, 'angle', 0.1))),
    ('spot', 'SPOT', lambda d: (setattr(d, 'spot_size', 0.7), setattr(d, 'spot_blend', 0.4))),
    ('area', 'AREA', lambda d: setattr(d, 'size', 1.3)), ('area disk', 'AREA',
        lambda d: (setattr(d, 'shape', 'DISK'), setattr(d, 'size', 1.3))),
    ('area ellipse', 'AREA', lambda d: (setattr(d, 'shape', 'ELLIPSE'), setattr(d, 'size', 1.3),
            setattr(d, 'size_y', 0.4))), ('area spread', 'AREA',
        lambda d: (setattr(d, 'shape', 'RECTANGLE'), setattr(d, 'size_y', 0.4), setattr(d, 'spread', 0.8))))


def viewed(change):
    s, o, m, l = scene_of()
    change(s.camera.data)
    return rendered()


CAMERAS = (('orthographic', lambda c: (setattr(c, 'type', 'ORTHO'), setattr(c, 'ortho_scale', 4))),
    ('depth of field', lambda c: (setattr(c.dof, 'use_dof', True), setattr(c.dof, 'aperture_fstop', 0.2),
            setattr(c.dof, 'focus_distance', 3))), ('blades',
        lambda c: (setattr(c.dof, 'use_dof', True), setattr(c.dof, 'aperture_fstop', 0.1),
            setattr(c.dof, 'aperture_blades', 5), setattr(c.dof, 'aperture_ratio', 1.5))),
    ('shift', lambda c: (setattr(c, 'shift_x', 0.2), setattr(c, 'lens', 30))))


def configured(change, samples=4):
    s, o, m, l = scene_of(samples=samples)
    change(s, o, m, l)
    bpy.context.view_layer.update()
    return rendered()


def principled(**values):
    def change(s, o, m, l):
        n = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        for k, v in values.items():
            n.inputs[k.replace('_', ' ')].default_value = v
    return change


def world(kind):
    def change(s, o, m, l):
        w = bpy.data.worlds.new('w')
        s.world = w
        w.use_nodes = True
        t = w.node_tree
        s.render.film_transparent = False
        if kind == 'image':
            n = t.nodes.new('ShaderNodeTexEnvironment')
            i = bpy.data.images.new('e', 32, 16, float_buffer=True)
            i.pixels[:] = [((k * 53) % 211) / 100.0 for k in range(32 * 16 * 4)]
            i.pack()
            n.image = i
        else:
            n = t.nodes.new('ShaderNodeTexSky')
            n.sky_type = kind
        t.links.new(n.outputs[0], next(x for x in t.nodes if x.type == 'BACKGROUND').inputs[0])
    return change


def hair(shape):
    def change(s, o, m, l):
        c = bpy.data.hair_curves.new('h')
        c.add_curves([6] * 40)
        at = np.array([(((i * 13) % 17) / 8 - 1, ((i * 7) % 11) / 5 - 1, k * 0.25 - 0.6) for i in range(40)
                for k in range(6)], dtype=np.float32)
        c.position_data.foreach_set('vector', at.ravel())
        r = c.attributes.new('radius', 'FLOAT', 'POINT')
        r.data.foreach_set('value', np.array([0.05 - 0.007 * k for i in range(40) for k in range(6)], dtype=np.float32))
        h = add_object('h', c)
        k = bpy.data.materials.new('k')
        k.use_nodes = True
        k.node_tree.nodes.clear()
        a, b = k.node_tree.nodes.new('ShaderNodeOutputMaterial'), k.node_tree.nodes.new('ShaderNodeBsdfHairPrincipled')
        k.node_tree.links.new(b.outputs[0], a.inputs[0])
        c.materials.append(k)
        if engine == 'CYCLES':
            s.cycles_curves.shape = shape
        else:
            s.render.hair_type = shape
        o.hide_render = True
    return change


def moving(s, o, m, l):
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = 1.0
    o.location = (-0.5, 0, 0)
    o.keyframe_insert('location', frame=0)
    o.location, o.rotation_euler = (0.7, 0.2, 0.1), (0, 0, 1)
    o.keyframe_insert('location', frame=2)
    s.frame_set(1)


def volume(s, o, m, l):
    m.node_tree.nodes.clear()
    a, b, t = m.node_tree.nodes.new('ShaderNodeOutputMaterial'), m.node_tree.nodes.new(
        'ShaderNodeVolumePrincipled'), m.node_tree.nodes.new('ShaderNodeTexNoise')
    m.node_tree.links.new(t.outputs[0], b.inputs['Density'])
    m.node_tree.links.new(b.outputs[0], a.inputs[1])
