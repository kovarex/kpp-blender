#!/usr/bin/env python3
# Blender's tree for kpp's converter (kpp/run.sh): the C++ sources that the blender executable links, every header
# of Blender's own that they reach, and the generated ones, copied to TREE at their paths below the checkout (a
# generated file at its path below the build), each #include of one of them rewritten to that path: the converter
# finds an included file beside its includer or below its roots (TREE), where Blender's build finds most of its
# headers through the -I folders of each target.
#
# What each #include reaches is what clang reached: every C++ source is preprocessed with its own command line
# (`-E -H -fshow-skipped-includes`), which lists the files each file included, skipped ones too, as clang found them
# (a folder of the command line, or the includer's own, then the include as written). An include of a file is
# rewritten when the files clang found for it, in every source that reached the includer, are one file of the tree;
# an include that no source reached (a branch of another platform or configuration) stays as written.
#
# usage: tree.py CHECKOUT BUILD TREE WORKDIR [JOBS [tests]]
#   CHECKOUT  Blender's checkout (its prebuilt libraries in lib/, which are no part of the tree)
#   BUILD     Blender's CMake build of the configuration, without unity build or precompiled headers, its generated
#             files made (kpp/run.sh)
#   TREE      written: the tree
#   WORKDIR   written: sources.txt (the tree's C++ sources), c-sources.txt (the executable's C sources and those of
#             the libraries converted, which stay C), headers.txt, defines.txt (the -D flags of the C++ sources:
#             `#define` lines, the most common value of each),
#             defines-report.txt (the -D flags some C++ sources have and others not, or with other values),
#             includes-report.txt (includes that reached several files), library-includes.txt (`LIBRARY FOLDER INCLUDE`:
#             each include of a library's header, the library and the folder clang found it in), commands.json (each
#             C++ source's compile command, as compile_commands.json has it, with `path`, its path in the tree); with
#             `tests`, tests.txt (the tree's files that the tests' programs alone read, which port.py keeps apart)
#   tests     the sources of Blender's unit tests too, those of the GoogleTest programs that a build with WITH_GTESTS
#             has (bin/tests/, but the three that only measure times): one tree of them all, a source that several of the
#             programs compile once. GoogleTest itself and testing_main.cc, the programs' main, are left out: the tests
#             become kpp's own, which kpp's runner runs
import collections, concurrent.futures, json, os, re, shlex, subprocess, sys

checkout, build, tree, work = (os.path.realpath(a) for a in sys.argv[1:5])
jobs = int(sys.argv[5]) if len(sys.argv) > 5 else os.cpu_count()
withTests = sys.argv[6:7] == ['tests']
libraries = os.path.join(checkout, 'lib') + '/'
googleTest = (os.path.join(checkout, 'extern/gtest') + '/', os.path.join(checkout, 'extern/gmock') + '/')
testMain = os.path.join(checkout, 'tests/gtests/testing/testing_main.cc')
# (makesdna_test's own list of its structs' numbers, which none of its tests asks: with Blender in one program the functions
# would be defined twice)
testStructIds = os.path.join(build, 'source/blender/makesdna/tests/test_dna_struct_ids.cc')


def ninjaEdges(path):
    # build.ninja's edges: (outputs, rule, explicit inputs, implicit inputs), its escapes undone (`$ `, `$:`, `$$`)
    text = open(path).read().replace('$\n', ' ')
    edges = {}
    for line in text.split('\n'):
        if not line.startswith('build '):
            continue
        words = re.findall(r'(?:\$.|[^ $])+', line[6:])
        words = [re.sub(r'\$(.)', r'\1', w) for w in words]
        colon = next(i for i, w in enumerate(words) if w.endswith(':') and not w.endswith('\\:'))
        outputs = words[:colon] + [words[colon][:-1]] if words[colon] != ':' else words[:colon]
        outputs = [o for o in outputs if o]
        rest = words[colon + 1:]
        rule, rest = rest[0], rest[1:]
        explicit, implicit, part = [], [], 0
        for w in rest:
            if w == '|':
                part = 1
            elif w == '||':
                part = 2
            elif part == 0:
                explicit.append(w)
            elif part == 1:
                implicit.append(w)
        for o in outputs:
            edges[o] = (rule, explicit, implicit)
    return edges


edges = ninjaEdges(os.path.join(build, 'build.ninja'))
# The executable's objects: its own, and those of the libraries of the build that it links (static ones, and its
# shared blender_cpu_check)
objects = []
seen = set()


