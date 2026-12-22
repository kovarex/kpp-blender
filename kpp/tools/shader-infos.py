#!/usr/bin/env python3
# The shader descriptions that Blender's build generates, written in place in the functions that include them (kpp/run.sh).
# CMake writes one glsl_*_infos_list.hh per shader library, a list of #include lines of what the build's shader tool makes
# of each shader's source (SOURCE.hh.info, SOURCE.glsl.info): calls of macros, GPU_SHADER_CREATE_INFO(name)
# .push_constant(...) GPU_SHADER_CREATE_END(), that gpu_shader_create_info.cc defines before it includes the lists, each
# inside a function, where a description is four statements and the calls on it. kpp has no macros and converts a header
# once, at its file's scope, where a description is no code: the converted program had none of Blender's shaders. So each
# list becomes in the tree what clang's preprocessor makes of it in that function, plain statements, a file that several
# others include once, where the first does (#pragma once), and is written in place in gpu_shader_create_info.cc
# (in-place-includes.txt); the .info files leave the tree.
# usage: shader-infos.py CMAKE-BUILD TREE OVERRIDES   (rewrites the lists in TREE, appends to OVERRIDES/in-place-includes.txt)
import json, os, re, shlex, subprocess, sys

build, tree, overrides = sys.argv[1:4]
source = 'source/blender/gpu/intern/gpu_shader_create_info.cc'
with open(os.path.join(build, 'compile_commands.json'), encoding='utf-8') as f:
    commands = [c for c in json.load(f) if c['file'].endswith('/' + source)]
if len(commands) != 1:
    sys.exit('shader-infos.py: %d compile commands of %s' % (len(commands), source))
words = shlex.split(commands[0]['command'])
arguments = []
while words:
    word = words.pop(0)
    if word == '-o':
        words.pop(0)
    elif word != '-c':
        arguments.append(word)
run = subprocess.run(arguments + ['-E'], cwd=commands[0]['directory'], stdout=subprocess.PIPE, encoding='utf-8', errors='replace')
if run.returncode:
    sys.exit('shader-infos.py: the preprocessor failed on ' + source)
texts = {}  # a list's name -> the lines of the files it includes, preprocessed
lines = None
for line in run.stdout.split('\n'):
    marker = re.match(r'# \d+ "([^"]*)"((?: \d)*)$', line)
    if marker:
        name = os.path.basename(marker.group(1))
        if re.fullmatch(r'glsl_\w+_infos_list\.hh', name) and ' 1' in marker.group(2):
            lines = texts.setdefault(name, [])
        elif name == os.path.basename(source):
            lines = None
    elif lines is not None and line.strip() and not line.startswith('#'):
        # (a macro's statements and a description's calls on lines of their own, but what stands in a string)
        parts = re.split(r'("(?:\\.|[^"\\])*")', line.strip())
        parts[::2] = [re.sub(r'\s+(?=\.[a-z]\w*\()', '\n  ', re.sub(r'\s+;', ';', part)) for part in parts[::2]]
        line = ''.join(parts)
        if re.match(r'\w+ \*ptr_\w+ = new ', line):
            line = re.sub(r'; (?=\w)', ';\n', line)
        if line == ';' and lines:
            lines[-1] += ';'
        else:
            lines += ['  ' + part if part.startswith('.') else part for part in line.split('\n')]
with open(os.path.join(tree, source), encoding='utf-8') as f:
    listed = re.findall(r'^\s*#\s*include\s+"([^"]*/glsl_\w+_infos_list\.hh)"', f.read(), re.M)
entries = ['', "# (shader-infos.py) The build's shader descriptions, in the functions of gpu_shader_create_info.cc that include them"]
infos = 0
for path in listed:
    # (a list that the build does not make is not in the tree: `#ifdef WITH_OPENSUBDIV` with OpenSubdiv off)
    if not os.path.exists(os.path.join(tree, path)):
        continue
    text = texts.get(os.path.basename(path))
    if text is None:
        sys.exit('shader-infos.py: the preprocessor does not read ' + path)
    infos += sum(line.startswith('ShaderCreateInfo *ptr_') for line in text)
    with open(os.path.join(tree, path), 'w', encoding='utf-8') as f:
        f.write('\n'.join(text) + '\n')
    entries.append(source + ': ' + path)
if len(entries) == 2:
    sys.exit('shader-infos.py: ' + source + ' includes no glsl_*_infos_list.hh of the tree')
with open(os.path.join(overrides, 'in-place-includes.txt'), 'a', encoding='utf-8') as f:
    f.write('\n'.join(entries) + '\n')
# (the files the lists included are no files of the program then: nothing else includes them)
files = [os.path.join(root, name) for root, _, names in os.walk(tree) for name in names if name.endswith('.info')]
for name in files:
    os.remove(name)
print('shader-infos.py: %d shader descriptions of %d files, written in place in %d lists' % (infos, len(files), len(entries) - 2))
