#!/bin/bash
# Blender's C++ build, timed: the baseline that kpp's build of the same code is compared with (kpp/README.md, "Build
# times"). Configures Blender's CMake in WORKDIR/b-NAME with clang 19 and lld (as kpp's back end), Blender's own
# defaults otherwise (its unity build and precompiled headers, the prebuilt libraries of lib/linux_x64), then times a
# clean `ninja blender`. Blender's CMake limits ninja's compile pools by memory (3 jobs on 15 GB); they are set to the
# machine's cores here, as kpp uses them all.
# usage: kpp/bench/cpp-build.sh BLENDER WORKDIR NAME BUILD_TYPE [CMAKE_ARGUMENTS...]
#   BLENDER     Blender's C++, a checkout of kpp/upstream.txt's commit, with `make update`'s lib/linux_x64 and LFS files
#   BUILD_TYPE  Debug, Release or RelWithDebInfo
#   e.g. kpp/bench/cpp-build.sh ~/blender ~/bench full-debug Debug -C ~/blender/build_files/cmake/config/blender_full.cmake
set -e
[ $# -ge 4 ] || { echo "usage: kpp/bench/cpp-build.sh BLENDER WORKDIR NAME BUILD_TYPE [CMAKE_ARGUMENTS...]"; exit 2; }
SRC=$(realpath "$1"); W=$(realpath -m "$2"); NAME=$3; TYPE=$4; shift 4
B=$W/b-$NAME
[ ! -e "$B" ] || { echo "$B exists: a clean build needs a new directory"; exit 1; }
mkdir -p "$B"
CORES=$(nproc)
seconds() { local t=$(($2 - $1)); printf '%d.%03d' $((t / 1000000000)) $((t / 1000000 % 1000)); }  # FROM TO, in ns
start=$(date +%s%N)
cmake -S "$SRC" -B "$B" -G Ninja -DCMAKE_BUILD_TYPE="$TYPE" \
  -DCMAKE_C_COMPILER=clang-19 -DCMAKE_CXX_COMPILER=clang++-19 -DWITH_LINKER_LLD=ON -DWITH_LINKER_MOLD=OFF \
  -DNINJA_MAX_NUM_PARALLEL_COMPILE_JOBS="$CORES" -DNINJA_MAX_NUM_PARALLEL_COMPILE_HEAVY_JOBS="$CORES" \
  "$@" > "$W/$NAME-configure.log"
configured=$(date +%s%N)
(cd "$B" && ninja blender > "$W/$NAME-build.log" 2>&1) || { tail -20 "$W/$NAME-build.log"; exit 1; }
built=$(date +%s%N)
echo "$NAME: configure $(seconds "$start" "$configured") s," \
  "ninja blender $(seconds "$configured" "$built") s ($CORES cores)" \
  | tee -a "$W/$NAME-times.txt"
