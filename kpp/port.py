#!/usr/bin/env python3
# The converted Blender as a tree that builds by itself: what a clone needs where `kpp` in its root builds Blender, in
# debug or release (the branch `converted`; README.md, "The converted tree"). All of it is made from a finished
# kpp/run.sh and kpp/link.sh:
#
#   extern/ intern/ source/ lib/   the converted code, and the C sources that stay C with their headers, at their paths
#   tests/                         below their own paths there, the files that Blender's unit tests alone use, where
#                                  kpp/run.sh converted them too (its option `tests`)
#   generated/                     what Blender generates in C: its data, icons, shaders and fonts as arrays, its theme
#   lib/linux_x64/NAME/            the prebuilt libraries that the program links and the C headers it imports, without
#                                  debug information
#   bin/                           where the program is linked: beside it, as Blender's install step lays them out, its
#                                  data files, scripts and Python (bin/VERSION/) and the shared libraries (bin/lib/)
#   build.kpp README.md .gitignore from kpp/port/, build.kpp with the lists of C libraries, headers and libraries
#
# usage: kpp/port.py CHECKOUT WORKDIR OUT     (OUT: a new folder)
import collections, glob, json, os, re, shlex, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

here = os.path.dirname(os.path.abspath(__file__))
if len(sys.argv) != 4:
    sys.exit('usage: kpp/port.py CHECKOUT WORKDIR OUT')
checkout, work, out = (os.path.realpath(a) for a in sys.argv[1:4])
if os.path.exists(out):
    sys.exit('port.py: %s exists' % out)
prebuilt = checkout + '/lib/linux_x64'
CLANG, OBJCOPY = 'clang-19', 'llvm-objcopy-19'
pool = ThreadPoolExecutor(os.cpu_count())
with open(checkout + '/source/blender/blenkernel/BKE_blender_version.h') as f:
    number = int(re.search(r'define BLENDER_VERSION (\d+)', f.read()).group(1))
