# Animation: interpolation, easing, F-curve modifiers, drivers, constraints, NLA, armatures with IK, shape keys,
# particles' and bodies' physics.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from math import radians

fresh()
scene = bpy.context.scene


def curve_of(obj, index=0, path='location'):
    obj.animation_data_create()
    action = bpy.data.actions.new('action')
    obj.animation_data.action = action
    slot = action.slots.new(id_type='OBJECT', name='slot') if not action.slots else action.slots[0]
    obj.animation_data.action_slot = slot
    bag = action.layers.new('layer').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)
    return bag.fcurves.new(path, index=index)


def keyed(interpolation, easing, handle):
    o = add_object('o', None)
    c = curve_of(o)
    c.keyframe_points.add(4)
    for k, (x, y) in zip(c.keyframe_points, ((1, 0), (11, 2.5), (20, -1), (32, 0.7))):
        k.co = (x, y)
        k.interpolation, k.easing = interpolation, easing
        k.handle_left_type = k.handle_right_type = handle
        k.amplitude, k.period, k.back = 0.8, 4.1, 1.3
    c.update()
    lines = [' '.join(number(c.evaluate(f * 0.7)) for f in range(-3, 55))]
    bpy.data.objects.remove(o)
    return lines


for interpolation in [i.identifier for i in bpy.types.Keyframe.bl_rna.properties['interpolation'].enum_items]:
    for easing in ('AUTO', 'EASE_IN', 'EASE_OUT', 'EASE_IN_OUT'):
        case('fcurve %s %s' % (interpolation, easing), lambda: keyed(interpolation, easing, 'AUTO_CLAMPED'))
for handle in ('FREE', 'ALIGNED', 'VECTOR', 'AUTO', 'AUTO_CLAMPED'):
    case('fcurve handle %s' % handle, lambda: keyed('BEZIER', 'AUTO', handle))


def modified(kind, settings):
    o = add_object('o', None)
    c = curve_of(o)
    c.keyframe_points.add(3)
    for k, (x, y) in zip(c.keyframe_points, ((1, 0), (11, 2.5), (20, -1))):
        k.co = (x, y)
    m = c.modifiers.new(kind)
    for k, v in settings.items():
        setattr(m, k, v)
    if kind == 'ENVELOPE':
        for f, low, high in ((1, -0.5, 0.5), (15, -0.2, 1.5)):
            p = m.control_points.add(f)
            p.min, p.max = low, high
    c.update()
    lines = [' '.join(number(c.evaluate(f * 0.9)) for f in range(-20, 60))]
    bpy.data.objects.remove(o)
    return lines


for kind, settings in [('GENERATOR', {}), ('GENERATOR', {'mode': 'POLYNOMIAL_FACTORISED', 'poly_order': 3}),
    ('CYCLES', {}), ('CYCLES', {'mode_after': 'REPEAT_OFFSET', 'mode_before': 'MIRROR'}),
    ('NOISE', {'scale': 3.1, 'strength': 0.6, 'phase': 0.3}),
    ('NOISE', {'blend_type': 'MULTIPLY', 'depth': 3, 'use_legacy_noise': True}), ('ENVELOPE', {'reference_value': 0.2}),
    ('LIMITS', {'use_min_y': True, 'min_y': -0.3, 'use_max_y': True, 'max_y': 1.1}),
    ('STEPPED', {'frame_step': 3, 'frame_offset': 1})] + [('FNGENERATOR',
        {'function_type': f, 'amplitude': 1.2, 'phase_multiplier': 0.7})
    for f in ('SIN', 'COS', 'TAN', 'SQRT', 'LN', 'SINC')]:
    case('fmodifier %s %s' % (kind, settings), lambda: modified(kind, settings))


