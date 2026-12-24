# Blender's own files: every .blend of the checkout that is no pointer opened, all its data read through RNA, saved,
# opened again; the node groups of its asset files run as modifiers, materials and compositor nodes.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

R = os.path.join(os.environ['BLENDER'], '')  # (the C++ checkout)
work = path + '.files'
os.makedirs(work, exist_ok=True)
FILES = ['release/datafiles/startup.blend', 'release/datafiles/preview.blend',
    'release/datafiles/preview_grease_pencil.blend', 'release/datafiles/icons_blend/toolbar.blend']
FILES += ['scripts/startup/bl_app_templates_system/%s/startup.blend' % n
    for n in ('2D_Animation', 'Sculpting', 'Storyboarding', 'VFX', 'Video_Editing')]
FILES += ['assets/brushes/essentials_brushes-%s.blend' % n
    for n in ('curve_sculpt', 'gp_draw', 'gp_sculpt', 'gp_vertex', 'gp_weight', 'mesh_sculpt', 'mesh_texture',
        'mesh_vertex', 'mesh_weight')]
NODES = ['assets/nodes/%s.blend' % n for n in ('compositing_nodes_essentials', 'geometry_nodes_dynamics_assets',
        'geometry_nodes_essentials', 'primitive_quad_sphere', 'principal_components', 'procedural_hair_node_assets',
        'shading_nodes_essentials')]
FILES += NODES

SKIP = {'rna_type', 'session_uid', 'preview', 'original', 'library', 'is_evaluated', 'asset_data', 'users', 'bl_rna',
    'library_weak_reference', 'override_library', 'icon', 'icon_id', 'is_dirty', 'has_data', 'use_fake_user', 'id_data',
    'icons_pixels', 'image_pixels', 'image_pixels_float', 'icon_pixels', 'icon_pixels_float', 'tag', 'filepath_raw',
    'bindcode', 'pixels', 'system_bookmarks', 'system_folders', 'bookmarks', 'recent_folders'}
BIG = {'vertices', 'edges', 'loops', 'polygons', 'loop_triangles', 'loop_triangle_polygons', 'corner_normals',
    'polygon_normals', 'vertex_normals', 'data', 'points', 'curve_offset_data', 'normals', 'position_data'}


def value(v):
    if isinstance(v, float):
        return number(v)
    if isinstance(v, (int, bool, str, bytes)) or v is None:
        return str(v).replace(path, 'OUT')[:120]
    if isinstance(v, set):
        return '{%s}' % ' '.join(sorted(v))
    try:
        return '(%s)' % ' '.join(value(x) for x in v)
    except TypeError:
        return type(v).__name__


def dump(struct, depth, prefix, lines, seen):
    """All of a struct's properties; an ID in it by its name alone, a struct met before (a link's node) not again."""
    key = (struct.as_pointer(), type(struct).__name__)
    if key in seen:
        lines.append('%s seen' % prefix)
        return
    seen.add(key)
    for p in struct.bl_rna.properties:
        i = p.identifier
        if i in SKIP:
            continue
        try:
            v = getattr(struct, i)
        except Exception as e:
            lines.append('%s%s raises %s' % (prefix, i, str(e)[:80]))
            continue
        if p.type == 'POINTER':
            if v is None:
                lines.append('%s%s None' % (prefix, i))
            elif isinstance(v, bpy.types.ID) and not getattr(v, 'is_embedded_data', False):
                lines.append('%s%s ID %s' % (prefix, i, v.name))
            elif depth > 0:
                dump(v, depth - 1, '%s%s.' % (prefix, i), lines, seen)
        elif p.type == 'COLLECTION':
            n = len(v)
            lines.append('%s%s %d items' % (prefix, i, n))
            if depth > 0 and (i not in BIG or n <= 32):
                for k, item in enumerate(v):
                    if k >= 300:
                        break
                    if isinstance(item, bpy.types.ID):
                        lines.append('%s%s[%d] ID %s' % (prefix, i, k, item.name))
                    elif item is not None:
                        dump(item, depth - 1, '%s%s[%d].' % (prefix, i, k), lines, seen)
        else:
            lines.append('%s%s %s' % (prefix, i, value(v)))


SHOW = os.environ.get('WIDE_SHOWN', '6') != '6'
KINDS_OF_DATA = ['actions', 'armatures', 'brushes', 'cache_files', 'cameras', 'collections', 'curves', 'fonts',
    'grease_pencils', 'hair_curves', 'images', 'lattices', 'lights', 'linestyles', 'masks', 'materials', 'meshes',
    'metaballs', 'movieclips', 'node_groups', 'objects', 'paint_curves', 'palettes', 'particles', 'pointclouds',
    'scenes', 'screens', 'shape_keys', 'sounds', 'speakers', 'texts', 'textures', 'volumes', 'workspaces', 'worlds']


def everything():
    out = []
    for kind in KINDS_OF_DATA:
        blocks = getattr(bpy.data, kind, None)
        if blocks is None:
            continue
        for block in blocks:
            lines = []
            dump(block, 6 if kind != 'screens' else 4, '', lines, set())
            if kind == 'meshes':
                lines += mesh_lines(block)
            if kind == 'grease_pencils':
                for layer in block.layers:
                    for frame in layer.frames:
                        lines += attributes(frame.drawing, 'strokes')
            keys = [k for k in block.keys()]
            for k in keys:
                lines.append('property %s %s' % (k, value(block[k]) if not hasattr(block[k], 'to_dict')
                        else str(block[k].to_dict())[:200]))
            text = '\n'.join(lines)
            out.append('%s %s %d lines %s' % (kind, block.name, len(lines),
                    hashlib.md5(text.encode(errors='replace')).hexdigest()[:12]))
            if SHOW:
                out += ['%s %s %s' % (kind, block.name, l) for l in lines]
    return out


