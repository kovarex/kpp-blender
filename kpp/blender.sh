#!/bin/bash
# Runs the converted Blender that kpp/link.sh made: BLENDER=CHECKOUT kpp/blender.sh WORKDIR ARGS...
# With the checkout's data files, scripts and prebuilt Python, as an installed Blender has them beside it, and a user folder
# of its own in WORKDIR (USER_RESOURCES names another).
O=$(realpath "${BLENDER:?BLENDER names the C++ checkout of Blender, with its libraries in lib/linux_x64}")
[ $# -ge 1 ] || { echo "usage: BLENDER=CHECKOUT kpp/blender.sh WORKDIR ARGS..."; exit 2; }
W=$(realpath "$1"); shift
[ -x "$W/blender" ] || { echo "kpp/blender.sh: $W has no blender (kpp/link.sh)"; exit 2; }
S=$W/system
if [ ! -d "$S/scripts" ]; then
  mkdir -p "$S"
  ln -sfn "$O/release/datafiles" "$S/datafiles"
  ln -sfn "$O/lib/linux_x64/python" "$S/python"
  # (the scripts are a copy: Cycles' add-on lies among them, which Blender's install step takes from Cycles' folder)
  cp -r "$O/scripts" "$S/scripts.new" && cp -r "$O/intern/cycles/blender/addon" "$S/scripts.new/addons_core/cycles" && mv "$S/scripts.new" "$S/scripts" || exit 1
fi
mkdir -p "${USER_RESOURCES:=$W/user}"
# (the prebuilt shared libraries that its own ones need: Embree's oneTBB, SYCL's runtime)
export LD_LIBRARY_PATH=$(ls -d "$O"/lib/linux_x64/*/lib | tr '\n' ':')$LD_LIBRARY_PATH
export BLENDER_SYSTEM_RESOURCES=$S BLENDER_USER_RESOURCES=$USER_RESOURCES
exec "$W/blender" "$@"
