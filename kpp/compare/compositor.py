# The compositor on the CPU: every node that its tree takes, with each of its enumerations' values and booleans, each
# output rendered into a small float picture; then a Cycles render's passes, a mask and a movie clip.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

N = 24
fresh()
scene = bpy.context.scene
work = path + '.pictures'
os.makedirs(work, exist_ok=True)


def settings():
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = 1
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    s.cycles.seed = 3
    s.render.resolution_x = s.render.resolution_y = N
    s.render.resolution_percentage = 100
    s.render.compositor_device = 'CPU'
    s.render.use_compositing = True
    s.view_settings.view_transform = 'Raw'
    s.render.image_settings.file_format = 'OPEN_EXR'
    s.render.image_settings.color_depth = '32'
    s.render.image_settings.color_mode = 'RGBA'


def picture(name, step, scale):
    image = bpy.data.images.new(name, N, N, float_buffer=True, alpha=True)
    image.colorspace_settings.name = 'Non-Color'
    values = np.array([((i * step) % 101) / 100.0 * scale for i in range(N * N * 4)], dtype=np.float32)
    values[3::4] = np.array([1.0 if (i % 7) else 0.4 for i in range(N * N)], dtype=np.float32)
    image.pixels.foreach_set(values)
    return image


def rendered():
    s = bpy.context.scene
    s.render.filepath = os.path.join(work, 'p.exr')
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(s.render.filepath)
    image.colorspace_settings.name = 'Non-Color'
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    n = image.size[0]
    at = (n * (n // 2) + n // 2) * 4
    lines = ['%dx%d %s middle %s' % (image.size[0], image.size[1], numbers(pixels, 4),
            ' '.join(number(v) for v in pixels[at:at + 4]))]
    bpy.data.images.remove(image)
    return lines


settings()
first = picture('first', 37, 1.0)
second = picture('second', 53, 1.5)


def new_tree():
    old = scene.compositing_node_group
    t = bpy.data.node_groups.new('compositor', 'CompositorNodeTree')
    t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    scene.compositing_node_group = t
    if old:
        bpy.data.node_groups.remove(old)
    return t


def fed(t, node):
    """The node's inputs from the two pictures: colours, and the first float of a node that has no colour."""
    pictures = [first, second]
    colors = [i for i in node.inputs if i.enabled and i.type == 'RGBA']
    if not colors:
        colors = [i for i in node.inputs if i.enabled and i.type == 'VALUE'][:1]
    for k, socket in enumerate(colors[:3]):
        source = t.nodes.new('CompositorNodeImage')
        source.image = pictures[k % 2]
        t.links.new(source.outputs['Image'], socket)


def results(t, node):
    out = t.nodes.new('NodeGroupOutput')
    lines = []
    names = [o.identifier for o in node.outputs if o.enabled
        and o.type in {'RGBA', 'VALUE', 'VECTOR', 'INT', 'BOOLEAN'}]
    for name in names:
        socket = next(o for o in node.outputs if o.identifier == name)
        t.links.new(socket, out.inputs[0])
        lines += ['%s %s' % (name, line) for line in rendered()]
    return lines


probe = bpy.data.node_groups.new('probe', 'CompositorNodeTree')
kinds = []
for name in sorted(dir(bpy.types)):
    if not name.startswith(('CompositorNode', 'ShaderNode', 'FunctionNode', 'TextureNode')) or name in (
        'CompositorNode', 'CompositorNodeCustomGroup', 'CompositorNodeGroup', 'ShaderNode', 'FunctionNode',
        'TextureNode', 'CompositorNodeTree', 'ShaderNodeTree', 'TextureNodeTree', 'CompositorNodeOutputFile',
        'CompositorNodeViewer', 'CompositorNodeSceneTime'):
        continue
    try:
        node = probe.nodes.new(name)
        kinds.append(name)
        probe.nodes.remove(node)
    except Exception:
        pass
bpy.data.node_groups.remove(probe)

NEEDS = {'CompositorNodeRLayers', 'CompositorNodeCryptomatte', 'CompositorNodeCryptomatteV2', 'CompositorNodeMovieClip',
    'CompositorNodeMovieDistortion', 'CompositorNodeStabilize', 'CompositorNodeTrackPos',
    'CompositorNodePlaneTrackDeform', 'CompositorNodeKeyingScreen', 'CompositorNodeMask', 'CompositorNodeBokehImage'}

for kind in kinds:
    if kind in NEEDS - {'CompositorNodeBokehImage'}:
        continue
    t = new_tree()
    base = bpy.types.FunctionNode if kind.startswith('FunctionNode') else bpy.types.ShaderNode if kind.startswith(
        'ShaderNode') else bpy.types.CompositorNode
    choices = [(p, v) for p, v in enum_choices(t.nodes.new(kind), base)]
    # (menus are sockets in this version: each of their items)
    menus = []
    for i in t.nodes[0].inputs:
        if i.type == 'MENU':
            try:
                items = i.bl_rna.properties['default_value'].enum_items
                values = [e.identifier for e in items] or [e.identifier for e in getattr(i, 'enum_items', [])]
            except Exception:
                values = []
            if not values: # (the names from the error that a wrong one gives)
                try:
                    i.default_value = 'NO SUCH ITEM'
                except Exception as e:
                    values = [w.strip("' ") for w in str(e).split('(')[-1].rstrip(')').split(',')]
            menus += [(i.identifier, v) for v in values if v]

    def one(prop, value, socket=False):
        def run():
            t = new_tree()
            node = t.nodes.new(kind)
            if socket:
                next(i for i in node.inputs if i.identifier == prop).default_value = value
            elif prop:
                setattr(node, prop, value)
            fed(t, node)
            return results(t, node)
        return run
    for p, v in choices:
        case('%s %s %s' % (kind, p or '', '' if v is None else v), one(p, v))
    for p, v in menus:
        case('%s %s = %s' % (kind, p, v), one(p, v, True))


# --- numbers given to the inputs of the filters
for kind, inputs in {'CompositorNodeBlur': [{'Size': (3, 2)}, {'Size': (5.5, 0.5), 'Extend Bounds': True},
        {'Size': (4, 4), 'Separable': False}], 'CompositorNodeBilateralblur': [{'Size': 3, 'Threshold': 0.4}],
    'CompositorNodeDilateErode': [{'Size': 2}, {'Size': -2}],
    'CompositorNodeGlare': [{'Threshold': 0.2, 'Strength': 1.0, 'Size': 0.5}],
    'CompositorNodeLensdist': [{'Distortion': 0.2, 'Dispersion': 0.1}, {'Distortion': -0.3}],
    'CompositorNodeRotate': [{'Angle': 0.4}], 'CompositorNodeScale': [{'X': 0.6, 'Y': 1.3}],
    'CompositorNodeTranslate': [{'X': 3.5, 'Y': -2}], 'CompositorNodeTransform': [{'X': 2, 'Y': 1, 'Angle': 0.3,
            'Scale': 1.2}], 'CompositorNodeDBlur': [{'Samples': 4, 'Translation Amount': 0.2, 'Rotation': 0.2,
            'Scale': 0.2}], 'CompositorNodeBokehBlur': [{'Size': 2.0}], 'CompositorNodeKuwahara': [{'Size': 3.0}],
    'CompositorNodeDespeckle': [{'Color Threshold': 0.1, 'Neighbor Threshold': 0.2}],
    'CompositorNodeInpaint': [{'Size': 4}], 'CompositorNodeCornerPin': [{'Upper Left': (0.1, 0.9),
            'Lower Right': (0.8, 0.2)}], 'CompositorNodeCrop': [{'X': 4, 'Y': 3, 'Width': 12, 'Height': 14}],
    'CompositorNodeExposure': [{'Exposure': 1.5}], 'CompositorNodeHueSat': [{'Hue': 0.3, 'Saturation': 1.4,
            'Value': 0.8}], 'CompositorNodeBrightContrast': [{'Bright': 0.2, 'Contrast': 5}],
    'CompositorNodeTonemap': [{'Key': 0.3}], 'CompositorNodePixelate': [{'Size': 4}],
    'CompositorNodeSunBeams': [{'Source': (0.4, 0.6), 'Length': 0.5}],
    'CompositorNodeBoxMask': [{'Position': (0.4, 0.5), 'Size': (0.4, 0.3), 'Rotation': 0.3}],
    'CompositorNodeEllipseMask': [{'Position': (0.4, 0.5), 'Size': (0.4, 0.3), 'Rotation': 0.3}],}.items():
    for k, values in enumerate(inputs):
        def run(kind=kind, values=values):
            t = new_tree()
            node = t.nodes.new(kind)
            for name, value in values.items():
                node.inputs[name].default_value = value
            fed(t, node)
            return results(t, node)
        case('%s given %d' % (kind, k), run)


# --- a render's passes
def scene_with_passes():
    import bmesh
    if 'camera' in bpy.data.objects:
        return
    data = bpy.data.cameras.new('camera')
    o = add_object('camera', data)
    o.location = (0, 0, 4)
    scene.camera = o
    data.dof.focus_distance = 3
    data.dof.aperture_fstop = 1.2
    lamp = add_object('lamp', bpy.data.lights.new('lamp', 'POINT'))
    lamp.location = (1, 1, 2)
    lamp.data.energy = 60
    for k in range(3):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=0.8)
        mesh = bpy.data.meshes.new('cube%d' % k)
        bm.to_mesh(mesh)
        bm.free()
        cube = add_object('cube%d' % k, mesh)
        cube.location = (k * 0.9 - 0.9, 0.1 * k, k * 0.5)
        cube.rotation_euler = (0.3 * k, 0.2, 0.1)
        material = bpy.data.materials.new('material%d' % k)
        material.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.2 + 0.3 * k, 0.5,
            0.8 - 0.3 * k, 1)
        mesh.materials.append(material)
        cube.keyframe_insert('location', frame=1)
        cube.location.x += 0.3
        cube.keyframe_insert('location', frame=2)
    layer = scene.view_layers[0]
    for p in ('use_pass_z', 'use_pass_vector', 'use_pass_normal', 'use_pass_uv', 'use_pass_position', 'use_pass_mist',
        'use_pass_cryptomatte_object', 'use_pass_cryptomatte_material', 'use_pass_diffuse_color',
        'use_pass_glossy_direct', 'use_pass_ambient_occlusion', 'use_pass_shadow', 'use_pass_object_index'):
        if hasattr(layer, p):
            setattr(layer, p, True)
    if hasattr(layer.cycles, 'use_pass_shadow_catcher'):
        layer.cycles.use_pass_shadow_catcher = False
    scene.frame_set(1)


