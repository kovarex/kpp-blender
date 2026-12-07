# Blender in kpp

This branch converts Blender's C++ to [kpp](https://github.com/kovarex/kpp), a C++-like language whose compiler is
designed for much faster builds ([what kpp changes from C++](https://github.com/kovarex/kpp/blob/master/docs/primer.md)),
as kovarex/OpenTTD's kpp branch does for OpenTTD. Its goal is Blender's full configuration
(`build_files/cmake/config/blender_full.cmake`: Cycles, USD, Alembic, OpenVDB, audio and video included) as committed
kpp code with a `build.kpp` at the root, so that a checkout builds with `kpp`. Blender's C++ of the commit
`upstream.txt` names (main of 2026-12-07, Blender 5.4 alpha) is what it is converted from. Everything here is
GPL-2.0-or-later, as Blender is.

## Status

- 2026-12-07: the fork and this directory; the C++ baseline below. Next: the conversion of the whole tree on Linux and
  kpp's errors on it.

## The plan

1. The conversion: Blender's own CMake, configured as the full build without its unity build and precompiled headers,
   gives the sources, their -D flags and the generated files (makesdna's, makesrna's, the shader tool's, datatoc's,
   wayland-scanner's); kpp's converter writes them as kpp, and `kpp --check` counts what kpp cannot compile yet, fixed
   in kpp (or in this directory where kpp decided not to have a C++ feature) until there is no error.
2. Libraries: kpp calls C only. Blender's C libraries (Python's C API, zlib, zstd, libpng, JPEG, FreeType, OpenGL,
   Vulkan, X11, Wayland, FFmpeg, ...) are imported as they are. A C++ library gets a thin C interface or a port: fmt's
   calls become kpp's text pieces (the converter does that), and the code that uses TBB, OpenImageIO, OpenColorIO,
   OpenEXR, Eigen, ThorVG, USD, OpenVDB, Alembic, MaterialX and Cycles' libraries needs the rest.
3. blenlib and its tests first (GoogleTest's tests become kpp's `test`s), then the whole of Blender, run headless with
   its Python tests against the C++ build; then this branch as the kpp tree with `build.kpp`, the GUI, Windows and
   macOS. Blender's code generators (makesdna, makesrna, the shader tool, datatoc) become kpp programs that
   `build.kpp`'s steps run.

## Build times

The C++ side, measured with `bench/cpp-build.sh` and `bench/cpp-edit.sh` on a cloud container (Linux, 4 cores, 15 GB),
clang 19 and lld, Blender's own defaults otherwise (its unity build and precompiled headers, the prebuilt libraries of
`lib/linux_x64`), Debug, `ninja blender`; Blender's CMake allows 3 compiles at a time on 15 GB of memory, set to 4
here, as kpp uses every core. The edits change no behaviour; Blender's buildinfo makes every build compile buildinfo.c
and link the 1.8 GB binary again.

| Build | C++ | kpp |
|---|---|---|
| clean, full configuration (7,560 steps, CMake's 12.5 s apart) | 3,314 s | |
| nothing changed (buildinfo, link) | 9.7 to 11.9 s | |
| one function's body (`BKE_mesh_mselect_find`, blenkernel/intern/mesh.cc) | 19.0 s | |
| an inline function in BKE_mesh.hh (`face_triangles_num`, 507 steps) | 681 s | |

The C++ build's binary runs headless: `blender -b --factory-startup --python-expr ...` (5.4.0 Alpha, Python 3.13.13).
