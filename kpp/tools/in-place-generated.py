#!/usr/bin/env python3
# The headers Blender's build generates that a file includes inside a namespace, written in place there (kpp/run.sh,
# the converter's in-place-includes.txt): the shader metadata. CMake writes one glsl_*_metadata_list.hh per shader
# library, a list of #include lines of its sources' metadata (SOURCE.hh.hh, SOURCE.glsl.hh: each one function,
# `static void metadata_NAME(GPUSource &source, ...)`), and gpu_shader_dependency.cc includes the lists inside its
# namespace blender::gpu::shader, whose GPUSource, GPUFunctionDictionary and metadata:: the functions name. kpp converts
# each header once, at its own file's scope, where it named none of them (7,400 errors of kpp's check); written in place,
# the functions are the includer's own code in its namespace. So each list's includes are written in place in the list,
# and then each list in gpu_shader_dependency.cc (a header written in place in another header comes before that
# header's own entries). And the RNA sources in the files makesrna generates, which include them (below).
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
# And makesrna's: it writes rna_NAME_gen.cc for each RNA source, which includes rna_NAME.cc (rna_space_gen.cc
# rna_space_api.cc too) with RNA_RUNTIME defined and then names the sources' static functions, the properties' getters,
# setters and update callbacks, in the tables it writes after them. The build compiles the sources there only: each
# generated file and its sources are one translation unit of C++'s, so the sources are written in place in it, their
# statics private to it. Each a file of its own, the generated file named another file's private names (12,265 uses in
# the 83 generated files once kpp has private in a namespace, "'rna_Modifier_name_set' is private to rna_modifier.kpp"),
# and two sources keep statics of one name (rna_grease_pencil_update in rna_grease_pencil.cc and rna_object.cc), which
# neither could make global for its generated file.
rna = 'source/blender/makesrna/intern'
generated = sorted(f for f in os.listdir(os.path.join(tree, rna)) if f.endswith('_gen.cc'))
lines += ['', "# (in-place-generated.py) makesrna's generated files, each with the RNA sources it includes: one translation",
          '# unit of the build']
sources = 0
for gen in generated:
    for source in includes(rna + '/' + gen, r'\.cc$'):
        if os.path.exists(os.path.join(tree, source)):
            lines.append(rna + '/' + gen + ': ' + source)
            sources += 1
with open(os.path.join(overrides, 'in-place-includes.txt'), 'a', encoding='utf-8') as out:
    out.write('\n'.join(lines) + '\n')
print('in-place-generated.py: %d metadata lists, %d generated files written in place; %d RNA sources in their %d '
      'generated files' % (len(lists), written, sources, len(generated)))
