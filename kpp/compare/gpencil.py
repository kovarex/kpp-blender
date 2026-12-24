# Grease pencil: its modifiers with each of their choices, the operators of its edit mode, line art of a scene, the
# drawing as curves and meshes
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *


def filled(drawing, sizes, seed, plain=False):
    drawing.add_strokes(sizes)
    n = sum(sizes)
    at = np.empty(n * 3, dtype=np.float32)
    k = 0
    for s, size in enumerate(sizes):
        for i in range(size):
            t = i / max(1, size - 1)
            at[3 * k] = 2.0 * t - 1.0 + 0.05 * math.sin(9 * t + seed)
            at[3 * k + 1] = 0.1 * math.cos(5 * t + s + seed)
            at[3 * k + 2] = 0.45 * s - 0.8 + 0.3 * math.sin(4.2 * t + 0.7 * s + seed)
            k += 1
    drawing.attributes['position'].data.foreach_set('vector', at)
    radius = drawing.attributes.get('radius') or drawing.attributes.new('radius', 'FLOAT', 'POINT')
    radius.data.foreach_set('value', np.array([0.01 + 0.004 * (i % 7) for i in range(n)], dtype=np.float32))
    opacity = drawing.attributes.get('opacity') or drawing.attributes.new('opacity', 'FLOAT', 'POINT')
    opacity.data.foreach_set('value', np.array([0.3 + 0.1 * (i % 6) for i in range(n)], dtype=np.float32))
    cyclic = drawing.attributes.get('cyclic') or drawing.attributes.new('cyclic', 'BOOLEAN', 'CURVE')
    cyclic.data.foreach_set('value', np.array([s % 3 == 1 and not plain for s in range(len(sizes))]))
    material = drawing.attributes.get('material_index') or drawing.attributes.new('material_index', 'INT', 'CURVE')
    material.data.foreach_set('value', np.array([s % 2 for s in range(len(sizes))], dtype=np.int32))
    color = drawing.attributes.get('vertex_color') or drawing.attributes.new('vertex_color', 'FLOAT_COLOR', 'POINT')
    color.data.foreach_set('color', np.array([[(i % 5) / 5, (i % 3) / 3, 0.4, (i % 2) * 0.6] for i in range(n)],
            dtype=np.float32).ravel())
    drawing.tag_positions_changed()


def begin(plain=False):
    """Two layers with two drawings each. PLAIN: no cyclic stroke and none of one point, which fail assertions
    of Blender's own in some modifiers and operators."""
    fresh()
    gp = bpy.data.grease_pencils.new('GP')
    obj = add_object('GP', gp)
    for k in range(3):
        m = bpy.data.materials.new('M%d' % k)
        bpy.data.materials.create_gpencil_data(m)
        m.grease_pencil.color = (0.2 * k, 0.5, 0.9 - 0.3 * k, 1)
        m.grease_pencil.show_fill = k == 1
        gp.materials.append(m)
    for l in range(2):
        layer = gp.layers.new('Layer%d' % l)
        for f in (1, 6):
            filled(layer.frames.new(f).drawing, [7, 12, 3, 20, 1][:5 - l - plain], l + 0.31 * f, plain)
    names = [obj.vertex_groups.new(name=n) for n in ('group', 'other')]
    for layer in gp.layers:
        for frame in layer.frames:
            n = frame.drawing.attributes.domain_size('POINT')
            frame.drawing.set_vertex_weights('group', list(range(n)),
                [(i * 7 % 11) / 10 for i in range(n)]) if n else None
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.scene.frame_set(3)
    return obj


def original_lines(gp):
    lines = []
    for layer in gp.layers:
        lines.append('layer %s %d frames' % (layer.name, len(layer.frames)))
        for frame in layer.frames:
            d = frame.drawing
            lines.append('frame %d %d strokes %d points' % (frame.frame_number, d.attributes.domain_size('CURVE'),
                    d.attributes.domain_size('POINT')))
            lines += attributes(d, 'frame %d' % frame.frame_number)
    return lines


def helpers():
    cube_mesh = bpy.data.meshes.new('Cube')
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.9)
    bm.to_mesh(cube_mesh)
    bm.free()
    cube = add_object('Cube', cube_mesh)
    empty = add_object('Empty', None)
    empty.location = (0.3, 0.2, 0.5)
    empty.rotation_euler = (0.2, 0.5, 0.7)
    lattice_data = bpy.data.lattices.new('Lattice')
    lattice_data.points_u = lattice_data.points_v = lattice_data.points_w = 3
    for p in lattice_data.points:
        p.co_deform = p.co_deform + p.co.zxy * 0.4
    lattice = add_object('Lattice', lattice_data)
    lattice.scale = (3, 3, 3)
    armature_data = bpy.data.armatures.new('Armature')
    armature = add_object('Armature', armature_data)
    active = bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode='EDIT')
    bone = armature_data.edit_bones.new('group')
    bone.head, bone.tail = (0, 0, -1), (0, 0, 1)
    bpy.ops.object.mode_set(mode='OBJECT')
    armature.pose.bones['group'].rotation_mode = 'XYZ'
    armature.pose.bones['group'].rotation_euler = (0.4, 0.1, 0.8)
    bpy.context.view_layer.objects.active = active
    return cube, empty, lattice, armature