version = '%d.%d' % (number // 100, number % 100)


def place(path):
    """Where a file of the build stands in OUT; None for one of the system's."""
    path = os.path.normpath(path)
    library = re.match(re.escape(work) + r'/libraries/([^/]+)/(source|build|installed|include)(/.*|$)', path)
    if library:
        name, folder, rest = library.groups()
        return {'source': 'lib/' + name, 'build': 'lib/%s/generated' % name}.get(folder, 'lib/linux_x64/%s%s' % (
            name, '' if folder == 'installed' else '/include')) + rest
    # (release/ holds the default theme alone, which a script of Blender's writes; a kpp too old for this tree would take the
    # word of `kpp release` for a folder of that name and not say so)
    for folder, to in ((prebuilt + '/python/lib', 'bin/%s/python/lib' % version), (work + '/cmake', 'generated'),
                       (checkout + '/release', 'generated/release'), (work + '/overrides', 'extern'), (checkout, '')):
        if path == folder or path.startswith(folder + '/'):
            return (to + path[len(folder):]).lstrip('/')
    return None


copied = set()


def copy(path, to=None):
    to = to or place(path)
    if to in copied:
        return to
    copied.add(to)
    target = os.path.join(out, to)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copyfile(os.path.realpath(path), target)
    return to


def stripped(path, to):
    """A library without its debug information."""
    target = os.path.join(out, to)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    subprocess.run([OBJCOPY, '--strip-debug', os.path.realpath(path), target], check=True)
    os.chmod(target, 0o755 if '.so' in os.path.basename(to) else 0o644)
    return to


# The converted code (with the headers of its own that it imports); what the unit tests alone use, tools/tree.py's list and
# the files that overrides/tests adds, below tests/, a folder that build.kpp gives to the tests' build alone
def stems(paths):
    return {os.path.splitext(path)[0] for path in paths}


testFiles = set()
if os.path.exists(work + '/tests.txt'):
    with open(work + '/tests.txt') as f:
        testFiles = {line.strip() for line in f if line.strip()}
    everything = {os.path.relpath(os.path.join(folder, name), work + '/tree') for folder, _, names in os.walk(work + '/tree') for name in names}
    # (a header and a source of one name are one file in kpp)
    both = stems(testFiles) & stems(everything - testFiles)
    if both:
        sys.exit('port.py: of the tests and of Blender: %s' % ', '.join(sorted(both)))
added = here + '/overrides/tests/added'
testFiles |= {os.path.relpath(os.path.join(folder, name), added) for folder, _, names in os.walk(added) for name in names}
testStems = stems(testFiles)
files = tests = 0
for folder, _, names in os.walk(work + '/out'):
    for name in names:
        if name.endswith(('.kpp', '.h')):
            path = os.path.relpath(os.path.join(folder, name), work + '/out')
            ofTests = name.endswith('.kpp') and os.path.splitext(path)[0] in testStems
            copy(os.path.join(folder, name), ('tests/' if ofTests else '') + path)
            files += 1
            tests += ofTests
print('port: %d converted files, %d of them the unit tests\'' % (files, tests))

# The C sources: a library of build.kpp for each folder of them, with its sources' definitions and include folders, and one
# for all that Blender's build generates as arrays, which include nothing
with open(work + '/c-sources.txt') as f:
    sources = [line.strip() for line in f if line.strip()]
commands = {}
for path in [work + '/cmake/compile_commands.json'] + sorted(glob.glob(work + '/libraries/*/build/compile_commands.json')):
    with open(path) as f:
        for entry in json.load(f):
            commands.setdefault(entry['file'], entry)


def words(entry):
    arguments = shlex.split(entry['command'])[1:]
    defines, includes = [], []
    at = 0
    while at < len(arguments):
        a = arguments[at]
        if a in ('-isystem', '-I'):
            at += 1
            includes.append(os.path.join(entry['directory'], arguments[at]))
        elif a.startswith('-I'):
            includes.append(os.path.join(entry['directory'], a[2:]))
        elif a.startswith('-D'):
            defines.append(a[2:])
        at += 1
    return defines, [os.path.normpath(i) for i in includes]


def readBy(source):
    """The files that a C source reads beside itself, as clang names them, the system's left out."""
    entry = commands[source]
    defines, includes = words(entry)
    command = [CLANG, '-x', 'c', '-M'] + ['-D' + d for d in defines] + ['-I' + i for i in includes] + [source]
    text = subprocess.run(command, cwd=entry['directory'], check=True, capture_output=True, text=True).stdout
    found = [os.path.normpath(os.path.join(entry['directory'], p))
             for p in re.split(r'(?<!\\)\s+', text.replace('\\\n', ' ').split(':', 1)[1].strip())]
    # (the system's folders that a compiler does not search by itself: build.kpp's cLibrary() knows D-Bus', dbus_dynload's)
    foreign = [i for i in includes if place(i) is None and any(p.startswith(i + '/') for p in found)]
    assert not foreign or '/dbus_dynload/' in source, (source, foreign)
    return [p for p in found if place(p) and p != source]


def texts(paths):
    for path in paths:
        with open(path, encoding='utf-8', errors='replace') as f:
            yield f.read()


including = re.compile(r'^\s*#\s*include', re.M)
arrays, others = [], []
for source, text in zip(sources, texts(sources)):
    (others if including.search(text) or not source.startswith(work + '/cmake/') else arrays).append(source)
for source in arrays:
    copy(source)
# (what Blender's build defines for all its C, which build.kpp's cLibrary() says once, or what kpp does)
COMMON = ('_FILE_OFFSET_BITS=64', '_LARGEFILE_SOURCE', '_LARGEFILE64_SOURCE', 'NDEBUG')
libraries = collections.OrderedDict()  # folder -> (sources, include folders, definitions), in order
for source, read in zip(others, pool.map(readBy, others)):
    to = copy(source)
    for path in read:
        copy(path)
    defines, includes = words(commands[source])
    text = '\n'.join(texts([source] + read))
    # (a definition that neither the source nor a header of its own names says nothing)
    defines = [d for d in dict.fromkeys(defines) if d not in COMMON and re.search(r'\b%s\b' % re.escape(d.split('=')[0]), text)]
    includes = [place(i) for i in dict.fromkeys(includes) if place(i) and any(p.startswith(i + '/') for p in read)]
    folder = os.path.dirname(to)
    # (one library for a converted library's C sources, whatever folders they stand in)
    folder = '/'.join(folder.split('/')[:2]) if folder.startswith('lib/') else folder
    members, itsIncludes, itsDefines = libraries.setdefault(folder, ([], [], []))
    members.append(to)
    itsIncludes += [i for i in includes if i not in itsIncludes]
    itsDefines += [d for d in defines if d not in itsDefines]
# What the splash screen and `blender --version` say of the build, which Blender's build writes from git and its own options:
# the commit that was converted, and the configuration, which build.kpp gives as a definition
with open(work + '/cmake/source/creator/buildinfo.h') as f:
    said = dict(re.findall(r'^#define (\w+) (.*)$', f.read(), re.M))
with open(out + '/generated/source/creator/buildinfo.h', 'w') as f:
    f.write('''// What the splash screen and `blender --version` say of the build (kpp/port.py): Blender's commit that was converted to kpp
#define BUILD_HASH %(BUILD_HASH)s
#define BUILD_COMMIT_TIMESTAMP %(BUILD_COMMIT_TIMESTAMP)s
#define BUILD_BRANCH "converted to kpp"
#define BUILD_DATE %(BUILD_DATE)s
#define BUILD_TIME %(BUILD_TIME)s
#define BUILD_PLATFORM "Linux"
#ifdef BLENDER_RELEASE
#  define BUILD_TYPE "Release"
#else
#  define BUILD_TYPE "Debug"
#endif
#define BUILD_CFLAGS "build.kpp's"
#define BUILD_CXXFLAGS "none: compiled by kpp"
#define BUILD_LINKFLAGS "build.kpp's"
#define BUILD_SYSTEM "kpp"
''' % said)
if os.path.exists(out + '/generated/source/creator/buildinfo_static.h'):
    os.remove(out + '/generated/source/creator/buildinfo_static.h')
print('port: %d C sources, %d of them arrays, %d libraries' % (len(sources), len(arrays), len(libraries)))

# The C headers that the code imports, as kpp reads them: all in one C file, with its definitions before them
with open(work + '/cinclude.txt') as f:
    folders = [line.strip() for line in f if line.strip()]
wrapper, seen = '', set()
for path in sorted(glob.glob(out + '/**/*.kpp', recursive=True)):
    if os.path.basename(path) != 'c-imports.kpp' and '/kpp/' not in path:
        continue
    with open(path, encoding='utf-8') as f:
        text = f.read()
    for kind, name, value in re.findall(r'^extern "C" (define|import) "?([^";= ]+)"?(?: = ([^;]*))?;', text, re.M):
        if kind == 'define':
            wrapper = '#define %s %s\n' % (name, value) + wrapper
        elif name not in seen:
            seen.add(name)
            wrapper += '#include <%s>\n' % ('immintrin.h' if name == 'intrin.h' else name)
os.makedirs(out + '.imports', exist_ok=True)
with open(out + '.imports/all.c', 'w') as f:
    f.write(wrapper)
command = [CLANG, '-x', 'c', '-w', '-M', '-D_GNU_SOURCE'] + ['-I' + f for f in folders] + [out + '.imports/all.c']
text = subprocess.run(command, check=True, capture_output=True, text=True).stdout.replace('\\\n', ' ').split(':', 1)[1]
used = []
for path in re.split(r'(?<!\\)\s+', text.strip()):
    at = max((f for f in folders if path.startswith(f + '/')), key=len, default=None)
    if place(path) is None or os.path.normpath(path) == out + '.imports/all.c':
        continue
    copy(path)
    if at and at not in used:
        used.append(at)
cIncludes = [place(f) for f in folders if f in used]
print('port: %d C headers imported, from %d folders' % (len(seen), len(cIncludes)))

# What the program links beside its own code: the prebuilt libraries at their paths below lib/linux_x64/, the shared ones in
# bin/lib/ with those that they need, the system's by name
with open(work + '/link-arguments.txt') as f:
    arguments = [line.rstrip('\n') for line in f if line.strip()]
static, shared, system, options = [], [], [], []
at = 0
while at < len(arguments):
    a = arguments[at]
    at += 1
    if a.startswith(('-Wl,-rpath,', '-Wl,--version-script=')) or a.endswith('/c-objects/libc-sources.a'):
        continue
    if a == '-Xlinker':
        options.append('-Wl,' + arguments[at])
        at += 1
    elif a.startswith('-l'):
        system.append(a[2:])
    elif a.startswith('-'):
        options.append(a)
    elif a.endswith('.a'):
        static.append(a)
    elif place(a):
        shared.append(a)
    else:
        system.append(re.match(r'lib(.*)\.so', os.path.basename(a)).group(1))


def dynamic(path, tag):
    text = subprocess.run(['readelf', '-d', path], check=True, capture_output=True, text=True).stdout
    return re.findall(r'\(%s\).*\[(.*)\]' % tag, text)


prebuiltShared = {}
for path in sorted(glob.glob(prebuilt + '/*/lib/*.so*')):
    prebuiltShared.setdefault(os.path.basename(path), path)
queue, needed = list(shared), collections.OrderedDict()
# (loaded by name where they are used: SYCL's loader takes its adapter for Intel's cards, Cycles AMD's ray tracing)
queue += [prebuiltShared[n] for n in ('libur_adapter_level_zero_v2.so.0',) if n in prebuiltShared]
queue += [p for n, p in prebuiltShared.items() if re.fullmatch(r'libhiprt\d+\.so', n)]
# (and Open Image Denoise its part for each kind of processor and card, from its own folder)
if any('/openimagedenoise/' in path for path in shared):
    queue += [p for n, p in prebuiltShared.items() if re.fullmatch(r'libOpenImageDenoise_device_\w+\.so\.[\d.]+', n)]
while queue:
    path = queue.pop(0)
    name = (dynamic(path, 'SONAME') or [os.path.basename(path)])[0]
    if name in needed:
        continue
    needed[name] = path
    queue += [prebuiltShared[n] for n in dynamic(path, 'NEEDED') if n in prebuiltShared]
staticTo = [place(p) if p.startswith(work + '/') else 'lib/linux_x64' + p[len(prebuilt):] for p in static]
jobs = list(zip(static, staticTo)) + [(path, 'bin/lib/' + name) for name, path in needed.items()]
list(pool.map(lambda job: stripped(*job), jobs))
linked = ['bin/lib/' + (dynamic(path, 'SONAME') or [os.path.basename(path)])[0] for path in shared]
copy(checkout + '/source/creator/symbols_unix.map')
print('port: %d static libraries, %d shared ones, %d of the system' % (len(static), len(needed), len(system)))

# Its data files, scripts and Python, by the install step of Blender's own build, without the programs and shared libraries
# that it installs beside them; the translations are compiled from their .po files, as Blender's build does
build = work + '/cmake'
if not glob.glob(build + '/source/creator/*.mo'):
    text = subprocess.run(['ninja', '-C', build, '-t', 'targets', 'all'], check=True, capture_output=True, text=True).stdout
    subprocess.run(['ninja', '-C', build] + re.findall(r'^(source/creator/\w+\.mo):', text, re.M), check=True, stdout=subprocess.DEVNULL)
with open(build + '/source/creator/cmake_install.cmake') as f:
    blocks = re.split(r'(?m)^(?=if\(CMAKE_INSTALL_COMPONENT STREQUAL)', f.read())
left = ('/bin/blender', '/lib/libbf_intern_', '/bin/lib/', '/vulkan/lib/libvulkan.so"', '/creator/blender.1"')
with open(out + '.imports/install.cmake', 'w') as f:
    f.write(''.join(b for b in blocks if not any(l in b for l in left)))
subprocess.run(['cmake', '-DCMAKE_INSTALL_PREFIX=' + out + '/bin', '-P', out + '.imports/install.cmake'], check=True, stdout=subprocess.DEVNULL)
python = '%s/bin/%s/python' % (out, version)
installed = [p for p in glob.glob(python + '/**/*', recursive=True) if os.path.isfile(p)]
for path in installed:
    if path.endswith('.a'):  # (Python's own library, which the program holds)
        os.remove(path)
binaries = [p for p in installed if re.search(r'\.so(\.\d+)*$', p) or p.startswith(python + '/bin/')]
list(pool.map(lambda p: subprocess.run([OBJCOPY, '--strip-debug', p], check=True), binaries))
# (Python's packages of libraries that this Blender is built without, or whose C++ it has converted: their modules need
# the prebuilt shared library)
packages = glob.glob(python + '/lib/*/site-packages')[0]
without = collections.OrderedDict()
for path in binaries:
    lacks = [n for n in dynamic(path, 'NEEDED') if n in prebuiltShared and n not in needed]
    if lacks and path.startswith(packages + '/'):
        without.setdefault(os.path.relpath(path, packages).split('/')[0], lacks[0])
for name in without:
    path = os.path.join(packages, name)
    shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
print('port: without the Python packages %s' % ', '.join('%s (%s)' % w for w in without.items()))
for path in [checkout + '/COPYING', checkout + '/AUTHORS'] + sorted(glob.glob(checkout + '/doc/license/*license*')):
    if os.path.isfile(path):
        copy(path)

# build.kpp's lists
def listed(items, indent, width=120):
    lines, line = [], ''
    for item in items:
        piece = '"%s",' % item.replace('\\', '\\\\').replace('"', '\\"')
        if line and len(indent) + len(line) + 1 + len(piece) > width:
            lines.append(indent + line)
            line = ''
        line += (' ' if line else '') + piece
    return '\n'.join(lines + [indent + line.rstrip(',')])


cLibraries, text = [], ''
for folder, (members, includes, defines) in libraries.items():
    name = {'generated/intern/ghost/libwayland': 'wayland-protocols'}.get(
        folder, [p for p in folder.split('/') if p not in ('intern', 'src', 'source')][-1])
    assert name not in cLibraries, name
    cLibraries.append(name)
    everything = {os.path.relpath(p, out) for p in glob.glob(os.path.join(out, folder) + '/**/*.c', recursive=True)}
    lists = [listed(l, ' ' * 11).lstrip() if l else '' for l in ([folder] if everything == set(members) else members, includes, defines)]
    line = '  cLibrary(project, "%s", {%s}, {%s}, {%s});' % (name, *lists)
    text += (line if len(line) <= 120 and '\n' not in line else
             '  cLibrary(project, "%s", {%s},\n          {%s},\n          {%s});' % (name, *lists)) + '\n'
with open(here + '/port/build.kpp') as f:
    description = f.read()
for name, value in (('C-LIBRARIES', text.rstrip('\n')), ('C-LIBRARY-NAMES', listed(['data'] + cLibraries, ' ' * 8)),
                    ('C-INCLUDES', listed(cIncludes, ' ' * 8)), ('OPTIONS', listed(options, ' ' * 8)),
                    ('LIBRARIES', listed(staticTo + linked, ' ' * 8)), ('SYSTEM-LIBRARIES', listed(system, ' ' * 8))):
    assert description.count('@%s@' % name) == 1, name
    description = re.sub(r'(?m)^ *@%s@$' % name, lambda m: value, description)
with open(out + '/build.kpp', 'w') as f:
    f.write(description.replace('@VERSION@', version))
with open(here + '/port/README.md') as f:
    readme = f.read()
with open(out + '/README.md', 'w') as f:
    f.write(readme.replace('@KPP@', re.search('minimumKpp = "([^"]+)"', description).group(1))
            .replace('@TESTS-KPP@', re.search('TestsKpp = "([^"]+)"', description).group(1)))
shutil.copyfile(here + '/port/gitignore', out + '/.gitignore')
with open(out + '/.gitattributes', 'w') as f:
    f.write('# Every file as it is: the conversion keeps the line ends of its source.\n* -text\n')
shutil.rmtree(out + '.imports')
print('port: written to %s' % out)