def passes():
    scene_with_passes()
    t = new_tree()
    node = t.nodes.new('CompositorNodeRLayers')
    return results(t, node)


case('a render\'s passes', passes)


def with_layers(kind, links, values=None, props=None):
    def run():
        scene_with_passes()
        t = new_tree()
        layers = t.nodes.new('CompositorNodeRLayers')
        node = t.nodes.new(kind)
        for p, v in (props or {}).items():
            setattr(node, p, v)
        for name, value in (values or {}).items():
            node.inputs[name].default_value = value
        for to, source in links.items():
            t.links.new(layers.outputs[source], node.inputs[to])
        return results(t, node)
    return run


case('defocus by the z pass', with_layers('CompositorNodeDefocus', {'Image': 'Image', 'Z': 'Depth'},
        props={'use_zbuffer': True, 'f_stop': 2.0, 'blur_max': 4.0}))
case('vector blur', with_layers('CompositorNodeVecBlur', {'Image': 'Image', 'Z': 'Depth', 'Speed': 'Vector'},
        {'Samples': 8}))
case('normalize the z pass', with_layers('CompositorNodeNormalize', {'Value': 'Depth'}))
case('anti aliasing', with_layers('CompositorNodeAntiAliasing', {'Image': 'Image'}))
case('map uv', with_layers('CompositorNodeMapUV', {'Image': 'Image', 'UV': 'UV'}))
case('denoise', with_layers('CompositorNodeDenoise', {'Image': 'Image'}))
case('glare of the render', with_layers('CompositorNodeGlare', {'Image': 'Image'}, {'Threshold': 0.1}))
case('kuwahara of the render', with_layers('CompositorNodeKuwahara', {'Image': 'Image'}, {'Size': 2}))


