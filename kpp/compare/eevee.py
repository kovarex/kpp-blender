# EEVEE and Workbench: every shader node with each of its enumerations' values, lights, cameras, light probes, kinds of
# objects, passes, and each setting of the engine, of a material, of a light and of the viewport's shading. They need a
# graphics card and its Vulkan driver, no window; compare.sh runs this area only where it is named.
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pictures
from pictures import *

pictures.engine = 'BLENDER_EEVEE'


def other_values(owner, left_out=()):
    """A property's name with another value than it has, one for each: every one of an enumeration, a boolean's other
    one, and of a number one between it and its softer limit."""
    for p in owner.bl_rna.properties:
        if p.is_readonly or p.identifier in left_out or p.identifier.startswith(('is_', 'show_expanded')):
            continue
        now = getattr(owner, p.identifier)
        if p.type == 'ENUM' and not p.is_enum_flag:
            for i in p.enum_items:
                if i.identifier != now:
                    yield p.identifier, i.identifier
        elif p.type == 'BOOLEAN' and not p.is_array:
            yield p.identifier, not now
        elif p.type in ('INT', 'FLOAT') and not p.is_array:
            low, high = max(p.soft_min, -1000), min(p.soft_max, 1000)
            value = (now + high) / 2 if now < high else (now + low) / 2
            yield p.identifier, int(value) if p.type == 'INT' else value


def rich(samples=2):
    """A scene that asks for all of the engine: a mirror floor, a glass and a translucent object, a volume, the depth of
    field, motion."""
    s, o, m, l = scene_of(samples=samples)
    principled(Transmission_Weight=0.6, Roughness=0.2, Subsurface_Weight=0.3, Alpha=0.8)(s, o, m, l)
    floor = bpy.data.objects['surface.001']
    mirror = bpy.data.materials.new('mirror')
    mirror.use_nodes = True
    floor.data.materials.append(mirror)
    principled(Metallic=1.0, Roughness=0.1)(s, floor, mirror, l)
    fog = add_object('fog', surface('sphere').data.copy())
    bpy.data.objects.remove(bpy.data.objects['surface.002'])
    fog.location, fog.scale = (1, 0.5, 0), (0.8, 0.8, 0.8)
    v = bpy.data.materials.new('v')
    v.use_nodes = True
    fog.data.materials.append(v)
    volume(s, fog, v, l)
    s.eevee.use_raytracing = True
    c = s.camera.data
    c.dof.use_dof, c.dof.aperture_fstop, c.dof.focus_distance = True, 0.4, 3.5
    moving(s, o, m, l)
    return s, o, m, l


def setting(find, name, value):
    s, o, m, l = rich()
    setattr(find(s, m, l), name, value)
    return rendered()


# (the last two end the C++ program too)
shader_nodes(NO_NODES_OF_A_SURFACE | {'ShaderNodeLightIterInternalInput', ('ShaderNodeMapping', 'NORMAL')})
for name, kind, change in LIGHTS:
    case('light %s' % name, lambda: lit(kind, change))
for name, change in CAMERAS:
    case('camera %s' % name, lambda: viewed(change))
case('all', lambda: (rich(), rendered())[1])
for label, find in (('engine', lambda s, m, l: s.eevee), ('ray', lambda s, m, l: s.eevee.ray_tracing_options),
    ('material', lambda s, m, l: m), ('light', lambda s, m, l: l.data), ('layer', lambda s, m, l: s.view_layers[0])):
    s, o, m, l = rich()
    for name, value in list(other_values(find(s, m, l), {'taa_samples', 'time_limit', 'type', 'use', 'tag',
                'use_fake_user', 'use_extra_user', 'use_freestyle', 'use_nodes', 'preview_render_type'})):
        case('%s %s %s' % (label, name, '%.6g' % value if isinstance(value, float) else value),
            lambda: setting(find, name, value))


def strands(kind):
    def change(s, o, m, l):
        hair(kind)(s, o, m, l)
        s.render.hair_subdiv = 2
    return change


def points(s, o, m, l):
    cloud = bpy.data.pointclouds.new('p')
    cloud.resize(60)
    at = np.array([((i * 13) % 17 / 8 - 1, (i * 7) % 11 / 5 - 1, (i * 5) % 9 / 6) for i in range(60)], dtype=np.float32)
    cloud.attributes['position'].data.foreach_set('vector', at.ravel())
    radius = cloud.attributes.get('radius') or cloud.attributes.new('radius', 'FLOAT', 'POINT')
    radius.data.foreach_set('value', np.full(60, 0.12, dtype=np.float32))
    cloud.materials.append(m)
    add_object('p', cloud)
    o.hide_render = True


