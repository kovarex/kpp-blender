#!/usr/bin/env python3
# The entries of in-place-includes.txt (`FILE: HEADER`) whose files are in the tree, the others left out and named: a
# file that the configuration does not build is in no tree (features-off.txt: Cycles' OSL closures with
# WITH_CYCLES_OSL off, the OpenSubdiv shader list that CMake generates only with WITH_OPENSUBDIV), and the converter
# refuses an entry that names no file of its conversion.
# usage: in-place-in-tree.py TREE OVERRIDES   (rewrites OVERRIDES/in-place-includes.txt, which run.sh copied there)
import os, sys

tree, overrides = sys.argv[1:3]
path = os.path.join(overrides, 'in-place-includes.txt')
kept, left = [], []
for line in open(path, encoding='utf-8'):
    entry = line.split('#', 1)[0].strip()
    if entry and ':' in entry and not all(os.path.isfile(os.path.join(tree, p.strip())) for p in entry.split(':', 1)):
        left.append(entry)
        continue
    kept.append(line)
with open(path, 'w', encoding='utf-8') as out:
    out.writelines(kept)
if left:
    print('in-place-includes.txt: %d entries of files that this configuration does not build, left out: %s'
          % (len(left), '; '.join(left)))
