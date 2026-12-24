#!/bin/bash
# The C++ Blender that kpp/compare.sh compares the converted one with: WORKDIR/reference/cmake/bin/blender, built by
# clang with the configuration of kpp/run.sh, and with Blender's unity build and precompiled headers. What is no
# difference of the converted code (kpp/README.md, "Against the C++ build") is taken out of it: Cycles is compiled
# without -freciprocal-math and -fno-signed-zeros, QuadriFlow with kpp's std::shuffle and std::priority_queue
# (quadriflow.h), Mantaflow with kpp's std::hypot of three numbers (mantaflow.h). In WORKDIR/reference/lib, for the runs:
# an OpenColorIO built from the sources of WORKDIR/tree with the pipeline's settings (opencolorio.py), and a roundf that
# rounds as SSE4.1's roundps does, for the prebuilt OpenImageIO (roundf.c).
# usage: BLENDER=CHECKOUT kpp/compare/reference.sh WORKDIR     (WORKDIR of kpp/run.sh and kpp/link.sh)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
O=$(realpath "${BLENDER:?BLENDER names the C++ checkout of Blender, with its libraries in lib/linux_x64}")
[ $# -eq 1 ] || { echo "usage: BLENDER=CHECKOUT kpp/compare/reference.sh WORKDIR"; exit 2; }
W=$(realpath "$1"); D=$W/reference; B=$D/cmake
mkdir -p "$B" "$D/lib"
if [ ! -f "$B/build.ninja" ]; then
  OFF=$(sed -e 's/#.*//' "$HERE/../features-off.txt" | awk 'NF { printf "-D%s=OFF ", $1 }')
  # shellcheck disable=SC2086 # (OFF: one word per option)
  cmake -S "$O" -B "$B" -G Ninja -DCMAKE_BUILD_TYPE=Debug -C "$O/build_files/cmake/config/blender_full.cmake" \
    -DCMAKE_C_COMPILER=clang-19 -DCMAKE_CXX_COMPILER=clang++-19 -DWITH_LINKER_LLD=ON -DWITH_LINKER_MOLD=OFF \
    -DWITH_UNITY_BUILD=ON -DWITH_COMPILER_PRECOMPILED_HEADERS=ON -DCXX_HAS_AVX2=OFF $OFF > "$D/configure.log" 2>&1 \
    || { tail -20 "$D/configure.log"; exit 1; }
fi
python3 -I - "$B/build.ninja" "$HERE" <<'P'
import sys
path, here = sys.argv[1:]
with open(path) as f:
    lines = f.read().split('\n')
changed, library = {'cycles': 0, 'quadriflow': 0, 'mantaflow': 0}, None
for i, line in enumerate(lines):
    if line.startswith('build '):
        built = line.split(':')[0]
        library = next((n for n in ('quadriflow', 'mantaflow')
                        if 'CMakeFiles/extern_%s.dir/' % n in built and '.cpp.o' in built), None)
    elif line.startswith('  FLAGS = '):
        flags = line.replace(' -freciprocal-math', '').replace(' -fno-signed-zeros', '')
        changed['cycles'] += flags != line
        header = '%s/%s.h' % (here, library)
        if library and header not in flags:
            flags += ' -include ' + header
            changed[library] += 1
        lines[i] = flags
if any(changed.values()):
    with open(path, 'w') as f:
        f.write('\n'.join(lines))
print('reference: %(cycles)d sources without -freciprocal-math, %(quadriflow)d of QuadriFlow, %(mantaflow)d of Mantaflow'
      % changed)
P
(cd "$B" && ninja blender > "$D/build.log" 2>&1) || { grep -A5 'error:\|FAILED' "$D/build.log" | head -40; exit 1; }
tail -1 "$D/build.log" | cut -c1-120
clang-19 -O2 -msse4.1 -shared -fPIC -o "$D/lib/libroundf.so" "$HERE/roundf.c"
[ -f "$D/lib/libOpenColorIO.so.2.5" ] || python3 -I "$HERE/opencolorio.py" "$O" "$W" "$D/lib" "$(nproc)"
ls -la "$B/bin/blender" "$D/lib" | awk 'NF > 8 { print $5, $9 }'