def addObjects(output):
    if output in seen:
        return
    seen.add(output)
    rule, explicit, implicit = edges[output]
    for i in explicit:
        if i.endswith('.o'):
            objects.append(i)
    for i in explicit + implicit:
        if (i.endswith('.a') or i.endswith('.so')) and i in edges and not i.startswith('/'):
            addObjects(i)


addObjects('bin/blender')
programs = sorted(o for o in edges if o.startswith('bin/tests/') and 'performance' not in o and
                  o != 'bin/tests/BLI_group_indices_test') if withTests else []
ofBlender = len(objects)
for program in programs:
    addObjects(program)
# The C++ libraries converted with Blender (tools/libraries.py's WORKDIR/libraries.txt, `NAME PREBUILT_INCLUDE SOURCE
# COMMANDS HEADERS BUILD`): their sources are the tree's too, at lib/NAME/, each compiled as the library's own build
# compiles it, and a header that CMake wrote in its BUILD folder (Imath's ImathConfig.h) at lib/NAME/generated/. Blender's
# sources, and those of the other libraries converted (OpenEXR's, configured with the prebuilt Imath), find the library's
# headers in HEADERS, links to them at the prebuilt ones' paths, which takes the place of the prebuilt library's include
# folder, and of the folders below it, on their command lines
converted = []
if os.path.exists(os.path.join(work, 'libraries.txt')):
    for line in open(os.path.join(work, 'libraries.txt')):
        name, prebuilt, source, built, headers, configured = line.split()
        converted.append((name, os.path.normpath(prebuilt), os.path.realpath(source), built, os.path.normpath(headers),
                          os.path.realpath(configured)))


def asConverted(command):
    # (a compile command, with the headers of the libraries converted in the place of the prebuilt ones)
    for name, prebuilt, source, built, headers, configured in converted:
        command = re.sub(re.escape(prebuilt) + r'(?=[\s"/]|$)', lambda m: headers, command)
    return command


commands = {}
for entry in json.load(open(os.path.join(build, 'compile_commands.json'))):
    output = entry.get('output')
    if output is None:
        arguments = shlex.split(entry['command'])
        output = arguments[arguments.index('-o') + 1]
    commands[output] = dict(entry, command=asConverted(entry['command']))
cxx, c = [], []
ofPrograms = {commands[o]['file'] for o in objects[:ofBlender] if o in commands}  # (blender's own sources)
for o in objects:
    entry = commands.get(o)
    if entry is None:
        sys.exit(f'tree.py: no compile command for {o}')
    if entry['file'].startswith(googleTest) or entry['file'] in (testMain, testStructIds):
        continue
    (c if entry['file'].endswith('.c') else cxx).append(entry)
if withTests:
    # (each source once, as the first of the programs compiles it, blender before the tests')
    cxx, c = (list({e['file']: e for e in reversed(entries)}.values())[::-1] for entries in (cxx, c))
    print(f'blender: and its {len(programs)} test programs, {len(objects) - ofBlender} objects of {len(objects)}')
print(f'blender: {len(objects)} objects, {len(cxx)} C++ sources, {len(c)} C sources')
# The sources that Blender's build compiles nowhere though a header of the program uses what they define
# (kpp/sources-beside.txt, `SOURCE LIKE`): each is compiled as the program's source LIKE is
beside = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sources-beside.txt')
for source, like in (l.split() for l in open(beside) if l.strip() and not l.startswith('#')):
    source, like = (os.path.join(checkout, f) for f in (source, like))
    if not os.path.exists(source):
        sys.exit(f'tree.py: {beside} names {source}, which does not exist')
    for entry in [e for e in cxx if os.path.join(e['directory'], e['file']) == like]:
        cxx.append(dict(entry, file=source, command=entry['command'].replace(like, source)))
        print(f'beside them: {os.path.relpath(source, checkout)}')
for name, prebuilt, source, built, headers, configured in converted:
    entries = [dict(e, command=asConverted(e['command'])) for e in json.load(open(built))]
    # (a library's C sources, OpenEXR's core and libdeflate, stay C beside the executable's)
    inC = [e for e in entries if e['file'].endswith('.c')]
    cxx += [e for e in entries if not e['file'].endswith('.c')]
    c += inC
    print(f'libraries: {name}, {len(entries) - len(inC)} C++ sources' + (f', {len(inC)} C sources' if inC else '') + f', its headers in {headers}')


def own(path):
    # a file of the tree: Blender's own (not its prebuilt libraries', nor GoogleTest's), generated, or a converted library's
    return (path.startswith(checkout + '/') and not path.startswith((libraries,) + googleTest)) or path.startswith(build + '/') or \
        any(path.startswith((source + '/', configured + '/')) for name, prebuilt, source, built, headers, configured in converted)


