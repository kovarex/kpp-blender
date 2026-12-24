# bmesh's operators on a cube, a grid and two crossing bodies, and the mesh tools that need no window.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import random
import bmesh
from mathutils import Matrix, Vector

fresh()


def body(kind):
    bm = bmesh.new()
    if kind == 'cube':
        bmesh.ops.create_cube(bm, size=2)
    elif kind == 'grid':
        bmesh.ops.create_grid(bm, x_segments=4, y_segments=5, size=1)
        for i, v in enumerate(bm.verts):
            v.co.z = ((i * 7) % 5) * 0.07
    elif kind == 'sphere':
        # (create_uvsphere's order of faces differs from run to run: a hash of addresses)
        from math import cos, pi, sin
        rows = [[bm.verts.new((sin(pi * i / 6) * cos(pi * j / 4), sin(pi * i / 6) * sin(pi * j / 4), cos(pi * i / 6)))
                for j in range(8)] for i in range(1, 6)]
        top, bottom = bm.verts.new((0, 0, 1)), bm.verts.new((0, 0, -1))
        uv = bm.loops.layers.uv.new('UVMap')
        for j in range(8):
            k = (j + 1) % 8
            bm.faces.new((top, rows[0][j], rows[0][k]))
            for i in range(4):
                bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][k], rows[i][k]))
            bm.faces.new((rows[4][j], bottom, rows[4][k]))
        for f in bm.faces:
            for l in f.loops:
                l[uv].uv = (l.vert.co.x * 0.5 + 0.5, l.vert.co.z * 0.5 + 0.5)
    elif kind == 'ico':
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
    bm.normal_update()
    bm.verts.index_update()
    bm.edges.index_update()
    bm.faces.index_update()
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return bm


def lines_of(bm, result=None):
    mesh = bpy.data.meshes.new('result')
    bm.normal_update()
    bm.to_mesh(mesh)
    lines = mesh_lines(mesh)
    if result:
        for k in sorted(result):
            v = result[k]
            lines.append('%s %s' % (k, len(v) if hasattr(v, '__len__') else v))
    bpy.data.meshes.remove(mesh)
    bm.free()
    return lines


