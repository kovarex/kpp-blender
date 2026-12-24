# Motion tracking (libmv): features found, markers followed by each motion model, cameras solved from tracks with each
# lens model and refinement, plane tracks, tripod scenes, stabilization, lens distortion and the reconstructed scene.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from math import cos, sin, radians
import tempfile

folder = tempfile.mkdtemp()
WIDTH, HEIGHT, FRAMES = 160, 120, 12
random = np.random.RandomState(5)
# (a textured plane that moves, turns and grows: smoothed noise with some sharp marks)
texture = random.uniform(0, 1, (64, 64))
for axis in (0, 1):
    texture = (texture + np.roll(texture, 1, axis) + np.roll(texture, -1, axis)) / 3
texture = (texture - texture.min()) / (texture.max() - texture.min())
for x, y in ((12, 14), (40, 20), (22, 44), (50, 50), (32, 32)):
    texture[y - 2:y + 3, x - 2:x + 3] = (x % 3) / 2


def vector(v):
    return '(%s)' % ' '.join(number(x) for x in v)


def matrix(m):
    return ' '.join(vector(row) for row in m)


def picture(frame):
    ys, xs = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float64)
    angle, scale = 0.012 * frame, 0.4 * (1 + 0.006 * frame)
    x, y = xs - 80 - 1.3 * frame, ys - 60 + 0.8 * frame
    u = (cos(angle) * x - sin(angle) * y) * scale + 32
    v = (sin(angle) * x + cos(angle) * y) * scale + 32
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - iu, v - iv
    at = lambda a, b: texture[np.clip(b, 0, 63), np.clip(a, 0, 63)]
    value = ((at(iu, iv) * (1 - fu) + at(iu + 1, iv) * fu) * (1 - fv)
        + (at(iu, iv + 1) * (1 - fu) + at(iu + 1, iv + 1) * fu) * fv)
    pixels = np.ones((HEIGHT, WIDTH, 4), dtype=np.float32)
    pixels[..., 0], pixels[..., 1], pixels[..., 2] = value, value * 0.7 + 0.1, 1 - value
    return pixels


for frame in range(FRAMES):
    image = bpy.data.images.new('frame', WIDTH, HEIGHT)
    image.pixels.foreach_set(picture(frame).ravel())
    image.filepath_raw = os.path.join(folder, 'frame%04d.png' % (frame + 1))
    image.file_format = 'PNG'
    image.save()
    bpy.data.images.remove(image)


def load():
    fresh()
    clip = bpy.data.movieclips.load(os.path.join(folder, 'frame0001.png'))
    bpy.context.scene.frame_end = FRAMES
    bpy.context.scene.active_clip = clip
    return clip


def editor(clip, mode='TRACKING'):
    window = bpy.context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    area.type = 'CLIP_EDITOR'
    space = area.spaces.active
    space.clip = clip
    space.mode = mode
    space.view = 'CLIP'
    region = next(r for r in area.regions if r.type == 'WINDOW')
    return dict(window=window, area=area, region=region, space_data=space, edit_movieclip=clip)


def tracks_of(tracks):
    lines = []
    for t in tracks:
        at = np.array([(m.frame, m.co[0], m.co[1], m.mute, m.is_keyed) for m in t.markers], dtype=np.float32)
        corners = np.array([c for m in t.markers for corner in m.pattern_corners for c in corner], dtype=np.float32)
        lines.append('track %s markers %d %s corners %s bundle %s %s error %s weight %s' % (t.name, len(t.markers),
            numbers(at), numbers(corners), t.has_bundle, vector(t.bundle), number(t.average_error), number(t.weight)))
    return lines


def followed(settings, backwards=False):
    clip = load()
    tracking = clip.tracking
    for k, v in settings.items():
        setattr(tracking.settings, k, v)
    for x, y in ((0.35, 0.55), (0.6, 0.45), (0.5, 0.5), (0.45, 0.3), (0.55, 0.68)):
        t = tracking.tracks.new(name='', frame=FRAMES if backwards else 1)
        t.markers[0].co = (x, y)
        t.select = True
        for k, v in settings.items():
            name = k.replace('default_', '')
            if hasattr(t, name):
                setattr(t, name, v)
    bpy.context.scene.frame_set(FRAMES if backwards else 1)
    with bpy.context.temp_override(**editor(clip)):
        bpy.ops.clip.track_markers(backwards=backwards, sequence=True)
    return tracks_of(tracking.tracks)


for model in ('Perspective', 'Affine', 'LocRotScale', 'LocScale', 'LocRot', 'Loc'):
    for matching in ('KEYFRAME', 'PREV_FRAME'):
        case('track %s %s' % (model, matching),
             lambda: followed(dict(default_motion_model=model, default_pattern_match=matching, default_margin=2)))
