#!/bin/bash
# Blender to kpp: the whole pipeline, from Blender's C++ (BLENDER) to `kpp --check` of the converted tree (README.md).
# usage: kpp/run.sh KPP WORKDIR
#   KPP      a kpp binary at compiler/build/kpp of a kovarex/kpp checkout, its stdlib beside it: the fix passes run
#            that checkout's programs/factorio, tools/ports and tools/unused scripts (KPP_ROOT=DIR names another checkout)
#   WORKDIR  Blender's CMake build, the tree, the converted tree and the logs; the CMake build is kept between runs
# BLENDER is a checkout of the commit kpp/upstream.txt names, its prebuilt libraries in lib/linux_x64 (a submodule of
# projects.blender.org's, with its LFS files) and its own LFS files. Needs clang 19 and lld 19 (clang-19, clang++-19,
# ld.lld-19: Blender's main needs a newer clang than Ubuntu 24.04's default), cmake, ninja, python3 and, for ThorVG's
# build, meson (MESON=PROGRAM, or the PATH's; versions.cmake's MESON_VERSION, 1.9.0: pip install meson==1.9.0).
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
O=$(realpath "${BLENDER:?BLENDER names the C++ checkout of Blender, with its libraries in lib/linux_x64}")
[ $# -eq 2 ] || { echo "usage: kpp/run.sh KPP WORKDIR"; exit 2; }
K=$(realpath "$1"); W=$(realpath -m "$2")
[ -x "$K" ] || { echo "kpp/run.sh: $K is no program"; exit 2; }
KROOT=${KPP_ROOT:-$(realpath "$(dirname "$K")/../..")}
[ -f "$KROOT/programs/factorio/apply-fixes.py" ] || { echo "kpp/run.sh: $KROOT is no kovarex/kpp checkout (KPP_ROOT)"; exit 2; }
[ -d "$O/lib/linux_x64" ] || { echo "kpp/run.sh: $O has no lib/linux_x64 (Blender's prebuilt libraries)"; exit 2; }
mkdir -p "$W/logs"
L=$W/logs
seconds() { local t=$(( $(date +%s%N) - $1 )); echo "$((t / 1000000000)).$(printf %03d $(( (t / 1000000) % 1000 )))"; }

# 1. Blender's own configuration, the full one (build_files/cmake/config/blender_full.cmake: Cycles, USD, Alembic,
#    OpenVDB, MaterialX, audio and video) but the features features-off.txt sets OFF, those that need a C++ library
#    kpp does not convert yet; Debug, without its unity build and precompiled headers: each source is
#    compiled alone, as the converter reads it, and compile_commands.json gives each one's command line. Cycles' CPU
#    kernel is compiled once, for the build's x86-64-v2 (CXX_HAS_AVX2=OFF): a C++ build compiles it a second time, for
#    AVX2 (kernel_avx2.cpp with -mavx2 ...), where kpp compiles a program's functions for one target; kernel_avx2.cpp is
#    then the stub Blender builds where the compiler has no AVX2 (its functions are never called). Then the files
#    its generators write (makesdna, makesrna, datatoc, the shader tools, wayland-scanner, ...): those that a
#    compile command or a header of the build reads, the outputs of the build's custom commands with a source's or a
#    header's extension. Nothing else of Blender is built.
B=$W/cmake
mkdir -p "$B"
# (configured again where features-off.txt changed: blender_full.cmake turns on, FORCE, what its lines no longer name)
OFF=$(sed -e 's/#.*//' "$HERE/features-off.txt" | awk 'NF { printf "-D%s=OFF ", $1 }')
if [ ! -f "$B/build.ninja" ] || [ "$(cat "$B/kpp-features-off.txt" 2>/dev/null)" != "$OFF" ]; then
  start=$(date +%s%N)
  # shellcheck disable=SC2086 # (OFF: one word per option)
  cmake -S "$O" -B "$B" -G Ninja -DCMAKE_BUILD_TYPE=Debug -C "$O/build_files/cmake/config/blender_full.cmake" \
    -DCMAKE_C_COMPILER=clang-19 -DCMAKE_CXX_COMPILER=clang++-19 -DWITH_LINKER_LLD=ON -DWITH_LINKER_MOLD=OFF \
    -DWITH_UNITY_BUILD=OFF -DWITH_COMPILER_PRECOMPILED_HEADERS=OFF -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    -DCXX_HAS_AVX2=OFF $OFF > "$L/cmake-configure.log"
  echo "$OFF" > "$B/kpp-features-off.txt"
  echo "cmake: configured in $(seconds "$start") s, $(echo $OFF | wc -w) features off"
fi
(
  cd "$B"
  grep -E '^build [^:]*\.(c|cc|cpp|h|hh|hpp): CUSTOM_COMMAND' build.ninja | sed -E 's/^build //; s/: CUSTOM_COMMAND.*//' \
    | tr ' ' '\n' | grep -E '\.(c|cc|cpp|h|hh|hpp)$' | sed -e 's/[$]:/:/g' -e 's/^[$][{]cmake_ninja_workdir[}]//' > "$W/generated.txt"
)
start=$(date +%s%N)
(cd "$B" && ninja $(cat "$W/generated.txt") > "$L/cmake-generate.log" 2>&1) || { tail -20 "$L/cmake-generate.log"; exit 1; }
echo "cmake: $(wc -l < "$W/generated.txt") generated files made in $(seconds "$start") s"

# 1b. The C++ libraries converted with Blender (libraries.txt): each one's source, the archive Blender's build of its
#    prebuilt libraries takes (versions.cmake), from Blender's mirror, configured with CMake, or Meson, for its compile
#    commands (tools/libraries.py: WORKDIR/libraries/, and libraries.txt for tree.py)
python3 -I "$HERE/tools/libraries.py" "$O" "$HERE/libraries.txt" "$W"

# 2. The tree: the C++ sources of the blender executable and the files they include, Blender's own and generated,
#    every include of one of them written as its path in the tree (tools/tree.py); and which libraries' headers they
#    include. The C sources (Blender's C libraries: xxhash, rangetree, ..., and its data, icons, shaders and fonts
#    as datatoc's C arrays) stay C (c-sources.txt).
T=$W/tree
rm -rf "$T"
start=$(date +%s%N)
python3 -I "$HERE/tools/tree.py" "$O" "$B" "$T" "$W" "$(nproc)" > "$L/tree.log"
grep -E '^(blender|libraries|tree):' "$L/tree.log"
#    (volk.c, the only C source that a file of the tree includes: volk.h does, where volk_impl.cc defines
#    VOLK_IMPLEMENTATION. The conversion takes no C source, and volk.h once, alike for every file: volk.c under a name that
#    it takes, which volk_impl.cc includes by an edit of source-edits.txt, written in place there, in-place-includes.txt)
[ ! -f "$T/extern/volk/volk.c" ] || cp "$T/extern/volk/volk.c" "$T/extern/volk/volk_source.inl"
echo "tree: $(seconds "$start") s"

# 3. The predefined macros: clang's, for the build's target (-march=x86-64-v2, -funsigned-char as Blender compiles
#    every file), then the -D flags of the C++ sources, each with its value (tree.py's defines.txt: no flag has two).
#    And three of Blender's own that some files define before their includes, for every file: kpp converts each header
#    once, alike for every file, and these show more of a header, where a file without them sees it marked
#    [[deprecated]] or not at all. DNA_DEPRECATED_ALLOW: the DNA headers' deprecated members and enum values (65 files
#    define it). GHASH_INTERNAL_API: BLI_ghash.hh's flag for a GHash used as a GSet (BLI_ghash.cc defines it).
#    DNA_GENFILE_VERSIONING_MACROS_LEGACY: DNA_genfile.h's DNA_struct_exists and DNA_struct_member_exists, which the
#    versioning files of older .blend files call (11 files define it; without it, 223 errors of kpp's check).
#    But not __SIZEOF_INT128__, which says that the compiler has a 128-bit integer type: kpp has none, and each library
#    has its code for a compiler without one (abseil's int128, fast_float, xxHash).
clang++-19 -std=c++20 -march=x86-64-v2 -funsigned-char -fPIC -dM -E -x c++ /dev/null \
  | grep -v __SIZEOF_INT128__ > "$W/predefines.txt"
cat "$W/defines.txt" >> "$W/predefines.txt"
printf '#define DNA_DEPRECATED_ALLOW\n#define GHASH_INTERNAL_API\n#define DNA_GENFILE_VERSIONING_MACROS_LEGACY\n' >> "$W/predefines.txt"

# 4. The C imports: the C libraries' headers (c-libraries.txt) as the converter's c-headers.txt, and the folders kpp
#    --check imports them from.
V=$W/overrides
rm -rf "$V"
python3 -I "$HERE/tools/c-imports.py" "$HERE/c-libraries.txt" "$W" "$V"
#    Then the converter's other settings (overrides/README.md): the headers written in place, where their includers
#    define the macros they use (in-place-includes.txt), the edits of Blender's C++ before the converter reads it
#    (source-edits.txt), Python's macros, which kpp's import of Python's headers does not carry, written out where
#    Blender uses them before the converter reads it (expand-macros.txt: `written-out python-macros.h`), and the
#    libraries' log macros named as the converter's for Factorio, which are their own (own-macros.txt).
cp "$HERE"/overrides/in-place-includes.txt "$HERE"/overrides/source-edits.txt "$HERE"/overrides/python-macros.h \
  "$HERE"/overrides/own-macros.txt "$V"/
#    And the kpp files that the converted code calls and no C++ file of the tree becomes, which the converter writes into
#    its output at their path below added/ (overrides/added/source/kpp: to_string_as_std.kpp, toStringAsStd, which it
#    writes for a std::to_string of a value whose type it does not know; c_library_macros.kpp, the C headers'
#    function-like macros that Blender calls, which kpp's C import does not carry: S_ISDIR, XR_FAILED, RootWindow, ...;
#    c_imports_as_cpp.kpp, the defines that make the C import read a header as Blender's C++ files do: FFTW_NO_Complex).
cp -r "$HERE"/overrides/added "$V"/
#    (but the entries of in-place-includes.txt whose files this configuration does not build: tools/in-place-in-tree.py)
python3 -I "$HERE/tools/in-place-in-tree.py" "$T" "$V"
#    The build's generated headers that a file includes inside its namespace are written in place there too: the
#    shader metadata, which gpu_shader_dependency.cc includes in namespace blender::gpu::shader; and the RNA sources in
#    the files makesrna generates, which include them, one translation unit each (tools/in-place-generated.py).
python3 -I "$HERE/tools/in-place-generated.py" "$T" "$V"
#    The shader descriptions that gpu_shader_create_info.cc includes inside functions, 1,994 of them, as the statements
#    that the preprocessor makes of them there (tools/shader-infos.py).
python3 -I "$HERE/tools/shader-infos.py" "$B" "$T" "$V"
#    And the source edits a rule makes: Bullet's alignment macros written as Linux's preprocessor writes them
#    (tools/source-edits-generated.py).
python3 -I "$HERE/tools/source-edits-generated.py" "$T" "$V"
echo "written-out python-macros.h" > "$V/expand-macros.txt"
#    And the headers that are no file of the tree (the libraries', the C and C++ runtimes', the compiler's) as the build
#    finds them: the macros an #include of each defines, which the #if lines after it test, and which ones the build
#    does not find, for __has_include (tools/system-macros.py: system-macros-linux.txt, clang's -dM of each header
#    with the build's flags). The converter reads no header that it does not convert: without them each such #if
#    answered as if its macros were undefined.
python3 -I "$HERE/tools/system-macros.py" "$T" "$W" "$V/system-macros-linux.txt"
#    And the -D flags of step 3 that a file's build lacks: each target of Blender's build has its own (quadriflow's
#    sources are built without the WITH_TBB and WITH_CUDA of Cycles' and blenlib's, wm_draw.cc without WITH_OPENSUBDIV),
#    where the conversion predefines every flag of every source. file-undefines.txt lists each source with the flags its
#    command line lacks, and each header with those that every source that reaches it lacks, the flags that an #if line
#    of the file or of a file it reaches tests (tools/file-undefines.py); the converter preprocesses each without them.
python3 -I "$HERE/tools/file-undefines.py" "$O" "$B" "$T" "$W" "$V/file-undefines.txt"

# 5. The conversion
set +e
rm -rf "$W/out"
start=$(date +%s%N)
# (the tree's top directories as the roots, each written at its path below the tree: a root that is the base itself
# writes its files below its own name, and kpp calls each of them written elsewhere than at its path; the {fmt} of
# Blender's libraries, versions.cmake's FMT_VERSION, whose major version says how a field's precision cuts a text:
# display columns from {fmt} 12 on, code points before; --ext's trailing comma picks up the files with no extension too,
# Eigen's module headers Eigen/Core, Eigen/Dense ..., the tree's only such files)
FMT=$(sed -n 's/^set(FMT_VERSION \([0-9]*\)\..*/\1/p' "$O/build_files/build_environment/cmake/versions.cmake")
[ -n "$FMT" ] || { echo "kpp/run.sh: versions.cmake names no FMT_VERSION"; exit 1; }
"$K" --no-std --convert "$W/out" --convert-base "$T" --convert-platform linux --convert-predefines "$W/predefines.txt" \
  --overrides "$V" --convert-fmt-version "$FMT" --ext .cc,.cpp,.hh,.h,.hpp,.inl,.tables, \
  "$T/extern" "$T/intern" "$T/source" "$T/lib" > "$L/convert.log" 2>&1
status=$?
echo "convert: exit $status, $(seconds "$start") s; $(grep -E 'parse errors|[Ff]iles written' "$L/convert.log" | tr '\n' ' ')"
# (an error of the conversion, a file it could not write as C++ reads it, is counted, not the end: the check shows the rest)
echo "convert: $(grep -c 'error: ' "$L/convert.log") errors (logs/convert.log)"
[ -d "$W/out" ] || exit 1

# 6. kpp's fix passes (tools/fixpasses.sh): the fixes kpp's errors name, written into the converted tree, which
#    ends with `this` a reference, as kpp has it
start=$(date +%s%N)
bash "$HERE/tools/fixpasses.sh" "$K" "$KROOT" "$W/out" "$L" "$W/cinclude.txt"
echo "fix passes: $(seconds "$start") s"

# 7. The check of the converted tree, its C imports from the folders the C++ build found them in
folders=()
while read -r folder; do folders+=(--cinclude "$folder"); done < "$W/cinclude.txt"
start=$(date +%s%N)
"$K" "${folders[@]}" --tests --check --errors 0 "$W/out" > "$L/check.log" 2>&1
echo "check: $(seconds "$start") s, $(grep -c ': error: ' "$L/check.log") errors (logs/check.log)"