half = lambda s: [x for x in s if x.index % 2 == 0]
OPERATORS = {'smooth_vert': lambda bm: dict(verts=bm.verts[:], factor=0.4, use_axis_x=True, use_axis_y=True,
        use_axis_z=True), 'smooth_laplacian_vert': lambda bm: dict(verts=bm.verts[:], lambda_factor=0.3,
        lambda_border=0.1, use_x=True, use_y=True, use_z=True, preserve_volume=True),
    'recalc_face_normals': lambda bm: dict(faces=bm.faces[:]),
    'planar_faces': lambda bm: dict(faces=bm.faces[:], iterations=5, factor=0.7),
    'region_extend': lambda bm: dict(geom=bm.faces[:1], use_contract=False, use_faces=True, use_face_step=True),
    'rotate_edges': lambda bm: dict(edges=half(bm.edges)[:3], use_ccw=False),
    'reverse_faces': lambda bm: dict(faces=half(bm.faces)),
    'bisect_edges': lambda bm: dict(edges=half(bm.edges), cuts=2),
    'mirror': lambda bm: dict(geom=bm.verts[:] + bm.edges[:] + bm.faces[:], axis='X', merge_dist=0.01,
        matrix=Matrix.Translation((0.3, 0, 0))), 'find_doubles': lambda bm: dict(verts=bm.verts[:], dist=1.1),
    'remove_doubles': lambda bm: dict(verts=bm.verts[:], dist=0.6),
    'collapse': lambda bm: dict(edges=bm.edges[:2], uvs=False),
    'pointmerge': lambda bm: dict(verts=bm.verts[:3], merge_co=(0.1, 0.2, 0.3)),
    'collapse_uvs': lambda bm: dict(edges=bm.edges[:2]), 'connect_verts': lambda bm: dict(verts=[bm.faces[0].verts[0],
            bm.faces[0].verts[2]], check_degenerate=True), 'connect_verts_concave': lambda bm: dict(faces=bm.faces[:]),
    'connect_verts_nonplanar': lambda bm: dict(faces=bm.faces[:], angle_limit=0.01),
    'connect_vert_pair': lambda bm: dict(verts=[bm.verts[0], bm.verts[len(bm.verts) - 1]]),
    'extrude_face_region': lambda bm: dict(geom=half(bm.faces)),
    'extrude_discrete_faces': lambda bm: dict(faces=half(bm.faces)),
    'extrude_edge_only': lambda bm: dict(edges=half(bm.edges)),
    'extrude_vert_indiv': lambda bm: dict(verts=half(bm.verts)), 'duplicate': lambda bm: dict(geom=half(bm.faces)),
    'split': lambda bm: dict(geom=half(bm.faces)), 'spin': lambda bm: dict(geom=bm.faces[:1], cent=(2, 0, 0),
        axis=(0, 1, 0.1), angle=1.7, steps=5, use_merge=True, use_normal_flip=False, use_duplicate=False),
    'dissolve_verts': lambda bm: dict(verts=bm.verts[3:5], use_face_split=True, use_boundary_tear=False),
    'dissolve_edges': lambda bm: dict(edges=bm.edges[2:5], use_verts=True, use_face_split=False),
    'dissolve_faces': lambda bm: dict(faces=half(bm.faces)[:2], use_verts=False),
    'dissolve_limit': lambda bm: dict(angle_limit=0.6, use_dissolve_boundaries=False, verts=bm.verts[:],
        edges=bm.edges[:]), 'dissolve_degenerate': lambda bm: dict(dist=0.4, edges=bm.edges[:]),
    'triangulate': lambda bm: dict(faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY'),
    'unsubdivide': lambda bm: dict(verts=bm.verts[:], iterations=1),
    'subdivide_edges': lambda bm: dict(edges=bm.edges[:], smooth=0.3, fractal=0.2, along_normal=0.1, cuts=2, seed=3,
        use_grid_fill=True, use_smooth_even=True), 'subdivide_edgering': lambda bm: dict(edges=bm.edges[:4], cuts=2,
        smooth=0.5, interp_mode='PATH'), 'bisect_plane': lambda bm: dict(geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        dist=0.001, plane_co=(0.1, 0.1, 0), plane_no=(0.5, 0.3, 0.8), clear_outer=True),
    'delete': lambda bm: dict(geom=bm.faces[:2], context='FACES'),
    'split_edges': lambda bm: dict(edges=bm.edges[:4], use_verts=True),
    'inset_individual': lambda bm: dict(faces=bm.faces[:], thickness=0.1, depth=0.05, use_even_offset=True),
    'inset_region': lambda bm: dict(faces=half(bm.faces), thickness=0.1, depth=-0.05, use_boundary=True,
        use_even_offset=True, use_outset=False), 'offset_edgeloops': lambda bm: dict(edges=bm.edges[:3],
        use_cap_endpoint=True), 'wireframe': lambda bm: dict(faces=bm.faces[:], thickness=0.08, offset=0.1,
        use_replace=True, use_boundary=True, use_even_offset=True, use_relative_offset=True),
    'poke': lambda bm: dict(faces=bm.faces[:], offset=0.2, center_mode='MEAN_WEIGHTED', use_relative_offset=True),
    'beautify_fill': lambda bm: dict(faces=bm.faces[:], edges=bm.edges[:], use_restrict_tag=False, method='AREA'),
    'join_triangles': lambda bm: dict(faces=bm.faces[:], cmp_seam=False, angle_face_threshold=1.5,
        angle_shape_threshold=1.5), 'convex_hull': lambda bm: dict(input=bm.verts[:], use_existing_faces=False),
    'holes_fill': lambda bm: dict(edges=bm.edges[:], sides=0),
    'face_attribute_fill': lambda bm: dict(faces=half(bm.faces), use_normals=True, use_data=True),
    'symmetrize': lambda bm: dict(input=bm.verts[:] + bm.edges[:] + bm.faces[:], direction='-X', dist=0.001),
    'solidify': lambda bm: dict(geom=bm.faces[:], thickness=0.15),
    'flip_quad_tessellation': lambda bm: dict(faces=bm.faces[:]),
    'translate': lambda bm: dict(verts=half(bm.verts), vec=(0.1, 0.2, 0.3)),
    'rotate': lambda bm: dict(verts=half(bm.verts), cent=(0, 0, 1), matrix=Matrix.Rotation(0.4, 3, 'X')),
    'scale': lambda bm: dict(verts=half(bm.verts), vec=(0.9, 1.2, 1.3)), 'create_vert': lambda bm: dict(co=(1, 2, 3)),
    'average_vert_facedata': lambda bm: dict(verts=bm.verts[:]), 'dissolve_limit all': None,}
for name, make in OPERATORS.items():
    if not make:
        continue
    for kind in ('cube', 'grid', 'sphere', 'ico'):
        def run():
            bm = body(kind)
            result = getattr(bmesh.ops, name)(bm, **make(bm))
            return lines_of(bm, result)
        case('bmesh %s %s' % (name, kind), run)

for kind in ('cube', 'grid', 'sphere', 'ico'):
    for offset_type in ('OFFSET', 'WIDTH', 'DEPTH', 'PERCENT', 'ABSOLUTE'):
        for segments in (1, 3):
            for affect in ('EDGES', 'VERTICES'):
                for profile_type, miter in (('SUPERELLIPSE', 'SHARP'), ('SUPERELLIPSE', 'ARC'),
                    ('SUPERELLIPSE', 'PATCH')):
                    def bevel():
                        bm = body(kind)
                        r = bmesh.ops.bevel(bm, geom=half(bm.edges) + bm.verts[:], offset=0.15
                            if offset_type != 'PERCENT' else 15, offset_type=offset_type, segments=segments,
                            profile=0.6, affect=affect, clamp_overlap=True, profile_type=profile_type,
                            miter_outer=miter, miter_inner='ARC' if miter == 'ARC' else 'SHARP', loop_slide=True)
                        return lines_of(bm, r)
                    case('bevel %s %s %d %s %s %s' % (kind, offset_type, segments, affect, profile_type, miter), bevel)
for method in ('BEAUTY', 'FIXED', 'ALTERNATE', 'SHORT_EDGE', 'LONG_EDGE'):
    for ngon in ('BEAUTY', 'EAR_CLIP'):
        def triangulate():
            bm = body('grid')
            bmesh.ops.dissolve_faces(bm, faces=bm.faces[:3])
            r = bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method=method, ngon_method=ngon)
            return lines_of(bm, r)
        case('triangulate %s %s' % (method, ngon), triangulate)