for name, settings in {'normalized': dict(use_default_normalization=True), 'brute force': dict(use_default_brute=True),
    'one channel': dict(use_default_red_channel=False, use_default_blue_channel=False),
    'mask': dict(use_default_mask=True),
    'sizes': dict(default_pattern_size=15, default_search_size=41), 'correlation': dict(default_correlation_min=0.98),
    'limit': dict(default_frames_limit=4), 'weight': dict(default_weight=0.4)}.items():
    case('track with %s' % name, lambda: followed(settings))
case('track backwards', lambda: followed({}, True))


def detected(**settings):
    clip = load()
    bpy.context.scene.frame_set(3)
    with bpy.context.temp_override(**editor(clip)):
        bpy.ops.clip.detect_features(**settings)
    return tracks_of(clip.tracking.tracks)


for settings in (dict(threshold=0.1, min_distance=10, margin=8), dict(threshold=0.02, min_distance=20, margin=4),
    dict(threshold=0.3, min_distance=5, margin=16)):
    case('detect %s' % settings, lambda: detected(**settings))

points = random.uniform(-1, 1, (40, 3)) * (3, 2, 1.5) + (0, 0, 9)


def project(frame, tripod=False, distortion=(0, 0, 0)):
    turn, tilt = 0.03 * frame, 0.01 * sin(frame * 0.7)
    place = (0, 0, 0) if tripod else (0.25 * frame - 1.2, 0.1 * cos(frame * 0.4), 0.05 * frame)
    p = points - place
    p = np.stack([cos(turn) * p[:, 0] - sin(turn) * p[:, 2], p[:, 1],
            sin(turn) * p[:, 0] + cos(turn) * p[:, 2]], axis=1)
    p = np.stack([p[:, 0], cos(tilt) * p[:, 1] - sin(tilt) * p[:, 2],
            sin(tilt) * p[:, 1] + cos(tilt) * p[:, 2]], axis=1)
    x, y = p[:, 0] / p[:, 2], p[:, 1] / p[:, 2]
    r2 = x * x + y * y
    bend = 1 + distortion[0] * r2 + distortion[1] * r2 * r2 + distortion[2] * r2 ** 3
    focal = 35.0 / 32.0
    return x * bend * focal + 0.5, y * bend * focal * WIDTH / HEIGHT + 0.5


def solve_scene(tripod=False, distortion=(0, 0, 0), noise=0.0):
    clip = load()
    tracking = clip.tracking
    tracking.camera.sensor_width, tracking.camera.focal_length = 32, 35
    shift = np.random.RandomState(3).normal(0, 1, (FRAMES, 40, 2)) * noise
    for i in range(len(points)):
        t = tracking.tracks.new(name='t%02d' % i, frame=1)
        for frame in range(1, FRAMES + 1):
            x, y = project(frame, tripod, distortion)
            at = (x[i] + shift[frame - 1, i, 0], y[i] + shift[frame - 1, i, 1])
            if frame == 1:
                t.markers[0].co = at
            elif (i + frame) % 11:
                t.markers.insert_frame(frame, co=at)
    return clip


def solved(clip, settings, refine=()):
    tracking = clip.tracking
    for k, v in settings.items():
        owner = (tracking.camera if hasattr(tracking.camera, k)
            else tracking.objects[0] if k.startswith('keyframe') else tracking.settings)
        setattr(owner, k, v)
    for k in refine:
        setattr(tracking.settings, 'refine_intrinsics_' + k, True)
    with bpy.context.temp_override(**editor(clip)):
        bpy.ops.clip.solve_camera()
    r = tracking.reconstruction
    c = tracking.camera
    lines = ['valid %s error %s' % (r.is_valid, number(r.average_error)),
        'camera focal %s centre %s k %s division %s nuke %s brown %s %s' % (number(c.focal_length_pixels),
            vector(c.principal_point),
            vector((c.k1, c.k2, c.k3)), vector((c.division_k1, c.division_k2)), vector((c.nuke_k1, c.nuke_k2)),
            vector((c.brown_k1, c.brown_k2, c.brown_k3, c.brown_k4)), vector((c.brown_p1, c.brown_p2)))]
    lines += ['frame %d error %s %s' % (k.frame, number(k.average_error), matrix(k.matrix)) for k in r.cameras]
    return lines + tracks_of(tracking.tracks)


for noise in (0.0, 0.0008):
    case('solve %s' % noise, lambda: solved(solve_scene(noise=noise), dict(keyframe_a=1, keyframe_b=FRAMES)))
    case('solve tripod %s' % noise, lambda: solved(solve_scene(True, noise=noise), dict(use_tripod_solver=True)))
