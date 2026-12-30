#!/bin/bash
# kpp's builds of the converted Blender, timed (kpp/README.md, "Build times"): what `kpp debug` and `kpp release` take in
# a copy of the converted tree, as in a clone of it. ROUNDS times each from nothing, by a kpp of its own; then as they run
# by default, through a compile server that keeps the program: its first build, and ROUNDS times nothing changed, one
# function's body changed and changed back (BKE_mesh_mselect_find, the edit of cpp-edit.sh's example) and an inline
# function of BKE_mesh.hh (face_triangles_num); at last the program once more from nothing with the C libraries' objects
# kept, and that inline function changed as the first edit after it. The edits change no behaviour, but the code (an edit
# that leaves an object as it was is not linked). A debug build has debug information, as the C++ Debug build's -g writes
# it; a release build has it for the lines.
# usage: kpp/bench/kpp-build.sh KPP TREE BENCHDIR [ROUNDS [CONFIGURATION...]]
#   TREE      a clone of the branch converted, or a folder that kpp/port.py wrote; it is copied into BENCHDIR, a new folder
# Writes BENCHDIR/times.txt, and each build's report into BENCHDIR/LABEL.log.
set -e
[ $# -ge 3 ] || { echo "usage: kpp/bench/kpp-build.sh KPP TREE BENCHDIR [ROUNDS [CONFIGURATION...]]"; exit 2; }
K=$(realpath "$1"); T=$(realpath "$2"); B=$(realpath -m "$3"); ROUNDS=${4:-3}; shift $(($# > 4 ? 4 : $#))
[ $# -gt 0 ] || set -- debug release
[ ! -e "$B" ] || { echo "$B exists: a clean build needs a new folder"; exit 1; }
[ -f "$T/build.kpp" ] || { echo "$T has no build.kpp"; exit 1; }
mkdir -p "$B"
cp -a --reflink=auto "$T" "$B/tree"
cd "$B/tree"
BODY=source/blender/blenkernel/intern/mesh.kpp
INLINE=source/blender/blenkernel/BKE_mesh.kpp

seconds() { local t=$(($2 - $1)); printf '%d.%03d' $((t / 1000000000)) $((t / 1000000 % 1000)); }  # FROM TO, in ns
build() {  # LABEL ARGUMENT...: the seconds of `kpp ARGUMENT...`
  local label=$1 start end; shift
  start=$(date +%s%N)
  "$K" "$@" < /dev/null > "$B/$label.log" 2>&1 || { echo "$label failed:"; grep -m 5 'error' "$B/$label.log"; exit 1; }
  end=$(date +%s%N)
  echo "$label $(seconds "$start" "$end") s" | tee -a "$B/times.txt"
}
edit() {  # FILE FUNCTION FROM TO: FROM written as TO in the body of the function
  local before; before=$(md5sum < "$1")
  sed -i "/\b$2(/,/^}/ s/$3/$4/" "$1"
  [ "$before" != "$(md5sum < "$1")" ] || { echo "$1: $2 has no '$3'"; exit 1; }
}
for configuration in "$@"; do
  for ((i = 1; i <= ROUNDS; i++)); do
    rm -rf build
    build "$configuration-clean-$i" "$configuration" --no-server
  done
  rm -rf build
  build "$configuration-server-first" "$configuration"
  for ((i = 1; i <= ROUNDS; i++)); do
    build "$configuration-nothing-$i" "$configuration"
    edit "$BODY" BKE_mesh_mselect_find 'i < mesh->totselect' 'i != mesh->totselect'
    build "$configuration-body-$i" "$configuration"
    edit "$BODY" BKE_mesh_mselect_find 'i != mesh->totselect' 'i < mesh->totselect'
    build "$configuration-body-undone-$i" "$configuration"
    edit "$INLINE" face_triangles_num 'return face_size - 2;' 'return face_size - 1 - 1;'
    build "$configuration-inline-$i" "$configuration"
    edit "$INLINE" face_triangles_num 'return face_size - 1 - 1;' 'return face_size - 2;'
    build "$configuration-inline-undone-$i" "$configuration"
  done
  "$K" "$configuration" --stop-server > /dev/null 2>&1 || true
  # the program again from nothing, its C libraries' objects kept (they are in build/clib-*), and the first edit after that
  rm -rf "build/${configuration:?}"
  build "$configuration-rebuild" "$configuration"
  edit "$INLINE" face_triangles_num 'return face_size - 2;' 'return face_size - 1 - 1;'
  build "$configuration-rebuild-inline" "$configuration"
  edit "$INLINE" face_triangles_num 'return face_size - 1 - 1;' 'return face_size - 2;'
  "$K" "$configuration" --stop-server > /dev/null 2>&1 || true
done