def shape(kind):
    def change(s, o, m, l):
        if kind == 'text':
            d = bpy.data.curves.new('t', 'FONT')
            d.body, d.extrude, d.bevel_depth, d.align_x = 'kpp', 0.1, 0.02, 'CENTER'
        elif kind == 'curve':
            d = bpy.data.curves.new('c', 'CURVE')
            d.dimensions, d.bevel_depth = '3D', 0.15
            spline = d.splines.new('NURBS')
            spline.points.add(5)
            for i, p in enumerate(spline.points):
                p.co = (i * 0.5 - 1.2, (i % 2) * 0.6, (i % 3) * 0.4, 1)
        elif kind == 'metaball':
            d = bpy.data.metaballs.new('b')
            for i in range(3):
                e = d.elements.new()
                e.co, e.radius = (i * 0.7 - 0.7, 0, i * 0.2), 0.9
        d.materials.append(m)
        t = add_object('t', d)
        t.rotation_euler = (1.4, 0, 0) if kind == 'text' else (0, 0, 0)
        o.hide_render = True
    return change


def drawn(s, o, m, l):
    """A grease pencil object of two layers, with strokes, a fill and lights."""
    data = bpy.data.grease_pencils.new('g')
    g = add_object('g', data)
    ink = bpy.data.materials.new('ink')
    bpy.data.materials.create_gpencil_data(ink)
    ink.grease_pencil.color, ink.grease_pencil.show_fill = (0.9, 0.2, 0.1, 1), True
    ink.grease_pencil.fill_color = (0.1, 0.5, 0.8, 0.7)
    data.materials.append(ink)
    for i in range(2):
        layer = data.layers.new('l%d' % i)
        frame = layer.frames.new(1)
        frame.drawing.add_strokes([7, 5])
        for k, stroke in enumerate(frame.drawing.strokes):
            for j, p in enumerate(stroke.points):
                a = j * 0.9 + k
                p.position = (math.cos(a) * (1 - 0.3 * i), -1.2 - 0.1 * i, math.sin(a) * (1 - 0.3 * k))
                p.radius, p.opacity = 0.03 + 0.01 * j, 0.9
        layer.blend_mode = 'REGULAR' if i == 0 else 'ADD'


def probe(kind, bake=False):
    def change(s, o, m, l):
        principled(Metallic=1.0, Roughness=0.15)(s, o, m, l)
        s.eevee.use_raytracing = True
        world('image')(s, o, m, l)
        d = bpy.data.lightprobes.new('probe', kind)
        p = add_object('probe', d)
        p.scale = (3, 3, 3)
        if kind == 'PLANE':
            p.location = (0, 0, -0.9)
        if bake:
            d.resolution_x = d.resolution_y = d.resolution_z = 3
            d.bake_samples, d.surfel_density = 64, 5
            bpy.context.view_layer.objects.active = p
            p.select_set(True)
            bpy.ops.object.lightprobe_cache_bake(subset='ALL')
    return change


def surface_node(idname, displaced=False):
    def change(s, o, m, l):
        tree = m.node_tree
        principal = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        output = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL')
        noise = tree.nodes.new('ShaderNodeTexNoise')
        if displaced:
            d = tree.nodes.new('ShaderNodeDisplacement')
            d.inputs['Scale'].default_value = 0.4
            tree.links.new(noise.outputs[0], d.inputs['Height'])
            tree.links.new(d.outputs[0], output.inputs[2])
            m.displacement_method = idname
            return
        n = tree.nodes.new(idname)
        tree.links.new(principal.outputs[0], n.inputs[0])
        e = tree.nodes.new('ShaderNodeEmission')
        tree.links.new(n.outputs[0], e.inputs[0])
        tree.links.new(e.outputs[0], output.inputs[0])
    return change


