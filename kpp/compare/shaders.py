# Cycles: every shader node with each of its enumerations' values on a small picture, lights, cameras, passes, hair,
# volumes, subsurface, motion.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pictures import *

shader_nodes(NO_NODES_OF_A_SURFACE | {'ShaderNodeShaderToRGB', 'ShaderNodeEeveeSpecular'})
for name, kind, change in LIGHTS:
    case('light %s' % name, lambda: lit(kind, change))
for name, change in CAMERAS:
    case('camera %s' % name, lambda: viewed(change))
for kind in ('EQUIRECTANGULAR', 'EQUIANGULAR_CUBEMAP_FACE', 'MIRRORBALL', 'FISHEYE_EQUIDISTANT', 'FISHEYE_EQUISOLID',
    'FISHEYE_LENS_POLYNOMIAL', 'CENTRAL_CYLINDRICAL'):
    case('camera %s' % kind.lower(), lambda: viewed(lambda c: (setattr(c, 'type', 'PANO'),
                setattr(c, 'panorama_type', kind))))


def integrator(**values):
    def change(s, o, m, l):
        for k, v in values.items():
            setattr(s.cycles, k, v)
    return change


def caustics(s, o, m, l):
    principled(Transmission_Weight=1.0, Roughness=0.0)(s, o, m, l)
    l.data.cycles.is_caustics_light = True
    o.cycles.is_caustics_caster = True
    bpy.data.objects['surface.001'].cycles.is_caustics_receiver = True


def catcher(s, o, m, l):
    bpy.data.objects['surface.001'].is_shadow_catcher = True


def bevel_ao(s, o, m, l):
    b, a = m.node_tree.nodes.new('ShaderNodeBevel'), m.node_tree.nodes.new('ShaderNodeAmbientOcclusion')
    n = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    m.node_tree.links.new(b.outputs[0], n.inputs['Normal'])
    m.node_tree.links.new(a.outputs[0], n.inputs['Base Color'])


for name, change in (('subsurface', principled(Subsurface_Weight=1.0, Subsurface_Scale=0.3)),
    ('coat sheen', principled(Coat_Weight=0.7, Sheen_Weight=0.8, Coat_Tint=(0.9, 0.5, 0.4, 1))),
    ('metal', principled(Metallic=1.0, Roughness=0.2, Anisotropic=0.7)),
    ('glass', principled(Transmission_Weight=1.0, IOR=1.4, Roughness=0.1)),
    ('thin film', principled(Thin_Film_Thickness=400.0, Metallic=0.0, Roughness=0.05)),
    ('emission', principled(Emission_Strength=2.0, Emission_Color=(0.3, 0.9, 0.5, 1))),
    ('alpha', principled(Alpha=0.4)), ('world image', world('image')), ('hair ribbons', hair('RIBBONS')),
    ('hair thick', hair('THICK')), ('hair linear', hair('THICK_LINEAR')), ('motion blur', moving), ('volume', volume),
    ('caustics', caustics), ('shadow catcher', catcher), ('bevel and occlusion', bevel_ao),
    ('no light tree', integrator(use_light_tree=False)), ('branched bounces',
        integrator(max_bounces=2, diffuse_bounces=1, glossy_bounces=1)),
    ('sobol', integrator(sampling_pattern='TABULATED_SOBOL')),
    ('blue noise', integrator(sampling_pattern='BLUE_NOISE')),
    ('adaptive', integrator(use_adaptive_sampling=True, adaptive_threshold=0.1)),
    ('clamp', integrator(sample_clamp_direct=0.5, sample_clamp_indirect=0.2)),
    ('box filter', integrator(pixel_filter_type='BOX')), ('gaussian filter', integrator(pixel_filter_type='GAUSSIAN')),
    ('fast gi', integrator(use_fast_gi=True))):
    case('scene %s' % name, lambda: configured(change))
for sky in [i.identifier for i in bpy.types.ShaderNodeTexSky.bl_rna.properties['sky_type'].enum_items]:
    case('scene sky %s' % sky, lambda: configured(world(sky)))


def passes():
    s, o, m, l = scene_of()
    layer = s.view_layers[0]
    names = [p.identifier for p in layer.bl_rna.properties if p.identifier.startswith('use_pass_')
        and p.type == 'BOOLEAN']
    for n in names:
        if n != 'use_pass_vector':
            setattr(layer, n, True)
    s.render.image_settings.media_type = 'MULTI_LAYER_IMAGE' if hasattr(s.render.image_settings, 'media_type') else ''
    s.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    s.render.filepath = os.path.join(work, 'passes.exr')
    bpy.ops.render.render(write_still=True)
    import OpenImageIO as oiio
    r = oiio.ImageInput.open(s.render.filepath)
    spec = r.spec()
    pixels = r.read_image('float')
    return ['%s %s' % (n, numbers(pixels[:, :, i], 4)) for i, n in enumerate(spec.channelnames)]


case('passes', passes)


def baked(kind):
    s, o, m, l = scene_of(samples=2)
    i = bpy.data.images.new('b', 24, 24, float_buffer=True)
    n = m.node_tree.nodes.new('ShaderNodeTexImage')
    n.image = i
    m.node_tree.nodes.active = n
    bpy.context.view_layer.objects.active = o
    for x in bpy.data.objects:
        x.select_set(x == o)
    bpy.ops.object.bake(type=kind, margin=2)
    pixels = np.empty(len(i.pixels), dtype=np.float32)
    i.pixels.foreach_get(pixels)
    return [numbers(pixels)]


for kind in ('COMBINED', 'AO', 'SHADOW', 'POSITION', 'NORMAL', 'UV', 'ROUGHNESS', 'EMIT', 'DIFFUSE', 'GLOSSY'):
    case('bake %s' % kind, lambda: baked(kind))
finish()
