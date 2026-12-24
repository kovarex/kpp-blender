# The operators of the edit mode and of the UV editor: each on meshes with a part selected, with each choice of its own
# properties
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import bmesh


def height(x, y):
    return 0.3 * math.sin(2.1 * x + 0.3) * math.cos(1.7 * y - 0.2) + 0.05 * x * y


def finished(bm, obj, name):
    uv = bm.loops.layers.uv.new('UVMap')
    color = bm.loops.layers.float_color.new('Color')
    crease = bm.edges.layers.float.new('crease_edge')
    group = bm.verts.layers.deform.new()
    for f in bm.faces:
        f.material_index = f.index % 3
        f.smooth = f.index % 2 == 0
        for l in f.loops:
            l[uv].uv = (l.vert.co.x * 0.21 + 0.5 + 0.03 * l.vert.co.z, l.vert.co.y * 0.19 + 0.5)
            l[color] = (abs(l.vert.co.x) % 1, abs(l.vert.co.y) % 1, 0.25, 1)
    for e in bm.edges:
        e[crease] = (e.index % 5) / 5
        e.seam = e.index % 7 == 0
        e.smooth = e.index % 6 != 0
    for v in bm.verts:
        v[group][0] = (v.index % 4) / 4


def grid(select):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=6, y_segments=5, size=1.5)
    for v in bm.verts:
        v.co.z = height(v.co.x, v.co.y)
    return bm, select


def cube(select):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
    for v in bm.verts:
        v.co.x += 0.13 * v.co.y * v.co.z
        v.co.z += 0.07 * v.co.x
    return bm, select


def rings(select):
    bm = bmesh.new()
    for k, n in enumerate((8, 11)):
        circle = bmesh.ops.create_circle(bm, segments=n, radius=1.0 + 0.3 * k, cap_ends=False)
        for v in circle['verts']:
            v.co.z = 1.5 * k + 0.1 * v.co.x
    return bm, select


def cone(select):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=9, radius1=1.2, radius2=0.4, depth=2.0)
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.8)
    for v in bm.verts:
        v.co.x += 0.4 * v.co.z
    return bm, select


BASES = {
    'grid faces': lambda: grid(('FACE', lambda c: c.x > -0.4 and c.x < 0.9 and c.y > -0.8)),
    'grid edges': lambda: grid(('EDGE', lambda c: abs(c.x + 0.3) < 0.02)),
    'grid verts': lambda: grid(('VERT', lambda c: c.x + c.y > 0.9)),
    'cube faces': lambda: cube(('FACE', lambda c: c.z > 0.5 and c.x > -0.5)),
    'cube all': lambda: cube(('FACE', lambda c: True)),
    'rings': lambda: rings(('EDGE', lambda c: True)),
    'cone all': lambda: cone(('FACE', lambda c: True)),
}


def begin(base):
    fresh()
    for k in range(3):
        bpy.data.materials.new('M%d' % k)
    mesh = bpy.data.meshes.new('Mesh')
    obj = add_object('Object', mesh)
    for m in bpy.data.materials:
        mesh.materials.append(m)
    obj.vertex_groups.new(name='Group')
    bm, (mode, chosen) = BASES[base]()
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    bm.verts.index_update(); bm.edges.index_update(); bm.faces.index_update()
    finished(bm, obj, base)
    for v in bm.verts: v.select = False
    for e in bm.edges: e.select = False
    for f in bm.faces: f.select = False
    if mode == 'FACE':
        for f in bm.faces:
            if chosen(f.calc_center_median()): f.select_set(True)
    elif mode == 'EDGE':
        for e in bm.edges:
            if chosen((e.verts[0].co + e.verts[1].co) / 2) and (base == 'rings'
                or abs(e.verts[0].co.x - e.verts[1].co.x) < 0.02): e.select_set(True)
    else:
        for v in bm.verts:
            if chosen(v.co): v.select_set(True)
    bm.to_mesh(mesh)
    bm.free()
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.scene.tool_settings.mesh_select_mode = (mode == 'VERT', mode == 'EDGE', mode == 'FACE')
    bpy.ops.object.mode_set(mode='EDIT')
    return obj


def end(obj):
    lines = []
    if obj.mode == 'EDIT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if o.type == 'MESH':
            lines += mesh_lines(o.data, o.name)
    return lines


