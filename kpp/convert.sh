#!/bin/bash
# The steps of the pipeline (run.sh) from the tree on: the conversion of WORKDIR/tree with the settings in
# WORKDIR/overrides, kpp's fix passes over the converted tree, WORKDIR/out, and its check. run.sh runs it; by itself it
# converts a tree that run.sh made once more, after a change of the overrides or with another kpp.
# usage: kpp/convert.sh KPP WORKDIR   (KPP_ROOT=DIR: the kovarex/kpp checkout of the fix passes' scripts, as for run.sh)
HERE=$(cd "$(dirname "$0")" && pwd)
O=$(realpath "${BLENDER:?BLENDER names the C++ checkout of Blender, with its libraries in lib/linux_x64}")
[ $# -eq 2 ] || { echo "usage: kpp/convert.sh KPP WORKDIR"; exit 2; }
K=$(realpath "$1"); W=$(realpath "$2"); T=$W/tree; V=$W/overrides; L=$W/logs
KROOT=${KPP_ROOT:-$(realpath "$(dirname "$K")/../..")}
[ -d "$T" ] && [ -d "$V" ] || { echo "kpp/convert.sh: $W has no tree and overrides: kpp/run.sh makes them"; exit 2; }
# (a tree with Blender's unit tests, run.sh's `tests`, has a root more, their testing/testing.h's, and uses kpp's library
# testing, whose `this` is a reference before the converted code's is)
roots=("$T/extern" "$T/intern" "$T/source" "$T/lib"); tests=()
[ ! -d "$T/tests" ] || { roots+=("$T/tests"); tests=(--this-reference-library testing --library-root testing "$KROOT/libraries/testing/src"); }
seconds() { local t=$(( $(date +%s%N) - $1 )); echo "$((t / 1000000000)).$(printf %03d $(( (t / 1000000) % 1000 )))"; }

# 5. The conversion, of each file twice: as Blender's debug build preprocesses it and as its release build does, which
#    defines NDEBUG for every file (overrides-release: file-undefines.txt without NDEBUG), each #if group marked. The two
#    become one text (kpp --convert-merge): what the debug build alone has is written `when (config::debug)` or
#    `if constexpr (config::debug)`, and the asserts are kpp's, which are nothing in a release build. Where that says no
#    choice (an #if inside an expression), source-edits.txt gives both configurations one text ("debug and release from
#    one text").
# (the tree's top directories as the roots, each written at its path below the tree: a root that is the base itself
# writes its files below its own name, and kpp calls each of them written elsewhere than at its path; the {fmt} of
# Blender's libraries, versions.cmake's FMT_VERSION, whose major version says how a field's precision cuts a text:
# display columns from {fmt} 12 on, code points before; --ext's trailing comma picks up the files with no extension too,
# Eigen's module headers Eigen/Core, Eigen/Dense ..., the tree's only such files)
FMT=$(sed -n 's/^set(FMT_VERSION \([0-9]*\)\..*/\1/p' "$O/build_files/build_environment/cmake/versions.cmake")
[ -n "$FMT" ] || { echo "kpp/convert.sh: versions.cmake names no FMT_VERSION"; exit 1; }
# (a header written in place takes its edits of source-edits.txt only where it is an input of its own, so one that --ext
# leaves out, Eigen's .inc, is named beside the roots)
edited=()
while read -r file; do edited+=("$T/$file"); done < <(sed -n 's/^@ \([^:]*\): .*/\1/p' "$V/source-edits.txt" | sort -u \
  | grep -vE '\.(cc|cpp|hh|h|hpp|inl|tables)$|/[^./]*$')
rm -rf "$W/out" "$W/out-debug" "$W/out-release" "$W/overrides-release"
cp -r "$V" "$W/overrides-release"
sed -E 's/ NDEBUG\b//; /:$/d' "$V/file-undefines.txt" > "$W/overrides-release/file-undefines.txt"
start=$(date +%s%N)
for configuration in debug release; do
  settings=$V; [ $configuration = debug ] || settings=$W/overrides-release
  "$K" --no-std --convert "$W/out-$configuration" --convert-marks --convert-base "$T" --convert-platform linux \
    --convert-predefines "$W/predefines.txt" --overrides "$settings" --convert-fmt-version "$FMT" \
    --ext .cc,.cpp,.hh,.h,.hpp,.inl,.tables, "${roots[@]}" "${edited[@]}" \
    > "$L/convert-$configuration.log" 2>&1 &
done
wait
for configuration in debug release; do
  log=$L/convert-$configuration.log
  # (an error of the conversion, a file it could not write as C++ reads it, is counted, not the end: the check shows the rest)
  echo "convert $configuration: $(grep -E 'parse errors|[Ff]iles written:' "$log" | tr '\n' ' '), $(grep -c 'error: ' "$log") errors (logs/convert-$configuration.log)"
  [ -d "$W/out-$configuration" ] || exit 1
done
echo "convert: $(seconds "$start") s"
start=$(date +%s%N)
"$K" --convert-merge "$W/out-debug" "$W/out-release" "$W/out" > "$L/convert-merge.log" 2>&1
echo "$(grep '^convert-merge: [0-9]* files' "$L/convert-merge.log") (logs/convert-merge.log), $(seconds "$start") s"
[ -d "$W/out" ] || exit 1

# 6. kpp's fix passes (tools/fixpasses.sh): the fixes kpp's errors name, written into the converted tree, which
#    ends with `this` a reference, as kpp has it
start=$(date +%s%N)
bash "$HERE/tools/fixpasses.sh" "$K" "$KROOT" "$W/out" "$L" "$W/cinclude.txt" "${tests[@]}"
echo "fix passes: $(seconds "$start") s"

# 7. The check of the converted tree in each configuration, its C imports from the folders the C++ build found them in
folders=()
while read -r folder; do folders+=(--cinclude "$folder"); done < "$W/cinclude.txt"
start=$(date +%s%N)
for debug in true false; do
  "$K" "${folders[@]}" "${tests[@]}" --tests --config debug=$debug --check --errors 0 "$W/out" > "$L/check-debug-$debug.log" 2>&1 &
done
wait
mv "$L/check-debug-true.log" "$L/check.log"; mv "$L/check-debug-false.log" "$L/check-release.log"
echo "check: $(seconds "$start") s, $(grep -c ': error: ' "$L/check.log") errors in debug (logs/check.log), $(grep -c ': error: ' "$L/check-release.log") in release (logs/check-release.log)"
