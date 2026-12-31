#!/usr/bin/env python3
# The C++ libraries converted with Blender (kpp/run.sh, kpp/libraries.txt): each one's source, as Blender's build of
# its prebuilt libraries takes it (build_files/build_environment/cmake/versions.cmake: the archive and its hash, from
# Blender's mirror of the libraries' sources), configured with CMake, or Meson, as the tree's other C++ is built (clang
# 19, C++20) for its compile commands, which tools/tree.py adds to the executable's: the library's sources and headers
# are files of the tree (lib/NAME/...), converted with Blender's. The files that include its headers as the prebuilt
# library has them (Blender's own sources, and those of another library converted, which Blender's build configures
# against the prebuilt one) find the source's in libraries/NAME/include, which takes the place of
# lib/linux_x64/NAME/include on their command lines: a link at each of the prebuilt headers' paths to the file of the
# source, or the one CMake wrote in the build folder (Imath's ImathConfig.h), that Blender's build of the library
# installs there. So a library may have its headers anywhere in its source: Eigen's in its top folder, prebuilt in
# include/eigen3; OpenEXR's in three folders, prebuilt in one.
# usage: libraries.py CHECKOUT LIST WORKDIR
#   LIST     kpp/libraries.txt: `NAME PREFIX OPTION...` per library: its folder in lib/linux_x64, the prefix of its
#            variables in versions.cmake, the options of its CMake configuration (${LIBDIR} in one is the checkout's
#            lib/linux_x64, as in Blender's NAME.cmake), or after the word `meson` those of its Meson one (ThorVG's;
#            the meson program is the one MESON names, or the PATH's); `NAME without FLAG...`, the flags its compile
#            commands are converted without (-DMACRO also with any value, -DMACRO=VALUE); and `NAME patch DIFF...`, the
#            patches of build_files/build_environment/patches Blender's build of the library applies to its source
#            (build_files/build_environment/cmake/NAME.cmake's PATCH_COMMAND), applied the same way; `NAME targets
#            TARGET...`, the targets of its CMake to convert, with those they link, directly or not (abseil's that
#            ceres links), where not all of them are; `NAME also PATH...`, files that the prebuilt library's headers
#            include and it does not have (abseil's .inc, of which Blender's build keeps the .h alone), linked as its
#            headers; `NAME finds LIBRARY...`, other libraries of lib/linux_x64 whose headers its own include, where the
#            prebuilt library's have a copy of them (OpenImageIO's {fmt}), linked beside its headers, for the commands that
#            find those; `NAME installed`, a library that lib/linux_x64 does not have, since Blender's build links it into
#            another's (yaml-cpp and pystring, in OpenColorIO's): it is built and installed, with CMake, in
#            libraries/NAME/installed, which takes the place of the prebuilt one: ${INSTALLED}/NAME/installed in the
#            options of a library after it; `NAME imported`, such a library that is C (expat, minizip-ng): installed
#            the same, not converted, its headers imported as those of kpp/c-libraries.txt; `NAME headers PATH...`, the
#            C++ headers of a C library, classes over its C functions (shaderc's shaderc.hpp), converted: copies of them
#            are the library's source, its other headers stay imported; the library is an `imported` one, or a prebuilt
#            one of lib/linux_x64 that has no line of its own; `NAME links LIBRARY...`, other prebuilt libraries that such
#            a one calls and that are converted (link-arguments.py); `NAME cmakelists FILE`, the CMakeLists.txt that Blender's
#            build gives a library without one, of the same patches folder; and `NAME folder PATH`, the folder of its
#            source with its CMakeLists.txt, where that is not the top one (NAME.cmake's SOURCE_SUBDIR)
#   WORKDIR  written: libraries/downloads/ (the archives), libraries/NAME/source, build and commands.json (its compile
#            commands, without those flags; none for a library of headers alone), include (the links), and libraries.txt
#            (for tree.py: `NAME PREBUILT_INCLUDE SOURCE COMMANDS HEADERS BUILD` per library, HEADERS the links' folder)
import hashlib, json, os, re, shlex, shutil, subprocess, sys, tarfile

checkout, listed, work = sys.argv[1:4]
checkout, work = os.path.realpath(checkout), os.path.realpath(work)
mirror = 'https://projects.blender.org/blender/lib-source/media/branch/main/'

variables = {}
for m in re.finditer(r'^\s*set\((\w+)\s+([^)\n]*)\)', open(os.path.join(checkout, 'build_files/build_environment/cmake/versions.cmake')).read(), re.M):
    variables[m.group(1)] = m.group(2).strip().strip('"')


def value(name):
    text = variables[name]
    while '${' in text:
        text = re.sub(r'\$\{(\w+)\}', lambda m: variables[m.group(1)], text)
    return text