def called(kind, name, base, settings, space=None):
    obj = begin(base)
    op = getattr(getattr(bpy.ops, kind), name)
    r = set()
    if space:
        window = bpy.context.window_manager.windows[0] if len(bpy.context.window_manager.windows) else None
        if window is None:
            return ['no window']
        area = window.screen.areas[0]
        area.type = 'IMAGE_EDITOR'
        area.ui_type = 'UV'
        region = next(r for r in area.regions if r.type == 'WINDOW')
        bpy.ops.object.mode_set(mode='OBJECT'); bpy.ops.object.mode_set(mode='EDIT')
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.uv.select_all(action='SELECT')
            r = op(**settings)
    else:
        r = op(**settings)
    return ['returned %s' % ' '.join(sorted(r))] + end(obj)


LEFT_OUT = {'knife_tool', 'knife_project', 'loopcut', 'loopcut_slide', 'polybuild_face_at_cursor_move',
    'dupli_extrude_cursor', 'rip', 'rip_edge', 'rip_move', 'rip_edge_move', 'bisect', 'customdata_mask_clear',
    'customdata_skin_add', 'extrude_manifold', 'primitive_monkey_add'}


def variations(op, limit=12):
    """The settings one property at a time, and first none."""
    yield {}
    for p in op.get_rna_type().properties:
        i = p.identifier
        if i == 'rna_type' or p.is_hidden and i != 'type':
            continue
        if p.type == 'ENUM' and not p.is_enum_flag:
            for v in [e.identifier for e in p.enum_items][:limit]:
                if v != p.default:
                    yield {i: v}
        elif p.type == 'BOOLEAN' and not p.is_array:
            yield {i: not p.default}
        elif p.type == 'INT' and not p.is_array:
            for v in {max(p.hard_min, min(p.hard_max, p.default + 1)), max(p.hard_min, min(p.hard_max, 3))}:
                if v != p.default:
                    yield {i: v}
        elif p.type == 'FLOAT' and not p.is_array:
            for v in (0.35, -0.2):
                v = max(p.hard_min, min(p.hard_max, v))
                if v != p.default:
                    yield {i: v}


def text(settings):
    return ' '.join('%s=%s' % (k, v if not isinstance(v, float) else '%g' % v) for k, v in settings.items())


for name in sorted(dir(bpy.ops.mesh)):
    if name in LEFT_OUT or name.startswith('primitive_') or name.startswith('_'):
        continue
    op = getattr(bpy.ops.mesh, name)
    try:
        choices = list(variations(op))
    except Exception:
        continue
    for base in BASES:
        for settings in choices:
            case('mesh.%s | %s | %s' % (name, base, text(settings)), lambda: called('mesh', name, base, settings))
for name in sorted(n for n in dir(bpy.ops.mesh) if n.startswith('primitive_') and n not in LEFT_OUT):
    for settings in variations(getattr(bpy.ops.mesh, name)):
        case('mesh.%s | %s' % (name, text(settings)), lambda: called('mesh', name, 'grid faces', settings))
for name in ('smart_project', 'unwrap', 'cube_project', 'cylinder_project', 'sphere_project', 'lightmap_pack', 'reset',
    'project_from_view', 'follow_active_quads'):
    for base in ('grid faces', 'cube all', 'cone all', 'cube faces'):
        for settings in variations(getattr(bpy.ops.uv, name)):
            case('uv.%s | %s | %s' % (name, base, text(settings)), lambda: called('uv', name, base, settings))
for name in ('average_islands_scale', 'pack_islands', 'minimize_stretch', 'align', 'align_rotation', 'arrange_islands',
    'copy_mirrored_faces', 'randomize_uv_transform', 'remove_doubles', 'seams_from_islands', 'select_overlap',
    'select_split', 'snap_selected', 'stitch', 'weld', 'pin', 'mark_seam', 'custom_region_set', 'move_on_axis',
    'unwrap'):
    if not hasattr(bpy.ops.uv, name):
        continue
    for base in ('cube all', 'cone all'):
        try:
            choices = list(variations(getattr(bpy.ops.uv, name)))
        except Exception:
            continue
        for settings in choices:
            if name == 'pack_islands' and base == 'cone all' and settings.get('margin_method') == 'FRACTION':
                continue  # (half a minute in a debug build)
            case('uv editor %s | %s | %s' % (name, base, text(settings)),
                lambda: called('uv', name, base, settings, True))
finish()
