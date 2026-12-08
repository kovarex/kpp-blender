#!/usr/bin/env python3
# The headers Blender's build generates that a file includes inside a namespace, written in place there (kpp/run.sh,
# the converter's in-place-includes.txt): the shader metadata. CMake writes one glsl_*_metadata_list.hh per shader
# library, a list of #include lines of its sources' metadata (SOURCE.hh.hh, SOURCE.glsl.hh: each one function,
# `static void metadata_NAME(GPUSource &source, ...)`), and gpu_shader_dependency.cc includes the lists inside its
# namespace blender::gpu::shader, whose GPUSource, GPUFunctionDictionary and metadata:: the functions name. kpp converts
# each header once, at its own file's scope, where it named none of them (7,400 errors of kpp's check); written in place,
# the functions are the includer's own code in its namespace. So each list's includes are written in place in the list,
# and then each list in gpu_shader_dependency.cc (a header written in place in another header comes before that
# header's own entries).
# usage: in-place-generated.py TREE OVERRIDES   (appends to OVERRIDES/in-place-includes.txt, which run.sh copied there)
import os, re, sys

tree, overrides = sys.argv[1:3]
includer = 'source/blender/gpu/intern/gpu_shader_dependency.cc'
include = re.compile(r'^\s*#\s*include\s+"([^"]+)"')


def includes(path, pattern):
    found = []
    for line in open(os.path.join(tree, path), encoding='utf-8', errors='replace'):
        m = include.match(line)
        if m and re.search(pattern, m.group(1)):
            found.append(m.group(1))
    return found


lists = includes(includer, r'glsl_\w+_metadata_list\.hh$')
if not lists:
    sys.exit('in-place-generated.py: ' + includer + ' includes no glsl_*_metadata_list.hh')
# (a list that the build does not make is not in the tree: its #include is in a branch that the build drops, `#ifdef
# WITH_OPENSUBDIV` with OpenSubdiv off)
lists = [listed for listed in lists if os.path.exists(os.path.join(tree, listed))]
lines = ['', '# (in-place-generated.py) The shader metadata of the build, in gpu_shader_dependency.cc\'s namespace',
         '# blender::gpu::shader: each list\'s generated files in the list, and the lists there']
written = 0
for listed in lists:
    for source in includes(listed, r'.'):
        lines.append(listed + ': ' + source)
        written += 1
for listed in lists:
    lines.append(includer + ': ' + listed)
with open(os.path.join(overrides, 'in-place-includes.txt'), 'a', encoding='utf-8') as out:
    out.write('\n'.join(lines) + '\n')
print('in-place-generated.py: %d metadata lists, %d generated files written in place' % (len(lists), written))
