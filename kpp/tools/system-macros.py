#!/usr/bin/env python3
# The system headers of Blender's conversion as its C++ build finds them (kpp/run.sh, step 4): the converter's
# system-macros-linux.txt (kpp's SystemHeaders, compiler/src/Converter/PreprocessorConfiguration.inl), for each header
# an #include of the tree names that is no file of the tree (a C library's, a C++ library's, the C runtime's, the C++
# standard library's or the compiler's), the macros an #include of it defines, as clang's -dM of the header alone with
# the build's flags prints them: the predefines' flags (-march=x86-64-v2, -funsigned-char, C++20), the -D flags of the
# C++ sources (defines.txt), and the libraries' folders the build found headers in (library-includes.txt,
# cinclude.txt), before the system's. The converter reads no header that it does not convert: without this file an
# #if of such a macro (Embree's `RTC_VERSION >= 40400` in Cycles, X11's X_HAVE_UTF8_STRING, glibc's __GLIBC__, xmmintrin.h's
# _MM_SET_FLUSH_ZERO_MODE, Python's PY_VERSION_HEX) answered as if it were undefined, taking another branch than the
# build, and `__has_include(<endian.h>)` answered no.
# Only the macros an #if of the tree tests are written, the string macros its code names (inttypes.h's PRId64, which
# the converter writes at their uses as their literals), and those their bodies name in turn (XR_CURRENT_API_VERSION's
# XR_MAKE_VERSION), of each header: those it defines beyond the predefines, or otherwise. A computed include's macro
# (FreeType's `#include FT_GLYPH_H`, the macros ft2build.h defines) is one an #if tests, and the header its body names
# (`<freetype/ftglyph.h>`; BLI_system.h's BLI_SYSTEM_PID_H, `<unistd.h>`) is one the tree includes: the converter
# imports it as an #include of its name. A header that clang does not
# find is `missing <H>` (Windows' and macOS' headers: the converter's error, where its configuration takes a branch that
# includes one, is a branch the build does not take), and one that does not compile alone `failing <H>` where its text,
# or a header of its folder that it names, defines a name the tree tests (an error at an #include of it that the
# configuration takes: the converter cannot know what it defines); others that do not compile alone are left out, as they
# define nothing an #if reads.
# And clang's feature tests, which no -dM prints (`feature` lines, first): those it defines for the build (all but
# __has_c_attribute), and its answer to each query of the tree's #if lines, `__has_cpp_attribute(likely)` 201803L, also
# those a macro of the tree or of a system header asks with its argument (xxhash.h's `XXH_HAS_ATTRIBUTE(noescape)`,
# json.hpp's JSON_HEDLEY_HAS_ATTRIBUTE): without them the converter took fast_float.h's `#ifdef __has_cpp_attribute`
# fallback, and toml.hpp's and Cycles' math_base.h's `#define __has_builtin(x) 0`, where clang has each; it refuses a
# query of a defined test that the file does not answer.
# usage: system-macros.py TREE WORKDIR OUT [JOBS]   (WORKDIR: tree.py's, with run.sh's predefines.txt; writes OUT)
import concurrent.futures, json, os, re, shlex, subprocess, sys

tree, work, out = sys.argv[1:4]
jobs = int(sys.argv[4]) if len(sys.argv) > 4 else os.cpu_count()
# (the tree's sources and headers: those of these extensions, and those of none, Eigen's Eigen/Core and the other module
# headers, as the C++ library's; .inc, Eigen's plugins, written in place in its classes)
extensions = ('.cc', '.cpp', '.hh', '.h', '.hpp', '.inl', '.info', '.tables', '.inc')

