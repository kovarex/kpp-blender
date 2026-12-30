#!/usr/bin/env python3
# What the converted Blender links beside its own code, one argument a line: the link line of `bin/blender` in the build's
# own build.ninja without what kpp compiles or the pipeline builds itself.
#
# usage: tools/link-arguments.py WORKDIR LIBRARIES.txt
#
# Left out: Blender's own libraries, and the prebuilt ones that libraries.txt converts or builds in their place (and {fmt},
# which kpp's library has), but for one that a prebuilt library of the line calls (`openpgl links tbb`). In: the archive of the C sources (tools/c-objects.py), those of the C libraries that
# libraries.txt builds (`imported`), the linker flags of the build, the folders of the shared libraries as run paths.
import glob
import os
import re
import shlex
import sys

work, libraries = os.path.abspath(sys.argv[1]), sys.argv[2]
built, imported, linked = {'fmt'}, [], {}
with open(libraries) as f:
    for line in f:
        words = line.split('#')[0].split()
        if len(words) > 1 and words[1].isupper():
            built.add(words[0])  # (NAME PREFIX OPTION...: a library that tools/libraries.py builds)
        elif len(words) > 1 and words[1] == 'imported':
            imported.append(words[0])
        elif len(words) > 2 and words[1] == 'links':
            linked[words[0]] = words[2:]  # (NAME links LIBRARY...: a prebuilt library's calls of another that is converted)
with open(work + '/cmake/build.ninja') as f:
    text = f.read()
found = re.search(r'^build bin/blender[: ].*\n((?:  .*\n)+)', text, re.M)
if not found:
    sys.exit('link-arguments: build.ninja has no bin/blender')
variables = dict(re.findall(r'^  (\w+) = (.*)$', found.group(1), re.M))


def words(name):
    return shlex.split(variables[name].replace('$ ', ' '))


arguments = [a for a in words('LINK_FLAGS') if not a.startswith('--ld-path')]
arguments.append(work + '/c-objects/libc-sources.a')
for name in imported:
    archives = sorted(glob.glob('%s/libraries/%s/installed/lib/*.a' % (work, name)))
    if not archives:
        sys.exit('link-arguments: %s has no archive in %s/libraries/%s/installed/lib' % (name, work, name))
    arguments += archives
for name in linked:
    if any('/lib/linux_x64/%s/' % name in a for a in words('LINK_LIBRARIES')):
        built.difference_update(linked[name])
shared = set()
for a in words('LINK_LIBRARIES'):
    prebuilt = re.search(r'/lib/linux_x64/([^/]+)/', a)
    if a.startswith(('lib/', 'bin/lib/')) or (prebuilt and prebuilt.group(1) in built) or a in arguments:
        continue
    arguments.append(a)
    if re.search(r'\.so(\.|$)', a):
        shared.add(os.path.dirname(a))
arguments += ['-Wl,-rpath,' + folder for folder in sorted(shared)]
# (the prebuilt shared libraries name others that the C++ build links for them; libstdc++ is theirs and C++ archives')
arguments += ['-Wl,--allow-shlib-undefined', '-lstdc++']
# GHOST loads libwayland when it runs, through a table that macros put in place of the functions' names
# (WITH_GHOST_WAYLAND_DYNLOAD). The protocols' headers, imported as C, have inline functions that call them by name.
if '-DWITH_GHOST_WAYLAND_DYNLOAD' in text:
    arguments.append('-lwayland-client')
print('\n'.join(arguments))