def cryptomatte(layer, names):
    def run():
        scene_with_passes()
        t = new_tree()
        node = t.nodes.new('CompositorNodeCryptomatteV2')
        node.scene = scene
        node.layer_name = layer
        node.matte_id = names
        return results(t, node)
    return run


for layer, names in (('ViewLayer.CryptoObject', 'cube1'), ('ViewLayer.CryptoObject', 'cube0,cube2'),
    ('ViewLayer.CryptoMaterial', 'material2')):
    case('cryptomatte %s %s' % (layer, names), cryptomatte(layer, names))


# --- a mask, a movie clip
def mask_of(falloff):
    def run():
        mask = bpy.data.masks.new('mask')
        layer = mask.layers.new(name='layer')
        layer.falloff = falloff
        spline = layer.splines.new()
        spline.points.add(3)
        for p, at in zip(spline.points, ((0.2, 0.2), (0.8, 0.3), (0.7, 0.8), (0.3, 0.7))):
            p.co = at
            p.handle_left_type = p.handle_right_type = 'AUTO'
            p.weight = 0.4
        spline.use_cyclic = True
        t = new_tree()
        node = t.nodes.new('CompositorNodeMask')
        node.mask = mask
        return results(t, node)
    return run


for falloff in ('SMOOTH', 'SPHERE', 'ROOT', 'INVERSE_SQUARE', 'SHARP', 'LINEAR'):
    case('mask %s' % falloff, mask_of(falloff))