def linkHeaders(name, prebuilt, roots, view):
    # The links of VIEW: for each prebuilt header, the file of ROOTS (the source, the build folder) with its name and
    # its text, the one whose path ends most as the header's where several have them (Eigen's InternalHeaderCheck.h, one
    # in each module). A header whose text no file has is linked to the one of its name, and printed (a file that CMake
    # writes otherwise for the options of libraries.txt); one that no file is named as is left out, and printed: a
    # source that includes it does not preprocess then (tree.py), so that none is taken from the prebuilt library.
    files = {}
    for root in roots:
        for folder, _, names in os.walk(root):
            for n in names:
                files.setdefault(n, []).append(os.path.join(folder, n))

    def content(path):
        with open(path, 'rb') as f:
            return f.read()

    def common(a, b):
        return len(os.path.commonprefix([a.split('/')[::-1], b.split('/')[::-1]]))

    if os.path.exists(view):
        shutil.rmtree(view)
    count = 0
    for folder, _, names in os.walk(prebuilt):
        for n in sorted(names):
            header = os.path.join(folder, n)
            path = os.path.relpath(header, prebuilt)
            named = [f for f in files.get(n, []) if os.path.isfile(f)]
            same = [f for f in named if content(f) == content(header)]
            if not named:
                print(f'libraries: {name}: no file of the source or the build is the prebuilt {path}')
                continue
            best = max(common(header, f) for f in same or named)
            found = [f for f in same or named if common(header, f) == best]
            # (one of the source that its CMake copies to the build folder too, OpenEXR's openexr_version.h: the source's,
            # which the headers beside it include)
            if len(found) > 1 and same:
                found = [f for f in found if f.startswith(roots[0] + '/')] or found
            # (and where none has its text, the one CMake wrote in the build folder, ceres' export.h, not the one its source
            # has for builds without CMake)
            if len(found) > 1 and not same:
                found = [f for f in found if f.startswith(roots[1] + '/')] or found
            if len(found) > 1:
                sys.exit(f'libraries.py: {name}: the prebuilt {path} may be any of {", ".join(found)}')
            if not same:
                print(f'libraries: {name}: {found[0]} is not as the prebuilt {path}')
            link = os.path.join(view, path)
            os.makedirs(os.path.dirname(link), exist_ok=True)
            os.symlink(found[0], link)
            count += 1
    for path in also.get(name, []):
        os.symlink(os.path.join(roots[0], path), os.path.join(view, path))
    for library in finds.get(name, []):
        include = os.path.join(checkout, 'lib', 'linux_x64', library, 'include')
        for n in os.listdir(include):
            os.symlink(os.path.join(include, n), os.path.join(view, n))
    return count


def convertedHeaders(name, include):
    # The line of libraries.txt for the C++ headers of a C library, `NAME headers`: copies of them below cxx/, the source
    # tree.py converts, and the links of its headers, to those copies and, for its C headers, to the library's own files,
    # which are no file of a source: imported.
    folder = os.path.join(work, 'libraries', name)
    copies, view, built = os.path.join(folder, 'cxx'), os.path.join(folder, 'include'), os.path.join(folder, 'commands.json')
    for old in (copies, view):
        if os.path.exists(old):
            shutil.rmtree(old)
    for path in cxxHeaders[name]:
        os.makedirs(os.path.dirname(os.path.join(copies, path)), exist_ok=True)
        shutil.copy(os.path.join(include, path), os.path.join(copies, path))
    for directory, _, names in os.walk(include):
        for n in names:
            path = os.path.relpath(os.path.join(directory, n), include)
            os.makedirs(os.path.dirname(os.path.join(view, path)), exist_ok=True)
            os.symlink(os.path.join(copies if path in cxxHeaders[name] else include, path), os.path.join(view, path))
    with open(built, 'w') as out:
        json.dump([], out)
    return f'{name} {include} {copies} {built} {view} {copies}\n'


def linkedTargets(name, graph):
    # the targets of libraries.txt's `NAME targets` and all they link: CMake's own graph of the targets (--graphviz), a
    # node for each (its label the target's name, then its aliases), an edge to each target it links
    text = open(graph).read()
    names = dict(re.findall(r'^\s*"(node\d+)"\s*\[\s*label\s*=\s*"([^"\\]+)', text, re.M))
    links = {}
    for a, b in re.findall(r'^\s*"(node\d+)"\s*->\s*"(node\d+)"', text, re.M):
        links.setdefault(names[a], set()).add(names[b])
    taken, left = set(), list(targets[name])
    for target in left:
        if target not in names.values():
            sys.exit(f'libraries.py: {name} has no target {target}')
    while left:
        target = left.pop()
        if target not in taken:
            taken.add(target)
            left.extend(links.get(target, ()))
    return taken


