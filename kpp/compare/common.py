# Shared by the wide comparisons: each case writes lines `NAME<tab>TEXT` to the file named first after `--`; the cases
# that the file names already (an earlier run's, one that crashed) are passed over, and the one that runs is in
# FILE.now. After FILE come parts of the names of the cases to run, or @NAMES, a file of whole names.
import hashlib, os, struct, sys, traceback
import bpy
import numpy as np

arguments = sys.argv[sys.argv.index('--') + 1:]
path = arguments[0]
only, named = arguments[1:], None
if only and only[0].startswith('@'):
    with open(only[0][1:], errors='replace') as f:
        only, named = [], set(f.read().split('\n'))
known = set()
if os.path.exists(path):
    with open(path, errors='replace') as f:
        known = {line.split('\t', 1)[0] for line in f if '\t' in line}
out = open(path, 'a', buffering=1)


def number(x):
    return '%.9g' % x


SHOWN = int(os.environ.get('WIDE_SHOWN', '6'))


def numbers(array, shown=SHOWN):
    """An array's size, a hash of its bytes and its first values (WIDE_SHOWN of them, where that is more)."""
    shown = max(shown, SHOWN) if SHOWN > 6 else shown
    array = np.ascontiguousarray(array)
    if array.dtype.kind == 'f':
        array = array + 0.0  # (no -0)
        array[np.isnan(array)] = np.nan
    digest = hashlib.md5(array.tobytes()).hexdigest()[:12]
    first = ' '.join(number(v) if array.dtype.kind == 'f' else str(v) for v in array.ravel()[:shown])
    total = '' if array.dtype.kind not in 'fiub' else ' sum %.6g' % np.abs(np.nan_to_num(array.astype(np.float64),
            nan=0.0, posinf=0.0, neginf=0.0)).sum()
    return '%d %s [%s]%s' % (array.size, digest, first, total)


def case(name, function):
    name = name.replace('\t', ' ').replace('\n', ' ')
    if name in known or (only and not any(o in name for o in only)) or (named is not None and name not in named):
        return
    with open(path + '.now', 'w') as f:
        f.write(name)
    try:
        lines = list(function() or ['-'])
    except Exception as e:
        # (a traceback names the program's own scripts, which lie elsewhere in each)
        text = str(e).replace(bpy.utils.system_resource('SCRIPTS') or '\0', 'SCRIPTS').replace('\n', ' ')
        lines = ['EXCEPTION %s: %s' % (type(e).__name__, text[:300])]
        if os.environ.get('WIDE_TRACE'):
            traceback.print_exc()
    known.add(name)
    out.write(''.join('%s\t%s\n' % (name, line) for line in lines))


def finish():
    if os.path.exists(path + '.now'):
        os.remove(path + '.now')
    out.close()
    print('WIDE DONE', len(known))


KINDS = {'FLOAT': ('value', 1, 'f'), 'INT': ('value', 1, 'i'), 'BOOLEAN': ('value', 1, '?'), 'INT8': ('value', 1, 'i'),
    'FLOAT_VECTOR': ('vector', 3, 'f'), 'FLOAT_COLOR': ('color', 4, 'f'), 'BYTE_COLOR': ('color', 4, 'f'),
    'FLOAT2': ('vector', 2, 'f'), 'INT32_2D': ('value', 2, 'i'), 'INT16_2D': ('value', 2, 'i'),
    'QUATERNION': ('value', 4, 'f'), 'FLOAT4X4': ('value', 16, 'f'),}


def attributes(owner, label):
    lines = []
    for a in sorted(owner.attributes, key=lambda a: a.name):
        if a.data_type == 'STRING':
            lines.append('%s %s %s STRING %d' % (label, a.name, a.domain, len(a.data)))
            continue
        field, width, kind = KINDS[a.data_type]
        n = len(a.data)
        array = np.empty(n * width, dtype=np.float32 if kind == 'f' else np.int32 if kind == 'i' else np.bool_)
        if n:
            a.data.foreach_get(field, array)
        lines.append('%s %s %s %s %s' % (label, a.name, a.domain, a.data_type, numbers(array)))
    return lines


def mesh_lines(mesh, label='mesh'):
    lines = ['%s %d vertices %d edges %d faces %d corners' % (label, len(mesh.vertices), len(mesh.edges),
            len(mesh.polygons), len(mesh.loops))]
    lines += attributes(mesh, label)
    starts = np.empty(len(mesh.polygons), dtype=np.int32)
    if len(starts):
        mesh.polygons.foreach_get('loop_start', starts)
    lines.append('%s starts %s' % (label, numbers(starts)))
    if len(mesh.loops):
        normals = np.empty(len(mesh.loops) * 3, dtype=np.float32)
        mesh.corner_normals.foreach_get('vector', normals)
        lines.append('%s normals %s' % (label, numbers(normals)))
    return lines


def curves_lines(curves, label='curves'):
    return ['%s %d curves %d points' % (label, len(curves.curves), len(curves.points))] + attributes(curves, label)


def geometry_lines(obj):
    """All that the evaluated geometry of an object holds."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    geometry = obj.evaluated_get(depsgraph).evaluated_geometry()
    lines = []
    if geometry.mesh:
        lines += mesh_lines(geometry.mesh)
    if geometry.curves:
        lines += curves_lines(geometry.curves)
    if geometry.pointcloud:
        lines += ['points %d' % len(geometry.pointcloud.points)] + attributes(geometry.pointcloud, 'points')
    if geometry.grease_pencil:
        lines += ['grease pencil %d layers' % len(geometry.grease_pencil.layers)]
        for layer in geometry.grease_pencil.layers:
            for frame in layer.frames:
                lines += curves_lines(frame.drawing, 'strokes') if hasattr(frame.drawing,
                    'curves') else attributes(frame.drawing, 'strokes')
    instances = geometry.instances_pointcloud()
    if instances:
        lines += ['instances %d' % len(instances.points)] + attributes(instances, 'instances')
    return lines


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_object(name, data):
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def enum_choices(node, base, limit=60):
    """The node's own enumerations and booleans: (property, value) one at a time, and first none."""
    yield None, None
    inherited = set(base.bl_rna.properties.keys())
    for p in node.bl_rna.properties:
        if p.identifier in inherited or p.is_readonly or p.identifier.startswith('active_') or p.identifier in (
            'show_expanded',):
            continue
        if p.type == 'ENUM' and not p.is_enum_flag:
            now = getattr(node, p.identifier)
            values = [i.identifier for i in p.enum_items] or []
            for v in values[:limit]:
                if v != now:
                    yield p.identifier, v
        elif p.type == 'BOOLEAN' and not p.is_array:
            yield p.identifier, not getattr(node, p.identifier)
