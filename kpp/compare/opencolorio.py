#!/usr/bin/env python3
# An OpenColorIO for the C++ Blender that kpp/compare.sh compares with, built by clang from the C++ sources of
# WORKDIR/tree (its yaml-cpp, pystring and Imath with it) by the pipeline's own commands: OUT/libOpenColorIO.so.2.5, in
# place of the prebuilt one, which chooses AVX2 code when it runs. Each source has libstdc++'s <math.h> before it, by
# which log2(x) of a float is the function of a float, as it is in kpp and with Microsoft's library; <cmath> alone
# leaves C's, of a double.
# usage: opencolorio.py CHECKOUT WORKDIR OUT JOBS     (CHECKOUT: Blender's, for its prebuilt zlib)
import concurrent.futures
import json
import os
import re
import shlex
import subprocess
import sys

checkout, work, out, jobs = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
objects = os.path.join(out, 'opencolorio')
os.makedirs(objects, exist_ok=True)
with open(work + '/commands.json') as f:
    entries = [e for e in json.load(f) if re.match(r'lib/(opencolorio|yamlcpp|pystring|imath)/', e['path'])]


def compiled(k):
    entry, target = entries[k], '%s/%d.o' % (objects, k)
    given, arguments, i = shlex.split(entry['command']), [], 1
    while i < len(given):
        if given[i] in ('-o', '-MF', '-MT', '-MQ'):
            i += 1
        elif given[i] not in ('-c', '-MD', '-MMD', '-fvisibility=hidden', '-fvisibility-inlines-hidden', entry['file']):
            arguments.append(given[i])
        i += 1
    command = [given[0], '-I', work + '/tree', '-include', 'math.h', '-fPIC', '-w', *arguments,
               '-c', os.path.join(work, 'tree', entry['path']), '-o', target]
    result = subprocess.run(command, cwd=entry['directory'], capture_output=True, text=True)
    return target, '%s: %s' % (entry['path'], result.stderr[:600]) if result.returncode else None


with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
    results = list(pool.map(compiled, range(len(entries))))
failed = [message for _, message in results if message]
if failed:
    sys.exit('opencolorio.py: ' + '\n'.join(failed[:3]))
library = os.path.join(out, 'libOpenColorIO.so.2.5')
subprocess.run(['clang++-19', '-shared', '-fuse-ld=lld', '-Wl,-soname,libOpenColorIO.so.2.5', '-o', library,
                *[target for target, _ in results], work + '/c-objects/libc-sources.a',
                checkout + '/lib/linux_x64/zlib/lib/libz.a'], check=True)
for target, _ in results:
    os.remove(target)
os.rmdir(objects)
print('opencolorio: %d sources' % len(entries))