# The names the tree's #if lines test, and the headers its #include lines and __has_include name.
condition = re.compile(r'^\s*#\s*(?:if|ifdef|ifndef|elif|elifdef|elifndef)\b(.*)$')
include = re.compile(r'^\s*#\s*include\s*<([^>]+)>')
quoted = re.compile(r'^\s*#\s*include\s*"([^"]+)"')
# (a computed include, `#include FT_FREETYPE_H`: the macro is tested, so that the header that defines it has it, and
# the header its body names is one of the tree's, below)
computed_include = re.compile(r'^\s*#\s*include\s+([A-Za-z_]\w*)\s*(?:/[/*].*)?$')
computed_names = set()
has_include = re.compile(r'__has_include\s*\(\s*[<"]([^>"]+)[>"]\s*\)')
word = re.compile(r'\b[A-Za-z_]\w*\b')
tested, headers, files, named = set(), set(), set(), set()
# (the feature tests: the #if lines, for the queries they ask, and the macros, by name, their parameters and bodies)
feature_tests = ('__has_attribute', '__has_builtin', '__has_cpp_attribute', '__has_c_attribute', '__has_declspec_attribute',
                 '__has_extension', '__has_feature', '__has_warning')
define_line = re.compile(r'^\s*#\s*define\s+([A-Za-z_]\w*)(\([^)]*\))?(.*)$')
conditions, macro_bodies = [], {}  # (macro_bodies: name -> [(parameters or None, body)])


def parameters(spelled):
    # (a function-like macro's parameter names, from `(a, b)`; None for an object-like macro's '')
    if not spelled:
        return None
    inner = spelled[1:-1].strip()
    return [p.strip() for p in inner.split(',')] if inner else []


for root, dirs, names in os.walk(tree):
    files.update(os.path.relpath(os.path.join(root, name), tree) for name in names)
for root, dirs, names in os.walk(tree):
    for name in names:
        path = os.path.join(root, name)
        if not name.endswith(extensions) and '.' in name:
            continue
        lines = open(path, errors='replace').read().split('\n')
        for i, line in enumerate(lines):
            m = condition.match(line)
            if m:
                text = m.group(1)
                while text.rstrip().endswith('\\') and i + 1 < len(lines):
                    i += 1
                    text = text.rstrip()[:-1] + ' ' + lines[i]
                text = re.sub(r'/\*.*?\*/', ' ', text)
                text = re.sub(r'//.*', '', text)
                tested.update(re.findall(r'\b[A-Za-z_]\w*\b', text))
                headers.update(has_include.findall(text))
                conditions.append(text)
                continue
            m = define_line.match(line)
            if m:
                body, j = m.group(3), i
                while body.rstrip().endswith('\\') and j + 1 < len(lines):
                    j += 1
                    body = body.rstrip()[:-1] + ' ' + lines[j]
                body = re.sub(r'//.*', '', re.sub(r'/\*.*?\*/', ' ', body))
                macro_bodies.setdefault(m.group(1), []).append((parameters(m.group(2)), body))
            if '#' not in line or not line.lstrip().startswith('#'):
                named.update(word.findall(line))  # (the names its code uses: a string macro's, written out there)
                continue
            m = computed_include.match(line)
            if m:
                tested.add(m.group(1))
                computed_names.add(m.group(1))
                continue
            m = include.match(line) or quoted.match(line)
            if m:
                header = m.group(1)
                # (a quoted include of a file beside the includer or of the tree is the tree's: tree.py wrote each that
                # Clang found as its path in the tree)
                if line.lstrip()[1:].lstrip()[len('include'):].lstrip().startswith('"') and (
                        os.path.exists(os.path.join(root, header)) or header in files):
                    continue
                headers.add(header)
tested.discard('defined')
# (and the names that the text of a macro of the tree's own names, where an #if tests that macro: OpenImageIO's `#if
# OIIO_TIFFLIB_VERSION >= 40500` of `(TIFFLIB_MAJOR_VERSION * 10000 + TIFFLIB_MINOR_VERSION * 100 + TIFFLIB_MICRO_VERSION)`:
# without the minor version the converter took it for 40000, and the Exif data of TIFF files was left out without a word)
through = sorted(tested)
while through:
    for params, body in macro_bodies.get(through.pop(), []):
        for used in word.findall(re.sub(r'"(?:[^"\\]|\\.)*"', ' ', body)):
            if used not in tested and used not in (params or ()):
                tested.add(used)
                through.append(used)
