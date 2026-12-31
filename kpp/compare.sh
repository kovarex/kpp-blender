#!/bin/bash
# The converted Blender against the one built from the C++ (kpp/README.md, "Against the C++ build"): the scripts of
# kpp/compare/ run with both, with the C++ one twice, all three side by side; then the cases whose results differ, those
# that are never alike in more runs.
# usage: BLENDER=CHECKOUT kpp/compare.sh WORKDIR [AREA...]
#   WORKDIR   of kpp/run.sh, kpp/link.sh and kpp/compare/reference.sh
#   AREA      a script of kpp/compare/ (gnodes, modifiers, compositor, ...), or python_tests, Blender's own; without one
#             all of them but eevee, which needs a graphics card with a Vulkan driver. AREA:PART runs the cases whose
#             names have PART (_ for a space); parts may run side by side
#   PROGRAM=FILE  another converted blender than WORKDIR/blender, such as bin/blender of the branch converted, the
#             release build
#   RESULTS=DIR   where the results go, instead of WORKDIR/compare
#   JOBS=N    areas at once (4); LIMIT=N the seconds that one run of a program may take (1800)
# Writes AREA.{kpp,cxx,cxx2} there, a line `CASE<tab>VALUES` for each thing compared, and AREA.differ.
HERE=$(cd "$(dirname "$0")" && pwd)
[ $# -ge 1 ] || { echo "usage: BLENDER=CHECKOUT kpp/compare.sh WORKDIR [AREA...]"; exit 2; }
BLENDER=$(realpath "${BLENDER:?BLENDER names the C++ checkout of Blender, with its libraries in lib/linux_x64}")
W=$(realpath "$1"); shift
D=$W/reference
P=$(realpath -m "${PROGRAM:-$W/blender}")
R=$(realpath -m "${RESULTS:-$W/compare}")
[ -x "$P" ] || { echo "kpp/compare.sh: no $P (kpp/link.sh)"; exit 2; }
[ -x "$D/cmake/bin/blender" ] || { echo "kpp/compare.sh: $W has no reference (kpp/compare/reference.sh)"; exit 2; }
AREAS=(python_tests gnodes modifiers bmops boolean anim maths compositor images files blends sequencer gpencil shaders
  denoise sound fluid tracking bakes)
# (the operators, some 15,000 cases, in parts: of the edit mode by the mesh, the others by the mode)
for part in grid_faces grid_edges grid_verts cube_faces cube_all rings cone_all; do AREAS+=("ops:|_${part}_|"); done
AREAS+=(ops:mesh.primitive)
for part in objects curve surface font mball lattice armature pose hair mesh sculpt vertexpaint weightpaint particles \
  nodes action graph nla; do AREAS+=("allops:$part"); done
# Both with the same data files, scripts and Python: those beside a program of the branch converted, else kpp/blender.sh's
for S in "${P%/*}"/[0-9]*.[0-9]*; do
  [ ! -d "$S/scripts" ] || export BLENDER_SYSTEM_RESOURCES=$S
done
mkdir -p "$R"
# Each program by one name, with the resources that kpp/blender.sh gives
printf '#!/bin/bash\nexport PROGRAM="%s"\nexec "%s/blender.sh" "%s" "$@"\n' "$P" "$HERE" "$W" > "$R/blender-kpp"
printf '#!/bin/bash\nexport PROGRAM="%s/cmake/bin/blender" LD_LIBRARY_PATH="%s/lib"\nexec "%s/blender.sh" "%s" "$@"\n' \
  "$D" "$D" "$HERE" "$W" > "$R/blender-cxx"
chmod +x "$R/blender-kpp" "$R/blender-cxx"
"$R/blender-kpp" --version > /dev/null 2>&1 || { echo "kpp/compare.sh: $P does not start"; exit 1; }

ran() {  # WHO AREA PROGRAM [@NAMES]: an area's script with a program
  if [ "$2" = python_tests ]; then
    LIMIT=120 python3 -I "$HERE/compare/python_tests.py" "$D/cmake" "$3" "$R/$2.$1" 8
  else
    python3 -I "$HERE/compare/run.py" "$3" "$2" "$R/$2.$1" "${@:4}"
  fi > "$R/$2.$1.run" 2>&1
}
area() {
  local o=$R/$1 preload= i
  shopt -s nullglob
  # (the prebuilt OpenImageIO rounds a half away from zero: compare/roundf.c)
  [ "$1" != images ] || preload=$D/lib/libroundf.so
  rm -rf "$o".{kpp,cxx}[0-9]*
  ran kpp "$1" "$R/blender-kpp" &
  LD_PRELOAD=$preload ran cxx "$1" "$R/blender-cxx" &
  LD_PRELOAD=$preload ran cxx2 "$1" "$R/blender-cxx" &
  wait
  # The cases that differ are run four times more: what gives the C++ program's result in one of them (an order of
  # threads, a hash of addresses, a seed taken from the time) is no difference
  python3 -I "$HERE/compare/compare.py" --names "$o.names" 0 "$o.kpp" -- "$o".cxx{,2} > /dev/null
  if [ -s "$o.names" ] && [ "$1" != python_tests ]; then
    for i in 3 4 5 6; do
      ran "kpp$i" "$1" "$R/blender-kpp" "@$o.names" &
      LD_PRELOAD=$preload ran "cxx$i" "$1" "$R/blender-cxx" "@$o.names" &
    done
    wait
  fi
  {
    echo "== $1"
    python3 -I "$HERE/compare/compare.py" --names "$o.names" 60 "$o.kpp" "$o".kpp[0-9] -- "$o.cxx" "$o".cxx[0-9] \
      | cut -c1-400
  } > "$o.differ"
  cat "$o.differ"
}
export HERE BLENDER D R LIMIT=${LIMIT:-1800}
export -f ran area
[ $# -gt 0 ] || set -- "${AREAS[@]}"
printf '%s\n' "$@" | xargs -P "${JOBS:-4}" -I{} bash -c 'area "$1"' - {}