BASE = {p.identifier for p in bpy.types.Modifier.bl_rna.properties}


def prepared(kind, plain=False):
    obj = begin(plain)
    cube, empty, lattice, armature = helpers()
    m = obj.modifiers.new('m', kind)
    bpy.context.view_layer.update()
    if hasattr(m, 'object'):
        m.object = {'GREASE_PENCIL_LATTICE': lattice, 'GREASE_PENCIL_ARMATURE': armature}.get(kind, empty)
    if hasattr(m, 'target'):
        m.target = cube
    if hasattr(m, 'offset_object'):
        m.offset_object = empty
    if kind in ('GREASE_PENCIL_VERTEX_WEIGHT_PROXIMITY', 'GREASE_PENCIL_VERTEX_WEIGHT_ANGLE'):
        m.target_vertex_group = 'other'
    if kind == 'GREASE_PENCIL_ARMATURE':
        m.use_vertex_groups = True
    if kind == 'GREASE_PENCIL_HOOK':
        m.falloff_radius = 1.5
    return obj, m


def modified(kind, prop, value):
    obj, m = prepared(kind, kind in ('GREASE_PENCIL_LENGTH', 'GREASE_PENCIL_TEXTURE') or value == 'MERGE')
    if prop:
        setattr(m, prop, value)
    return geometry_lines(obj)


def choices(m):
    yield None, None
    for p in m.bl_rna.properties:
        i = p.identifier
        if i in BASE or p.is_readonly or p.is_hidden:
            continue
        if p.type == 'ENUM' and not p.is_enum_flag:
            for v in [e.identifier for e in p.enum_items][:20]:
                if v != getattr(m, i):
                    yield i, v
        elif p.type == 'BOOLEAN' and not p.is_array:
            yield i, not getattr(m, i)
        elif p.type == 'FLOAT' and not p.is_array:
            for v in (0.35, 1.8):
                yield i, max(p.hard_min, min(p.hard_max, v))
        elif p.type == 'INT' and not p.is_array:
            yield i, max(p.hard_min, min(p.hard_max, 3))
        elif p.type == 'FLOAT' and p.is_array:
            yield i, tuple(0.3 + 0.2 * k for k in range(p.array_length))
        elif p.type == 'STRING' and i == 'vertex_group_name':
            yield i, 'group'


KINDS_OF = [i.identifier for i in bpy.types.Modifier.bl_rna.properties['type'].enum_items
    if i.identifier.startswith('GREASE')]
for kind in KINDS_OF:
    fresh()
    # (without strokes: nothing to compute outside a case)
    m = add_object('GP', bpy.data.grease_pencils.new('GP')).modifiers.new('m', kind)
    for prop, value in list(choices(m)):
        case('modifier %s %s %s' % (kind, prop, value), lambda: modified(kind, prop, value))


def lineart(prop, value):
    fresh()
    import bmesh
    cube, empty, lattice, armature = helpers()
    cone_mesh = bpy.data.meshes.new('Cone')
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=0.8, radius2=0.1, depth=2.2)
    bm.to_mesh(cone_mesh)
    bm.free()
    cone = add_object('Cone', cone_mesh)
    cone.location = (1.1, -0.4, 0.2)
    lattice.hide_render = lattice.hide_viewport = True
    for e in cone_mesh.edges:
        e.use_edge_sharp = e.index % 3 == 0
    for k, o in enumerate((cube, cone)):
        for j in range(2):
            m = bpy.data.materials.new('S%d%d' % (k, j))
            o.data.materials.append(m)
        for f in o.data.polygons:
            f.material_index = f.index % 2
    light = add_object('Light', bpy.data.lights.new('Light', 'SUN'))
    light.rotation_euler = (0.7, 0.3, 0.2)
    camera = add_object('Camera', bpy.data.cameras.new('Camera'))
    camera.location = (3.5, -5, 3)
    camera.rotation_euler = (1.15, 0, 0.6)
    bpy.context.scene.camera = camera
    gp = bpy.data.grease_pencils.new('GP')
    obj = add_object('GP', gp)
    gp.layers.new('Lines').frames.new(1)
    gp.materials.append(bpy.data.materials.new('Line'))
    bpy.data.materials.create_gpencil_data(gp.materials[0])
    m = obj.modifiers.new('m', 'LINEART')
    m.source_type = 'SCENE'
    m.target_layer = 'Lines'
    m.target_material = gp.materials[0]
    m.light_contour_object = light
    if prop:
        setattr(m, prop, value)
    return geometry_lines(obj)