def clip():
    if 'clip.png' in bpy.data.movieclips:
        return bpy.data.movieclips['clip.png']
    where = os.path.join(work, 'clip.png')
    copy = first.copy()
    copy.filepath_raw = where
    copy.file_format = 'PNG'
    copy.save()
    bpy.data.images.remove(copy)
    c = bpy.data.movieclips.load(where)
    c.tracking.camera.focal_length = 24
    c.tracking.camera.k1 = 0.1
    c.tracking.camera.k2 = -0.05
    track = c.tracking.tracks.new(name='track', frame=1)
    track.markers.insert_frame(1, co=(0.4, 0.5))
    other = c.tracking.tracks.new(name='other', frame=1)
    other.markers.insert_frame(1, co=(0.7, 0.2))
    third = c.tracking.tracks.new(name='third', frame=1)
    third.markers.insert_frame(1, co=(0.2, 0.8))
    return c


def clip_node(kind, props=None):
    def run():
        t = new_tree()
        node = t.nodes.new(kind)
        node.clip = clip()
        for p, v in (props or {}).items():
            setattr(node, p, v)
        fed(t, node)
        return results(t, node)
    return run


case('movie clip', clip_node('CompositorNodeMovieClip'))
case('movie distortion', clip_node('CompositorNodeMovieDistortion'))
for model in ('POLYNOMIAL', 'DIVISION', 'NUKE', 'BROWN'):
    def run(model=model):
        clip().tracking.camera.distortion_model = model
        return clip_node('CompositorNodeMovieDistortion')()
    case('movie distortion %s' % model, run)
case('stabilize', clip_node('CompositorNodeStabilize'))
case('track position', clip_node('CompositorNodeTrackPos', {'track_name': 'track'}))
case('keying screen', clip_node('CompositorNodeKeyingScreen'))
finish()