def many(s, o, m, l):
    """Lights and objects enough for the culling: 60 of each."""
    for i in range(60):
        d = bpy.data.lights.new('m', ('POINT', 'SPOT', 'AREA')[i % 3])
        d.energy, d.color = 20, ((i % 5) / 4, (i % 7) / 6, (i % 3) / 2)
        add_object('m', d).location = ((i % 8) - 4, (i // 8) - 4, 1.5 + (i % 4) * 0.3)
        c = add_object('c', o.data)
        c.location, c.scale = ((i % 9) * 0.7 - 3, (i // 9) * 0.7 - 2, -0.6), (0.25, 0.25, 0.25)


for name, change in (('subsurface', principled(Subsurface_Weight=1.0, Subsurface_Scale=0.3)),
    ('coat sheen', principled(Coat_Weight=0.7, Sheen_Weight=0.8, Coat_Tint=(0.9, 0.5, 0.4, 1))),
    ('metal', principled(Metallic=1.0, Roughness=0.2, Anisotropic=0.7)),
    ('glass', principled(Transmission_Weight=1.0, IOR=1.4, Roughness=0.1)),
    ('emission', principled(Emission_Strength=2.0, Emission_Color=(0.3, 0.9, 0.5, 1))),
    ('alpha', principled(Alpha=0.4)), ('world image', world('image')), ('hair strand', strands('STRAND')),
    ('hair strip', strands('STRIP')), ('hair cylinder', strands('CYLINDER')), ('motion blur', moving),
    ('volume', volume), ('points', points), ('text', shape('text')), ('curve', shape('curve')),
    ('metaball', shape('metaball')), ('grease pencil', drawn), ('probe sphere', probe('SPHERE')),
    ('probe plane', probe('PLANE')), ('probe volume', probe('VOLUME')), ('probe volume baked', probe('VOLUME', True)),
    ('shader to colour', surface_node('ShaderNodeShaderToRGB')), ('displaced', surface_node('DISPLACEMENT', True)),
    ('bumped', surface_node('BUMP', True)), ('displaced and bumped', surface_node('BOTH', True)), ('many', many),
    ('holdout', lambda s, o, m, l: setattr(o, 'is_holdout', True)),
    ('no camera ray', lambda s, o, m, l: setattr(o, 'visible_camera', False)),
    ('no shadow', lambda s, o, m, l: setattr(o, 'visible_shadow', False))):
    case('scene %s' % name, lambda: configured(change))
for sky in [i.identifier for i in bpy.types.ShaderNodeTexSky.bl_rna.properties['sky_type'].enum_items]:
    case('scene sky %s' % sky, lambda: configured(world(sky)))


def passes(freestyle=False):
    s, o, m, l = rich()
    layer = s.view_layers[0]
    for p in layer.bl_rna.properties:
        if p.identifier.startswith('use_pass_') and p.type == 'BOOLEAN':
            setattr(layer, p.identifier, True)
    layer.eevee.use_pass_volume_direct = layer.eevee.use_pass_transparent = True
    a = layer.aovs.add()
    a.name = 'own'
    n = m.node_tree.nodes.new('ShaderNodeOutputAOV')
    n.aov_name = 'own'
    n.inputs[0].default_value = (0.2, 0.4, 0.6, 1)
    s.render.image_settings.media_type = 'MULTI_LAYER_IMAGE'
    s.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    s.render.filepath = os.path.join(work, 'passes.exr')
    bpy.ops.render.render(write_still=True)
    import OpenImageIO as oiio
    r = oiio.ImageInput.open(s.render.filepath)
    spec = r.spec()
    pixels = r.read_image('float')
    return ['%s %s' % (n, numbers(pixels[:, :, i], 4)) for i, n in enumerate(spec.channelnames)]


case('passes', passes)

# Workbench, the viewport's solid shading
pictures.engine = 'BLENDER_WORKBENCH'


def solid(name=None, value=None, display=False, **more):
    s, o, m, l = scene_of()
    m.diffuse_color, m.metallic, m.roughness = (0.8, 0.3, 0.2, 0.7), 0.3, 0.4
    o.color = (0.2, 0.7, 0.4, 0.8)
    s.camera.data.dof.use_dof, s.camera.data.dof.aperture_fstop = True, 0.3
    s.camera.data.dof.focus_distance = 3.5
    for k, v in more.items():
        setattr(s.display.shading, k, v)
    if name:
        setattr(s.display if display else s.display.shading, name, value)
    return rendered()


case('workbench', solid)
settings_of_all = [list(other_values(bpy.context.scene.display.shading, {'type', 'render_pass', 'use_compositor',
                'aov_name', 'studio_light'})), list(other_values(bpy.context.scene.display))]
for name, value in settings_of_all[0]:
    text = '%.6g' % value if isinstance(value, float) else value
    case('workbench %s %s' % (name, text), lambda: solid(name, value))
    if name.startswith(('cavity', 'curvature')):
        case('workbench cavity %s %s' % (name, text), lambda: solid(name, value, show_cavity=True))
    if name.startswith(('shadow', 'light')):
        case('workbench shadow %s %s' % (name, text), lambda: solid(name, value, show_shadows=True))
    if name.startswith('xray'):
        case('workbench xray %s %s' % (name, text), lambda: solid(name, value, show_xray=True))
for name, value in settings_of_all[1]:
    text = '%.6g' % value if isinstance(value, float) else value
    case('workbench display %s %s' % (name, text),
        lambda: solid(name, value, True, show_shadows=True, show_cavity=True, cavity_type='BOTH'))
for light in ('STUDIO', 'MATCAP', 'FLAT'):
    for color in ('MATERIAL', 'OBJECT', 'RANDOM', 'VERTEX', 'TEXTURE', 'SINGLE'):
        case('workbench light %s color %s' % (light, color), lambda: solid(light=light, color_type=color,
                show_object_outline=True, use_dof=True))
for light in [(i.name, i.type) for i in bpy.context.preferences.studio_lights if i.type != 'WORLD']:
    case('workbench studio light %s' % light[0], lambda: solid(light=light[1], studio_light=light[0]))
finish()
