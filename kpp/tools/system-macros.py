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
# XR_MAKE_VERSION), of each header: those it defines beyond the predefines, or otherwise. A header that clang does not
# find is `missing <H>` (Windows' and macOS' headers: the converter's error, where its configuration takes a branch that
# includes one, is a branch the build does not take), and one that does not compile alone `failing <H>` where its text,
# or a header of its folder that it names, defines a name the tree tests (an error at an #include of it that the
# configuration takes: the converter cannot know what it defines); others that do not compile alone are left out, as they
# define nothing an #if reads.
# usage: system-macros.py TREE WORKDIR OUT [JOBS]   (WORKDIR: tree.py's, with run.sh's predefines.txt; writes OUT)
import concurrent.futures, os, re, subprocess, sys

tree, work, out = sys.argv[1:4]
jobs = int(sys.argv[4]) if len(sys.argv) > 4 else os.cpu_count()
extensions = ('.cc', '.cpp', '.hh', '.h', '.hpp', '.inl', '.info', '.tables')

# The names the tree's #if lines test, and the headers its #include lines and __has_include name.
condition = re.compile(r'^\s*#\s*(?:if|ifdef|ifndef|elif|elifdef|elifndef)\b(.*)$')
include = re.compile(r'^\s*#\s*include\s*<([^>]+)>')
quoted = re.compile(r'^\s*#\s*include\s*"([^"]+)"')
has_include = re.compile(r'__has_include\s*\(\s*[<"]([^>"]+)[>"]\s*\)')
word = re.compile(r'\b[A-Za-z_]\w*\b')
tested, headers, files, named = set(), set(), set(), set()
for root, dirs, names in os.walk(tree):
    files.update(os.path.relpath(os.path.join(root, name), tree) for name in names)
for root, dirs, names in os.walk(tree):
    for name in names:
        path = os.path.join(root, name)
        if not name.endswith(extensions):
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
                continue
            if '#' not in line or not line.lstrip().startswith('#'):
                named.update(word.findall(line))  # (the names its code uses: a string macro's, written out there)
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
# (and not one that names a file of the tree by its path's end: Blender's own headers, which its build finds by its -I
# folders, `#include <BLI_utildefines.h>`, and Cycles' `#include <bvh/bvh.h>`, which the converter takes for the tree's)
tails = set()
for path in files:
    parts = path.split('/')
    tails.update('/'.join(parts[i:]) for i in range(len(parts)))
headers = {header for header in headers if header not in tails}

# The build's flags: clang's for the target, the C++ sources' -D flags, the libraries' folders before the system's.
defines = os.path.join(work, 'system-macros-defines.h')
with open(defines, 'w') as f:
    f.write(open(os.path.join(work, 'defines.txt')).read())
folders = []
for line in open(os.path.join(work, 'library-includes.txt')):
    folder = line.split()[1]
    if '/lib/linux_x64/' in folder and folder not in folders:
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
lines = ['// The system headers of Blender\'s C++ build, as kpp/tools/system-macros.py writes them (kpp/run.sh, step 4): for',
         '// each, the macros an #include of it defines that the tree\'s #if lines test or its code names as string macros.']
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
      f'{found} found ({written} macros written), {missing} missing, {failing} failing, {left} failing that define no tested name')