def driven(expression, kind='SCRIPTED'):
    o, a, b = add_object('o', None), add_object('a', None), add_object('b', None)
    a.location, a.rotation_euler, b.location = (1.5, 0.3, -0.7), (0.4, 0.5, 0.6), (0.2, 2, 0.4)
    d = o.driver_add('location', 0).driver
    d.type = kind
    for name, target, path in (('x', a, 'location.x'), ('y', b, 'location.y')):
        v = d.variables.new()
        v.name = name
        v.targets[0].id, v.targets[0].data_path = target, path
    v = d.variables.new()
    v.name, v.type = 'r', 'TRANSFORMS'
    v.targets[0].id, v.targets[0].transform_type = a, 'ROT_Z'
    v = d.variables.new()
    v.name, v.type = 'far', 'LOC_DIFF'
    v.targets[0].id, v.targets[1].id = a, b
    if expression:
        d.expression = expression
    scene.frame_set(9)
    bpy.context.view_layer.update()
    lines = [number(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).location.x)]
    for x in (o, a, b):
        bpy.data.objects.remove(x)
    return lines


for e in ('x + y * 2', 'sin(x) ** 2 + cos(frame / 7)', 'x if y > 1 else -x', 'min(x, y, r) + max(1, far)',
    'pow(x, y) % 1.3', 'atan2(x, y) + degrees(r)', 'lerp(x, y, 0.3)', 'clamp(x * 3, 0, 1)', 'smoothstep(0, 2, x)',
    'noise.random() * 0 + sqrt(far)', 'floor(x) + ceil(y) + fmod(x, 0.4) + round(x)',
    'exp(-x) + log(y) + hypot(x, y) if False else exp(-x) + log(y)', 'x < y and y < 3', 'not x', 'pi + tau',
    'radians(90) * trunc(y)', '(x, y)[1]', 'self.location.y' if False else 'x // 0.7'):
    case('driver %s' % e, lambda: driven(e))
for kind in ('AVERAGE', 'SUM', 'MIN', 'MAX'):
    case('driver type %s' % kind, lambda: driven('', kind))

NEEDS_BONES = {'IK', 'SPLINE_IK', 'ARMATURE', 'POSE'}


def constrained(kind, prop=None, value=None):
    o, t, u = add_object('o', None), add_object('t', None), add_object('u', None)
    path = bpy.data.curves.new('path', 'CURVE')
    path.dimensions = '3D'
    path.use_path = True
    s = path.splines.new('NURBS')
    s.points.add(4)
    for i, p in enumerate(s.points):
        p.co = (i * 0.7, (i % 2) * 1.0, i * 0.2, 1)
    c = add_object('c', path)
    mesh = bpy.data.meshes.new('m')
    mesh.from_pydata([(-3, -3, 0.2), (3, -3, 0), (3, 3, 0.5), (-3, 3, 0.1)], [], [(0, 1, 2, 3)])
    ground = add_object('g', mesh)
    o.location, o.rotation_euler, o.scale = (0.3, 1.1, 0.8), (0.3, 0.2, 0.9), (1.1, 0.8, 1.3)
    t.location, t.rotation_euler, t.scale = (2.0, -0.6, 0.4), (0.7, -0.4, 0.2), (0.7, 1.4, 1.2)
    u.location = (0.5, 2.5, 1.5)
    k = o.constraints.new(kind)
    for p in k.bl_rna.properties:
        if p.type == 'POINTER' and p.fixed_type.identifier == 'Object' and not p.is_readonly:
            v = c if kind in ('FOLLOW_PATH', 'CLAMP_TO') else ground if kind in ('SHRINKWRAP',
                'FLOOR') else u if p.identifier == 'pole_target' else t
            setattr(k, p.identifier, v)
        elif p.type == 'BOOLEAN' and p.identifier.startswith(('use_min', 'use_max', 'use_limit',
                'use_transform_limit')):
            setattr(k, p.identifier, True)
    if kind.startswith('LIMIT_'):
        for p in k.bl_rna.properties:
            if p.type == 'FLOAT' and p.identifier.startswith('min_'):
                setattr(k, p.identifier, 0.1)
            elif p.type == 'FLOAT' and p.identifier.startswith('max_'):
                setattr(k, p.identifier, 0.5)
        if kind == 'LIMIT_DISTANCE':
            k.distance = 1.2
    if kind == 'STRETCH_TO':
        k.rest_length = 1.0
    if kind == 'TRANSFORM':
        k.from_max_x, k.to_max_x, k.from_max_y, k.to_max_y = 2, 1, 1, 3
    if kind == 'FOLLOW_PATH':
        k.offset = 30
    k.influence = 0.8
    if prop:
        setattr(k, prop, value)
    bpy.context.view_layer.update()
    lines = [' '.join(number(v) for row in o.matrix_world for v in row)]
    for x in (o, t, u, c, ground):
        bpy.data.objects.remove(x)
    return lines


