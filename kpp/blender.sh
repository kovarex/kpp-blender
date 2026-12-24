#!/bin/bash
# Runs the converted Blender that kpp/link.sh made: BLENDER=CHECKOUT kpp/blender.sh WORKDIR ARGS... With the checkout's
# data files, scripts and prebuilt Python, as an installed Blender has them beside it (or those of
# BLENDER_SYSTEM_RESOURCES), and a user folder of its own in WORKDIR (or BLENDER_USER_RESOURCES). PROGRAM=FILE runs
# another blender so, the C++ one of kpp/compare.sh.
O=$(realpath "${BLENDER:?BLENDER names the C++ checkout of Blender, with its libraries in lib/linux_x64}")
[ $# -ge 1 ] || { echo "usage: BLENDER=CHECKOUT kpp/blender.sh WORKDIR ARGS..."; exit 2; }
W=$(realpath "$1"); shift
P=${PROGRAM:-$W/blender}
[ -x "$P" ] || { echo "kpp/blender.sh: no $P (kpp/link.sh)"; exit 2; }
S=${BLENDER_SYSTEM_RESOURCES:-$W/system}
if [ ! -d "$S/scripts" ]; then
  mkdir -p "$S"
  ln -sfn "$O/release/datafiles" "$S/datafiles"
  ln -sfn "$O/lib/linux_x64/python" "$S/python"
  # (the scripts are a copy: Cycles' add-on lies among them, which Blender's install step takes from Cycles' folder)
  cp -r "$O/scripts" "$S/scripts.new" && cp -r "$O/intern/cycles/blender/addon" "$S/scripts.new/addons_core/cycles" \
    && mv "$S/scripts.new" "$S/scripts" || exit 1
fi
export BLENDER_SYSTEM_RESOURCES=$S
[ -n "$BLENDER_USER_RESOURCES" ] || export BLENDER_USER_RESOURCES=$W/user XDG_CACHE_HOME=$W/user/.cache
mkdir -p "$BLENDER_USER_RESOURCES"
# (the prebuilt shared libraries that its own ones need: Embree's oneTBB, SYCL's runtime; the caller's folders first)
LD_LIBRARY_PATH=${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$(printf '%s:' "$O"/lib/linux_x64/*/lib)
export LD_LIBRARY_PATH
exec "$P" "$@"
