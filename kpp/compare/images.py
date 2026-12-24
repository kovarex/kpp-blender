# Pictures: every file format with its modes, depths and codecs, written and read back; colour spaces, view transforms,
# looks; scaled, packed and generated images; a movie.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

fresh()
scene = bpy.context.scene
work = path + '.pictures'
os.makedirs(work, exist_ok=True)
scene.view_settings.view_transform = 'Standard'
for p in dir(scene.render):
    if p.startswith('use_stamp'):
        try:
            setattr(scene.render, p, False)
        except Exception:
            pass


def picture(name, w=20, h=14, floats=True, scale=1.0, alpha=True):
    image = bpy.data.images.new(name, w, h, float_buffer=floats, alpha=alpha)
    values = np.array([((i * 37) % 101) / 100.0 * scale for i in range(w * h * 4)], dtype=np.float32)
    values[3::4] = np.array([1.0 if (i % 5) else 0.6 for i in range(w * h)], dtype=np.float32) if alpha else 1.0
    image.pixels.foreach_set(values)
    image.update()
    return image


def pixels(image, label='pixels'):
    n = len(image.pixels)
    array = np.empty(n, dtype=np.float32)
    image.pixels.foreach_get(array)
    return '%s %dx%d channels %d depth %d %s %s' % (label, image.size[0], image.size[1], image.channels, image.depth,
        image.colorspace_settings.name, numbers(array, 5))


def file_bytes(where):
    with open(where, 'rb') as f:
        data = f.read()
    return 'file %d bytes %s' % (len(data), hashlib.md5(data).hexdigest()[:12])


bright = picture('bright', scale=1.6)
plain = picture('plain', floats=False)
# JPEG2000 refuses a picture smaller than its blocks
big = picture('big', 96, 72, scale=1.6)
big_plain = picture('big plain', 96, 72, floats=False)


def written(source, label, **options):
    s = scene.render.image_settings
    s.color_management = 'FOLLOW_SCENE'
    for k, v in options.items():
        setattr(s, k, v)
    where = os.path.join(work, 'x' + scene.render.file_extension if scene.render.use_file_extension else 'x')
    if os.path.exists(where):
        os.remove(where)
    if s.file_format == 'JPEG2000':
        source = big if source == bright else big_plain
    source.save_render(where, scene=scene)
    lines = ['%s %s' % (label, file_bytes(where))]
    back = bpy.data.images.load(where)
    back.reload()
    lines.append('%s %s' % (label, pixels(back)))
    bpy.data.images.remove(back)
    return lines


s = scene.render.image_settings
formats = [i.identifier for i in s.bl_rna.properties['file_format'].enum_items]
for form in formats:
    if form in ('FFMPEG', 'AVI_JPEG', 'AVI_RAW', 'AVIF'):
        continue
    try:
        s.file_format = form
    except Exception:
        continue
    modes = []
    for mode in ('BW', 'RGB', 'RGBA'):
        try:
            s.color_mode = mode
            modes.append(mode)
        except Exception:
            pass
    depths = []
    for depth in ('8', '10', '12', '16', '32'):
        try:
            s.color_depth = depth
            depths.append(depth)
        except Exception:
            pass
    codecs = [(None, None)]
    for p in ('exr_codec', 'tiff_codec', 'jpeg2k_codec'):
        if (form.startswith('OPEN_EXR') and p == 'exr_codec') or (form == 'TIFF'
            and p == 'tiff_codec') or (form == 'JPEG2000' and p == 'jpeg2k_codec'):
            codecs = [(p, i.identifier) for i in s.bl_rna.properties[p].enum_items]
    for mode in modes:
        for depth in depths:
            for p, codec in codecs:
                def run(form=form, mode=mode, depth=depth, p=p, codec=codec):
                    options = {'file_format': form, 'color_mode': mode, 'color_depth': depth}
                    if p:
                        options[p] = codec
                    return written(bright, 'float', **options) + written(plain, 'byte', **options)
                case('%s %s %s %s' % (form, mode, depth, codec or ''), run)
for form, p, values in (('JPEG', 'quality', (5, 50, 100)), ('PNG', 'compression', (0, 40, 100)),
    ('WEBP', 'quality', (10, 80, 100)), ('JPEG2000', 'quality', (20, 100))):
    for v in values:
        case('%s %s %d' % (form, p, v), lambda form=form, p=p,
            v=v: written(bright, 'float', file_format=form, color_mode='RGB', color_depth='8', **{p: v}))
for p in ('use_cineon_log', 'use_jpeg2k_ycc', 'use_jpeg2k_cinema_preset', 'use_jpeg2k_cinema_48', 'use_preview',
    'use_exr_interleave'):
    if p in s.bl_rna.properties:
        form = 'CINEON' if 'cineon' in p else 'JPEG2000' if 'jpeg2k' in p else 'OPEN_EXR'
        for v in (True, False):
            case('%s %s %s' % (form, p, v), lambda form=form, p=p,
                v=v: written(bright, 'float', file_format=form, color_mode='RGB', color_depth='16' if form == 'OPEN_EXR'
                    else '10' if form == 'CINEON' else '8', **{p: v}))


# --- colour management
def by_view(view, look='None', gamma=1.0, exposure=0.0, device=None, curves=False, balance=False):
    def run():
        v = scene.view_settings
        old = scene.display_settings.display_device
        try:
            if device:
                scene.display_settings.display_device = device
            v.view_transform = view
            v.look = look
            v.gamma = gamma
            v.exposure = exposure
            v.use_curve_mapping = curves
            if curves:
                c = v.curve_mapping
                c.initialize()
                c.curves[3].points.new(0.3, 0.6)
                c.update()
            v.use_white_balance = balance
            if balance:
                v.white_balance_temperature = 4000
                v.white_balance_tint = 20
            return written(bright, 'float', file_format='PNG', color_mode='RGBA', color_depth='16')
        finally:
            scene.display_settings.display_device = old
            v.view_transform = 'Standard'
            v.look = 'None'
            v.gamma, v.exposure, v.use_curve_mapping, v.use_white_balance = 1.0, 0.0, False, False
    return run


