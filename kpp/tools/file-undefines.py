#!/usr/bin/env python3
# The -D flags of Blender's C++ sources that a file of the tree is preprocessed without (kpp/run.sh, step 4): kpp's
# converter's file-undefines.txt (SourceConfiguration, compiler/src/Converter/HeaderMacros.inl). The conversion
# predefines every flag of every C++ source (tools/tree.py's defines.txt), where each target of Blender's build has its
# own: quadriflow's sources are built without the WITH_TBB and WITH_CUDA of Cycles' and blenlib's targets, wm_draw.cc
# without WITH_OPENSUBDIV, the function nodes without WITH_MATERIALX, and the conversion took the branches of builds
# that have them. A source is listed with the flags its command line lacks, and a header with those that the command
# line of every source that reaches it lacks (quadriflow's hierarchy.hpp, which only quadriflow's sources reach, none of
# them with WITH_CUDA). Where the sources that reach a header differ, the header keeps the flag, and the converter checks
# that a file without it reads the header alike but for a class's or an enum's members. Only the flags that an #if line
# of the file, or of a file it reaches, tests are listed.
# usage: file-undefines.py CHECKOUT BUILD TREE WORKDIR OUT
#   (WORKDIR: tree.py's, with commands.json, defines.txt and includes.pickle; OUT: written)
import collections, json, os, pickle, re, shlex, sys

checkout, build, tree, work = (os.path.realpath(a) for a in sys.argv[1:5])
out = sys.argv[5]


# (the C++ libraries converted with Blender, tools/libraries.py's: their files are the tree's at lib/NAME/)
converted = []
if os.path.exists(os.path.join(work, 'libraries.txt')):
    for line in open(os.path.join(work, 'libraries.txt')):
        name, prebuilt, source, built, headers, configured = line.split()
        converted.append((os.path.join('lib', name), os.path.realpath(source)))
        converted.append((os.path.join('lib', name, 'generated'), os.path.realpath(configured)))


def relative(path):
    # (tree.py's: a file's path in the tree)
    for folder, source in converted:
        if path.startswith(source + '/'):
            return os.path.join(folder, os.path.relpath(path, source))
    return os.path.relpath(path, build if path.startswith(build + '/') else checkout)


program = set()
for line in open(os.path.join(work, 'defines.txt')):
    m = re.match(r'#define (\w+)', line)
    if m:
        program.add(m.group(1))
missing = {}  # source -> the program's flags its command line lacks
for entry in json.load(open(os.path.join(work, 'commands.json'))):
    arguments = shlex.split(entry['command'])
    flags = set()
    for i, a in enumerate(arguments):
        if a == '-D' and i + 1 < len(arguments):
            flags.add(arguments[i + 1].partition('=')[0])
        elif a.startswith('-D'):
            flags.add(a[2:].partition('=')[0])
    missing[entry['path']] = program - flags
children, reached, through = pickle.load(open(os.path.join(work, 'includes.pickle'), 'rb'))
includes = collections.defaultdict(set)  # file -> the files of the tree it includes
for includer, found in children.items():
    if not os.path.exists(os.path.join(tree, relative(includer))):
        continue
    for path, normal in found:
        if os.path.exists(os.path.join(tree, relative(normal))):
            includes[relative(includer)].add(relative(normal))
# (and those that a prebuilt library's header it includes includes: OpenImageIO's, Imath's)
for includer, found in through.items():
    includes[relative(includer)].update(relative(normal) for prebuilt, normal in found)


def closure(start):
    seen, stack = {start}, [start]
    while stack:
        for f in includes[stack.pop()]:
            if f not in seen:
                seen.add(f)
                stack.append(f)
    return seen


condition = re.compile(r'^\s*#\s*(?:if|ifdef|ifndef|elif|elifdef|elifndef)\b(.*)$')
testedIn = {}


def tested(f):
    # (the program's flags an #if line of the file names)
    if f not in testedIn:
        names = set()
        lines = open(os.path.join(tree, f), errors='replace').read().split('\n')
        for i, line in enumerate(lines):
            m = condition.match(line)
            if m:
                text = m.group(1)
                while text.rstrip().endswith('\\') and i + 1 < len(lines):
                    i += 1
                    text = text.rstrip()[:-1] + ' ' + lines[i]
                text = re.sub(r'/\*.*?\*/', ' ', text)
                text = re.sub(r'//.*', '', text)
                names.update(re.findall(r'\b[A-Za-z_]\w*\b', text))
        testedIn[f] = names & program
    return testedIn[f]


# (each file: the flags that every source reaching it lacks)
lacking = {}
for source, lacks in missing.items():
    for f in closure(source):
        lacking[f] = lacking[f] & lacks if f in lacking else set(lacks)
listed = {}
for f, lacks in lacking.items():
    if lacks:
        names = lacks & set().union(*(tested(g) for g in closure(f)))
        if names:
            listed[f] = names
with open(out, 'w') as o:
    o.write('# The -D flags of the conversion (tools/tree.py\'s defines.txt) that each file is preprocessed without: those its\n'
            '# build lacks, a header\'s those that every source that reaches it lacks (tools/file-undefines.py).\n')
    for f in sorted(listed):
        o.write(f'{f}: {" ".join(sorted(listed[f]))}\n')
sources = sum(1 for f in listed if f in missing)
print(f'file-undefines.py: {sources} sources and {len(listed) - sources} headers preprocessed without some of the build\'s '
      f'-D flags ({len(set().union(*listed.values())) if listed else 0} flags)')
