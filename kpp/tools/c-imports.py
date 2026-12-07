#!/usr/bin/env python3
# The C imports of Blender's conversion (kpp/run.sh): from tree.py's library-includes.txt, the includes of the C
# libraries' headers (kpp/c-libraries.txt), as the converter's c-headers.txt (an include of one is a C import of it),
# and the folders they were found in, one a line, for kpp --check's --cinclude.
# The converter takes a header of c-headers.txt by its file name, and a file of the tree by that name would be that
# header, not converted; a line that is a path (libavutil/log.h) is the header of an include whose path ends so (or
# that the line ends as), not the tree's intern/cycles/util/log.h, whose includes name it by its path in the tree
# (since kpp's converter of 2026-12-07, kpp PR #241, such an include is the tree's file, and a line that is a path
# takes no other header of its name: sys/types.h is no <opensubdiv/sdc/types.h>). So a header with the name of a file
# of the tree is written as a path: its include's (libavutil/log.h), or the one Clang found it at, without the leading
# `/` (usr/include/semaphore.h), when the include names no directory.
# A system header that is in none of the system's own folders (D-Bus' dbus/dbus.h, in /usr/include/dbus-1.0) has its
# folder in cinclude.txt, and so does the folder of its architecture's headers where Debian has one
# (/usr/lib/x86_64-linux-gnu/dbus-1.0/include: dbus-arch-deps.h). A header that Blender includes after defining a macro
# it needs (`=HEADER CONFIGURING` in c-libraries.txt: Python's internal/pycore_code.h needs Py_BUILD_CORE) is imported
# through CONFIGURING, a header of kpp/overrides that defines the macro and includes it, copied to OVERRIDES, which
# cinclude.txt names for kpp's check.
# usage: c-imports.py LIBRARIES WORKDIR OVERRIDES   (WORKDIR: tree.py's; writes OVERRIDES/c-headers.txt and
#        WORKDIR/cinclude.txt)
import os, shutil, sys

libraries, work, overrides = sys.argv[1:4]
names, cxx, configured = set(), set(), {}
for line in open(libraries):
    line = line.strip()
    if line.startswith('='):
        header, configuring = line[1:].split()
        configured[header] = configuring
    elif line and not line.startswith('#'):
        (cxx if line.startswith('-') else names).add(line.lstrip('-'))
system_folders = ('/usr/include', '/usr/include/x86_64-linux-gnu', '/usr/local/include')
tree = set()
for listed in ('sources.txt', 'headers.txt'):
    for line in open(os.path.join(work, listed)):
        tree.add(os.path.basename(line.strip()))
headers, folders, left = [], [], []
for line in open(os.path.join(work, 'library-includes.txt')):
    library, folder, header = line.split()
    if library not in names or header in cxx:
        continue
    name = header
    if '/' not in header and header in tree:
        left.append(header)
        header = (folder + '/' + header).lstrip('/')
    if header not in headers:
        headers.append(header)
    if library == 'system' and folder not in system_folders and folder not in folders and \
            not any(os.path.exists(os.path.join(f, name)) for f in system_folders):
        folders.append(folder)
        arch = '/usr/lib/x86_64-linux-gnu/' + folder[len('/usr/include/'):] + '/include'
        if folder.startswith('/usr/include/') and os.path.isdir(arch) and arch not in folders:
            folders.append(arch)
    elif library not in ('system', 'compiler') and folder not in folders:
        folders.append(folder)
os.makedirs(overrides, exist_ok=True)
for header, configuring in configured.items():
    if header in headers:
        shutil.copy(os.path.join(os.path.dirname(os.path.abspath(libraries)), 'overrides', configuring), overrides)
        if overrides not in folders:
            folders.append(overrides)
with open(os.path.join(overrides, 'c-headers.txt'), 'w') as o:
    o.write('# the C libraries\' headers that Blender\'s C++ includes (kpp/tools/c-imports.py)\n')
    o.write(''.join(h + (' ' + configured[h] if h in configured else '') + '\n' for h in headers))
with open(os.path.join(work, 'cinclude.txt'), 'w') as o:
    o.write(''.join(f + '\n' for f in folders))
print(f'C imports: {len(headers)} headers of {len(names)} libraries, {len(folders)} folders'
      + (f'; by their paths, named as files of the tree are: {" ".join(sorted(set(left)))}' if left else ''))
