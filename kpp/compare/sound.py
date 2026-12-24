# Sound: Audaspace's generators, effects, resamplers, convolution, sequences with sources in space, files of each codec,
# and Blender's own mixdown of strips and speakers.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import aud
import tempfile

random = np.random.RandomState(7)
folder = tempfile.mkdtemp()


def samples(sound, label='samples'):
    data = sound.data()
    rate, channels = sound.specs
    return ['%s rate %s channels %d shape %s %s' % (label, number(rate), channels, 'x'.join(map(str, data.shape)),
            numbers(data.astype(np.float32), 8))]


def noise(seconds=0.25, rate=48000, channels=2, level=0.5):
    count = int(seconds * rate)
    t = np.arange(count) / rate
    wave = np.stack([np.sin(2 * np.pi * (220 + 110 * c) * t) * np.exp(-3 * t) for c in range(channels)], axis=1)
    return (level * (wave * 0.7 + 0.3 * random_table[:count, :channels])).astype(np.float32)


random_table = random.uniform(-1, 1, (96000, 8))
stereo = aud.Sound.buffer(noise(), 48000)
mono = aud.Sound.buffer(noise(channels=1), 48000)

for kind in ('sine', 'square', 'sawtooth', 'triangle'):
    for frequency, rate in ((440, 48000), (97.3, 44100), (5000, 22050), (0.7, 48000)):
        case('generator %s %s %s' % (kind, frequency, rate),
             lambda: samples(getattr(aud.Sound, kind)(frequency, rate).limit(0, 0.1)))
case('generator silence', lambda: samples(aud.Sound.silence(48000).limit(0, 0.05)))

EFFECTS = {
    'accumulate': ((False,), (True,)),  # (without an argument it reads a pointer that nothing sets)
    'ADSR': ((0.01, 0.05, 0.6, 0.1), (0.1, 0.02, 0.2, 0.0)),
    'delay': ((0.05,), (0.0,)),
    'envelope': ((0.005, 0.02, 0.1, 0.1), (0.05, 0.2, 0.0, 0.5)),
    'fadein': ((0.0, 0.1), (0.05, 0.02)),
    'fadeout': ((0.0, 0.2), (0.1, 0.05)),
    'filter': (((0.2, 0.3, 0.2), (1.0, -0.4, 0.1)), ((0.5, 0.25, 0.125, 0.0625),), ((1.0,), (2.0, 0.5))),
    'highpass': ((300,), (2000, 0.9), (20, 4.0)),
    'lowpass': ((300,), (2000, 0.9), (20, 4.0)),
    'limit': ((0.03, 0.07), (0.0, 0.01)),
    'loop': ((2,), (0,)),
    'pingpong': ((),),
    'reverse': ((),),
    'pitch': ((1.5,), (0.31,)),
    'rechannel': tuple((n,) for n in range(1, 9)),
    'resample': tuple((rate, quality) for rate in (44100, 96000, 8000, 47999.5) for quality in range(4)),
    'sum': ((),),
    'threshold': ((0.1,), (0.0,)),
    'volume': ((0.5,), (-1.7,)),
    'peakDetector': ((),),
    'echo': ((0.03, 0.5, 0.4), (0.1, 0.0, 1.0)),
    'cache': ((),),
    'mutable': ((),),
    'timeStretchPitchScale': tuple((stretch, pitch, quality, formant) for stretch, pitch in
        ((1.0, 1.5), (2.0, 1.0), (0.6, 0.8)) for quality in range(3) for formant in (False, True)),
}
for name, choices in EFFECTS.items():
    for arguments_ in choices:
        for label, sound in (('stereo', stereo), ('mono', mono)):
            case('effect %s %s %s' % (name, arguments_, label), lambda: samples(getattr(sound, name)(*arguments_)))
for name in ('mix', 'join', 'modulate'):
    case('two %s' % name, lambda: samples(getattr(stereo, name)(stereo.reverse().volume(0.3))))