# (and not one that names a file of the tree by its path's end: Blender's own headers, which its build finds by its -I
# folders, `#include <BLI_utildefines.h>`, and Cycles' `#include <bvh/bvh.h>`, which the converter takes for the tree's)
tails = set()
for path in files:
    parts = path.split('/')
    tails.update('/'.join(parts[i:]) for i in range(len(parts)))
# (but one that Clang found in a library's folder or the system's at an #include of the build is that one, whatever file of
# the tree ends so: `<fmt/format.h>` beside OpenImageIO's own detail/fmt/format.h, whose one line includes it, `<string.h>`)
outside = {line.split()[2] for line in open(os.path.join(work, 'library-includes.txt'))}
tails -= outside
headers -= tails

# The build's flags: clang's for the target, the C++ sources' -D flags, the libraries' folders before the system's.
defines = os.path.join(work, 'system-macros-defines.h')
with open(defines, 'w') as f:
    f.write(open(os.path.join(work, 'defines.txt')).read())
folders = []
for line in open(os.path.join(work, 'library-includes.txt')):
    folder = line.split()[1]
    if '/lib/linux_x64/' in folder and folder not in folders:
        folders.append(folder)
# (and the folders of the libraries converted with Blender, as the commands have them, libraries.py's links: the prebuilt
# headers include them, OpenEXR's and OpenImageIO's Imath's, and do not compile without)
views = []
if os.path.exists(os.path.join(work, 'libraries.txt')):
    views = [line.split()[4] for line in open(os.path.join(work, 'libraries.txt'))]
for entry in json.load(open(os.path.join(work, 'commands.json'))):
    for argument in shlex.split(entry['command']):
        folder = re.sub(r'^(-isystem|-I)', '', argument)
        if folder not in folders and any(folder == view or folder.startswith(view + '/') for view in views):
            folders.append(folder)
for line in open(os.path.join(work, 'cinclude.txt')):
    folder = line.strip()
    if folder and folder not in folders and os.path.isdir(folder):
        folders.append(folder)
flags = ['clang++-19', '-std=c++20', '-march=x86-64-v2', '-funsigned-char', '-fPIC', '-include', defines]
for folder in folders:
    flags += ['-I', folder]
flags += ['-dM', '-E', '-x', 'c++', '-']

definition = re.compile(r'^#define ([A-Za-z_]\w*)(\([^)]*\))?(?: (.*))?$')


def macros(text):
    run = subprocess.run(flags, input=text, capture_output=True, text=True)
    if run.returncode != 0:
        return None, run.stderr
    found = {}
    for line in run.stdout.split('\n'):
        m = definition.match(line)
        if m:
            found[m.group(1)] = ((m.group(2) or ''), (m.group(3) or ''))
    return found, ''


base, error = macros('')
if base is None:
    sys.exit('system-macros.py: clang fails without a header: ' + error)


def one(header):
    found, error = macros(f'#include <{header}>\n')
    if found is None:
        return header, None, error
    return header, {name: value for name, value in found.items() if base.get(name) != value}, ''


string_token = re.compile(r'\s*("(?:[^"\\]|\\.)*"|[A-Za-z_]\w*)')


def is_string(name, new, seen=()):
    # (an object-like macro whose body is string literals, through the header's other such macros: glibc's PRId64,
    # `__PRI64_PREFIX "d"`, which the converter writes at the code's uses, `"%" PRId64`, as a C library's)
    params, body = new[name]
    if params or not body.strip() or name in seen:
        return False
    at, text = 0, body.strip()
    while at < len(text):
        m = string_token.match(text, at)
        if not m:
            return False
        token = m.group(1)
        if not token.startswith('"') and not (token in new and is_string(token, new, seen + (name,))):
            return False
        at = m.end()
        while at < len(text) and text[at] == ' ':
            at += 1
    return True


def kept(new):
    # the tested names it defines, the string macros the code names, and the names their bodies use that it defines,
    # in turn
    names = [name for name in new if name in tested or (name in named and is_string(name, new))]
    keep, i = set(names), 0
    while i < len(names):
        params, body = new[names[i]]
        for used in re.findall(r'\b[A-Za-z_]\w*\b', body):
            if used in new and used not in keep:
                keep.add(used)
                names.append(used)
        i += 1
    return keep