def absolute(arguments, directory):
    # Meson's command line as CMake writes one: its -I folders, relative to the build's, as full paths (tree.py compares
    # them with the folders clang found the headers in), and without the dependency file (-MD -MQ TARGET -MF FILE)
    out, i = [], 0
    while i < len(arguments):
        a = arguments[i]
        if a in ('-MQ', '-MF'):
            i += 1
        elif a.startswith('-I') and len(a) > 2:
            out.append('-I' + os.path.normpath(os.path.join(directory, a[2:])))
        elif a != '-MD':
            out.append(a)
        i += 1
    return out


downloads = os.path.join(work, 'libraries', 'downloads')
os.makedirs(downloads, exist_ok=True)
written = []
libraries, without, patches, targets, also, finds, cxxHeaders = [], {}, {}, {}, {}, {}, {}
cmakelists, subfolders = {}, {}
installed, imported = set(), set()
for line in open(listed):
    words = line.split('#', 1)[0].split()
    if len(words) > 1 and words[1] == 'without':
        without.setdefault(words[0], set()).update(words[2:])
    elif len(words) > 2 and words[1] == 'patch':
        patches.setdefault(words[0], []).extend(words[2:])
    elif len(words) > 2 and words[1] == 'targets':
        targets.setdefault(words[0], []).extend(words[2:])
    elif len(words) > 2 and words[1] == 'also':
        also.setdefault(words[0], []).extend(words[2:])
    elif len(words) > 2 and words[1] == 'finds':
        finds.setdefault(words[0], []).extend(words[2:])
    elif len(words) > 2 and words[1] == 'headers':
        cxxHeaders.setdefault(words[0], []).extend(words[2:])
    elif len(words) > 2 and words[1] == 'links':
        pass  # (link-arguments.py's)
    elif len(words) == 3 and words[1] == 'cmakelists':
        cmakelists[words[0]] = words[2]
    elif len(words) == 3 and words[1] == 'folder':
        subfolders[words[0]] = words[2]
    elif len(words) == 2 and words[1] in ('installed', 'imported'):
        installed.add(words[0])
        if words[1] == 'imported':
            imported.add(words[0])
    elif words:
        libdir = os.path.join(checkout, 'lib', 'linux_x64')
        libraries.append((words[0], words[1], [w.replace('${LIBDIR}', libdir).replace('${INSTALLED}', os.path.join(work, 'libraries'))
                                               for w in words[2:]]))
