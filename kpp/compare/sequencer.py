# The video sequencer: strips of pictures, colours, texts, scenes and metas, each effect with each of its settings,
# blend modes, modifiers, transforms, retiming, sounds' animation; rendered into small pictures
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

W, H = 48, 32
work = path + '.pictures'
os.makedirs(work, exist_ok=True)


def settings(kind='OPEN_EXR'):
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.render.resolution_x, s.render.resolution_y = W, H
    s.render.resolution_percentage = 100
    s.render.use_sequencer = True
    s.render.use_compositing = False
    s.view_settings.view_transform = 'Raw'
    s.render.image_settings.file_format = kind
    s.render.image_settings.color_depth = '32' if kind == 'OPEN_EXR' else '16'
    s.render.image_settings.color_mode = 'RGBA'
    s.sequencer_colorspace_settings.name = 'sRGB'
    return s


def source(name, step, w=40, h=30, kind='PNG'):
    p = os.path.join(work, name + '.' + kind.lower())
    if not os.path.exists(p):
        image = bpy.data.images.new(name, w, h, alpha=True)
        values = np.array([((i * step + i // 97) % 101) / 100.0 for i in range(w * h * 4)], dtype=np.float32)
        values[3::4] = np.array([1.0 if (i % 5) else 0.5 for i in range(w * h)], dtype=np.float32)
        image.pixels.foreach_set(values)
        image.filepath_raw = p
        image.file_format = kind
        image.save()
        bpy.data.images.remove(image)
    return p


def rendered(frame=1):
    s = bpy.context.scene
    s.frame_set(frame)
    s.render.filepath = os.path.join(work, 'p.exr')
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(s.render.filepath)
    image.colorspace_settings.name = 'Non-Color'
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    n, m = image.size[0], image.size[1]
    at = (n * (m // 2) + n // 2) * 4
    line = 'frame %d %dx%d %s middle %s' % (frame, n, m, numbers(pixels, 4),
        ' '.join(number(v) for v in pixels[at:at + 4]))
    bpy.data.images.remove(image)
    return line


def begin():
    fresh()
    s = settings()
    e = s.sequence_editor_create()
    return s, e.strips


def two(strips):
    a = strips.new_image('a', source('one', 37), 1, 1)
    a.frame_final_duration = 20
    b = strips.new_image('b', source('two', 53, 50, 28), 2, 1)
    b.frame_final_duration = 20
    b.transform.offset_x = 5
    b.transform.scale_x = 0.8
    return a, b


def strip_text(s):
    return ['%s %s channel %d start %d end %d duration %d' % (x.name, x.type, x.channel, x.frame_final_start,
            x.frame_final_end, x.frame_final_duration) for x in s]


INHERITED = {p.identifier for p in bpy.types.EffectStrip.bl_rna.properties} | {p.identifier
    for p in bpy.types.Strip.bl_rna.properties}


def choices(rna, inherited, limit=30):
    yield None, None
    for p in rna.properties:
        i = p.identifier
        if i in inherited or p.is_readonly or p.is_hidden:
            continue
        if p.type == 'ENUM' and not p.is_enum_flag:
            for v in [e.identifier for e in p.enum_items][:limit]:
                yield i, v
        elif p.type == 'BOOLEAN' and not p.is_array:
            yield i, True
            yield i, False
        elif p.type == 'FLOAT' and not p.is_array:
            for v in (0.3, 1.7):
                yield i, max(p.hard_min, min(p.hard_max, v))
        elif p.type == 'INT' and not p.is_array:
            yield i, max(p.hard_min, min(p.hard_max, 3))
        elif p.type == 'FLOAT' and p.is_array:
            yield i, tuple(0.2 + 0.25 * k for k in range(p.array_length))


EFFECTS = [e.identifier for e in bpy.types.StripsTopLevel.bl_rna.functions['new_effect'].parameters['type'].enum_items]
TWO = {'CROSS', 'ADD', 'SUBTRACT', 'ALPHA_OVER', 'ALPHA_UNDER', 'GAMMA_CROSS', 'MULTIPLY', 'WIPE', 'COLORMIX',
    'COMPOSITOR'}
ONE = {'GLOW', 'SPEED', 'GAUSSIAN_BLUR'}


def effect(kind, prop, value):
    s, strips = begin()
    a, b = two(strips)
    if kind in TWO:
        e = strips.new_effect('e', kind, 3, 1, input1=a, input2=b)
    elif kind in ONE:
        e = strips.new_effect('e', kind, 3, 1, input1=a)
    else:
        e = strips.new_effect('e', kind, 3, 1, length=20)
    if kind == 'TEXT':
        e.text = 'Blender 5\nkpp & C++'
        e.font_size = 11
    if kind == 'COLOR':
        e.color = (0.2, 0.5, 0.7)
    if kind == 'GLOW':
        e.threshold = 0.3
    if kind == 'GAUSSIAN_BLUR':
        e.size_x, e.size_y = 3.5, 1.2
    if kind == 'MULTICAM':
        e.multicam_source = 1
    if prop:
        setattr(e, prop, value)
    return strip_text([e]) + [rendered(1), rendered(7)]


for kind in EFFECTS:
    s, strips = begin()
    a, b = two(strips)
    try:
        e = strips.new_effect('e', kind, 3, 1, input1=a, input2=b) if kind in TWO else strips.new_effect('e', kind, 3,
            1, input1=a) if kind in ONE else strips.new_effect('e', kind, 3, 1, length=20)
        found = list(choices(e.bl_rna, INHERITED))
    except Exception as x:
        found = [(None, None)]
    for prop, value in found:
        case('effect %s %s %s' % (kind, prop, value), lambda: effect(kind, prop, value))


def blended(mode, alpha):
    s, strips = begin()
    a, b = two(strips)
    b.blend_type = mode
    b.blend_alpha = alpha
    return [rendered(2)]


for mode in [e.identifier for e in bpy.types.Strip.bl_rna.properties['blend_type'].enum_items]:
    for alpha in (1.0, 0.4):
        case('blend %s %g' % (mode, alpha), lambda: blended(mode, alpha))


MODIFIER = {p.identifier for p in bpy.types.StripModifier.bl_rna.properties}


def modified(kind, prop, value, mask):
    s, strips = begin()
    a, b = two(strips)
    m = b.modifiers.new('m', kind)
    if kind == 'BRIGHT_CONTRAST':
        m.bright, m.contrast = 0.1, 0.3
    if kind == 'COLOR_BALANCE':
        m.color_balance.lift, m.color_balance.gain, m.color_balance.gamma = (0.9, 1.0, 1.1), (1.2, 1.0, 0.8), (1.0, 0.7,
            1.3)
    if kind == 'CURVES':
        m.curve_mapping.curves[3].points.new(0.4, 0.6)
        m.curve_mapping.curves[0].points[1].location = (1.0, 0.8)
        m.curve_mapping.update()
    if kind == 'HUE_CORRECT':
        m.curve_mapping.curves[1].points[2].location = (m.curve_mapping.curves[1].points[2].location[0], 0.9)
        m.curve_mapping.update()
    if kind == 'WHITE_BALANCE':
        m.white_value = (0.9, 1.0, 0.7)
    if mask:
        m.input_mask_strip = a
    if prop:
        setattr(m, prop, value)
    return [rendered(2)]


for kind in ('BRIGHT_CONTRAST', 'COLOR_BALANCE', 'CURVES', 'HUE_CORRECT', 'MASK', 'TONEMAP', 'WHITE_BALANCE'):
    s, strips = begin()
    a, b = two(strips)
    m = b.modifiers.new('m', kind)
    for prop, value in choices(m.bl_rna, MODIFIER):
        case('modifier %s %s %s' % (kind, prop, value), lambda: modified(kind, prop, value, False))
    case('modifier %s masked' % kind, lambda: modified(kind, None, None, True))


def balance(how):
    s, strips = begin()
    a, b = two(strips)
    m = b.modifiers.new('m', 'COLOR_BALANCE')
    c = m.color_balance
    c.correction_method = how
    if how == 'LIFT_GAMMA_GAIN':
        c.lift, c.gain, c.gamma = (0.8, 1.0, 1.2), (1.3, 1.0, 0.7), (1.0, 0.7, 1.3)
        c.invert_gain = c.invert_gamma = c.invert_lift = True
    else:
        c.offset, c.power, c.slope = (0.8, 1.0, 1.2), (1.3, 1.0, 0.7), (1.0, 0.7, 1.3)
    m.color_multiply = 1.3
    return [rendered(2)]


for how in ('LIFT_GAMMA_GAIN', 'OFFSET_POWER_SLOPE'):
    case('color balance %s' % how, lambda: balance(how))


def transformed(filter_, settings_):
    s, strips = begin()
    a, b = two(strips)
    t = b.transform
    t.filter = filter_
    for k, v in settings_.items():
        setattr(t, k, v)
    return [rendered(2)]


for filter_ in [e.identifier for e in bpy.types.StripTransform.bl_rna.properties['filter'].enum_items]:
    for settings_ in ({}, {'rotation': 0.4}, {'scale_x': 1.7, 'scale_y': 0.6},
        {'scale_x': 0.3, 'scale_y': 0.3, 'offset_x': -7}, {'rotation': 1.1, 'scale_x': 1.4, 'scale_y': 1.3,
            'origin': (0.2, 0.7)}):
        case('transform %s %s' % (filter_, sorted(settings_.items())), lambda: transformed(filter_, settings_))


def cropped(kind, prop, value):
    s, strips = begin()
    a = strips.new_image('a', source('three', 41, 40, 30, kind), 1, 1)
    a.frame_final_duration = 10
    a.crop.min_x, a.crop.max_y = 6, 4
    if prop:
        setattr(a, prop, value)
    return [rendered(3)]


for kind in ('PNG', 'TARGA', 'BMP'):
    for prop, value in ((None, None), ('use_flip_x', True), ('use_flip_y', True), ('color_saturation', 0.3),
        ('color_multiply', 1.8), ('use_float', True), ('multiply_alpha', True), ('alpha_mode', 'PREMUL'),
        ('use_reverse_frames', True), ('strobe', 3.0), ('use_deinterlace', True)):
        case('image %s %s %s' % (kind, prop, value), lambda: cropped(kind, prop, value))


def colorspace(name):
    s, strips = begin()
    s.sequencer_colorspace_settings.name = name
    a, b = two(strips)
    b.blend_alpha = 0.6
    strips.new_effect('e', 'GAUSSIAN_BLUR', 3, 1, input1=a).size_x = 2
    return [rendered(2)]


for name in ('sRGB', 'Linear Rec.709', 'Rec.1886', 'ACEScg', 'AgX Log', 'Filmic Log', 'Linear Rec.2020', 'Non-Color'):
    case('colorspace %s' % name, lambda: colorspace(name))


def metas(offset):
    s, strips = begin()
    m = strips.new_meta('m', 1, 1)
    a = m.strips.new_image('a', source('one', 37), 1, 1)
    a.frame_final_duration = 14
    b = m.strips.new_effect('t', 'TEXT', 2, 3, length=9)
    b.text = 'meta'
    m.frame_final_duration = 14
    m.frame_offset_start = offset
    other = strips.new_scene('scene', bpy.data.scenes.new('Other'), 2, 1)
    lines = strip_text([m, a, b, other])
    strips.remove(other)
    return lines + [rendered(k) for k in (1, 4, 8, 13, 15)]


for offset in (0, 3):
    case('meta %d' % offset, lambda: metas(offset))


def animated():
    s, strips = begin()
    a, b = two(strips)
    b.blend_alpha = 0.0
    b.keyframe_insert('blend_alpha', frame=1)
    b.blend_alpha = 1.0
    b.keyframe_insert('blend_alpha', frame=11)
    b.transform.rotation = 0
    b.transform.keyframe_insert('rotation', frame=1)
    b.transform.rotation = 1
    b.transform.keyframe_insert('rotation', frame=11)
    return [rendered(k) for k in (1, 3, 6, 11)]


case('animated', animated)


def operated(name, **settings_):
    s, strips = begin()
    s.frame_end = 40
    a, b = two(strips)
    c = strips.new_effect('c', 'COLOR', 4, 25, length=10)
    d = strips.new_effect('d', 'CROSS', 3, 5, input1=a, input2=b)
    s.frame_set(8)
    window = bpy.context.window_manager.windows[0]
    window.scene = s
    window.workspace.sequencer_scene = s
    area = window.screen.areas[0]
    area.type = 'SEQUENCE_EDITOR'
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=window, area=area, region=region, scene=s):
        for x in strips:
            x.select = True
        s.sequence_editor.active_strip = b
        r = getattr(bpy.ops.sequencer, name)(**settings_)
    return ['returned %s' % ' '.join(sorted(r))] + strip_text(sorted(s.sequence_editor.strips_all,
            key=lambda x: (x.name, x.channel, x.frame_final_start))) + [rendered(8)]


OPERATORS = [('split', {'frame': 8, 'channel': 2, 'type': 'SOFT', 'side': 'BOTH', 'ignore_selection': True}),
    ('split', {'frame': 8, 'type': 'HARD', 'side': 'LEFT', 'ignore_selection': False}), ('meta_make', {}),
    ('duplicate', {}), ('delete', {}), ('ripple_delete', {}), ('mute', {'unselected': False}),
    ('mute', {'unselected': True}), ('lock', {}), ('snap', {'frame': 12}), ('swap', {'side': 'RIGHT'}),
    ('swap_inputs', {}), ('gap_insert', {'frames': 6}), ('gap_remove', {'all': True}),
    ('images_separate', {'length': 2}), ('offset_clear', {}), ('reassign_inputs', {}),
    ('strip_transform_clear', {'property': 'ALL'}), ('strip_transform_fit', {'fit_method': 'FILL'}),
    ('strip_transform_fit', {'fit_method': 'STRETCH'}), ('fades_add', {'duration_seconds': 0.2, 'type': 'IN_OUT'}),
    ('fades_add', {'type': 'CURSOR_TO'}), ('retiming_key_add', {'timeline_frame': 6}),
    ('strip_color_tag_set', {'color': 'COLOR_03'}), ('effect_strip_add',
        {'type': 'WIPE', 'frame_start': 1, 'length': 8, 'channel': 6}), ('change_effect_type', {'type': 'ADD'}),
    ('set_range_to_strips', {}), ('select_grouped', {'type': 'OVERLAP'}), ('select_linked', {}),
    ('text_strip_add', {'frame_start': 3, 'channel': 7}), ('slip', {'offset': 2})]
for name, settings_ in OPERATORS:
    case('operator %s %s' % (name, sorted(settings_.items())), lambda: operated(name, **settings_))


def speeds(speed):
    s, strips = begin()
    paths = [source('film%02d' % k, 31 + 2 * k, 24, 16) for k in range(12)]
    a = strips.new_image('film', paths[0], 1, 1)
    for p in paths[1:]:
        a.elements.append(os.path.basename(p))
    e = strips.new_effect('speed', 'SPEED', 2, 1, input1=a)
    e.speed_control = 'MULTIPLY'
    e.speed_factor = speed
    return strip_text([a, e]) + [rendered(k) for k in (1, 3, 5, 9)]


for speed in (0.5, 1.0, 2.0, 2.5):
    case('speed %g' % speed, lambda: speeds(speed))


def film(kind, codec):
    """A film written by the program's own FFmpeg and read as a strip."""
    s, strips = begin()
    paths = [source('film%02d' % k, 31 + 2 * k, 48, 32) for k in range(12)]
    a = strips.new_image('film', paths[0], 1, 1)
    for p in paths[1:]:
        a.elements.append(os.path.basename(p))
    s.frame_start, s.frame_end = 1, 6
    s.render.image_settings.media_type = 'VIDEO'
    s.render.ffmpeg.format = kind
    s.render.ffmpeg.codec = codec
    s.render.ffmpeg.constant_rate_factor = 'HIGH'
    s.render.threads_mode = 'FIXED'
    s.render.threads = 1
    s.render.filepath = os.path.join(work, 'film_%s_%s' % (kind, codec))
    s.render.use_file_extension = True
    bpy.ops.render.render(animation=True)
    written = [f for f in sorted(os.listdir(work)) if f.startswith('film_%s_%s' % (kind, codec))]
    strips.remove(a)
    s.render.image_settings.media_type = 'IMAGE'
    settings()
    m = strips.new_movie('movie', os.path.join(work, written[0]), 1, 1)
    return strip_text([m]) + ['fps %g' % m.fps] + [rendered(k) for k in (1, 2, 5)]


for kind, codec in (('MPEG4', 'H264'), ('MKV', 'FFV1'), ('MKV', 'MPEG4'), ('AVI', 'HUFFYUV'), ('QUICKTIME', 'PRORES'),
    ('WEBM', 'WEBM'), ('MKV', 'AV1'), ('MPEG4', 'H265')):
    case('film %s %s' % (kind, codec), lambda: film(kind, codec))
finish()