def defines_tested(header):
    # (a header clang does not compile alone: whether its text, or a header of its folder it includes, defines a name
    # the tree tests, as far as its folders' files tell)
    for folder in folders + ['/usr/include', '/usr/include/x86_64-linux-gnu', '/usr/lib/llvm-19/lib/clang/19/include']:
        path = os.path.join(folder, header)
        if os.path.isfile(path):
            text = open(path, errors='replace').read()
            for name in re.findall(r'^\s*#\s*define\s+([A-Za-z_]\w*)', text, re.M):
                if name in tested:
                    return name
            return None
    return None


results = {}
with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
    for header, new, error in pool.map(one, sorted(headers)):
        results[header] = (new, error)
    # (and the headers the computed includes name: a body `<freetype/ftglyph.h>` of a system header's macro, ft2build.h's
    # FT_GLYPH_H, or of the tree's own, BLI_system.h's `#define BLI_SYSTEM_PID_H <unistd.h>`, until no new one is named)
    named_headers = re.compile(r'^\s*<([^<>"]+)>\s*$|^\s*"([^<>"]+)"\s*$')
    while True:
        bodies = [body for name in computed_names for params, body in macro_bodies.get(name, []) if params is None]
        for header in results:
            new = results[header][0]
            bodies += [new[name][1] for name in computed_names if new is not None and name in new and not new[name][0]]
        more = set()
        for body in bodies:
            m = named_headers.match(body)
            header = m and (m.group(1) or m.group(2))
            if header and header not in results and header not in tails:
                more.add(header)
        if not more:
            break
        headers.update(more)
        for header, new, error in pool.map(one, sorted(more)):
            results[header] = (new, error)
lines = ['// The system headers of Blender\'s C++ build, as kpp/tools/system-macros.py writes them (kpp/run.sh, step 4): for',
         '// each, the macros an #include of it defines that the tree\'s #if lines test or its code names as string macros.']


def calls(text, names):
    # (each call of one of names in text: the name and its arguments, split at their top-level commas)
    for m in re.finditer(r'\b([A-Za-z_]\w*)\s*\(', text):
        if m.group(1) not in names:
            continue
        depth, at, args, start = 1, m.end(), [], m.end()
        while at < len(text) and depth:
            ch = text[at]
            if ch == '"':
                at += 1
                while at < len(text) and text[at] != '"':
                    at += 2 if text[at] == '\\' else 1
            elif ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if not depth:
                    args.append(text[start:at].strip())
            elif ch == ',' and depth == 1:
                args.append(text[start:at].strip())
                start = at + 1
            at += 1
        if not depth:
            yield m.group(1), args


def compact(argument):
    # (a query's argument as the converter compares it: no spaces outside its string literals)
    out, quote, at = '', None, 0
    while at < len(argument):
        ch = argument[at]
        if quote:
            out += ch
            if ch == '\\' and at + 1 < len(argument):
                at += 1
                out += argument[at]
            elif ch == quote:
                quote = None
        elif ch in '"\'':
            out += ch
            quote = ch
        elif not ch.isspace():
            out += ch
        at += 1
    return out


# The macros that ask a test with an argument made of theirs: name -> {(test, the argument, each of their parameters in
# it written \0K\0)}, through one another (json.hpp's `JSON_HEDLEY_HAS_CPP_ATTRIBUTE_NS(ns,attribute)`, which asks
# `__has_cpp_attribute(ns::attribute)`), the tree's and those of the system headers that this file writes (glibc's
# `__glibc_has_attribute(attr) __has_attribute (attr)`, where an #if tests it); and the queries whose arguments are
# their own, in a macro's body (an object-like macro's too) or in an #if line.
for header in sorted(results):
    new, error = results[header]
    if new is not None:
        for name in kept(new):
            spelled, body = new[name]
            macro_bodies.setdefault(name, []).append((parameters(spelled), body))


def fill(template, args):
    return re.sub('\x00(\\d+)\x00', lambda m: args[int(m.group(1))] if int(m.group(1)) < len(args) else '', template)