def relative(path):
    for name, prebuilt, source, built, headers, configured in converted:
        if path.startswith(source + '/'):
            return os.path.join('lib', name, os.path.relpath(path, source))
        if path.startswith(configured + '/'):
            return os.path.join('lib', name, 'generated', os.path.relpath(path, configured))
    return os.path.relpath(path, build if path.startswith(build + '/') else checkout)


views = tuple(headers + '/' for name, prebuilt, source, built, headers, configured in converted)


def preprocess(entry):
    arguments = shlex.split(entry['command'])
    at = arguments.index('-o')
    del arguments[at:at + 2]
    arguments = [a for a in arguments if a != '-c']
    result = subprocess.run(arguments + ['-E', '-o', '/dev/null', '-H', '-fshow-skipped-includes'], cwd=entry['directory'],
                            capture_output=True, text=True, errors='replace')
    if result.returncode != 0:
        return entry, None, result.stderr[-2000:]
    main = os.path.realpath(os.path.join(entry['directory'], entry['file']))
    stack = [main]
    found = []  # (includer, the file as clang found it, the file, None); and, of a file of the tree that a prebuilt
    #             library's header includes (OpenImageIO's Imath.h: Imath's), (the tree's file that reached it, ..., the
    #             prebuilt header that file includes)
    for line in result.stderr.splitlines():
        m = re.match(r'(\.+) (.*)$', line)
        if not m:
            continue
        depth = len(m.group(1))
        del stack[depth:]
        includer = stack[depth - 1]
        path = m.group(2)
        normal = os.path.normpath(path if path.startswith('/') else os.path.join(entry['directory'], path))
        if normal.startswith(views):
            normal = os.path.realpath(normal)
        stack.append(normal)
        if own(includer):
            found.append((includer, path, normal, None))
        elif own(normal):
            at = max(i for i, f in enumerate(stack[:-1]) if own(f))
            found.append((stack[at], path, normal, stack[at + 1]))
    return entry, found, None


children = collections.defaultdict(set)  # includer -> {(as found, normalized)}
through = collections.defaultdict(set)  # a file of the tree -> {(a prebuilt header it includes, a file of the tree that one includes)}
foundAt = collections.defaultdict(set)  # a file of the tree -> {the folders clang found it in, a library's links' too}
reached = set()
failed = []
# (the preprocessor's findings for each C++ source, kept in WORKDIR for a next run of the same build, KPP_TREE_CACHE=1, by
# its folder and command line: only a source whose command line is not the same is preprocessed again, those that find
# the headers of a library converted with Blender since in its source, not in the prebuilt library)
cache = os.path.join(work, 'includes-by-command.pickle')
findings = {}
if os.environ.get('KPP_TREE_CACHE') == '1' and os.path.exists(cache) and \
        os.path.getmtime(cache) > os.path.getmtime(os.path.join(build, 'compile_commands.json')):
    import pickle
    findings = pickle.load(open(cache, 'rb'))


def key(entry):
    return entry['directory'] + '\n' + entry['command']


findings = {key(e): findings[key(e)] for e in cxx if key(e) in findings}
cxx_ = [e for e in cxx if key(e) not in findings]
if findings:
    print(f'  {len(findings)} of {len(cxx)} sources preprocessed as the last run found them ({os.path.basename(cache)})')
with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
    for n, (entry, found, error) in enumerate(pool.map(preprocess, cxx_)):
        if found is None:
            failed.append((entry['file'], error))
            continue
        findings[key(entry)] = found
        if (n + 1) % 500 == 0:
            print(f'  preprocessed {n + 1} of {len(cxx_)}', flush=True)
if failed:
    for f, error in failed[:5]:
        print(f'tree.py: {f} does not preprocess:\n{error}')
    sys.exit(f'tree.py: {len(failed)} sources do not preprocess')
for found in findings.values():
    for includer, path, normal, via in found:
        if via is None:
            children[includer].add((path, normal))
        else:
            through[includer].add((via, normal))
        foundAt[normal].add(os.path.normpath(os.path.dirname(path)))
        if own(normal):
            reached.add(normal)
import pickle
os.makedirs(work, exist_ok=True)
if cxx_:
    pickle.dump(findings, open(cache, 'wb'))
# (and what every source found, together: file-undefines.py's includes.pickle)
pickle.dump((children, reached, through), open(os.path.join(work, 'includes.pickle'), 'wb'))

