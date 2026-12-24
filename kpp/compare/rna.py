# All data of Blender read through RNA, for the areas that compare it (blends.py, allops.py): a line per data block with
# a hash of all its properties; with WIDE_SHOWN=9 the properties themselves
import os
from common import *


SKIP = {'rna_type', 'session_uid', 'preview', 'original', 'library', 'is_evaluated', 'asset_data', 'users', 'bl_rna',
    'library_weak_reference', 'override_library', 'icon', 'icon_id', 'is_dirty', 'has_data', 'use_fake_user', 'id_data',
    'icons_pixels', 'image_pixels', 'image_pixels_float', 'icon_pixels', 'icon_pixels_float', 'tag', 'filepath_raw',
    'bindcode', 'pixels', 'system_bookmarks', 'system_folders', 'bookmarks', 'recent_folders'}
BIG = {'vertices', 'edges', 'loops', 'polygons', 'loop_triangles', 'loop_triangle_polygons', 'corner_normals',
    'polygon_normals', 'vertex_normals', 'data', 'points', 'curve_offset_data', 'normals', 'position_data'}


def value(v):
    if isinstance(v, float):
        return number(v)
    if isinstance(v, (int, bool, str, bytes)) or v is None:
        return str(v).replace(path, 'OUT')[:120]
    if isinstance(v, set):
        return '{%s}' % ' '.join(sorted(v))
    try:
        return '(%s)' % ' '.join(value(x) for x in v)
    except TypeError:
        return type(v).__name__


def dump(struct, depth, prefix, lines, seen):
    """All of a struct's properties; an ID in it by its name alone, a struct met before (a link's node) not again."""
    key = (struct.as_pointer(), type(struct).__name__)
    if key in seen:
        lines.append('%s seen' % prefix)
        return
    seen.add(key)
    for p in struct.bl_rna.properties:
        i = p.identifier
        if i in SKIP:
            continue
        try:
            v = getattr(struct, i)
        except Exception as e:
            lines.append('%s%s raises %s' % (prefix, i, str(e)[:80]))
            continue
        if p.type == 'POINTER':
            if v is None:
                lines.append('%s%s None' % (prefix, i))
            elif isinstance(v, bpy.types.ID) and not getattr(v, 'is_embedded_data', False):
                lines.append('%s%s ID %s' % (prefix, i, v.name))
            elif depth > 0:
                dump(v, depth - 1, '%s%s.' % (prefix, i), lines, seen)
        elif p.type == 'COLLECTION':
            n = len(v)
            lines.append('%s%s %d items' % (prefix, i, n))
            if depth > 0 and (i not in BIG or n <= 32):
                for k, item in enumerate(v):
                    if k >= 300:
                        break
                    if isinstance(item, bpy.types.ID):
                        lines.append('%s%s[%d] ID %s' % (prefix, i, k, item.name))
                    elif item is not None:
                        dump(item, depth - 1, '%s%s[%d].' % (prefix, i, k), lines, seen)
        else:
            lines.append('%s%s %s' % (prefix, i, value(v)))


SHOW = os.environ.get('WIDE_SHOWN', '6') != '6'
KINDS_OF_DATA = ['actions', 'armatures', 'brushes', 'cache_files', 'cameras', 'collections', 'curves', 'fonts',
    'grease_pencils', 'hair_curves', 'images', 'lattices', 'lights', 'linestyles', 'masks', 'materials', 'meshes',
    'metaballs', 'movieclips', 'node_groups', 'objects', 'paint_curves', 'palettes', 'particles', 'pointclouds',
    'scenes', 'screens', 'shape_keys', 'sounds', 'speakers', 'texts', 'textures', 'volumes', 'workspaces', 'worlds']


def everything(kinds=None):
    out = []
    for kind in kinds or KINDS_OF_DATA:
        blocks = getattr(bpy.data, kind, None)
        if blocks is None:
            continue
        for block in blocks:
            lines = []
            dump(block, 6 if kind != 'screens' else 4, '', lines, set())
            if kind == 'meshes':
                lines += mesh_lines(block)
            if kind == 'grease_pencils':
                for layer in block.layers:
                    for frame in layer.frames:
                        lines += attributes(frame.drawing, 'strokes')
            keys = [k for k in block.keys()]
            for k in keys:
                lines.append('property %s %s' % (k, value(block[k]) if not hasattr(block[k], 'to_dict')
                        else str(block[k].to_dict())[:200]))
            text = '\n'.join(lines)
            out.append('%s %s %d lines %s' % (kind, block.name, len(lines),
                    hashlib.md5(text.encode(errors='replace')).hexdigest()[:12]))
            if SHOW:
                out += ['%s %s %s' % (kind, block.name, l) for l in lines]
    return out


