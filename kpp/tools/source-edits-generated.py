#!/usr/bin/env python3
# Source edits of Blender's C++ that a rule makes, appended to the converter's source-edits.txt (kpp/run.sh, which copied
# overrides/source-edits.txt there): Bullet's alignment macros, ATTRIBUTE_ALIGNED16(a) and its 64 and 128, are `a`
# on Linux (LinearMath/btScalar.h, for a compiler neither Apple's nor the Cell's), and Bullet writes its aligned classes
# `ATTRIBUTE_ALIGNED16(class) btVector3 { ... }`. kpp's converter parses a file before it writes its macros out, and
# that head is no class to its parse, which left the class unread (btVector3's conversion operators without `implicit`,
# about 2,500 errors of kpp's check). So each use outside btScalar.h is written as Linux's preprocessor makes it.
# And makesrna's functions (source/blender/makesrna/intern/*_gen.cc), which walk over their parameters by the sizes that
# makesrna itself was compiled with, a debug build's: a PointerRNA given by value is `_data += 88;`, where a release
# build's has 80 bytes (its Vector has no debug_size_). The tree is one text for both, so it asks for the size.
# usage: source-edits-generated.py TREE OVERRIDES   (appends to OVERRIDES/source-edits.txt)
import os, re, sys

tree, overrides = sys.argv[1:3]
use = re.compile(r'ATTRIBUTE_ALIGNED(?:16|64|128)\s*\(\s*(\w+)\s*\)')
definer = 'extern/bullet2/src/LinearMath/btScalar.h'
entries = []
files = 0
for root, dirs, names in os.walk(os.path.join(tree, 'extern/bullet2')):
    dirs.sort()
    for name in sorted(names):
        path = os.path.join(root, name)
        relative = os.path.relpath(path, tree).replace(os.sep, '/')
        if relative == definer or not name.endswith(('.h', '.cpp')):
            continue
        with open(path, encoding='utf-8', errors='replace') as f:
            spellings = sorted({(m.group(0), m.group(1)) for m in use.finditer(f.read())})
        if not spellings:
            continue
        files += 1
        for spelled, argument in spellings:
            entries += ['', '@ %s: (source-edits-generated.py) Bullet\'s %s is `%s` on Linux (btScalar.h), which kpp\'s converter '
                        'parses only written out' % (relative, spelled, argument), '- ' + spelled, '+ ' + argument]
if not files:
    sys.exit('source-edits-generated.py: no file of extern/bullet2 uses ATTRIBUTE_ALIGNED16')
bullet = len(entries) // 4
folder = 'source/blender/makesrna/intern'
generated = {}
for name in sorted(os.listdir(os.path.join(tree, folder))):
    if name.endswith('_gen.cc'):
        with open(os.path.join(tree, folder, name), encoding='utf-8', errors='replace') as f:
            generated[folder + '/' + name] = f.read()
sizes = {m.group(1) for text in generated.values() for m in re.finditer(r'\(\(PointerRNA \*\)_data\);\n\t_data \+= (\d+);', text)}
if len(sizes) != 1:
    sys.exit('source-edits-generated.py: the size of a PointerRNA in makesrna\'s functions: %s' % sorted(sizes))
step = '_data += %s;' % sizes.pop()
places = 0
for relative, text in generated.items():
    # (after the parameter itself, or after the place of the function's result, whose type stands elsewhere)
    others = re.findall(r'\n(?!.*\(\(PointerRNA \*\)_data\);|\t_retdata = _data;)(.*)\n\t' + re.escape(step), text)
    if others:
        sys.exit('source-edits-generated.py: %s: `%s` after a parameter of another type: %s' % (relative, step, others[0]))
    if step in text:
        places += text.count(step)
        entries += ['', '@ %s: (source-edits-generated.py) the size of a PointerRNA, another one in release than in the debug build '
                    'whose makesrna wrote it' % relative, '- ' + step, '+ _data += sizeof(PointerRNA);']
with open(os.path.join(overrides, 'source-edits.txt'), 'a', encoding='utf-8') as out:
    out.write('\n'.join(entries) + '\n')
print('source-edits-generated.py: %d edits of Bullet\'s alignment macros in %d files, %d sizes of a PointerRNA in makesrna\'s'
      % (bullet, files, places))
