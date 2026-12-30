# Open Image Denoise and Open PGL: Cycles' denoiser with each of its settings, the compositor's node that denoises, and
# Cycles' path guiding, on small scenes.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pictures import *


def denoiser(size=48, **values):
    def change(s, o, m, l):
        s.render.resolution_x = s.render.resolution_y = size
        s.cycles.use_denoising = True
        s.cycles.denoiser = 'OPENIMAGEDENOISE'
        s.cycles.denoising_use_gpu = False
        for k, v in values.items():
            setattr(s.cycles, k, v)
    return change


def both(*changes):
    def change(*scene):
        for c in changes:
            c(*scene)
    return change


for passes in ('RGB', 'RGB_ALBEDO', 'RGB_ALBEDO_NORMAL'):
    for prefilter in ('NONE', 'FAST', 'ACCURATE'):
        for quality in ('HIGH', 'BALANCED', 'FAST'):
            case('denoiser %s %s %s' % (passes, prefilter, quality), lambda: configured(denoiser(
                        denoising_input_passes=passes, denoising_prefilter=prefilter, denoising_quality=quality)))
for size in (8, 33, 100):
    case('denoiser size %d' % size, lambda: configured(denoiser(size)))
for samples in (1, 16):
    case('denoiser samples %d' % samples, lambda: configured(denoiser(), samples))
for name, change in (('glass', principled(Transmission_Weight=1.0, IOR=1.4, Roughness=0.1)),
    ('metal', principled(Metallic=1.0, Roughness=0.2)), ('emission', principled(Emission_Strength=9.0)),
    ('hair', hair('THICK')), ('motion', moving), ('volume', volume), ('world', world('image'))):
    case('denoiser %s' % name, lambda: configured(both(change, denoiser())))
case('denoiser tiles', lambda: configured(denoiser(100, use_auto_tile=True, tile_size=64)))
case('denoiser opaque', lambda: configured(both(denoiser(), lambda s, o, m, l: setattr(s.render, 'film_transparent',
                    False))))


def catcher(s, o, m, l):
    bpy.data.objects['surface.001'].is_shadow_catcher = True


case('denoiser shadow catcher', lambda: configured(both(catcher, denoiser())))


def kept(change):
    """Every pass that a denoised render keeps."""
    s, o, m, l = scene_of()
    change(s, o, m, l)
    s.view_layers[0].cycles.denoising_store_passes = True
    s.view_layers[0].use_pass_diffuse_direct = s.view_layers[0].use_pass_glossy_indirect = True
    return layers()


case('denoiser layers', lambda: kept(denoiser()))
case('denoiser layers prefiltered', lambda: kept(denoiser(denoising_prefilter='ACCURATE')))


def node(links, **values):
    """The compositor's node on a noisy render, fed by its passes."""
    s, o, m, l = scene_of()
    s.render.resolution_x = s.render.resolution_y = 40
    s.view_layers[0].cycles.denoising_store_passes = True
    s.render.compositor_device, s.render.use_compositing = 'CPU', True
    t = bpy.data.node_groups.new('compositor', 'CompositorNodeTree')
    t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    s.compositing_node_group = t
    source, n, out = (t.nodes.new(k) for k in ('CompositorNodeRLayers', 'CompositorNodeDenoise', 'NodeGroupOutput'))
    for to, name in links.items():
        t.links.new(source.outputs[name], n.inputs[to])
    for k, v in values.items():
        n.inputs[k].default_value = v
    t.links.new(n.outputs[0], out.inputs[0])
    return rendered()


IMAGE = {'Image': 'Image'}
ALBEDO = dict(IMAGE, Albedo='Denoising Albedo')
ALL = dict(ALBEDO, Normal='Denoising Normal')
for name, links in (('image', IMAGE), ('albedo', ALBEDO), ('all', ALL)):
    for prefilter in ('None', 'Fast', 'Accurate'):
        for quality in ('Follow Scene', 'High', 'Balanced', 'Fast'):
            for hdr in (True, False):
                case('node %s %s %s %s' % (name, prefilter, quality, hdr),
                    lambda: node(links, Prefilter=prefilter, Quality=quality, HDR=hdr))


def guiding(**values):
    def change(s, o, m, l):
        """The light behind a small wall: what the camera sees of the sphere is lit by way of the floor."""
        wall = surface('bumpy')
        wall.location, wall.scale = l.location * 0.75, (0.3, 0.3, 0.3)
        wall.rotation_euler = l.location.to_track_quat('Z', 'Y').to_euler()
        s.cycles.max_bounces = 6
        s.cycles.use_guiding = True
        s.cycles.guiding_training_samples = 16
        for k, v in values.items():
            setattr(s.cycles, k, v)
    return change


for kind in ('PARALLAX_AWARE_VMM', 'DIRECTIONAL_QUAD_TREE', 'VMM'):
    for sampling in ('MIS', 'RIS', 'ROUGHNESS'):
        case('guiding %s %s' % (kind, sampling), lambda: configured(guiding(guiding_distribution_type=kind,
                        guiding_directional_sampling_type=sampling), 32))
        case('guiding volume %s %s' % (kind, sampling), lambda: configured(both(volume, guiding(
                            guiding_distribution_type=kind, guiding_directional_sampling_type=sampling)), 32))
for values in (dict(use_surface_guiding=False), dict(use_volume_guiding=False), dict(surface_guiding_probability=0.9),
    dict(volume_guiding_probability=0.9), dict(use_guiding_direct_light=False), dict(use_guiding_mis_weights=False),
    dict(guiding_roughness_threshold=0.6), dict(guiding_training_samples=0), dict(guiding_training_samples=4)):
    name = ' '.join('%s=%s' % v for v in values.items())
    case('guiding %s' % name, lambda: configured(guiding(**values), 24))
    case('guiding volume %s' % name, lambda: configured(both(volume, guiding(**values)), 24))
for name, change in (('glass', principled(Transmission_Weight=1.0, IOR=1.4, Roughness=0.3)),
    ('metal', principled(Metallic=1.0, Roughness=0.4)), ('coat', principled(Coat_Weight=0.7, Sheen_Weight=0.8)),
    ('subsurface', principled(Subsurface_Weight=1.0, Subsurface_Scale=0.3)), ('hair', hair('THICK')),
    ('world', world('image'))):
    case('guiding %s' % name, lambda: configured(both(change, guiding()), 24))
case('guiding denoised', lambda: configured(both(guiding(), denoiser()), 8))
finish()