for name, prefix, options in libraries:
    archive, digest, kind = value(prefix + '_FILE'), value(prefix + '_HASH').lower(), value(prefix + '_HASH_TYPE').lower()
    path = os.path.join(downloads, archive)
    if not os.path.exists(path) or hashlib.new(kind, open(path, 'rb').read()).hexdigest() != digest:
        subprocess.run(['curl', '-fsSL', '--retry', '4', '-o', path + '.part', mirror + archive], check=True)
        os.replace(path + '.part', path)
    if hashlib.new(kind, open(path, 'rb').read()).hexdigest() != digest:
        sys.exit(f'libraries.py: {archive} is not the archive versions.cmake names ({kind} {digest})')
    folder = os.path.join(work, 'libraries', name)
    source, build = os.path.join(folder, 'source'), os.path.join(folder, 'build')
    stamp, graph = os.path.join(folder, 'configured.txt'), os.path.join(folder, 'targets.dot')
    configuration = archive + ' ' + ' '.join(options) + ''.join(' patch ' + p for p in patches.get(name, [])) \
        + (' targets' if name in targets else '') \
        + ''.join(f' {word} {of[name]}' for word, of in (('cmakelists', cmakelists), ('folder', subfolders)) if name in of) \
        + (' installed' if name in installed else '')
    if not os.path.exists(stamp) or open(stamp).read() != configuration:
        if os.path.exists(folder):
            shutil.rmtree(folder)
        unpacked = os.path.join(folder, 'unpacked')
        os.makedirs(unpacked)
        with tarfile.open(path) as tar:
            tar.extractall(unpacked, filter='data')
        (top,) = os.listdir(unpacked)
        os.rename(os.path.join(unpacked, top), source)
        os.rmdir(unpacked)
        for diff in patches.get(name, []):
            with open(os.path.join(checkout, 'build_files/build_environment/patches', diff)) as text:
                result = subprocess.run(['patch', '-p', '1', '-d', source], stdin=text, capture_output=True, text=True)
            if result.returncode != 0:
                sys.exit(f'libraries.py: {diff} does not apply to {name}:\n{result.stdout[-2000:]}{result.stderr[-2000:]}')
        if name in cmakelists:
            shutil.copy(os.path.join(checkout, 'build_files/build_environment/patches', cmakelists[name]), os.path.join(source, 'CMakeLists.txt'))
        if options[:1] == ['meson']:
            configure = [os.environ.get('MESON', 'meson'), 'setup', '--prefix', os.path.join(folder, 'install'), '--libdir', 'lib',
                         '--default-library', 'static', '-Dbuildtype=release', '-Dcpp_std=c++20'] + options[1:] + [build, source]
        else:
            configure = ['cmake', '-S', os.path.join(source, subfolders.get(name, '')), '-B', build, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release',
                         '-DCMAKE_C_COMPILER=clang-19', '-DCMAKE_CXX_COMPILER=clang++-19', '-DCMAKE_CXX_STANDARD=20',
                         '-DCMAKE_CXX_SCAN_FOR_MODULES=OFF', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON'] + options \
                + ([f'-DCMAKE_INSTALL_PREFIX={os.path.join(folder, "installed")}'] if name in installed else []) \
                + ([f'--graphviz={graph}'] if name in targets else [])
        try:
            result = subprocess.run(configure, capture_output=True, text=True, env=dict(os.environ, CC='clang-19', CXX='clang++-19'))
        except FileNotFoundError:
            sys.exit(f'libraries.py: {name} needs the program {configure[0]} (kpp/README.md, the pipeline)')
        if result.returncode != 0:
            sys.exit(f'libraries.py: {name} does not configure:\n{result.stdout[-2000:]}{result.stderr[-2000:]}')
        if name in installed:
            result = subprocess.run(['cmake', '--build', build, '--target', 'install'], capture_output=True, text=True)
            if result.returncode != 0:
                sys.exit(f'libraries.py: {name} does not build:\n{result.stdout[-2000:]}{result.stderr[-2000:]}')
        open(stamp, 'w').write(configuration)
    if name in imported:
        print(f'libraries: {name} {archive}, C, installed in {os.path.relpath(os.path.join(folder, "installed"), work)}'
              + (f', {" ".join(cxxHeaders[name])} converted' if name in cxxHeaders else ''))
        if name in cxxHeaders:
            written.append(convertedHeaders(name, os.path.join(folder, 'installed', 'include')))
        continue
    commands = []
    # (a library of headers alone, Eigen, compiles nothing: CMake writes no compile commands for it)
    compiled = os.path.join(build, 'compile_commands.json')
    entries = json.load(open(compiled)) if os.path.exists(compiled) else []
    taken = linkedTargets(name, graph) if name in targets else None
    for entry in entries:
        arguments = shlex.split(entry['command'])
        # (the object's folder is its target's: absl/log/CMakeFiles/log_globals.dir/globals.cc.o)
        if taken is not None and re.search(r'CMakeFiles/([^/]+)\.dir/', arguments[arguments.index('-o') + 1]).group(1) not in taken:
            continue
        dropped = without.get(name, set())
        kept = [a for a in arguments if a not in dropped and not (a.startswith('-D') and a.partition('=')[0] in dropped)]
        if options[:1] == ['meson']:
            kept = absolute(kept, entry['directory'])
        commands.append(dict(entry, command=shlex.join(kept)))
    with open(os.path.join(folder, 'commands.json'), 'w') as out:
        json.dump(commands, out, indent=0)
    prebuilt = os.path.join(folder, 'installed') if name in installed else os.path.join(checkout, 'lib', 'linux_x64', name)
    prebuilt, view = os.path.join(prebuilt, 'include'), os.path.join(folder, 'include')
    linked = linkHeaders(name, prebuilt, (source, build), view)
    written.append(f'{name} {prebuilt} {source} {os.path.join(folder, "commands.json")} {view} {build}\n')
    print(f'libraries: {name} {archive}, configured in {os.path.relpath(build, work)}, {linked} headers, {len(commands)} compile commands'
          + (f' of {len(entries)}, those of {len(taken)} targets' if taken is not None else '')
          + (f' without {" ".join(sorted(without[name]))}' if name in without else ''))
for name in cxxHeaders:
    if name not in imported:
        if any(name == library[0] for library in libraries):
            sys.exit(f'libraries.py: {name} is converted itself: `{name} headers` is for a C library')
        written.append(convertedHeaders(name, os.path.join(checkout, 'lib', 'linux_x64', name, 'include')))
        print(f'libraries: {name}, prebuilt, C, {" ".join(cxxHeaders[name])} converted')
with open(os.path.join(work, 'libraries.txt'), 'w') as out:
    out.writelines(written)