def parameterized(argument, params):
    return re.sub(r'\b[A-Za-z_]\w*\b', lambda m: f'\x00{params.index(m.group(0))}\x00' if m.group(0) in params else m.group(0), argument)


asking, queries = {test: {(test, '\x000\x00')} for test in feature_tests}, set()
for _ in range(20):  # (a macro that asks through itself with a longer argument each time stops here)
    changed = False
    for name, definitions in macro_bodies.items():
        for params, body in definitions:
            for called, args in calls(body, asking):
                for test, template in list(asking[called]):
                    argument = fill(template, args)
                    if not argument or '__VA_ARGS__' in argument:
                        continue
                    if params and any(re.search(r'\b' + re.escape(p) + r'\b', argument) for p in params):
                        entry = (test, parameterized(argument, params))
                        if entry not in asking.setdefault(name, set()):
                            asking[name].add(entry)
                            changed = True
                    else:
                        queries.add((test, compact(argument)))
    if not changed:
        break
for text in conditions:
    for called, args in calls(text, asking):
        for test, template in asking[called]:
            argument = fill(template, args)
            if argument and '\x00' not in argument:
                queries.add((test, compact(argument)))

# clang's answers, with the build's flags: the tests it defines, and each query of one
probe = []
for i, test in enumerate(feature_tests):
    probe += [f'#ifdef {test}', f'kpp_defined_{i}', '#endif']
ordered = sorted(queries)
for j, (test, argument) in enumerate(ordered):
    probe += [f'#ifdef {test}', f'kpp_query_{j} {test}({argument})', '#endif']
asked = [flag for flag in flags if flag != '-dM'] + ['-P']
run = subprocess.run(asked, input='\n'.join(probe) + '\n', capture_output=True, text=True)
output = run.stdout
if run.returncode != 0:
    # (a query clang refuses, a macro's argument that is no name, is left out: the converter refuses it where it
    # evaluates it)
    output = subprocess.run(asked, input='\n'.join(probe[:3 * len(feature_tests)]) + '\n', capture_output=True, text=True).stdout
    for j, (test, argument) in enumerate(ordered):
        one = subprocess.run(asked, input=f'#ifdef {test}\nkpp_query_{j} {test}({argument})\n#endif\n', capture_output=True, text=True)
        if one.returncode == 0:
            output += one.stdout
        else:
            print(f'system-macros.py: clang refuses {test}({argument}), left out', file=sys.stderr)
defined_tests, answers = set(), {}
for line in output.split('\n'):
    m = re.match(r'^kpp_defined_(\d+)$', line.strip())
    if m:
        defined_tests.add(feature_tests[int(m.group(1))])
    m = re.match(r'^kpp_query_(\d+) (\S+)$', line.strip())
    if m:
        answers[ordered[int(m.group(1))]] = m.group(2)
lines += ['// clang\'s feature tests for the build, which no -dM prints: those it defines, and its answer to each query of the',
          '// tree\'s #if lines, also through a macro of the tree or of a system header that asks with its argument.']
lines += [f'feature {test}' for test in feature_tests if test in defined_tests]
lines += [f'feature {test}({argument}) {answers[(test, argument)]}' for test, argument in ordered if (test, argument) in answers]
found = missing = failing = left = written = 0
for header in sorted(results):
    new, error = results[header]
    if new is None:
        if 'file not found' in error and f"'{header}'" in error.split('file not found')[0].split('\n')[-1]:
            lines.append(f'missing <{header}>')
            missing += 1
        elif defines_tested(header):
            lines.append(f'failing <{header}>')
            failing += 1
        else:
            left += 1
        continue
    lines.append(f'#include <{header}>')
    found += 1
    for name in sorted(kept(new)):
        params, body = new[name]
        lines.append(f'#define {name}{params}' + (f' {body}' if body else ''))
        written += 1
with open(out, 'w') as f:
    f.write('\n'.join(lines) + '\n')
print(f'system-macros.py: {len(headers)} headers the tree includes or asks about, {len(tested)} names its #if lines test: '
      f'{found} found ({written} macros written), {missing} missing, {failing} failing, {left} failing that define no tested name; '
      f'{len(defined_tests)} feature tests clang defines, {len(answers)} queries of them answered')