def opened(file):
    def run():
        bpy.ops.wm.open_mainfile(filepath=R + file, load_ui=True)
        first = everything()
        where = os.path.join(work, file.replace('/', '-'))
        bpy.ops.wm.save_as_mainfile(filepath=where, copy=True, compress=False)
        bpy.ops.wm.open_mainfile(filepath=where)
        second = everything()
        return first + ['saved and opened again %s' % ('the same' if first == second else 'not the same')] + (
            ['again %s' % l for a, l in zip(first, second) if a != l][:20])
    return run


for file in FILES:
    case('open %s' % file, opened(file))
case('save compressed', lambda: (bpy.ops.wm.open_mainfile(filepath=R + FILES[0]),
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, 'compressed.blend'), copy=True, compress=True),
        bpy.ops.wm.open_mainfile(filepath=os.path.join(work, 'compressed.blend')), everything())[-1])


# --- the asset files' node groups at work
def names_in(file):
    with bpy.data.libraries.load(R + file) as (there, here):
        return list(there.node_groups)


def append(file, name):
    with bpy.data.libraries.load(R + file, link=False) as (there, here):
        here.node_groups = [name]
    return here.node_groups[0]


def monkey():
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_monkey(bm)
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = (l.vert.co.x * 0.5 + 0.5, l.vert.co.z * 0.5 + 0.5)
    mesh = bpy.data.meshes.new('monkey')
    bm.to_mesh(mesh)
    bm.free()
    return add_object('monkey', mesh)


def hair(on):
    curves = bpy.data.hair_curves.new('hair')
    curves.add_curves([5] * 40)
    positions = []
    for c in range(40):
        for p in range(5):
            positions += [((c % 8) - 4) * 0.2 + 0.02 * p * p, ((c // 8) - 2) * 0.2, 0.15 * p]
    curves.position_data.foreach_set('vector', positions)
    curves.surface = on
    curves.surface_uv_map = 'UVMap'
    return add_object('hair', curves)


def as_modifier(file, name, on_hair):
    def run():
        fresh()
        o = monkey()
        if on_hair:
            o = hair(o)
        tree = append(file, name)
        m = o.modifiers.new('nodes', 'NODES')
        m.node_group = tree
        bpy.context.scene.frame_set(1)
        lines = ['%s %d nodes' % (tree.name, len(tree.nodes))] + geometry_lines(o)
        bpy.context.scene.frame_set(4)
        return lines + geometry_lines(o)
    return run


for file in NODES[1:6]:
    for name in names_in(file):
        on_hair = 'hair' in file
        case('modifier %s %s' % (os.path.basename(file), name), as_modifier(file, name, on_hair))


def rendered(kind):
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = 1
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    s.cycles.seed = 3
    s.render.resolution_x = s.render.resolution_y = 24
    s.render.resolution_percentage = 100
    s.render.compositor_device = 'CPU'
    s.view_settings.view_transform = 'Raw'
    s.render.image_settings.file_format = 'OPEN_EXR'
    s.render.image_settings.color_depth = '32'
    s.render.filepath = os.path.join(work, 'p.exr')
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(s.render.filepath)
    image.colorspace_settings.name = 'Non-Color'
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    return '%s %s' % (kind, numbers(pixels, 4))


def with_camera():
    from mathutils import Vector
    camera = add_object('camera', bpy.data.cameras.new('camera'))
    camera.location = (0, -4, 1)
    camera.rotation_euler = (Vector() - Vector((0, -4, 1))).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = camera
    lamp = add_object('lamp', bpy.data.lights.new('lamp', 'SUN'))
    lamp.data.energy = 3
    lamp.rotation_euler = (0.7, 0.2, 0.1)


def as_shader(file, name):
    def run():
        fresh()
        o = monkey()
        with_camera()
        group = append(file, name)
        material = bpy.data.materials.new('material')
        tree = material.node_tree
        node = tree.nodes.new('ShaderNodeGroup')
        node.node_tree = group
        out = next(n for n in tree.nodes if n.bl_idname == 'ShaderNodeOutputMaterial')
        principled = next(n for n in tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled')
        o.data.materials.append(material)
        lines = ['%s %d nodes' % (group.name, len(group.nodes))]
        for s in node.outputs:
            tree.links.new(s, out.inputs['Surface'] if s.type == 'SHADER' else principled.inputs['Base Color'])
            lines.append(rendered(s.name))
        return lines
    return run


for name in names_in(NODES[6]):
    case('shader %s' % name, as_shader(NODES[6], name))


def as_compositor(file, name):
    def run():
        fresh()
        monkey()
        with_camera()
        group = append(file, name)
        tree = bpy.data.node_groups.new('compositor', 'CompositorNodeTree')
        tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        bpy.context.scene.compositing_node_group = tree
        layers = tree.nodes.new('CompositorNodeRLayers')
        node = tree.nodes.new('CompositorNodeGroup')
        node.node_tree = group
        out = tree.nodes.new('NodeGroupOutput')
        for i in node.inputs:
            if i.type == 'RGBA':
                tree.links.new(layers.outputs['Image'], i)
                break
        lines = ['%s %d nodes' % (group.name, len(group.nodes))]
        for s in node.outputs:
            tree.links.new(s, out.inputs[0])
            lines.append(rendered(s.name))
        return lines
    return run


for name in names_in(NODES[0]):
    case('compositor %s' % name, as_compositor(NODES[0], name))
finish()