def items_of(owner, prop):
    """An enumeration's names that depend on the configuration: from the error that a wrong one gives."""
    try:
        setattr(owner, prop, 'NO SUCH ITEM')
    except TypeError as e:
        return [w.strip("' ") for w in str(e).split(' not found in (')[-1].rstrip(')').split("', '")]
    return []


devices = items_of(scene.display_settings, 'display_device')
for device in devices:
    old = scene.display_settings.display_device
    scene.display_settings.display_device = device
    views = items_of(scene.view_settings, 'view_transform')
    scene.display_settings.display_device = old
    for view in views:
        case('view %s %s' % (device, view), by_view(view, device=device))
for view in ('AgX', 'Filmic', 'Standard'):
    scene.view_settings.view_transform = view
    for look in items_of(scene.view_settings, 'look'):
        case('look %s %s' % (view, look), by_view(view, look))
scene.view_settings.view_transform = 'Standard'
case('gamma and exposure', by_view('Standard', gamma=1.7, exposure=0.8))
case('curves', by_view('Standard', curves=True))
case('white balance', by_view('AgX', balance=True))

for space in [i.identifier for i in bright.colorspace_settings.bl_rna.properties['name'].enum_items] or items_of(
    bright.colorspace_settings, 'name'):
    def run(space=space):
        lines = []
        for floats in (True, False):
            image = picture('in space', floats=floats)
            image.colorspace_settings.name = space
            lines.append(pixels(image, 'float' if floats else 'byte'))
            lines += written(image, 'float' if floats else 'byte', file_format='OPEN_EXR', color_mode='RGBA',
                color_depth='32', exr_codec='ZIP')
            bpy.data.images.remove(image)
        return lines
    case('colour space %s' % space, run)


# --- images in the program
def scaled(w, h, floats):
    def run():
        image = picture('scaled', floats=floats)
        image.scale(w, h)
        line = pixels(image)
        bpy.data.images.remove(image)
        return [line]
    return run


for w, h in ((40, 28), (10, 7), (7, 31), (1, 1)):
    for floats in (True, False):
        case('scaled %d %d %s' % (w, h, floats), scaled(w, h, floats))
for kind in ('BLANK', 'UV_GRID', 'COLOR_GRID'):
    for floats in (True, False):
        def run(kind=kind, floats=floats):
            image = bpy.data.images.new('generated', 64, 48, float_buffer=floats)
            image.generated_type = kind
            image.generated_color = (0.2, 0.4, 0.6, 0.8)
            line = pixels(image)
            bpy.data.images.remove(image)
            return [line]
        case('generated %s %s' % (kind, floats), run)


def packed():
    image = picture('packed', floats=False)
    image.pack()
    lines = ['packed %d %s' % (image.packed_file.size, hashlib.md5(image.packed_file.data).hexdigest()[:12])]
    image.reload()
    lines.append(pixels(image))
    image.preview_ensure()
    p = image.preview
    lines.append('preview %s %s %s' % (tuple(p.image_size), tuple(p.icon_size),
            numbers(np.array(p.icon_pixels_float[:], dtype=np.float32))))
    bpy.data.images.remove(image)
    return lines


case('packed', packed)


def saved_by_image(form, extension):
    def run():
        lines = []
        for floats in (True, False):
            image = picture('own', floats=floats)
            image.filepath_raw = os.path.join(work, 'own' + extension)
            image.file_format = form
            image.save()
            lines.append(file_bytes(image.filepath_raw))
            image.source = 'FILE'
            image.reload()
            lines.append(pixels(image))
            bpy.data.images.remove(image)
        return lines
    return run


for form, extension in (('PNG', '.png'), ('OPEN_EXR', '.exr'), ('TIFF', '.tif'), ('JPEG', '.jpg'), ('TARGA', '.tga'),
    ('HDR', '.hdr'), ('BMP', '.bmp'), ('WEBP', '.webp'), ('DPX', '.dpx'), ('CINEON', '.cin'), ('IRIS', '.rgb'),
    ('JPEG2000', '.jp2')):
    case('saved by the image %s' % form, saved_by_image(form, extension))

# --- imbuf's own Python functions
def imbuf_functions():
    import imbuf
    where = os.path.join(work, 'imbuf.png')
    image = picture('for imbuf', floats=False)
    image.filepath_raw = where
    image.file_format = 'PNG'
    image.save()
    bpy.data.images.remove(image)
    lines = []
    ib = imbuf.load(where)
    lines.append('%s %s %s %s' % (tuple(ib.size), ib.channels, ib.planes, tuple(ib.ppm)))
    for method in ('FAST', 'BILINEAR'):
        c = ib.copy()
        c.resize((9, 17), method=method)
        imbuf.write(c, filepath=os.path.join(work, 'r.png'))
        lines.append('%s %s' % (method, file_bytes(os.path.join(work, 'r.png'))))
    c = ib.copy()
    c.crop((2, 3), (11, 9))
    imbuf.write(c, filepath=os.path.join(work, 'c.png'))
    lines.append('crop %s' % file_bytes(os.path.join(work, 'c.png')))
    return lines


case('imbuf', imbuf_functions)
finish()
