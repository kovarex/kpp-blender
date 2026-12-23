#!/usr/bin/env python3
# The C sources of a finished run.sh (WORKDIR/c-sources.txt: Blender's C libraries, its data, icons, shaders and fonts
# as datatoc's C arrays, the C cores of OpenEXR and libdeflate), which stay C, as one archive for the link.
#
# usage: tools/c-objects.py WORKDIR JOBS
#
# Each is compiled by its own build's command (WORKDIR/cmake/compile_commands.json and those of WORKDIR/libraries), but
# optimized and without debug information, whatever the build's own type is. An object is kept from an earlier run where the
# command is the same and the source and the headers it read are no newer. Writes WORKDIR/c-objects/libc-sources.a; exits 1
# where a source does not compile.
import glob
import json
import os
import re
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

work, jobs = os.path.abspath(sys.argv[1]), int(sys.argv[2])
out = work + '/c-objects'
os.makedirs(out, exist_ok=True)
with open(work + '/c-sources.txt') as f:
    sources = [line.strip() for line in f if line.strip()]
commands = {}
for path in [work + '/cmake/compile_commands.json'] + sorted(glob.glob(work + '/libraries/*/build/compile_commands.json')):
    with open(path) as f:
        for entry in json.load(f):
            commands.setdefault(entry['file'], entry)
missing = [s for s in sources if s not in commands]
if missing:
    sys.exit('c-objects: no compile command for %d sources: %s' % (len(missing), ' '.join(missing[:5])))


def current(target, command):
    """Whether TARGET is what COMMAND makes: the command beside it, and nothing that it read is newer."""
    try:
        with open(target + '.command') as f:
            if f.read() != command:
                return False
        made = os.path.getmtime(target)
        with open(target + '.d') as f:
            read = f.read().replace('\\\n', ' ').split(':', 1)[1]
        return all(os.path.getmtime(p.replace('\\ ', ' ')) <= made for p in re.split(r'(?<!\\)\s+', read.strip()))
    except (OSError, IndexError):
        return False


def compiled(job):
    index, source = job
    arguments = shlex.split(commands[source]['command'])
    at = arguments.index('-o')
    del arguments[at:at + 2]
    arguments = [a for a in arguments[:-1] if a != '-c' and not re.fullmatch(r'-O[0-3sg]?|-g[0-9]?|-flto.*|-W(?!p,).*', a)]
    target = '%s/%04d-%s.o' % (out, index, os.path.basename(source))
    arguments += ['-O2', '-w', '-MD', '-MF', target + '.d', '-c', source, '-o', target]
    if current(target, shlex.join(arguments)):
        return target, None
    result = subprocess.run(arguments, cwd=commands[source]['directory'], capture_output=True, text=True)
    if result.returncode:
        return target, '%s: %s' % (source, result.stderr.strip()[:800])
    with open(target + '.command', 'w') as f:
        f.write(shlex.join(arguments))
    return target, ''


with ThreadPoolExecutor(jobs) as pool:
    results = list(pool.map(compiled, enumerate(sources)))
failed = [message for _, message in results if message]
for message in failed:
    print(message)
archive = out + '/libc-sources.a'
if not failed and (not os.path.exists(archive) or any(message == '' for _, message in results)):
    with open(out + '/objects.txt', 'w') as f:
        f.write('\n'.join(target for target, _ in results))
    made = archive + '.new'  # (an archive of its own each time: `ar r` keeps the objects of sources that are gone)
    if os.path.exists(made):
        os.remove(made)
    subprocess.run(['llvm-ar-19', 'rcs', made, '@' + out + '/objects.txt'], check=True)
    os.replace(made, archive)
print('c-objects: %d sources, %d compiled, %d failed' % (len(sources), sum(message is not None for _, message in results), len(failed)))
sys.exit(1 if failed else 0)