for threshold, ratio in ((-20, 4), (-40, 2), (-6, 20)):
    case('compress %s %s' % (threshold, ratio),
         lambda: samples(stereo.compress(stereo.peakDetector(), threshold, ratio, 0.01, 0.05, 3.0, 6.0)))


def convolved(channels, length):
    response = noise(length, channels=channels, level=0.2)
    return samples(stereo.convolver(aud.ImpulseResponse(aud.Sound.buffer(response, 48000)), aud.ThreadPool(2)))


for channels in (1, 2):
    for length in (0.01, 0.1, 0.4):
        case('convolver %d %s' % (channels, length), lambda: convolved(channels, length))


def binaural(azimuth, elevation, distance):
    hrtf = aud.HRTF()
    for a in range(0, 360, 45):
        for e in (-40, 0, 40):
            response = random.uniform(-0.3, 0.3, (128, 1)).astype(np.float32)
            hrtf.addImpulseResponseFromSound(aud.Sound.buffer(response, 48000), a, e)
    return samples(mono.binaural(hrtf, aud.Source(azimuth, elevation, distance), aud.ThreadPool(1)))


for place in ((0, 0, 0.0), (90, 40, 0.5), (200, -40, 0.9)):
    random.seed(11)
    case('binaural %s %s %s' % place, lambda: binaural(*place))


def sequence(model, channels):
    s = aud.Sequence(channels, 48000, 24)
    s.distance_model = model
    s.doppler_factor, s.speed_of_sound = 1.5, 100
    a = s.add(mono, 0.0, 0.2, 0.0)
    b = s.add(stereo, 0.05, 0.3, 0.01)
    c = s.add(mono.pitch(0.5), 0.1, 0.4, 0.02)
    a.distance_reference, a.distance_maximum, a.attenuation = 1.0, 30.0, 0.8
    a.cone_angle_inner, a.cone_angle_outer, a.cone_volume_outer = 60, 150, 0.2
    a.relative = False
    for frame in range(12):
        a.setAnimationData(aud.AP_LOCATION, frame, (frame * 0.7 - 4, 2.0, 0.5), True)
        a.setAnimationData(aud.AP_VOLUME, frame, (0.3 + frame * 0.05,), True)
        b.setAnimationData(aud.AP_PITCH, frame, (1 + 0.1 * np.sin(frame),), True)
        b.setAnimationData(aud.AP_PANNING, frame, (np.cos(frame),), True)
        s.setAnimationData(aud.AP_VOLUME, frame, (1 - frame * 0.03,), True)
    c.muted = False
    c.volume_maximum, c.volume_minimum = 0.7, 0.1
    return samples(s.limit(0, 0.45))


for model in ('EXPONENT', 'EXPONENT_CLAMPED', 'INVALID', 'INVERSE', 'INVERSE_CLAMPED', 'LINEAR', 'LINEAR_CLAMPED'):
    case('sequence %s' % model, lambda: sequence(getattr(aud, 'DISTANCE_MODEL_' + model), 2))
for channels in (1, 4, 6, 8):
    case('sequence channels %d' % channels, lambda: sequence(aud.DISTANCE_MODEL_INVERSE, channels))


def written(container, codec, form, channels=2, rate=48000):
    path = os.path.join(folder, 'sound.' + container.lower())
    source = stereo if channels == 2 else stereo.rechannel(channels)
    source.write(path, rate, channels, getattr(aud, 'FORMAT_' + form), getattr(aud, 'CONTAINER_' + container),
        getattr(aud, 'CODEC_' + codec), 192000, 4096)
    # (the encoded bytes are the codec library's, some with a serial number of their own: what a reader gets from them)
    lines = samples(aud.Sound.file(path), 'read again')
    os.remove(path)
    return lines