# The folders clang searches for an include, of every C++ source's command line: an include reaches a file found as a
# folder of these, or as its includer's own folder for a quoted include, and the include as written (device/cpu/device_impl.cpp's
# "device/cpu/kernel.h", found below intern/cycles, is not kernel/device/cpu/kernel.h, found there too, whose path
# ends the same)
folders = set()
for e in cxx:
    arguments = shlex.split(e['command'])
    for i, a in enumerate(arguments):
        for flag in ('-isystem', '-iquote', '-idirafter', '-I'):
            if a == flag and i + 1 < len(arguments):
                folders.add(os.path.normpath(os.path.join(e['directory'], arguments[i + 1])))
            elif a.startswith(flag) and len(a) > len(flag):
                folders.add(os.path.normpath(os.path.join(e['directory'], a[len(flag):])))
            else:
                continue
            break

sources = sorted(os.path.realpath(os.path.join(e['directory'], e['file'])) for e in cxx)
headers = sorted(reached - set(sources))
files = sources + headers
paths = {}
for f in files:
    r = relative(f)
    if r in paths.values():
        sys.exit(f'tree.py: {r} is both a file of the checkout and a generated file')
    paths[f] = r
inTree = set(files)
# The files that only prebuilt headers include (Imath's ImathBox.h, OpenEXR's ImfBoxAttribute.h's, until OpenEXR is
# converted too): the converter leaves out a header that no file of the tree includes, so the #include of such a
# prebuilt header is followed by theirs
included = {normal for found in children.values() for path, normal in found}
unincluded = reached - included - set(sources)

include = re.compile(r'^([ \t]*#[ \t]*include[ \t]*)([<"])([^>"\n]+)[>"]', re.M)
computed = re.compile(r'^[ \t]*#[ \t]*include[ \t]+[A-Za-z_]\w*', re.M)
searchedFolders = folders | {'/usr/include', '/usr/include/x86_64-linux-gnu', '/usr/local/include'}
rewritten = 0
ambiguous = []
addedIncludes = set()
# The includes of the libraries' headers, as written, and the library each reached: a folder of lib/ (its prebuilt
# libraries), a C library that libraries.py installed (WORKDIR/libraries/NAME/installed: expat), `system` (/usr/include, but not C++'s standard library) or `compiler` (clang's own headers)
external = collections.defaultdict(set)


def libraryOf(path):
    if path.startswith(libraries):
        return path[len(libraries):].split('/')[1]
    m = re.match(re.escape(os.path.join(work, 'libraries')) + r'/([^/]+)/installed/', path)
    if m:
        return m.group(1)
    if path.startswith('/usr/include/') and '/c++/' not in path:
        return 'system'
    if path.startswith('/usr/lib/llvm'):
        return 'compiler'
    return None
for f in files:
    text = open(f, encoding='utf-8', errors='surrogateescape').read()
    found = children.get(f, set())

    def rewrite(m):
        global rewritten
        written = m.group(3).strip()
        candidates = set()
        foundIn = {}  # (a library's header: the folder it was found in)
        for path, normal in found:
            if path.endswith('/' + written):
                folder = os.path.normpath(path[:len(path) - len(written) - 1])
                # (the includer's own folder only for a quoted include: clang looks for an <include> in the command's
                # folders alone, and Cycles' util/windows.cpp's `#include <windows.h>`, in its _WIN32 branch, is not
                # the util/windows.h beside it that its "util/windows.h" includes)
                beside = folder == os.path.dirname(f) or folder in foundAt[f]
                if not own(normal) or (m.group(2) == '"' and beside) or folder in folders:
                    candidates.add(normal)
                    foundIn[normal] = folder
            elif path == written:
                candidates.add(normal)
        if not candidates:
            return m.group(0)
        if len(candidates) > 1:
            ambiguous.append(f'{paths[f]}: {m.group(2)}{written}: {", ".join(sorted(relative(c) if own(c) else c for c in candidates))}')
            return m.group(0)
        (target,) = candidates
        if target not in inTree:
            library = libraryOf(target)
            if library and target in foundIn and foundIn[target] not in searchedFolders:
                # (a C header that a converted C++ header of its library includes from beside itself, shaderc.hpp's
                # "shaderc.h": by its path below the folder of the commands, which an import of it finds)
                base = max((d for d in folders if foundIn[target].startswith(d + '/')), key=len, default=None)
                if base:
                    written = os.path.relpath(os.path.join(foundIn[target], written), base)
                    external[written].add((library, base))
                    return f'{m.group(1)}"{written}"'
            if library and target in foundIn:
                external[written].add((library, foundIn[target]))
            added = sorted(paths[n] for via, n in through.get(f, ()) if via == target and n in unincluded)
            addedIncludes.update(added)
            return m.group(0) + ''.join(f'\n#include "{a}"' for a in added)
        rewritten += 1
        return f'{m.group(1)}"{paths[target]}"'

    text = include.sub(rewrite, text)
    # A computed include, `#include FT_FREETYPE_H` (ft2build.h's macros, each naming one of FreeType's headers:
    # `<freetype/freetype.h>`; BLI_system.h's BLI_SYSTEM_PID_H, `<unistd.h>`), names no header in its text: a library's
    # header that the file includes and that no include of its text names is one of them, written as its path below the
    # folder clang found it in (a folder of the commands, the system's or the compiler's), so that the converter imports
    # it where the computed include stands.
    if computed.search(text):
        writtenNames = [m.group(3).strip() for m in include.finditer(text)]
        for path, normal in found:
            library = libraryOf(normal)
            if not library or normal in inTree or any(path.endswith('/' + w) or path == w for w in writtenNames):
                continue
            base = max((d for d in searchedFolders if normal.startswith(d + '/')), key=len, default=None)
            m = re.match(r'(/usr/lib/llvm[^/]*/lib/clang/[^/]+/include)/', normal)
            base = base or (m and m.group(1))
            if base:
                external[normal[len(base) + 1:]].add((library, base))
    out = os.path.join(tree, paths[f])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8', errors='surrogateescape') as o:
        o.write(text)

