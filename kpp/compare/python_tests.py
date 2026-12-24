#!/usr/bin/env python3
# Blender's own Python tests with a program: those that the CTest file of BUILD, a C++ build, names, each run with
# PROGRAM in its place.
# usage: python_tests.py BUILD PROGRAM OUT JOBS [NAME-PART...]
#   DATA=1    also the tests that read tests/files (a checkout has only Git LFS's pointers there until they are fetched)
#   LIMIT=N   seconds after which a test is ended (120)
# Writes OUT: a line `NAME<tab>exit CODE` for each, as an area's script does (common.py); OUT.logs/NAME.log has what it
# printed.
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys

build, program, out, jobs, parts = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5:]
cxx = build + '/bin/blender'
logs = out + '.logs'


def plain(text):
    return text.replace('\\"', '"').replace('\\;', ';').replace('\\\\', '\\')


def tests():
    """The tests of the CTest file: name, arguments, environment."""
    with open(build + '/tests/python/CTestTestfile.cmake') as f:
        text = f.read()
    found = {}
    for line in text.split('\n'):
        added = re.match(r'add_test\(\[=*\[(.*?)\]=*\]\s+(.*)\)$', line) or re.match(r'add_test\((\S+)\s+(.*)\)$', line)
        if added:
            found[added[1]] = ([plain(a) for a in re.findall(r'"((?:[^"\\]|\\.)*)"', added[2])], {})
            continue
        properties = re.match(r'set_tests_properties\(\[=*\[(.*?)\]=*\]\s+PROPERTIES\s+(.*)\)$', line)
        variables = properties and re.search(r'ENVIRONMENT "((?:[^"\\]|\\.)*)"', properties[2])
        if variables and properties[1] in found:
            for pair in re.split(r'(?<!\\);', variables[1]):
                key, _, value = pair.partition('=')
                if key and '$' not in key and key != 'LD_LIBRARY_PATH':  # (the caller's, with the prebuilt libraries')
                    found[properties[1]][1][key] = plain(value)
    return [(name, *found[name]) for name in found]


def run(test):
    name, arguments, variables = test
    own = os.path.join(logs, 'tmp', name)
    for folder in ('out/io_tests', 'out/blendfile_io', 'user'):
        os.makedirs(os.path.join(own, folder), exist_ok=True)
    arguments = [a.replace(cxx, program).replace(build + '/tests', own + '/out') for a in arguments]
    environment = dict(os.environ, TMPDIR=own, HOME=own, XDG_CACHE_HOME=own + '/.cache',
                       BLENDER_USER_RESOURCES=own + '/user')
    environment.update((key, value.replace(cxx, program)) for key, value in variables.items())
    with open(os.path.join(logs, name + '.log'), 'wb') as log:
        log.write((' '.join(arguments) + '\n').encode())
        log.flush()
        try:
            code = subprocess.run(arguments, env=environment, cwd=own, stdin=subprocess.DEVNULL, stdout=log,
                                  stderr=subprocess.STDOUT, timeout=float(os.environ.get('LIMIT', '120'))).returncode
        except subprocess.TimeoutExpired:
            code = 'timeout'
        except OSError as error:
            code = 'not run: %s' % error
    shutil.rmtree(own, ignore_errors=True)
    return '%s\texit %s\n' % (name, code)


chosen = [t for t in tests() if (os.environ.get('DATA') or not any('/tests/files' in a for a in t[1]))
          and (not parts or any(p in t[0] for p in parts))]
shutil.rmtree(logs, ignore_errors=True)
os.makedirs(logs)
with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
    results = list(pool.map(run, chosen))
with open(out, 'w') as f:
    f.writelines(results)
print('python_tests: %d tests, %d with exit code 0' % (len(results), sum(r.endswith('\texit 0\n') for r in results)))