for kind in [i.identifier for i in bpy.types.Constraint.bl_rna.properties['type'].enum_items]:
    if kind in NEEDS_BONES or kind in ('CAMERA_SOLVER', 'FOLLOW_TRACK', 'OBJECT_SOLVER', 'TRANSFORM_CACHE',
        'GEOMETRY_ATTRIBUTE'):
        continue
    o = add_object('probe', None)
    try:
        choices = list(enum_choices(o.constraints.new(kind), bpy.types.Constraint))
    except Exception:
        choices = []
    bpy.data.objects.remove(o)
    for prop, value in choices:
        case('constraint %s %s %s' % (kind, prop, value), lambda: constrained(kind, prop, value))


def rig(solver, stretch=0.0, spline=False):
    data = bpy.data.armatures.new('a')
    o = add_object('rig', data)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    for i in range(5):
        b = data.edit_bones.new('B%d' % i)
        b.head, b.tail = (0.03 * i, 0, i * 0.5), (0.03 * (i + 1), 0.05 * (i % 2), (i + 1) * 0.5)
        b.roll = 0.1 * i
        if i:
            b.parent = data.edit_bones['B%d' % (i - 1)]
            b.use_connect = True
    bpy.ops.object.mode_set(mode='POSE')
    goal, pole = add_object('goal', None), add_object('pole', None)
    goal.location, pole.location = (1.2, 0.4, 1.1), (0, -3, 1)
    goal.rotation_euler = (0.3, 0.1, 0.5)
    extra = []
    if spline:
        path = bpy.data.curves.new('p', 'CURVE')
        path.dimensions = '3D'
        s = path.splines.new('BEZIER')
        s.bezier_points.add(2)
        for i, p in enumerate(s.bezier_points):
            p.co = (i * 0.5, i % 2, i * 0.9)
            p.handle_left_type = p.handle_right_type = 'AUTO'
        c = add_object('c', path)
        extra.append(c)
        k = o.pose.bones['B4'].constraints.new('SPLINE_IK')
        k.target, k.chain_count = c, 4
        k.y_scale_mode = solver
    else:
        o.pose.ik_solver = solver
        k = o.pose.bones['B4'].constraints.new('IK')
        k.target, k.pole_target = goal, pole if solver == 'LEGACY' else None
        k.chain_count, k.use_rotation = 4, solver != 'LEGACY'
        for b in o.pose.bones:
            b.ik_stretch = stretch
            b.use_ik_limit_x, b.ik_min_x, b.ik_max_x = True, -1.0, 1.0
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    lines = ['%s %s' % (b.name, ' '.join(number(v) for row in b.matrix for v in row)) for b in o.pose.bones]
    for x in [o, goal, pole] + extra:
        bpy.data.objects.remove(x)
    return lines


for solver in ('LEGACY', 'ITASC'):
    for stretch in (0.0, 0.3):
        case('ik %s %s' % (solver, stretch), lambda: rig(solver, stretch))
for mode in ('NONE', 'FIT_CURVE', 'BONE_ORIGINAL'):
    case('spline ik %s' % mode, lambda: rig(mode, spline=True))


