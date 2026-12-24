# mathutils: vectors, matrices, quaternions, geometry, noise, k-d trees, BVH trees; then numbers written and read by
# RNA.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import mathutils
from mathutils import Color, Euler, Matrix, Quaternion, Vector, bvhtree, geometry, interpolate, kdtree, noise
import random


def flat(x):
    if isinstance(x, (int, str, bool)) or x is None:
        return str(x)
    if isinstance(x, float):
        return number(x)
    if isinstance(x, bpy.types.bpy_struct):
        return x.bl_rna.identifier
    return '(' + ' '.join(flat(v) for v in x) + ')'


r = random.Random(3)
noise.seed_set(42)  # (else the time)
vectors = [Vector([r.uniform(-3, 3) for _ in range(3)]) for _ in range(12)]
flats = [Vector([r.uniform(-3, 3) for _ in range(2)]) for _ in range(40)]
matrices = [Matrix.LocRotScale(vectors[i], Euler(vectors[i + 1]), Vector((0.5 + i * 0.2, 1.1, 0.8))) for i in range(5)]
quaternions = [Quaternion([r.uniform(-1, 1) for _ in range(4)]).normalized() for _ in range(6)]
for i, (a, b) in enumerate(zip(vectors, vectors[1:])):
    case('vector %d' % i, lambda: [flat(x) for x in (a.cross(b), a.dot(b), a.length, a.normalized(), a.angle(b),
                a.lerp(b, 0.3), a.slerp(b, 0.4), a.project(b), a.reflect(b.normalized()), a.rotation_difference(b),
                a.to_track_quat('X', 'Z'), a.orthogonal(), a @ matrices[0].to_3x3(), a.xy.angle_signed(b.xy), a.zxy,
                a.to_tuple(2))])
for i, m in enumerate(matrices):
    case('matrix %d' % i, lambda: [flat(x) for x in (m.inverted(), m.inverted_safe(), m.adjugated(), m.determinant(),
                m.decompose(), m.to_euler('XZY'), m.to_quaternion(), m.to_scale(), m.normalized(),
                m.lerp(matrices[(i + 1) % 5], 0.3), m.transposed(), m.median_scale, m.is_negative, m.is_orthogonal,
                m @ m, m.to_3x3().inverted(), (m + m) * 0.3)])
for i, (p, q) in enumerate(zip(quaternions, quaternions[1:])):
    case('quaternion %d' % i, lambda: [flat(x) for x in (p.slerp(q, 0.3), p.to_euler('ZYX'), p.to_matrix(),
                p.to_axis_angle(), p.to_exponential_map(), p.to_swing_twist('Y'), p.rotation_difference(q), p @ q,
                p.inverted(), p.dot(q), p.make_compatible(q))])
for order in ('XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX'):
    case('euler %s' % order, lambda: [flat(x) for x in (Euler((0.4, 1.2, -2.3), order).to_matrix(),
                Euler((0.4, 1.2, -2.3), order).to_quaternion(), matrices[1].to_euler(order, Euler((3, 3, 3), order)))])
for i in range(6):
    c = Color((r.random(), r.random(), r.random()))
    case('color %d' % i, lambda: [flat(x) for x in (c.hsv, c.from_scene_linear_to_srgb(), c.from_srgb_to_scene_linear(),
                c.from_scene_linear_to_xyz_d65(), c.from_scene_linear_to_aces(), c.from_scene_linear_to_rec2020()
                if hasattr(c, 'from_scene_linear_to_rec2020') else 0)])
case('tessellate', lambda: [flat(geometry.tessellate_polygon(
                [[Vector((0, 0, 0)), Vector((3, 0, 0)), Vector((3, 3, 0)), Vector((1.5, 1, 0)), Vector((0, 3, 0))],
                [Vector((1, 0.3, 0)), Vector((1.4, 0.3, 0)), Vector((1.2, 0.6, 0))]]))])
for kind in range(5):
    case('delaunay %d' % kind, lambda: [flat(x) for x in geometry.delaunay_2d_cdt(flats, [(0, 1), (2, 3), (4, 9)],
                [(5, 6, 7), (10, 11, 12, 13)], kind, 1e-5)])
case('hull', lambda: [flat(geometry.convex_hull_2d(flats)), flat(geometry.box_fit_2d(flats)),
        flat(geometry.box_pack_2d([[0, 0, 1 + i * 0.3, 2 - i * 0.1, i] for i in range(7)]))])
case('area', lambda: [flat(geometry.area_tri(*vectors[:3])), flat(geometry.normal(vectors[:5])),
        flat(geometry.barycentric_transform(vectors[0], *vectors[1:7])),
        flat(geometry.intersect_line_line(*vectors[:4])), flat(geometry.intersect_line_plane(*vectors[:4])),
        flat(geometry.intersect_line_sphere(vectors[0], vectors[1], vectors[2], 3)),
        flat(geometry.intersect_plane_plane(*vectors[:4])), flat(geometry.intersect_point_line(*vectors[:3])),
        flat(geometry.intersect_point_tri(*vectors[:4])), flat(geometry.intersect_ray_tri(*vectors[:5], False)),
        flat(geometry.interpolate_bezier(*vectors[:4], 9)), flat(geometry.distance_point_to_plane(*vectors[:3])),
        flat(geometry.volume_tetrahedron(*vectors[:4])), flat(
            geometry.intersect_tri_tri_2d(*[v.xy for v in vectors[:6]])),
        flat(geometry.closest_point_on_tri(*vectors[:4])), flat(
            geometry.points_in_planes([Vector((1, 0, 0, -1)), Vector((-1, 0, 0, -1)), Vector((0, 1, 0, -1)),
                Vector((0, -1, 0, -1)), Vector((0, 0, 1, -1)), Vector((0, 0, -1, -1))]))])