for container, codec, forms in (
    ('WAV', 'PCM', ('U8', 'S16', 'S24', 'S32', 'FLOAT32', 'FLOAT64')), ('FLAC', 'FLAC', ('S16', 'S32')),
    ('OGG', 'VORBIS', ('FLOAT32',)), ('OGG', 'OPUS', ('S16',)), ('MATROSKA', 'PCM', ('S16', 'FLOAT32')),
    ('MATROSKA', 'OPUS', ('S16',)), ('MP3', 'MP3', ('S16',)), ('MP2', 'MP2', ('S16',)), ('AC3', 'AC3', ('FLOAT32',)),
    ('AAC', 'AAC', ('FLOAT32',)), ('MATROSKA', 'AAC', ('FLOAT32',))):
    for form in forms:
        case('file %s %s %s' % (container, codec, form), lambda: written(container, codec, form))
for channels in (1, 6):
    for container, codec in (('WAV', 'PCM'), ('FLAC', 'FLAC')):
        case('file %s %d channels' % (container, channels), lambda: written(container, codec, 'S16', channels, 44100))

for name in ('a.wav', 'b.wav'):
    count = 48000 if name == 'a.wav' else 22050
    aud.Sound.buffer(noise(1.0, count, 2 if name == 'a.wav' else 1), count).write(os.path.join(folder, name), count,
        2 if name == 'a.wav' else 1, aud.FORMAT_S16, aud.CONTAINER_WAV, aud.CODEC_PCM, 192000, 4096)


def mixed(setup, **options):
    fresh()
    scene = bpy.context.scene
    scene.render.fps, scene.frame_start, scene.frame_end = 25, 1, 40
    setup(scene)
    path = os.path.join(folder, 'mixed.wav')
    arguments_ = dict(filepath=path, accuracy=1024, container='WAV', codec='PCM', format='F32')
    arguments_.update(options)
    bpy.ops.sound.mixdown(**arguments_)
    lines = samples(aud.Sound.file(path), 'mixed')
    os.remove(path)
    return lines


def strips(scene):
    editor = scene.sequence_editor_create()
    for i, (name, start) in enumerate((('a.wav', 1), ('b.wav', 9), ('a.wav', 22))):
        strip = editor.strips.new_sound('s%d' % i, os.path.join(folder, name), i + 1, start)
        strip.volume = 0.8 - 0.2 * i
        strip.pan = (-0.7, 0.0, 0.9)[i]
        if i == 1:
            strip.sound.use_mono = True
            strip.frame_offset_start = 3
            strip.frame_offset_end = 2
        strip.keyframe_insert('volume', frame=start)
        strip.volume = 0.1
        strip.keyframe_insert('volume', frame=start + 12)


def speakers(scene):
    camera = add_object('camera', bpy.data.cameras.new('camera'))
    scene.camera = camera
    for i, name in enumerate(('a.wav', 'b.wav')):
        bpy.ops.object.speaker_add(location=(-5, 1, i))  # (with a sound strip in its animation)
        o = bpy.context.object
        speaker = o.data
        speaker.sound = bpy.data.sounds.load(os.path.join(folder, name))
        speaker.sound.use_mono = True
        speaker.volume, speaker.pitch, speaker.attenuation = 0.9, 1.0 + 0.2 * i, 0.7
        speaker.cone_angle_inner, speaker.cone_angle_outer, speaker.cone_volume_outer = 80, 200, 0.3
        o.keyframe_insert('location', frame=1)
        o.location = (6, 2, -i)
        o.keyframe_insert('location', frame=30)


case('mixdown strips', lambda: mixed(strips))
for form in ('U8', 'S16', 'S24', 'S32', 'F64'):
    case('mixdown strips %s' % form, lambda: mixed(strips, format=form))
for accuracy in (2048, 4096):
    case('mixdown strips accuracy %d' % accuracy, lambda: mixed(strips, accuracy=accuracy))
case('mixdown speakers', lambda: mixed(speakers))
finish()
