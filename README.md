# Blender in kpp

This branch is Blender converted to [kpp](https://github.com/kovarex/kpp), a C++-like language whose compiler is
designed for much faster builds ([what kpp changes from
C++](https://github.com/kovarex/kpp/blob/master/docs/primer.md)): Blender's C++ of commit
[f91b1c4f](https://github.com/blender/blender/commit/f91b1c4f91c4859714b0d2d66236f51a0c96b8de) (5.4.0 Alpha) and the
C++ libraries that it uses, one program of 8,009 files and 4.6 million lines that [build.kpp](build.kpp) builds in
debug and in release, for Linux on x86-64.

The branch [kpp](https://github.com/kovarex/kpp-blender/tree/kpp) holds the conversion that wrote this tree. Its
[kpp/README.md](https://github.com/kovarex/kpp-blender/blob/kpp/kpp/README.md) says how the conversion works, how its
result is compared with the C++ build, and how long both take to build.

## Building it

```
git clone --single-branch --branch converted https://github.com/kovarex/kpp-blender
cd kpp-blender
kpp
```

`kpp` asks what to build (the clone takes 200 MB, its files 700 MB). Without the question:

| Command | Does |
|---|---|
| `kpp release` | builds Blender in release: `bin/blender`, its debug information beside it (`bin/blender.debug`) |
| `kpp debug` | builds it in debug, with its assertions: `bin/blender-debug` |
| `kpp release --run` | builds it in release and starts it; so does `kpp debug --run` in debug |

From nothing the release build takes 3 minutes 52 seconds on 16 cores (Ryzen 9 9950X) and the debug build 57 seconds,
with its debug information. Both go through a compile server, which keeps the program in memory, about 40 GB, for an
hour after its last build: after an edit only what the edit changed is compiled, in debug 3 seconds for one function's
body. `kpp debug --stop-server` and `kpp release --stop-server` end it. `--no-server` builds without one and with less
memory: 38 seconds in debug, 3 minutes 43 seconds in release.

It needs

- kpp 0.2.3415 or newer; an older one stops with an error that names both versions. The changes of kpp that this tree needs
  go to its master in rounds: until one of [its releases](https://github.com/kovarex/kpp/releases) is new enough, build
  kpp from its branch claude/blender-w20 (below);
- clang and lld, 19 or newer (`KPP_CLANG=/usr/bin/clang-19` where `clang` is another version or missing), and LLVM's
  tools (llvm-objcopy);
- the development files of X11, Wayland, JACK, PulseAudio and D-Bus:
  - Arch: `sudo pacman -S --needed clang lld llvm libx11 libxrender libxfixes libxi libxkbcommon wayland pipewire-jack
    libpulse dbus`
  - Ubuntu 24.04: `sudo apt install clang-19 lld-19 llvm-19 libx11-dev libxrender-dev libxfixes-dev libxi-dev
    libxkbcommon-dev libwayland-dev libjack-jackd2-dev libpulse-dev libdbus-1-dev`
- memory: 45 GB for the debug build and 57 GB for the release build, on 32 threads; with `--no-server` 22 GB and 26 GB.

Blender runs from `bin/`, beside its data files, scripts and Python (`bin/5.4/`) and its shared libraries (`bin/lib/`),
and keeps its settings where every Blender 5.4 does, in `~/.config/blender/5.4`.

kpp from its branch, on Ubuntu 24.04 with `clang-19 llvm-19-dev lld-19 libzstd-dev zlib1g-dev cmake ninja-build`; the
result is `kpp/compiler/build/kpp`, which finds its libraries in that checkout:

```
git clone --branch claude/blender-w20 https://github.com/kovarex/kpp
cd kpp
cmake -S compiler -B compiler/build -G Ninja -DCMAKE_C_COMPILER=clang-19 -DCMAKE_CXX_COMPILER=clang++-19 \
  -DCMAKE_BUILD_TYPE=Release -DKPP_LLVM_DIR=/usr/lib/llvm-19
cmake --build compiler/build
```

## What is here

| Folder | Holds |
|---|---|
| `extern/`, `intern/`, `source/` | Blender's own code and the sources of others that come with it, in kpp; what is C there stays C |
| `lib/` | the C++ libraries, in kpp: Abseil, Ceres, Eigen, Imath, oneTBB, OpenColorIO, OpenEXR, OpenImageIO, OpenJPH, ThorVG and others |
| `generated/` | what Blender generates in C: its data, icons, shaders and fonts as arrays, and its default theme |
| `lib/linux_x64/` | libraries with a C interface, as Blender ships them, compiled: FFmpeg, Python, FreeType, shaderc, Embree and others |
| `bin/` | Blender's data files, scripts, Python and shared libraries, and the programs once they are built |

## What is missing

- Features whose C++ library is not converted yet: subdivision surfaces (OpenSubdiv: the Subdivision Surface and
  Multiresolution modifiers do nothing), volumes (OpenVDB, NanoVDB), the exact and the manifold boolean (GMP, Manifold;
  the float solver is there), denoising (OpenImageDenoise), path guiding, Open Shading Language, USD, Hydra and
  MaterialX, Alembic, OpenTimelineIO.
- AVIF pictures, and Draco, meshopt and KTX2 compression in glTF files.
- The Python module OpenImageIO, which scripts of the C++ build can import.
- Cycles on Intel's graphics cards (oneAPI), and its ready-made kernels for NVIDIA's and AMD's.
- Windows and macOS.

## License

As Blender itself: as a whole under the GNU General Public License, version 3, and individual files under a different but
compatible license, which they name ([COPYING](COPYING), [doc/license](doc/license)). `bin/license/` lists the libraries
with theirs.

The compiled libraries in `lib/linux_x64/`, `bin/lib/` and `bin/5.4/python/` are those of Blender's repository
[lib-linux_x64](https://projects.blender.org/blender/lib-linux_x64) at commit e17fb2bd5f8e, and expat, libheif, libtiff,
minizip-ng and WebP are built by the conversion with the options in its
[kpp/libraries.txt](https://github.com/kovarex/kpp-blender/blob/kpp/kpp/libraries.txt). The sources of all are in
Blender's repository [lib-source](https://projects.blender.org/blender/lib-source), and their versions, options and
patches in Blender's own `build_files/build_environment`, at the commit named above.