case('poly weights', lambda: [flat(interpolate.poly_3d_calc(vectors[:5], vectors[6]))])
for basis in ('BLENDER', 'PERLIN_ORIGINAL', 'PERLIN_NEW', 'VORONOI_F1', 'VORONOI_F2', 'VORONOI_F3', 'VORONOI_F4',
    'VORONOI_F2F1', 'VORONOI_CRACKLE', 'CELLNOISE'):
    case('noise %s' % basis, lambda: [flat(x) for v in vectors[:6]
            for x in (noise.noise(v, noise_basis=basis), noise.noise_vector(v, noise_basis=basis),
                noise.turbulence(v, 4, True, noise_basis=basis),
                noise.turbulence_vector(v, 3, False, noise_basis=basis),
                noise.fractal(v, 0.7, 2.1, 5, noise_basis=basis),
                noise.multi_fractal(v, 0.7, 2.1, 5, noise_basis=basis),
                noise.hetero_terrain(v, 0.7, 2.1, 5, 0.4, noise_basis=basis),
                noise.hybrid_multi_fractal(v, 0.7, 2.1, 5, 0.4, 1.2, noise_basis=basis),
                noise.ridged_multi_fractal(v, 0.7, 2.1, 5, 0.4, 1.2, noise_basis=basis),
                noise.variable_lacunarity(v, 0.6, noise_type1=basis, noise_type2='BLENDER'))])
for metric in ('DISTANCE', 'DISTANCE_SQUARED', 'MANHATTAN', 'CHEBYCHEV', 'MINKOVSKY', 'MINKOVSKY_HALF',
    'MINKOVSKY_FOUR'):
    case('voronoi %s' % metric, lambda: [flat(noise.voronoi(v, distance_metric=metric, exponent=1.7))
            for v in vectors[:5]])


def random_numbers():
    noise.seed_set(42)
    return [flat([noise.random() for _ in range(20)]), flat([noise.random_unit_vector() for _ in range(5)]),
        flat([noise.random_vector() for _ in range(5)]), flat(noise.cell(vectors[0])),
        flat(noise.cell_vector(vectors[1]))]


case('noise random', random_numbers)


def tree():
    t = kdtree.KDTree(500)
    points = [Vector([r2.uniform(-1, 1) for _ in range(3)]) for r2 in [random.Random(8)] for _ in range(500)]
    for i, p in enumerate(points):
        t.insert(p, i)
    t.balance()
    return [flat(t.find(v * 0.3)) for v in vectors] + [flat(t.find_n(v * 0.2, 7))
        for v in vectors] + [flat(t.find_range(v * 0.3, 0.25)) for v in vectors]


case('kdtree', tree)


def bvh():
    q = random.Random(4)
    points = [Vector([q.uniform(-1, 1) for _ in range(3)]) for _ in range(90)]
    t = bvhtree.BVHTree.FromPolygons(points, [(i, i + 1, i + 2) for i in range(0, 90, 3)], epsilon=0.001)
    u = bvhtree.BVHTree.FromPolygons([p * 0.8 for p in points], [(i, i + 1, i + 2) for i in range(0, 90, 3)])
    return [flat(t.ray_cast(v, -v)) for v in vectors] + [flat(t.find_nearest(v))
        for v in vectors] + [flat(t.find_nearest_range(v * 0.2, 0.6)) for v in vectors] + [flat(sorted(t.overlap(u)))]


case('bvhtree', bvh)

fresh()
import bpy.utils.units as units
for system in ('METRIC', 'IMPERIAL'):
    for category in ('LENGTH', 'AREA', 'VOLUME', 'MASS', 'ROTATION', 'TIME', 'VELOCITY', 'ACCELERATION', 'POWER',
        'TEMPERATURE'):
        case('units %s %s' % (system, category), lambda: [units.to_string(system, category, x, precision=5,
                    split_unit=s, compatible_unit=c) for x in (0.0123, 1.5, 1234.567, -3.2e6, 1e-7)
                for s in (False, True) for c in (False, True)] + [number(units.to_value(system, category, t))
                for t in ('1.5', "3' 4\"" if category == 'LENGTH' else '2*3', '12cm + 1m' if category == 'LENGTH'
                    else '7')])


def defaults():
    """Every property of every type: its default and its limits."""
    lines = []
    for name in sorted(dir(bpy.types)):
        t = getattr(bpy.types, name)
        rna = getattr(t, 'bl_rna', None)
        if rna is None or name.startswith(('WM_', 'VIEW3D_', 'NODE_', 'IMAGE_')):
            continue
        texts = []
        for p in rna.properties:
            d = [p.identifier, p.type, p.subtype]
            if p.type in ('INT', 'FLOAT'):
                d += [list(p.default_array) if p.is_array else p.default, p.hard_min, p.hard_max, p.soft_min,
                    p.soft_max, p.step, p.precision if p.type == 'FLOAT' else 0]
            elif p.type == 'BOOLEAN':
                d += [list(p.default_array) if p.is_array else p.default]
            elif p.type == 'STRING':
                d += [p.default, p.length_max]
            elif p.type == 'ENUM':
                d += [sorted(p.default_flag) if p.is_enum_flag else p.default,
                    [(i.identifier, i.value, i.name, i.icon) for i in p.enum_items]]
            texts.append(repr(d))
        import hashlib
        lines.append('%s %d %s' % (name, len(texts), hashlib.md5('\n'.join(texts).encode()).hexdigest()[:12]))
    return lines


case('rna defaults', defaults)
finish()