def bendy(segments, ease, handle):
    data = bpy.data.armatures.new('a')
    o = add_object('rig', data)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    for i in range(3):
        b = data.edit_bones.new('B%d' % i)
        b.head, b.tail = (0, 0.1 * i, i * 0.5), (0, 0.1 * (i + 1), (i + 1) * 0.5)
        b.bbone_segments, b.bbone_easein, b.bbone_easeout = segments, ease, ease * 0.5
        b.bbone_curveinx, b.bbone_rollout, b.bbone_scalein = 0.1, 0.3, (1.1, 0.9, 1.0)
        b.bbone_mapping_mode = handle
        if i:
            b.parent = data.edit_bones['B%d' % (i - 1)]
            b.use_connect = True
    bpy.ops.object.mode_set(mode='OBJECT')
    o.pose.bones['B1'].rotation_quaternion = (0.9, 0.3, 0.1, 0.2)
    bpy.context.view_layer.update()
    lines = []
    for b in o.pose.bones:
        for i in range(segments):
            lines.append('%s %d %s' % (b.name, i, ' '.join(number(v) for row in b.bbone_segment_matrix(i)
                        for v in row)))
    bpy.data.objects.remove(o)
    return lines


for segments in (2, 7):
    for handle in ('STRAIGHT', 'CURVED'):
        case('bbone %d %s' % (segments, handle), lambda: bendy(segments, 0.8, handle))


def shape(interpolation, relative):
    mesh = bpy.data.meshes.new('m')
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    o = add_object('o', mesh)
    for k in range(4):
        key = o.shape_key_add(name='K%d' % k, from_mix=False)
        for i, p in enumerate(key.data):
            p.co = (p.co[0] + 0.3 * k * (i % 2), p.co[1] - 0.2 * k, 0.4 * k * (i % 3))
        key.interpolation = interpolation
        key.value = 0.35 * k
    mesh.shape_keys.use_relative = relative
    if not relative:
        mesh.shape_keys.eval_time = 14
    bpy.context.view_layer.update()
    lines = geometry_lines(o)
    bpy.data.objects.remove(o)
    return lines


for interpolation in ('KEY_LINEAR', 'KEY_CARDINAL', 'KEY_CATMULL_ROM', 'KEY_BSPLINE'):
    for relative in (True, False):
        case('shape key %s %s' % (interpolation, relative), lambda: shape(interpolation, relative))


def nla(blend):
    o = add_object('o', None)
    tracks = []
    for n, (values, start) in enumerate((((0, 2, 1), 1), ((1, -1, 3), 6))):
        c = curve_of(o)
        c.keyframe_points.add(3)
        for i, v in enumerate(values):
            c.keyframe_points[i].co = (1 + i * 8, v)
        c.update()
        action, slot = o.animation_data.action, o.animation_data.action_slot
        track = o.animation_data.nla_tracks.new()
        strip = track.strips.new('s%d' % n, start, action)
        strip.action_slot = slot
        o.animation_data.action = None
        strip.blend_type = blend if n else 'REPLACE'
        strip.extrapolation, strip.scale, strip.repeat = 'HOLD', 0.8 + 0.3 * n, 1.5
        strip.blend_in, strip.blend_out = 3, 2
    lines = []
    for f in range(0, 40, 3):
        scene.frame_set(f)
        lines.append('%d %s' % (f, number(o.location.x)))
    bpy.data.objects.remove(o)
    return lines


for blend in ('REPLACE', 'ADD', 'SUBTRACT', 'MULTIPLY', 'COMBINE'):
    case('nla %s' % blend, lambda: nla(blend))


def box(name, size, at, mesh_kind='cube'):
    import bmesh
    bm = bmesh.new()
    if mesh_kind == 'cube':
        bmesh.ops.create_cube(bm, size=size)
    elif mesh_kind == 'grid':
        bmesh.ops.create_grid(bm, x_segments=10, y_segments=10, size=size)
    else:
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=size)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    o = add_object(name, mesh)
    o.location = at
    return o


