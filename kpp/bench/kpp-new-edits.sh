#!/bin/bash
# kpp-new-edits.sh KPP TREE BENCHDIR CONFIGURATION...: what an edit takes that was never compiled before, through the compile server: in each round another text of one function's body (BKE_mesh_mselect_find) or of an inline function of a header (face_triangles_num), whose code differs too, and then the text of the first build again (which ThinLTO's cache has); BENCHDIR/times.txt
set -e
K=$(realpath "$1"); T=$(realpath "$2"); B=$(realpath -m "$3"); shift 3
[ ! -e "$B" ] || { echo "$B exists"; exit 1; }
mkdir -p "$B"; cp -a --reflink=auto "$T" "$B/tree"; cd "$B/tree"
BODY=source/blender/blenkernel/intern/mesh.kpp
INLINE=source/blender/blenkernel/BKE_mesh.kpp
seconds() { local t=$(($2 - $1)); printf '%d.%03d' $((t / 1000000000)) $((t / 1000000 % 1000)); }
build() { local label=$1 start end; shift; start=$(date +%s%N)
  "$K" "$@" < /dev/null > "$B/$label.log" 2>&1 || { echo "$label failed:"; grep -m 5 'error' "$B/$label.log"; exit 1; }
  end=$(date +%s%N); echo "$label $(seconds "$start" "$end") s $(tail -1 "$B/$label.log" | sed 's/^[^(]*//' | cut -c1-120)" | tee -a "$B/times.txt"; }
edit() { local before; before=$(md5sum < "$1"); sed -i "/\b$2(/,/^}/ s/$3/$4/" "$1"; [ "$before" != "$(md5sum < "$1")" ] || { echo "$1: $2 has no '$3'"; exit 1; }; }
bodies=('i != mesh->totselect' 'mesh->totselect > i' 'i + 1 <= mesh->totselect')
inlines=('return face_size - 1 - 1;' 'return face_size + 1 - 3;')
for configuration in "$@"; do
  rm -rf build; build "$configuration-server-first" "$configuration"; build "$configuration-nothing" "$configuration"
  for i in 0 1 2; do
    edit "$BODY" BKE_mesh_mselect_find 'i < mesh->totselect' "${bodies[$i]}"; build "$configuration-body-new-$((i + 1))" "$configuration"
    edit "$BODY" BKE_mesh_mselect_find "${bodies[$i]}" 'i < mesh->totselect'; build "$configuration-body-back-$((i + 1))" "$configuration"
  done
  for i in 0 1; do
    edit "$INLINE" face_triangles_num 'return face_size - 2;' "${inlines[$i]}"; build "$configuration-inline-new-$((i + 1))" "$configuration"
    edit "$INLINE" face_triangles_num "${inlines[$i]}" 'return face_size - 2;'; build "$configuration-inline-back-$((i + 1))" "$configuration"
  done
  "$K" "$configuration" --stop-server > /dev/null 2>&1 || true
done
