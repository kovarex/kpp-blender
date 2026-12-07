#!/usr/bin/env python3
# The C imports of Blender's conversion (kpp/run.sh): from tree.py's library-includes.txt, the includes of the C
# libraries' headers (kpp/c-libraries.txt), as the converter's c-headers.txt (an include of one is a C import of it),
# and the folders they were found in, one a line, for kpp --check's --cinclude.
# The converter takes a header of c-headers.txt by its file name, also where an include names a file of the tree
# by that name (it would import intern/cycles/util/log.h as libavutil/log.h's): a header with the name of a file of
# the tree is left out, and its include is removed as any other library's is (system headers the converter knows,
# sys/time.h, string.h, it imports anyway).
# usage: c-imports.py LIBRARIES WORKDIR OVERRIDES   (WORKDIR: tree.py's; writes OVERRIDES/c-headers.txt and
#        WORKDIR/cinclude.txt)
import os, sys

libraries, work, overrides = sys.argv[1:4]
names, cxx = set(), set()
for line in open(libraries):
    line = line.strip()
    if line and not line.startswith('#'):
        (cxx if line.startswith('-') else names).add(line.lstrip('-'))
tree = set()
for listed in ('sources.txt', 'headers.txt'):
    for line in open(os.path.join(work, listed)):
        tree.add(os.path.basename(line.strip()))
headers, folders, left = [], [], []
for line in open(os.path.join(work, 'library-includes.txt')):
    library, folder, header = line.split()
    if library not in names or header in cxx:
        continue
    if os.path.basename(header) in tree:
        left.append(header)
        continue
    if header not in headers:
        headers.append(header)
    if library not in ('system', 'compiler') and folder not in folders:
        folders.append(folder)
os.makedirs(overrides, exist_ok=True)
with open(os.path.join(overrides, 'c-headers.txt'), 'w') as o:
    o.write('# the C libraries\' headers that Blender\'s C++ includes (kpp/tools/c-imports.py)\n')
    o.write(''.join(h + '\n' for h in headers))
with open(os.path.join(work, 'cinclude.txt'), 'w') as o:
    o.write(''.join(f + '\n' for f in folders))
print(f'C imports: {len(headers)} headers of {len(names)} libraries, {len(folders)} folders'
      + (f'; left out, by the name of a file of the tree: {" ".join(sorted(set(left)))}' if left else ''))
