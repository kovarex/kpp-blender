#!/bin/bash
# The executable of a finished kpp/run.sh: the converted tree compiled by kpp and linked with Blender's C code and
# libraries (README.md, step 8). Then kpp/blender.sh WORKDIR ARGS... runs it.
# usage: kpp/link.sh KPP WORKDIR [KPP-OPTION...]     (options of kpp's own, --release for one)
# Needs what run.sh needs, and libwayland-client's development files.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
[ $# -ge 2 ] || { echo "usage: kpp/link.sh KPP WORKDIR [KPP-OPTION...]"; exit 2; }
K=$(realpath "$1"); W=$(realpath "$2"); shift 2
L=$W/logs
[ -d "$W/out" ] || { echo "kpp/link.sh: $W has no converted tree (kpp/run.sh)"; exit 2; }
seconds() { local t=$(( $(date +%s%N) - $1 )); echo "$((t / 1000000000)).$(printf %03d $(( (t / 1000000) % 1000 )))"; }

# The C sources, which stay C: Blender's C libraries, its data, icons, shaders and fonts as C arrays
start=$(date +%s%N)
python3 -I "$HERE/tools/c-objects.py" "$W" "$(nproc)" > "$L/c-objects.log" 2>&1 || { tail -5 "$L/c-objects.log"; exit 1; }
echo "$(tail -1 "$L/c-objects.log") in $(seconds "$start") s"

# What the build links beside its own code: the C libraries, the C++ ones with a C interface (Embree, shaderc, ...), its flags
python3 -I "$HERE/tools/link-arguments.py" "$W" "$HERE/libraries.txt" > "$W/link-arguments.txt"
arguments=()
while read -r folder; do arguments+=(--cinclude "$folder"); done < "$W/cinclude.txt"
while read -r argument; do arguments+=(--lib "$argument"); done < "$W/link-arguments.txt"

# The program. A function that kpp does not compile yet is a stub that prints its name and ends the program
# (--stub-missing), and its error is in the log; the linker's words are in WORKDIR/blender.link.txt
start=$(date +%s%N)
set +e
"$K" "${arguments[@]}" --quiet --errors 0 --keep-going --stub-missing "$@" --exe "$W/blender" "$W/out" > "$L/link.log" 2>&1
[ -x "$W/blender" ] && [ "$W/blender" -nt "$W/link-arguments.txt" ] || { grep ': error: \|undefined' "$L/link.log" | head -5; echo "kpp/link.sh: no executable (logs/link.log)"; exit 1; }
echo "blender: compiled and linked in $(seconds "$start") s, $(grep -c ': error: ' "$L/link.log") functions left out (logs/link.log)"