def active(kind='sphere'):
    bm = body(kind)
    mesh = bpy.data.meshes.new('mesh')
    bm.to_mesh(mesh)
    bm.free()
    o = add_object('object', mesh)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    return o


def editing(name, call, kind='sphere'):
    def run():
        o = active(kind)
        try:
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            call()
            bpy.ops.object.mode_set(mode='OBJECT')
            return mesh_lines(o.data)
        finally:
            if bpy.context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            bpy.data.objects.remove(o)
    case('edit %s %s' % (name, kind), run)


for kind in ('cube', 'grid', 'sphere', 'ico'):
    editing('smart_project', lambda: bpy.ops.uv.smart_project(angle_limit=1.1, island_margin=0.02), kind)
    for method in ('ANGLE_BASED', 'CONFORMAL', 'MINIMUM_STRETCH'):
        def unwrap():
            bpy.ops.mesh.edges_select_sharp(sharpness=0.5)
            bpy.ops.mesh.mark_seam(clear=False)
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.unwrap(method=method, margin=0.01)
        editing('unwrap %s' % method, unwrap, kind)
    editing('lightmap_pack', lambda: bpy.ops.uv.lightmap_pack(PREF_CONTEXT='ALL_FACES'), kind)
    editing('cube_project', lambda: bpy.ops.uv.cube_project(cube_size=1.3), kind)
    editing('sphere_project', lambda: bpy.ops.uv.sphere_project(), kind)
    editing('cylinder_project', lambda: bpy.ops.uv.cylinder_project(), kind)
    editing('vertices_smooth', lambda: bpy.ops.mesh.vertices_smooth(factor=0.4, repeat=3), kind)
    editing('vertices_smooth_laplacian', lambda: bpy.ops.mesh.vertices_smooth_laplacian(repeat=2), kind)
    editing('decimate', lambda: bpy.ops.mesh.decimate(ratio=0.4), kind)
    editing('tris_convert_to_quads', lambda: (bpy.ops.mesh.quads_convert_to_tris(),
            bpy.ops.mesh.tris_convert_to_quads()), kind)
    editing('subdivide', lambda: bpy.ops.mesh.subdivide(number_cuts=2, smoothness=0.4, fractal=0.3, seed=4), kind)
    editing('subdivision_set noise', lambda: bpy.ops.transform.vertex_random(offset=0.1, seed=5), kind)
    editing('solidify', lambda: bpy.ops.mesh.solidify(thickness=0.1), kind)
    editing('wireframe', lambda: bpy.ops.mesh.wireframe(thickness=0.05), kind)
    editing('normals average', lambda: bpy.ops.mesh.average_normals(average_type='FACE_AREA'), kind)
    editing('sort', lambda: bpy.ops.mesh.sort_elements(type='RANDOMIZE', elements={'VERT', 'EDGE', 'FACE'}, seed=3),
        kind)
    editing('symmetrize', lambda: bpy.ops.mesh.symmetrize(direction='POSITIVE_Y'), kind)
    editing('fill_holes', lambda: (bpy.ops.mesh.delete(type='ONLY_FACE') if kind == 'grid' else None,
            bpy.ops.mesh.fill_holes()), kind)
    editing('tris beauty', lambda: (bpy.ops.mesh.quads_convert_to_tris(quad_method='SHORTEST_DIAGONAL'),
            bpy.ops.mesh.beautify_fill()), kind)