os.makedirs(work, exist_ok=True)
with open(os.path.join(work, 'sources.txt'), 'w') as o:
    o.write(''.join(paths[s] + '\n' for s in sources))
with open(os.path.join(work, 'headers.txt'), 'w') as o:
    o.write(''.join(paths[h] + '\n' for h in headers))
with open(os.path.join(work, 'commands.json'), 'w') as o:
    json.dump([dict(e, path=paths[os.path.realpath(os.path.join(e['directory'], e['file']))]) for e in cxx], o, indent=0)
with open(os.path.join(work, 'c-sources.txt'), 'w') as o:
    o.write(''.join(os.path.realpath(os.path.join(e['directory'], e['file'])) + '\n' for e in c))
if withTests:
    # (a source that blender does not link, and a header that no source of blender's or of a library's reads)
    ofTests = {o for o in objects[ofBlender:] if commands[o]['file'] not in ofPrograms}
    alone = {os.path.realpath(os.path.join(commands[o]['directory'], commands[o]['file'])) for o in ofTests}
    others = [e for e in cxx if os.path.realpath(os.path.join(e['directory'], e['file'])) not in alone]
    read = {normal for e in others for includer, path, normal, via in findings[key(e)]}
    with open(os.path.join(work, 'tests.txt'), 'w') as o:
        o.write(''.join(paths[f] + '\n' for f in files if f in alone or (f not in read and f in set(headers))))
with open(os.path.join(work, 'includes-report.txt'), 'w') as o:
    o.write(''.join(a + '\n' for a in ambiguous))
with open(os.path.join(work, 'library-includes.txt'), 'w') as o:
    o.write(''.join(f'{library} {folder} {w}\n' for w in sorted(external) for library, folder in sorted(external[w])))

# The -D flags: each one's values over the C++ sources
values = collections.defaultdict(collections.Counter)
for e in cxx:
    for a in shlex.split(e['command']):
        if a.startswith('-D'):
            name, eq, value = a[2:].partition('=')
            values[name][value if eq else '1'] += 1
with open(os.path.join(work, 'defines.txt'), 'w') as o:
    for name in sorted(values):
        o.write(f'#define {name} {values[name].most_common(1)[0][0]}\n')
with open(os.path.join(work, 'defines-report.txt'), 'w') as o:
    for name in sorted(values):
        total = sum(values[name].values())
        if total != len(cxx) or len(values[name]) > 1:
            o.write(f'{name}: {total} of {len(cxx)} sources; ' + ', '.join(f'{v!r} {n}' for v, n in values[name].most_common()) + '\n')

extensions = collections.Counter(os.path.splitext(f)[1] for f in files)
print(f'tree: {len(sources)} sources, {len(headers)} headers ({", ".join(f"{e} {n}" for e, n in extensions.most_common())}); '
      f'{rewritten} includes rewritten, {len(ambiguous)} reaching several files (includes-report.txt)')
if addedIncludes:
    print(f'tree: included by prebuilt headers alone, their includes written after those: {", ".join(sorted(addedIncludes))}')
left = sorted(paths[f] for f in unincluded if paths[f] not in addedIncludes)
if left:
    print(f'tree: included by prebuilt headers alone, and by no include written: {", ".join(left)}')