def rigid(shape_kind):
    fresh()
    scene = bpy.context.scene
    objects = [box('ground', 8, (0, 0, -4))] + [box('b%d' % i, 0.8 + 0.1 * i, (0.13 * i, 0.07 * i, 1 + 1.1 * i), 'cube'
            if i % 2 else 'ico') for i in range(4)]
    for i, o in enumerate(objects):
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]):
            bpy.context.view_layer.objects.active = o
            bpy.ops.rigidbody.object_add(type='PASSIVE' if i == 0 else 'ACTIVE')
        o.rigid_body.collision_shape = shape_kind if i else 'BOX'
        o.rigid_body.friction, o.rigid_body.restitution, o.rigid_body.mass = 0.4, 0.3, 1 + i
        o.rotation_euler = (0.1 * i, 0.2 * i, 0)
    lines = []
    for f in range(1, 40):
        scene.frame_set(f)
        if f % 13 == 0:
            lines += ['%d %s %s' % (f, o.name, ' '.join(number(v) for row in o.matrix_world for v in row))
                for o in objects[1:]]
    return lines


for shape_kind in ('BOX', 'SPHERE', 'CAPSULE', 'CYLINDER', 'CONE', 'CONVEX_HULL', 'MESH'):
    case('rigid body %s' % shape_kind, lambda: rigid(shape_kind))


def simulated(kind, settings, frames=12):
    fresh()
    scene = bpy.context.scene
    ground = box('ground', 0.5, (0.1, 0.05, -0.4), 'ico')
    ground.modifiers.new('collision', 'COLLISION')
    o = box('sheet', 1, (0, 0, 0.3), 'grid')
    m = o.modifiers.new('m', kind)
    for k, v in settings.items():
        setattr(m.settings if hasattr(m, 'settings') else m, k, v)
    if kind == 'CLOTH':
        m.collision_settings.use_self_collision = settings.get('quality', 0) == 7
    lines = []
    for f in range(1, frames):
        scene.frame_set(f)
    return geometry_lines(o)


for name, kind, settings in (('cloth', 'CLOTH', {}), ('cloth quality', 'CLOTH',
        {'quality': 7, 'mass': 0.5, 'tension_stiffness': 40}),
    ('cloth pressure', 'CLOTH', {'use_pressure': True, 'uniform_pressure_force': 2}),
    ('soft body', 'SOFT_BODY', {'use_goal': False, 'friction': 2}),
    ('soft body goal', 'SOFT_BODY', {'use_goal': True, 'goal_default': 0.5})):
    case('simulated %s' % name, lambda: simulated(kind, settings))


def particles(physics, emit, frames=20):
    fresh()
    scene = bpy.context.scene
    o = box('emitter', 1, (0, 0, 1), 'ico')
    ground = box('ground', 4, (0, 0, -2.5))
    ground.modifiers.new('collision', 'COLLISION')
    m = o.modifiers.new('p', 'PARTICLE_SYSTEM')
    s = o.particle_systems[0]
    s.seed = 5
    p = s.settings
    p.count, p.frame_end, p.lifetime, p.emit_from = 200, 10, 30, emit
    p.physics_type, p.normal_factor, p.factor_random, p.brownian_factor = physics, 1.5, 0.6, 0.3
    p.use_emit_random = True
    if physics == 'NO' :
        p.type, p.hair_step = 'HAIR', 4
    wind = add_object('wind', None)
    with bpy.context.temp_override(object=wind, active_object=wind, selected_objects=[wind]):
        bpy.context.view_layer.objects.active = wind
        bpy.ops.object.forcefield_toggle()
    wind.field.type = 'WIND' if physics != 'BOIDS' else 'VORTEX'
    wind.field.strength, wind.field.noise, wind.field.seed = 3, 0.4, 7
    for f in range(1, frames):
        scene.frame_set(f)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).particle_systems[0]
    at = np.empty(len(e.particles) * 3, dtype=np.float32)
    e.particles.foreach_get('location', at)
    lines = ['%d locations %s' % (len(e.particles), numbers(at, 9))]
    at = np.empty(len(e.particles) * 4, dtype=np.float32)
    e.particles.foreach_get('rotation', at)
    lines.append('rotations %s' % numbers(at, 8))
    return lines


for physics in ('NEWTON', 'KEYED', 'BOIDS', 'NO'):  # (FLUID differs from run to run: threads)
    for emit in ('VERT', 'FACE', 'VOLUME'):
        case('particles %s %s' % (physics, emit), lambda: particles(physics, emit))
finish()