for solver in ('EXACT', 'FLOAT', 'MANIFOLD'):
    for operation in ('UNION', 'DIFFERENCE', 'INTERSECT'):
        def boolean():
            o = active('cube')
            p = active('ico')
            p.location = (0.7, 0.6, 0.5)
            m = o.modifiers.new('boolean', 'BOOLEAN')
            m.object, m.solver, m.operation = p, solver, operation
            bpy.context.view_layer.update()
            lines = geometry_lines(o)
            bpy.data.objects.remove(o)
            bpy.data.objects.remove(p)
            return lines
        case('boolean %s %s' % (solver, operation), boolean)
for mode in ('QUADRIFLOW', 'VOXEL'):
    def remesh():
        o = active('ico')
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
            if mode == 'VOXEL':
                o.data.remesh_voxel_size = 0.15
                bpy.ops.object.voxel_remesh()
            else:
                bpy.ops.object.quadriflow_remesh(target_faces=120, seed=2)
        lines = mesh_lines(o.data)
        bpy.data.objects.remove(o)
        return lines
    case('remesh %s' % mode, remesh)
for seed in (0, 1, 2, 3, 7):
    for options in ({}, {'use_mesh_symmetry': False}, {'use_preserve_sharp': True}, {'use_preserve_boundary': True},
        {'smooth_normals': True}, {'target_faces': 400}):
        def remesh():
            # every edge has another length: which of several equal ones comes first is the library's own
            o = active('ico')
            random.seed(seed)
            for v in o.data.vertices:
                v.co = [c * (1 + random.random() * 0.1) for c in v.co]
            o.data.update()
            with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
                bpy.ops.object.quadriflow_remesh(**{'target_faces': 120, 'seed': seed, **options})
            lines = mesh_lines(o.data)
            bpy.data.objects.remove(o)
            return lines
        case('uneven quadriflow %d %s' % (seed, options), remesh)
finish()