fresh()
probe = add_object('GP', bpy.data.grease_pencils.new('GP')).modifiers.new('m', 'LINEART')
for prop, value in list(choices(probe)):
    if prop not in ('source_type',):
        case('lineart %s %s' % (prop, value), lambda: lineart(prop, value))


# What an operator leaves as the memory was (zeros in the converted program, whose new objects are zero where nothing
# initializes them): the handles of the strokes between two frames, and the mask of a stroke of one point
NEVER_SET = {'interpolate_sequence': ' handle_', 'select_less': ' .selection ', 'select_more': ' .selection '}


def operated(name, settings_, mode, select):
    obj = begin(name == 'stroke_merge_by_distance' or settings_.get('mode') == 'MERGE')
    gp = obj.data
    gp.layers.active = gp.layers[0]
    bpy.ops.object.mode_set(mode=mode)
    window = bpy.context.window_manager.windows[0]
    area = window.screen.areas[0]
    area.type = 'VIEW_3D'
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=window, area=area, region=region):
        if mode == 'EDIT':
            bpy.ops.grease_pencil.set_selection_mode(mode='POINT')
            bpy.ops.grease_pencil.select_all(action='SELECT' if select == 'all' else 'DESELECT')
            if select != 'all':
                for layer in gp.layers:
                    for frame in layer.frames:
                        d = frame.drawing
                        n = d.attributes.domain_size('POINT')
                        a = d.attributes.get('.selection') or d.attributes.new('.selection', 'BOOLEAN', 'POINT')
                        if a.domain == 'POINT':
                            a.data.foreach_set('value', np.array([i % 5 in (1, 2, 3) for i in range(n)]))
        r = getattr(bpy.ops.grease_pencil, name)(**settings_)
    bpy.ops.object.mode_set(mode='OBJECT')
    lines = ['returned %s' % ' '.join(sorted(r))]
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if o.type == 'GREASEPENCIL':
            lines += [o.name] + original_lines(o.data)
    return [line for line in lines if name not in NEVER_SET or NEVER_SET[name] not in line]


LEFT_OUT = {'brush_stroke', 'bake_grease_pencil_animation', 'erase_box', 'erase_lasso', 'fill', 'interpolate',
    'paintmode_toggle', 'pen', 'primitive_arc', 'primitive_box', 'primitive_circle', 'primitive_curve',
    'primitive_line', 'primitive_polyline', 'sculpt_paint', 'sculptmode_toggle', 'select_linked_pick',
    'snap_cursor_to_selected', 'stroke_carver', 'stroke_trim', 'texture_gradient', 'trace_image', 'vertex_brush_stroke',
    'vertexmode_toggle', 'weight_brush_stroke', 'weight_sample', 'weight_toggle_direction', 'weightmode_toggle',
    'extrude_move', 'duplicate_move', 'relative_layer_mask_add'}


def variations(op):
    yield {}
    for p in op.get_rna_type().properties:
        i = p.identifier
        if i == 'rna_type':
            continue
        if p.type == 'ENUM' and not p.is_enum_flag:
            for v in [e.identifier for e in p.enum_items][:12]:
                if v != p.default:
                    yield {i: v}
        elif p.type == 'BOOLEAN' and not p.is_array:
            yield {i: not p.default}
        elif p.type == 'INT' and not p.is_array:
            v = max(p.hard_min, min(p.hard_max, 3))
            if v != p.default:
                yield {i: v}
        elif p.type == 'FLOAT' and not p.is_array:
            v = max(p.hard_min, min(p.hard_max, 0.35))
            if v != p.default:
                yield {i: v}


for name in sorted(dir(bpy.ops.grease_pencil)):
    if name in LEFT_OUT or name.startswith('_'):
        continue
    mode = 'VERTEX_GREASE_PENCIL' if name.startswith('vertex_color') else 'WEIGHT_GREASE_PENCIL' if name.startswith(
        ('weight', 'vertex_group')) else 'EDIT'
    for select in ('all', 'some'):
        for settings_ in variations(getattr(bpy.ops.grease_pencil, name)):
            case('operator %s %s %s' % (name, select, sorted(settings_.items())),
                lambda: operated(name, settings_, mode, select))


def converted(target, back):
    obj = begin()
    bpy.ops.object.convert(target=target)
    o = bpy.context.view_layer.objects.active
    lines = ['%s %s' % (o.name, o.type)]
    if back:
        bpy.ops.object.convert(target=back)
        o = bpy.context.view_layer.objects.active
        lines.append('%s %s' % (o.name, o.type))
    return lines + geometry_lines(o)


for target, back in (('CURVES', None), ('CURVE', None), ('MESH', None), ('CURVES', 'GREASEPENCIL'),
    ('CURVE', 'GREASEPENCIL'), ('CURVES', 'MESH'), ('CURVE', 'MESH')):
    case('converted %s %s' % (target, back), lambda: converted(target, back))
finish()