case('solve with chosen keyframes', lambda: solved(solve_scene(noise=0.0005), dict(use_keyframe_selection=True)))
for lens in ('POLYNOMIAL', 'DIVISION', 'NUKE', 'BROWN'):
    for refine in ((), ('focal_length',), ('focal_length', 'radial_distortion'),
        ('focal_length', 'principal_point', 'radial_distortion', 'tangential_distortion')):
        if lens == 'DIVISION' and 'tangential_distortion' in refine:
            continue  # (libmv ends the program: the model has no tangential distortion to refine)
        case('solve %s refining %s' % (lens, refine),
            lambda: solved(solve_scene(distortion=(-0.08, 0.02, 0), noise=0.0003),
                dict(distortion_model=lens, keyframe_a=1, keyframe_b=FRAMES, focal_length=36), refine))


def scene_from(clip):
    solved(clip, dict(keyframe_a=1, keyframe_b=FRAMES))
    scene = bpy.context.scene
    scene.camera = add_object('camera', bpy.data.cameras.new('camera'))
    tracks = clip.tracking.tracks
    lines = []
    with bpy.context.temp_override(**editor(clip)):
        for i in range(3):
            tracks[i * 7].select = True
        bpy.ops.clip.set_plane(plane='FLOOR')
        for t in tracks:
            t.select = False
        tracks[5].select = True
        tracks.active = tracks[5]
        bpy.ops.clip.set_origin()
        tracks[9].select = True
        bpy.ops.clip.set_scale(distance=2.5)
        tracks.active = tracks[9]
        tracks[5].select = False
        bpy.ops.clip.set_axis(axis='X')
        for t in tracks:
            t.select = True
        bpy.ops.clip.bundles_to_mesh()
        bpy.ops.clip.track_to_empty()
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        for frame in (1, 5, FRAMES):
            scene.frame_set(frame)
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
            lines.append('object %s frame %d %s' % (o.name, frame, matrix(e.matrix_world)))
        if o.type == 'MESH':
            lines += mesh_lines(o.data, o.name)
    return lines


case('scene from tracks', lambda: scene_from(solve_scene()))


def plane_track():
    clip = load()
    tracks = clip.tracking.tracks
    for x, y in ((0.4, 0.4), (0.6, 0.42), (0.58, 0.62), (0.41, 0.6), (0.5, 0.5)):
        t = tracks.new(name='', frame=1)
        t.markers[0].co = (x, y)
        t.select = True
    with bpy.context.temp_override(**editor(clip)):
        bpy.ops.clip.track_markers(sequence=True)
        bpy.ops.clip.create_plane_track()
    return ['plane %s frame %d %s' % (p.name, m.frame, numbers(np.array(m.corners, dtype=np.float32)))
        for p in clip.tracking.plane_tracks for m in p.markers]


case('plane track', plane_track)


def stabilized(**settings):
    clip = load()
    s = clip.tracking.stabilization
    tracks = clip.tracking.tracks
    for i, (x, y) in enumerate(((0.4, 0.4), (0.6, 0.5), (0.5, 0.6))):
        t = tracks.new(name='', frame=1)
        t.markers[0].co = (x, y)
        t.select = True
    with bpy.context.temp_override(**editor(clip)):
        bpy.ops.clip.track_markers(sequence=True)
        for t in tracks:
            t.select = True
        bpy.ops.clip.stabilize_2d_add()
        for t in tracks[1:]:
            t.select = True
        bpy.ops.clip.stabilize_2d_rotation_add()
    s.use_2d_stabilization = True
    for k, v in settings.items():
        setattr(s, k, v)
    scene = bpy.context.scene
    tree = bpy.data.node_groups.new('compositor', 'CompositorNodeTree')
    scene.compositing_node_group = tree
    tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    source, change, out_ = (tree.nodes.new(n) for n in ('CompositorNodeMovieClip', 'CompositorNodeStabilize',
            'NodeGroupOutput'))
    source.clip = change.clip = clip
    tree.links.new(source.outputs[0], change.inputs[0])
    tree.links.new(change.outputs[0], out_.inputs[0])
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.render.image_settings.file_format = 'OPEN_EXR'
    lines = []
    for frame in (1, 6, FRAMES):
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(folder, 'stable.exr')
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(scene.render.filepath)
        at = np.empty(len(image.pixels), dtype=np.float32)
        image.pixels.foreach_get(at)
        bpy.data.images.remove(image)
        lines.append('frame %d %s' % (frame, numbers(at)))
    return lines


for settings in ({}, dict(use_stabilize_rotation=True), dict(use_stabilize_rotation=True, use_stabilize_scale=True),
    dict(use_autoscale=True, scale_max=1.5), dict(influence_location=0.5, anchor_frame=5), dict(filter_type='BICUBIC')):
    case('stabilize %s' % settings, lambda: stabilized(**settings))
finish()
