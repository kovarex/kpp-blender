#!/bin/bash
# An edit of Blender's C++ and the build after it, timed (kpp/README.md, "Build times"): in BUILD, a build made by
# kpp/bench/cpp-build.sh from BLENDER, `ninja blender` once with nothing changed (Blender's buildinfo makes every build
# compile buildinfo.c and link blender again), then with line LINE of FILE's FROM written as TO, then with the edit
# undone. FROM and TO are sed patterns; the edit changes no behaviour.
# usage: kpp/bench/cpp-edit.sh BLENDER BUILD LABEL FILE LINE FROM TO
#   e.g. kpp/bench/cpp-edit.sh ~/blender ~/bench/b-full-debug body source/blender/blenkernel/intern/mesh.cc 2203 \
#        'return -1;' 'return 0 - 1;'
set -e
[ $# -eq 7 ] || { echo "usage: kpp/bench/cpp-edit.sh BLENDER BUILD LABEL FILE LINE FROM TO"; exit 2; }
SRC=$(realpath "$1"); B=$(realpath "$2"); LABEL=$3; F=$SRC/$4; N=$5; FROM=$6; TO=$7
sed -n "${N}p" "$F" | grep -q -- "$FROM" || { echo "line $N of $4 has no '$FROM'"; exit 1; }
seconds() { local t=$(($2 - $1)); printf '%d.%03d' $((t / 1000000000)) $((t / 1000000 % 1000)); }  # FROM TO, in ns
timed() {
  local start end
  start=$(date +%s%N)
  (cd "$B" && ninja blender > "$B/edit-$LABEL-$1.log" 2>&1) || { tail -20 "$B/edit-$LABEL-$1.log"; exit 1; }
  end=$(date +%s%N)
  echo "$1 $(seconds "$start" "$end") s, $(grep -cE '^\[' "$B/edit-$LABEL-$1.log") steps"
}
(cd "$B" && ninja blender > /dev/null)
none=$(timed none)
cp "$F" "$B/edit-$LABEL.backup"
sed -i "${N}s/$FROM/$TO/" "$F"
edit=$(timed edit)
cp "$B/edit-$LABEL.backup" "$F"
undo=$(timed undo)
echo "$LABEL ($4:$N): $none | $edit | $undo" | tee -a "$B/edit-times.txt"
