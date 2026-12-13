#!/usr/bin/env python3
# The C++ libraries converted with Blender (kpp/run.sh, kpp/libraries.txt): each one's source, as Blender's build of
# its prebuilt libraries takes it (build_files/build_environment/cmake/versions.cmake: the archive and its hash, from
# Blender's mirror of the libraries' sources), configured with CMake as the tree's other C++ is built (clang 19, C++20)
# for its compile commands, which tools/tree.py adds to the executable's: the library's sources and headers are files
# of the tree (lib/NAME/...), converted with Blender's, and Blender's own sources find its headers in the source's
# include folder, which takes the place of the prebuilt library's (lib/linux_x64/NAME/include) on their command lines.
# usage: libraries.py CHECKOUT LIST WORKDIR
#   LIST     kpp/libraries.txt: `NAME PREFIX OPTION...` per library: its folder in lib/linux_x64, the prefix of its
#            variables in versions.cmake, the options of its CMake configuration; `NAME without FLAG...`, the flags its
#            compile commands are converted without; and `NAME headers PREBUILT SOURCE`, the folder of its headers in the
#            prebuilt library and in its source, where they are not include and include (Eigen's: include/eigen3 and .);
#            and `NAME patch DIFF...`, the patches of build_files/build_environment/patches Blender's build of the library
#            applies to its source (build_files/build_environment/cmake/NAME.cmake's PATCH_COMMAND), applied the same way
#   WORKDIR  written: libraries/downloads/ (the archives), libraries/NAME/source, build and commands.json (its compile
#            commands, without those flags; none for a library of headers alone), and libraries.txt (for tree.py: `NAME
#            PREBUILT_INCLUDE SOURCE COMMANDS HEADERS` per library, HEADERS the source's folder of its headers)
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


downloads = os.path.join(work, 'libraries', 'downloads')
os.makedirs(downloads, exist_ok=True)
written = []
libraries, without, headers, patches = [], {}, {}, {}
for line in open(listed):
    words = line.split('#', 1)[0].split()
    if len(words) > 1 and words[1] == 'without':
        without.setdefault(words[0], set()).update(words[2:])
    elif len(words) == 4 and words[1] == 'headers':
        headers[words[0]] = (words[2], words[3])
    elif len(words) > 2 and words[1] == 'patch':
        patches.setdefault(words[0], []).extend(words[2:])
    elif words:
        libraries.append((words[0], words[1], words[2:]))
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
    stamp = os.path.join(folder, 'configured.txt')
    configuration = archive + ' ' + ' '.join(options) + ''.join(' patch ' + p for p in patches.get(name, []))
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
        result = subprocess.run(['cmake', '-S', source, '-B', build, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release',
                                 '-DCMAKE_C_COMPILER=clang-19', '-DCMAKE_CXX_COMPILER=clang++-19', '-DCMAKE_CXX_STANDARD=20',
                                 '-DCMAKE_CXX_SCAN_FOR_MODULES=OFF', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON'] + options,
                                capture_output=True, text=True)
        if result.returncode != 0:
            sys.exit(f'libraries.py: {name} does not configure:\n{result.stdout[-2000:]}{result.stderr[-2000:]}')
        open(stamp, 'w').write(configuration)
    commands = []
    # (a library of headers alone, Eigen, compiles nothing: CMake writes no compile commands for it)
    compiled = os.path.join(build, 'compile_commands.json')
    for entry in json.load(open(compiled)) if os.path.exists(compiled) else []:
        arguments = shlex.split(entry['command'])
        kept = [a for a in arguments if a not in without.get(name, set())]
        commands.append(dict(entry, command=shlex.join(kept)))
    with open(os.path.join(folder, 'commands.json'), 'w') as out:
        json.dump(commands, out, indent=0)
    inPrebuilt, inSource = headers.get(name, ('include', 'include'))
    prebuilt = os.path.normpath(os.path.join(checkout, 'lib', 'linux_x64', name, inPrebuilt))
    written.append(f'{name} {prebuilt} {source} {os.path.join(folder, "commands.json")} '
                   f'{os.path.normpath(os.path.join(source, inSource))}\n')
    print(f'libraries: {name} {archive}, configured in {os.path.relpath(build, work)}, {len(commands)} compile commands'
          + (f' without {" ".join(sorted(without[name]))}' if name in without else ''))
with open(os.path.join(work, 'libraries.txt'), 'w') as out:
    out.writelines(written)
