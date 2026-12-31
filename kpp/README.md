# Blender in kpp

This branch converts Blender's C++ to [kpp](https://github.com/kovarex/kpp), a C++-like language whose compiler is
designed for much faster builds ([what kpp changes from C++](https://github.com/kovarex/kpp/blob/master/docs/primer.md)),
as kovarex/OpenTTD's kpp branch does for OpenTTD. Its goal is Blender's full configuration
(`build_files/cmake/config/blender_full.cmake`: Cycles, USD, Alembic, OpenVDB, audio and video included) as committed
kpp code with a `build.kpp` at the root, so that a checkout builds with `kpp`. It gets there core first: the features
that need a C++ library kpp does not convert yet are off (`features-off.txt`: USD, Alembic, OpenVDB, OpenSubdiv, OSL,
MaterialX, ...), and each comes back on once its library converts, after the C++ libraries the core needs
(fmt, OpenImageIO, OpenColorIO, TBB, Eigen). Blender's C++ of the commit `upstream.txt` names (main of 2026-12-07,
Blender 5.4 alpha) is what it is converted from. Everything here is GPL-2.0-or-later, as Blender is.

The result is the branch [converted](https://github.com/kovarex/kpp-blender/tree/converted): Blender in kpp with its
`build.kpp`, which a clone builds with `kpp` alone. This branch holds what makes it.

## Status

- 2026-12-07: the fork and this directory; the C++ baseline below.
- 2026-12-07: the conversion's pipeline, `run.sh` (below). The tree: the 4,277 C++ sources of the `blender` executable
  and the 5,368 headers they include. Converted into 7,402 kpp files with 56 errors of the converter (from 1,898 once
  the -D flags, `source-edits.txt` and the X-macro headers of `in-place-includes.txt` were in). kpp's first check of
  them: 10,125 parse errors in 1,365 of 7,494 files and about 256,000 errors, most from four gaps of the converter:
  Cycles' own `util/windows.h` was imported as Windows' header, so every C import failed (each C name was undeclared),
  Cycles' namespace macros (`CCL_NAMESPACE_BEGIN`, a -D flag) and audaspace's were names, DNA's `_Pragma`s were
  written out, and Cycles' `ccl_device` was no macro to the parse. Fixes in kpp: kovarex/kpp#236 (7) and kovarex/kpp#241
  (6), both on master.
- 2026-12-07, with kovarex/kpp#241: the C imports of the 23 C libraries work (a header named as a file of the tree is
  given by its path, D-Bus' folders, Python's internal `pycore_code.h` imported under `Py_BUILD_CORE` through
  `overrides/kpp_pycore_code.h`). The converter: 4,997 parse errors in 881 files (from 8,723 in 1,043). kpp's check:
  4,963 parse errors in 568 files (from 10,125 in 1,365) and 213,593 errors, the largest groups 36,464 names made
  ambiguous by a source file's `using namespace` inside a namespace (which reaches every file in kpp: shader_tool's
  `float3` beside blenlib's), about 30,200 members declared after `BLI_NO_UNIQUE_ADDRESS` (the macro stayed a name),
  29,419 uses of the `_ustr` literal (a string literal operator template, C++20, which kpp has not yet) and 9,109 of
  DNA's static_asserts on member offsets.
- 2026-12-07, with kovarex/kpp#247 (4 fixes) and `source-edits.txt`'s GNU statement expressions (kpp has none: the
  type checks of `BLI_compiler_typecheck.hh` and glog's `VLOG_IS_ON` take their headers' branches for other
  compilers): kpp's check has 2,983 parse errors in 418 files and 110,866 errors (from 213,593): 198 ambiguous names
  (from 36,464), none in makesdna's `dna_verify.cc` (from 19,026). The largest groups left: 29,442 uses of `_ustr`,
  about 8,900 names in the shader tools' generated metadata files (included inside `namespace blender::gpu::shader`,
  converted outside it), and the C++ libraries (`pxr` 2,793, `tbb` 591, `Eigen` 461, `Alembic` 328, ...).
- 2026-12-07, with kovarex/kpp#247 (all six), kovarex/kpp#250 (six more) and the next converter fix (a removed
  using-directive's names in a macro's text), the generated shader metadata written in place
  (`tools/in-place-generated.py`), Bullet's alignment macros written as Linux's preprocessor writes them
  (`tools/source-edits-generated.py`: 106 edits in 84 files, whose classes the converter could not parse) and
  Mantaflow's source edits (its debug messages without a stream's format state, its two headers that only `manta.h`
  includes taken whole): converting takes 570 s (from 1,891 s); kpp's check has 2,385 parse errors in 392 files and
  58,434 errors (from 110,866). The largest groups left: the C++ libraries (`pxr` 2,793, `tbb` 591, `Eigen` 461, `fmt`
  368, `Alembic` 328, ...), 2,288 arguments in braces that name no type, 1,554 subscripts of Bullet's `btVector3`
  through its conversion to `btScalar*` (not marked implicit), about 1,760 argument lists of the shader create infos,
  995 `0`s as pointers, 516 `break;`s ending a case and Python's C macros (`Py_RETURN_NONE` 388, `Py_None` 211).
- 2026-12-08, with kovarex/kpp#250 (on master) and kovarex/kpp#253 (Python's C macros written out before the
  conversion reads the code; glibc's `assert` in imported C headers, which lost Python's inline functions), Python's
  macros in `overrides/python-macros.h` (kpp's import of Python's headers carries no function-like macro, nor an
  object-like one that is no constant): kpp's check has 2,860 parse errors in 530 files and 47,273 errors (from 56,451
  with kovarex/kpp#250 alone), 136 of them in Python's names (from 5,055). The largest groups left: the C++ libraries
  (`pxr` 2,793, `tbb` 591, `Eigen` 461, `fmt` 382, `Alembic` 328, ...), 2,380 arguments in braces that name no type,
  about 1,760 argument lists of the shader create infos, 1,373 `0`s as pointers, 518 `break;`s ending a case (kpp's fix
  passes write the fixes of the braces, the `0`s and the `break;`s) and 211 uses of `DNA_struct_member_exists`.
- 2026-12-08, kpp's fix passes (`tools/fixpasses.sh`, step 6 of `run.sh`) on that conversion: 8,068 fixes of `this`,
  1,393 `nullptr`s, 8,408 unused names kept, 465 `override`s and 80 static members, and the arguments' braces named
  (their errors 2,839 to 391): kpp's check has 34,553 errors (from 47,273). With kovarex/kpp#253's resolver commit
  (a using-directive's names where C++ finds them), 32,878: shader_tool's `Vector<T>`, which kpp took for lexit's
  own, is blender's (1,995 errors), and names a source file declares in `namespace blender` that the program sees
  everywhere hide lexit's or are ambiguous (348, the converter's next gap, beside a header's macro constants inside a
  namespace, `NODE_CLASS_*` and `UI_*`, about 1,000).
- 2026-12-13, with kovarex/kpp#373 (a pointer to an array after a number type's name declares) and kovarex/kpp#378
  (computed includes, a C macro of a variable, ELEM's glued calls, GNU's named variadic macros, __func__ as GCC and
  Clang give it), the computed includes' headers in the tree (`tools/tree.py`, `tools/system-macros.py`), the fork's
  own kpp files (`overrides/added`: toStringAsStd, the C headers' function-like macros that Blender calls, the C
  import's `FFTW_NO_Complex`) and gpu_matrix.cc's `#undef`s: kpp's check of the conversion, before the fix passes, has
  24,383 errors (from 27,770 with kovarex/kpp#367). The largest groups left: 1,393 `0`s as pointers (the fix passes
  write `nullptr`), 1,081 functions that C++ keeps to their file inside `namespace blender`, where kpp has no
  `private` (the modifiers' `panel_draw`, `init_data`, ...), the C++ libraries (`Eigen` 460, `OCIO_NAMESPACE` 173,
  `OIIO` 73, Vulkan Memory Allocator 88), four files' own `LaplacianSystem` (341 members not found) and the names a
  source file declares in `namespace blender` that hide lexit's (206 case labels, 109 comparisons).
- 2026-12-13, with kovarex/kpp#381 (an object-like macro that names the place of its use, `AT`'s `__FILE__` and
  `__LINE__`, written out at its uses; a pointer to an array after a type's plain name, `uint (*tris)[3]`, declares):
  kpp's check of the conversion, before the fix passes, has 24,130 errors (from 24,383 with kovarex/kpp#378). The
  largest groups left are those above: 1,393 `0`s as pointers, 1,081 functions that C++ keeps to their file inside
  `namespace blender` (kovarex/kpp's `private` in a namespace, prepared, waits for kovarex's answer), the C++
  libraries, `LaplacianSystem`'s 341 and lexit's 315.
- 2026-12-13, makesrna's generated files written with the RNA sources they include in place, one translation unit
  each, as the build compiles them (`tools/in-place-generated.py`): kpp's check of the conversion, before the fix
  passes, has 24,121 errors with kovarex/kpp#381 (9 fewer: rna_blender_project_gen.cc's `BlenderProject`, which it
  names through its source's `using namespace bke;`), and 21,419 with kovarex/kpp#387, `private` in a named namespace,
  which waits for kovarex's answer (14 functions defined twice of the 1,081, 182 names declared in two files of 866,
  304 members not found of 757, lexit's 315 gone; new: 40 of makesrna's prototypes, repeated after the calls with
  other parameters, which the calls take better than the file's own function).
- 2026-12-13, with kovarex/kpp#392 (a converted declaration of a function defined nowhere goes when the file names it
  only before it: makesrna's prototypes, repeated after the calls with other parameters), #393 (std's Invocable,
  RegularInvocable and Predicate, and character traits), #394 (an operator on enumeration operands ranked beside the
  built-in one, as C++ ranks it) and #398 (a macro naming a type is that type's alias beside a class's enumerator of
  its name: listbase's `SORT_IMPL_LINKTYPE`), Vulkan Memory Allocator's handle types written out as C expands them,
  audaspace's PulseAudio and JACK symbol lists in place and GHOST's `ARRAY_SIZE` named `GHOST_ARRAY_SIZE`: kpp's check
  of the conversion, before the fix passes, has 20,815 errors (from 24,121 with kovarex/kpp#381; kovarex/kpp#399,
  enumerations compared through C++20's rewritten `operator==`, changes none of them). The largest groups left: 2,463
  braces and 1,393 `0`s that the fix passes write, 2,849 names not declared (the C++ libraries among them: Eigen,
  OCIO, OIIO, OpenEXR), the functions C++ keeps to their file inside `namespace blender` (kovarex/kpp#387 waits for
  kovarex's answer), `LaplacianSystem`'s 341, mantaflow's names declared in two preprocessed files (332 in
  grid.h.reg), 262 brace initializations that narrow to `char` and lexit's 315.
- 2026-12-13: Eigen converted with the tree (`lib/eigen`, its source with Blender's oneTBB patch, as Blender's build
  of it has it), with kovarex/kpp#408 (a class template's member whose type needs itself under the same arguments,
  Eigen's `h_array_reduce`, had kpp's conversion pass 10 GB in 80 s): kpp's check of the conversion has 20,669 errors
  (from 20,816). The code that uses Eigen (quadriflow, slim, itasc, libmv, iksolver, ...) has 790 fewer, Eigen's own
  code 630: `std::complex` (142), `0` for a null pointer (101), its functions' names in parentheses in its macros
  (70), its `numext::uint16_t`-like typedefs, `true_type` and `false_type`, `numeric_limits`.
- 2026-12-20: Imath converted with the tree (`lib/imath`), the base of OpenEXR, OpenColorIO and OpenImageIO, and the
  pipeline made ready for them: a converted library's headers are found at the prebuilt library's paths, through links
  to its source's files and to those its CMake writes (`tools/libraries.py`), on the other converted libraries' command
  lines too, and a header that only a prebuilt library's headers include stays in the tree (`tools/tree.py`). kpp's
  check of the conversion (kovarex/kpp 34110acdf) has 2,876 errors (from 2,830): 12 fewer in the code that uses Imath,
  58 in Imath's own, 29 of them one gap of the converter (`enable_if_t` from a macro that writes a whole template
  parameter, `IMATH_ENABLE_IF`), 11 `std::domain_error`.
- 2026-12-20: ceres converted with the tree (`lib/ceres`, its 156 sources), with what it links of abseil (`lib/abseil`,
  125 of 154 sources, configured without `__int128`, which kpp does not have). At kovarex/kpp's 516b2f52c, after the
  fix passes, none of Blender's errors names ceres (from 91; its errors in all 2,632, from 2,723), and kpp's check of
  the whole conversion has 3,350 errors, from 2,882 without the two: ceres' own 82, abseil's 456, and 21 more in
  Eigen's, mostly partial specializations of `Assignment` for ceres' matrix products that kpp finds ambiguous. About 110 of
  ceres' and abseil's name C++'s streams, which kpp does not have. A kpp before 0f97fe62c does not end the check of
  Eigen's products in ceres, and one before 9cae47417 may run out of memory in it.
- 2026-12-20: OpenColorIO converted with the tree (`lib/opencolorio`, 191 sources), with the two C++ libraries Blender's
  build links into it (`lib/yamlcpp`, 29, and `lib/pystring`, 1); the two C ones, expat and minizip-ng, are built and
  their headers imported. Its SIMD code is that of SSE 4.2: its AVX, AVX2 and AVX-512 functions, in files compiled each
  for its own instructions, would add 269 errors (766 in the libraries' own check, from 497), since kpp compiles a
  program's functions for one target. At kovarex/kpp's c307181db, whose library has small streams, with its pull
  requests 603 and 604, none of Blender's errors is for a name of OpenColorIO that is missing (from 173 for
  `OCIO_NAMESPACE` alone), and kpp's check of the whole conversion has 2,513 errors, from 3,350 without the three
  libraries and those streams: 1,978 outside `lib/` (from 2,655), OpenColorIO's own 40, yaml-cpp's 23, pystring's none.
  32 of these 63 are the stream types' names the converter does not map (`std::ios`, `std::ios_base`,
  `std::streampos`), 10 `std::locale`, 4 an `override` the converter leaves out (`CDLRendererFwd`, `CDLRendererRev`),
  4 `traits_type` and `int_type` of a stream, 3 `std::valarray`, 2 OpenColorIO's xxHash beside Blender's.
- 2026-12-20: ThorVG converted with the tree (`lib/thorvg`, 1.0.3 with Blender's patch, configured with Meson as
  Blender's build of it is: the software engine and the SVG loader). The 48 errors that name `tvg::` in Blender's two
  SVG files are gone, and the 6 others ThorVG's absence caused there; kpp's check of the conversion after the fix
  passes (kovarex/kpp cebec31c) has 2,060 errors (from 2,099 without ThorVG): 16 in ThorVG's own code, 55 fewer in
  the rest. 15 of the 16 are structs not written as classes after `TVG_API`, a macro that is empty here but a name in a
  branch not taken (the conversion's 7 new parse errors, in thorvg.h, too), the other X11's `Status`. A kpp before
  e10d8b4b, where the `using namespace tvg;` of ThorVG's tvgCommon.h reaches the whole program, has about 200 more:
  ThorVG's `Matrix`, `Array`, `None` and `Invalid` are ambiguous with Eigen's, X11's and shader_tool's.
- 2026-12-21: OpenEXR converted with the tree (`lib/openexr`, the 109 C++ sources of its library, Iex and IlmThread),
  with OpenJPH (`lib/openjph`, 28 sources: its SSE code, not AVX's). OpenEXR's C core (37 sources) and libdeflate (11)
  stay C. At kovarex/kpp's 299e39905, after the fix passes, kpp's check of the whole conversion has 1,677 errors, from
  1,920 without the two libraries: the 243 of openexr_api.cpp, where Blender uses OpenEXR, are gone, and neither library
  has one of its own. A kpp before 32c8a1177 has 6 more: 3 of a string stream that is an input one alone, 2 of file
  streams opened with a filesystem::path, 1 of a char assigned to a string. One before 25fda0459 has about 150 more: it
  takes neither the name `when` in Iex nor OpenEXR's namespace, one of using-directives alone (`Imf`), as the C++ means
  them.
- 2026-12-22: four steps by edits of the C++ (`source-edits.txt`) and of the lists of libraries. At kovarex/kpp's
  299e39905, after the fix passes, kpp's check of the whole conversion has 1,285 errors, from 1,677. 85 were of names
  that two files declare, which no C++ file sees both of (the key codes of three text editors, two structs
  `TimeMapping`, Cycles' `KernelGlobals` of the CPU and of the GPUs), 69 abseil's (a case label inside a do-while in its
  Rust demangler; the command line flags of its log, named as glog's, now left out), 128 of the platform's parts (what
  an import of a C header does not carry: Vulkan's empty macros, glibc's `si_addr`, OpenXR's types of X11 and Wayland;
  shaderc's C++ header, converted now) and 111 of about 30 single places. One is new, hidden before: abseil's
  `FormatConvertImpl(long double)` is its `double` one in kpp. At 1778ae311, where the macro constants that a source file
  defines in a namespace are its own, it has 1,240.
- 2026-12-22: 42 more edits of the C++, each of a single place or two: a header's macros that name what only its
  includers include (`UI_UNIT_X`, a value that changes, so no constant), attributes that kpp does not read (abseil's),
  seven switches that leave out the enumerators C++ declares only with `DNA_DEPRECATED_ALLOW`, and the library's
  `to_string` and `sqrt` that Cycles' own hide in kpp (about 35 errors). At 1778ae311 with kovarex/kpp's pull requests
  690 to 696, which came of this conversion, kpp's check of the whole conversion has 858 errors, from 1,240 at 1778ae311
  without them and without these edits. A kpp without 690 is not only short of that: 140 calls lose arguments in the
  conversion and nothing says so, 108 of `GPU_link` and 32 of BMesh's operators.
- 2026-12-22: the libraries' own code in terms of kpp's library, by 159 more edits of the C++, one commit each for
  toml11, nlohmann's JSON and Bullet, for oneTBB and ceres, for abseil, and for glog, yaml-cpp and about 30 single
  places. Most are of what kpp's library does without: stream buffers (a class derived from std::ostream takes the bytes
  itself), strings of any character type, allocators of one's own, `long double`; or of its operators (`a != b` is
  `!(a == b)`). With kovarex/kpp's pull requests 712 to 720, which came of this conversion, kpp's check of the whole
  conversion has 462 errors, from 858: 303 of Blender's own are 135, abseil's 111 are 17, oneTBB's 55 are 10, ceres' 36
  are 3, and toml11, glog and yaml-cpp have none. 165 of the 462 are in Cycles, nearly all of OpenImageIO's names.
  48 are new, hidden before, in Eigen: construct_at, destroy_at and make_unsigned, which its namespace `internal` has
  from std by using-declarations.
- 2026-12-22: OpenImageIO converted with the tree (`lib/openimageio`, the 118 sources of its library and of the formats
  it has in it), with pugixml (`lib/pugixml`) and robin-map (`lib/robinmap`, headers alone). libtiff, libheif and
  libwebp stay C, built and imported as expat is, but for libheif's C++ header, classes over its C interface. {fmt} is
  kpp's library's: OpenImageIO's functions that format a text take its pattern at run time, as they do in C++ below
  their templates, and its printf-like ones have each conversion written as {fmt}'s field. 151 edits of the C++ go with
  it (`source-edits.txt`): the texts of its classes for {fmt}, a namespace that a macro of its headers opens, what kpp's
  library does not have (std::bind, timed mutexes, wide streams, locales). With kovarex/kpp's pull requests 712 to 720,
  after the fix passes, kpp's check of the whole conversion has 192 errors, from 462 without the three libraries:
  Cycles' 165 are 3, Blender's own 135 are 36, and none is in OpenImageIO's own files, which had 915 of 1,950 at the
  first count. 63 of the 192 are Eigen's, 19 audaspace's, 17 abseil's.
- 2026-12-22: code that was missing from the conversion without an error, and single places. The 1,994 descriptions of
  Blender's shaders, which the build generates, were in no converted file, nor were the function bodies that one file
  gives a library by defining a macro before it includes the library's header (Vulkan's memory allocator, volk, JACK,
  PulseAudio, OpenImageIO's two functions for half): they are now. Rubber Band's class is written over its library's C
  functions, numpy's macros as functions, and Grease Pencil's SVG import and export are back on. 57 more edits of the C++
  are of a single place or two; 22 are gone, which kpp needs no longer. With kovarex/kpp's pull requests 738 to 745 and
  the changes after them that this conversion led to, kpp's check of the whole conversion has 23 errors, from 192: 13 of
  one macro of gflags, a private using-declaration in a namespace, 6 of macros of Vulkan's and Xlib's headers, which are
  written since, 3 of abseil's and one of Blender's own.
- 2026-12-23: the whole of Blender compiles, links and runs. kpp's check of the conversion has no error (from 23). Its
  code generation, which makes every instance of every template and finds what the check of the templates cannot, has
  one (from 15,502 at 3,899 places at its first run, a day before): a list of values for a class with a reference member
  in OpenColorIO's merge of two configurations, which kovarex/kpp#813 cures. This took about 70 changes of kovarex/kpp
  (all on its master since 0.2.3447) and here 70 more edits of the C++, the fix passes going on into the templates'
  instances, two sources that Blender's build compiles nowhere (`sources-beside.txt`), and three repairs of what was
  missing from the conversion without a word: branches of `#if` lines that test {fmt}'s version and libtiff's (the Exif
  data of TIFF files), and a table of OpenImageIO's in an .inc file. The branch that the preprocessor takes at each of
  the tree's 27,986 `#if`, `#elif` and `#else` lines is Clang's now, but for what is meant to differ (128-bit integers,
  SSE4.2 for every file).
- 2026-12-23: the link is the pipeline's eighth step (`link.sh`): one executable, 490 MB with kpp's debug build, with no
  symbol missing, compiled and linked in 36 seconds on 32 cores. `blender.sh` runs it: it renders the default scene with
  Cycles pixel for pixel as the C++ build does. Of the 49 of Blender's Python tests that need no test data 48 end as
  with the C++ build; the last one writes an AVIF file, whose AV1 codec the pipeline's libheif is built without
  (`libraries.txt`).
- 2026-12-24: debug and release from one text (steps 5 to 7 below): each of the 8,009 files is converted as Blender's
  debug build and as its release build preprocesses it, and the two are merged; 452 groups of lines differ, 438 of them
  by asserts alone, and none is left to merge by hand, with 53 edits of the C++ where kpp cannot say a choice. No error
  in either. And the branch `converted` ("The converted tree" below): `kpp debug` in a clone of it takes 38 seconds and
  `kpp release` 3 minutes 43 seconds on 16 cores, with its C libraries, debug information and link; the release program
  renders the default scene with Cycles and with EEVEE pixel for pixel as the C++ build does, and of 74 screens of its
  window (the workspaces, editors, preferences, modes and kinds of shading) 72 have the C++ build's pixels and two differ
  as they do between two runs of the C++ build.
- 2026-12-24: converted with kpp 0.2.3447, the first release that has all the changes of kpp which this conversion
  needs: the branch `converted` builds with a released kpp now. No error in either configuration. Twelve more places of
  the C++ are edited: ten where the address of the first element of an empty list was taken, or an entry of a map or a
  set of flags was made by a conversion that kpp refuses, and two types of callbacks of C libraries, in oneTBB and
  xxHash, that take or return a structure: they are named by a C function now.
- 2026-12-28: kpp 0.2.3533 gives 448 errors at 119 places of that conversion, of three causes. Two are edits of the C++
  now: Eigen names `std::complex` of types that are no floating-point ones, in declarations that nobody uses, which
  kpp's `std::Complex` does not allow, and abseil asks Clang's `__is_trivially_relocatable`, which kpp does not have. The
  third was the converter's, abseil's `std::conjunction` in a macro's text written as the value instead of the class:
  kovarex/kpp#885. The branch `converted` has the same three changes: a fresh clone of it builds with 0.2.3533 in debug
  and in release, and 0.2.3447 finds no error in it.
- 2026-12-31: three features are back on that need no other library converted, only the C++ headers of prebuilt ones
  with a C interface (`headers` in `libraries.txt`): the exact boolean solver (GMP), Cycles' and the compositor's
  denoiser (Open Image Denoise) and path guiding (Open PGL). In the 591 cases of `boolean` and `denoise` the debug and
  the release build give the C++ build's result. Two guided pictures first differed in debug: Cycles asks the
  processor for AVX2 with a register left as it was, and took Open PGL's narrower device; an edit sets it. And
  Blender's own unit tests are converted ("The unit tests" below): of 3,245 that both programs have, 3,163 pass in
  debug and in release, and the 82 others fail in the C++ build too, 78 of them for want of Blender's test files.
  Converted with kpp 0.2.3708. Two faults of the published tree are gone with it: libmv's checks of its debug build
  (DCHECK_EQ, DCHECK_GE) checked nothing, and `foreach_get` gave negative numbers for bytes of 128 to 255.

## The pipeline

`BLENDER=CHECKOUT kpp/run.sh KPP WORKDIR [tests]` (KPP a kpp binary with its stdlib beside it, 0.2.3708 or newer, at
compiler/build/kpp of a kovarex/kpp checkout, whose scripts the fix passes run, or KPP_ROOT=CHECKOUT; clang 19, lld 19,
cmake, ninja, python3 and, for ThorVG's build, meson 1.9.0, `pip install meson==1.9.0`, on the PATH or named by MESON;
ten minutes on 32 cores, about an hour on 4, most of it `tools/tree.py`'s preprocessing of every source and the fix
passes' checks; `tests`: with Blender's unit tests, "The unit tests" below):

1. Blender's CMake, the full configuration but the features of `features-off.txt`, in Debug without its unity build
   and precompiled headers (`compile_commands.json`), and the files its generators write (makesdna, makesrna,
   datatoc, the shader tools).
2. `tools/tree.py`: the sources of `bin/blender` and every header they include, Blender's and generated, copied into
   one tree, each `#include "..."` written as the tree's path of the file Clang found (`-H`), and the -D flags. With them
   go the few sources that the build compiles nowhere though a header uses what they define (`sources-beside.txt`).
3. The predefined macros: clang's but `__SIZEOF_INT128__` (kpp has no 128-bit integer type), the -D flags, and the
   macros some files define before their includes.
4. `tools/c-imports.py`: the C libraries' headers (`c-libraries.txt`: Python, FFmpeg, FreeType, Wayland, Vulkan,
   zlib, ...), imported as they are, and the folders `kpp --check` finds them in. `overrides/` holds the converter's
   other settings: the X-macro headers written in place (`in-place-includes.txt`), edits of the C++ before the
   conversion reads it (`source-edits.txt`) and Python's C API macros (`python-macros.h`, which kpp's import of
   Python's headers does not carry), written out wherever Blender uses them before the conversion reads the code.
   Where a C library has C++ classes in a header beside its C one (GMP's gmpxx.h, Open Image Denoise's oidn.hpp, Open
   PGL's openpgl/cpp), that header alone is converted, over the prebuilt library (`headers` in `libraries.txt`).
   A library's function bodies that one file brings in by defining a macro before it includes the library's header
   (`VMA_IMPLEMENTATION`) are converted with the header, by an edit: kpp converts a header once.
   `tools/system-macros.py` writes the headers that are no file of the tree as the build finds them
   (`system-macros-linux.txt`: the macros an #include of each defines, which the #if lines after it test, as clang's
   -dM of the header with the build's flags prints them, and the headers it does not find, for `__has_include`).
   `tools/shader-infos.py` writes the shader descriptions that the build generates, `glsl_*_infos_list.hh`, as the
   statements that the preprocessor makes of them inside the functions of gpu_shader_create_info.cc.
   `tools/file-undefines.py` lists the -D flags of other targets that a file's build lacks (`file-undefines.txt`:
   quadriflow's sources have no WITH_TBB, wm_draw.cc no WITH_OPENSUBDIV), which the converter leaves undefined there.
5. `kpp --convert` of the tree, twice: as Blender's debug build preprocesses it and as its release build does, which
   defines NDEBUG. `kpp --convert-merge` makes one text of the two, which builds in both: the asserts are kpp's own, and
   what the debug build alone has stands in `when (config::debug)` or `if constexpr (config::debug)`. Where the two
   differ inside an expression, `source-edits.txt` gives them one text.
6. kpp's fix passes (`tools/fixpasses.sh`, as OpenTTD's and Unreal's pipelines run them): each checks the converted
   tree in both configurations and writes the fixes the errors name, where the converter, reading C++, could not know
   them (a braced argument's type, `nullptr` for a literal 0, `this` written as kpp has it, unused names kept,
   `override`). The last one goes on to the code generation, for what only the instances of a template show, until a
   check names no fix more.
7. `kpp --check` of the result in both configurations; the logs are in WORKDIR/logs. Steps 5 to 7 are `kpp/convert.sh
   KPP WORKDIR`, which by itself converts the tree of an earlier run again, with another kpp or after a change of
   WORKDIR/overrides.
8. `kpp/link.sh KPP WORKDIR`, on its own: the C sources compiled by Clang into one archive (`tools/c-objects.py`:
   Blender's C libraries, its data, icons, shaders and fonts as C arrays), the link line of Blender's build without what
   kpp compiles (`tools/link-arguments.py`), and the executable WORKDIR/blender. A function that kpp does not compile
   yet is a stub that prints its name and ends the program; `logs/link.log` names it. `BLENDER=CHECKOUT kpp/blender.sh
   WORKDIR ARGS...` runs the executable with the checkout's data files, scripts and prebuilt Python.

## The converted tree

`kpp/port.py CHECKOUT WORKDIR OUT` writes a tree that builds by itself from a WORKDIR that `run.sh` and `link.sh` are
through with: the converted code, the C sources that stay C with their headers, what Blender's build generates in C, the
prebuilt libraries that the program links and the headers of them that it imports, Blender's data files, scripts and
Python beside the place where the program is linked, and from `kpp/port/` its `build.kpp`, `README.md` and `.gitignore`.
`build.kpp`'s lists of C libraries, header folders and libraries come from the command lines of Blender's own build.

That tree is the branch [converted](https://github.com/kovarex/kpp-blender/tree/converted): a clone of it builds with
`kpp` alone. It holds nothing of Blender's history, and no C++ but the kernels that Cycles compiles for a graphics card
when it runs; each conversion is one commit there, whose message names the commit of this branch that wrote it.

## The unit tests

Blender's own tests are GoogleTest's: 3,333 in 317 files. `kpp/run.sh KPP WORKDIR tests` converts them with the program
into one tree, as its build with `WITH_GTESTS` compiles them, and leaves each file of the program as it is without them.
The converter writes GoogleTest's macros as kpp's own tests over kpp's library `testing`: `TEST(Array, Copy)` is
`test Array_Copy`, a fixture's class stays one, the instances of a `TEST_P` are generated tests, `EXPECT_EQ(a, b)` is
`check(a == b)`. What the main of Blender's test programs does (the allocator, the folders of the test files) is
`overrides/tests/added/source/kpp/testing_main.kpp`; `overrides/tests/source-edits.txt` has the edits of the tests' C++,
among them the expected zeros of four tests that ask for memory left as it was: kpp initializes it.

`kpp/port.py` puts what the tests alone use below `tests/` of the converted tree. A plain `kpp` there builds nothing of
it; `kpp --test --set tests=on` builds Blender with it and runs the tests, each on its own and as many at once as the
processor has threads, and `-- --filter array` after it only those whose names have `array` in them.

## Against the C++ build

`BLENDER=CHECKOUT kpp/compare/reference.sh WORKDIR` builds the C++ Blender with the pipeline's configuration (once, in
WORKDIR/reference; 6 minutes on 32 cores), and `BLENDER=CHECKOUT kpp/compare.sh WORKDIR [AREA...]` runs the scripts of
`kpp/compare/` with both programs and compares what they print: positions, attributes, animated values, properties and
pictures, each as a hash of its bytes with its first values and its sum. The C++ program runs twice beside the
converted one, and a case that differs four times more with both: what the C++ program gives in one run and not in the
other (an order of threads, a hash of an address, a seed taken from the time) is no difference.

| Area | Cases | What runs |
|---|---|---|
| `gnodes` | 1,622 | every node of geometry nodes, with each value of its enumerations and switches |
| `modifiers`, `bmops` | 1,710 | every mesh modifier and mesh operator (bmesh.ops), with their settings |
| `boolean` | 432 | the exact boolean solver: its modifier, geometry node and operators, on bodies that cross, touch or share planes |
| `ops`, `allops` | 15,195 | every operator that works on data, in 18 modes, with each of its settings |
| `anim` | 378 | F-curves, drivers, constraints, inverse kinematics, rigid bodies, cloth, particles |
| `gpencil` | 1,196 | grease pencil's modifiers, operators and line art |
| `compositor`, `images`, `sequencer` | 1,663 | the compositor's nodes, image formats, colour spaces and views, the video sequencer |
| `shaders` | 406 | Cycles on the processor: every shader node, lights, cameras, passes, hair, volumes, baking |
| `denoise` | 159 | Cycles' denoiser and path guiding and the compositor's Denoise node, with each of their settings |
| `eevee` | 767 | the same with EEVEE, and the viewport's solid shading; only where it is named, on a machine with a Vulkan driver |
| `blends`, `files` | 370 | Blender's own .blend files, read, saved and read again; OBJ, PLY, STL, FBX, glTF, SVG and BVH |
| `sound` | 236 | audaspace through its Python module and the sequencer: tones, filters, effects, mixing, sound files |
| `fluid` | 36 | Mantaflow: gas, fire and liquid with their settings, baked, and what their caches hold |
| `tracking` | 52 | motion tracking: markers followed through a clip, cameras solved with each lens model, stabilization |
| `bakes` | 46 | geometry nodes' bakes and simulations, written to files and read again |
| `maths` | 83 | mathutils, noise, kd-trees, BVH trees |
| `python_tests` | 49 | Blender's own Python tests that need no test files |

They are alike to the last bit, but for `python_tests`' AVIF file (above) and the last digits of a few solved cameras.
What would differ and is no difference of the converted code, `reference.sh` and `compare.sh` take out of the C++ side:

- Cycles is compiled with `-freciprocal-math` and `-fno-signed-zeros`, by which Clang turns `a / b` into `a * (1 / b)`;
  kpp divides, as IEEE 754 says. The reference is built without the two.
- QuadriFlow, the remesher, shuffles with std::shuffle and pops equal elements from a std::priority_queue, whose order
  each library chooses. The reference has kpp's two algorithms there (`compare/quadriflow.h`).
- `std::hypot(x, y, z)` of three floats computes with floats in libstdc++ and with doubles in kpp, which changes a last
  digit in fluids. The reference compiles Mantaflow with kpp's (`compare/mantaflow.h`).
- The prebuilt OpenColorIO chooses AVX2 code when it runs, the pipeline's has SSE4.2's alone. The reference runs with
  one that Clang built from the same source with the pipeline's settings (`compare/opencolorio.py`), and with the
  float functions of `<cmath>`: `log2(x)` of a float, unqualified and with `<cmath>` alone, is C's function of a
  double with libstdc++ and the float one with kpp, as with Microsoft's library.
- The prebuilt OpenImageIO is compiled for SSE2 and rounds a half away from zero, the pipeline's for SSE4.1 (`roundps`),
  which rounds it to the even number: one step of a 16-bit PNG's 65,535 in a few pixels. The reference reads and writes
  images with a roundf that does as roundps (`compare/roundf.c`).
- Memory that Blender never sets (the Bézier handles of the strokes that grease pencil's interpolation makes, the mask
  of a stroke of one point) is zero in the converted program, whose new objects are zero where nothing initializes
  them, and whatever it was in the C++ one. The scripts leave it out.

`PROGRAM=CLONE/bin/blender BLENDER=CHECKOUT kpp/compare.sh WORKDIR` compares the release build of a clone of the branch
`converted` instead, both programs with the data files beside it. The C++ side stays a debug build, so there it ends at
an assertion of its own in some forty cases where the release goes on (`transform.vert_slide` and `paint.weight_gradient`
without a view, `object.data_transfer`, ...), and `anim.debug_channel_list` is an operator of debug builds alone. The
other 22,900 cases are alike there too.

## The plan

1. The conversion: Blender's own CMake, configured as the full build without its unity build and precompiled headers,
   gives the sources, their -D flags and the generated files (makesdna's, makesrna's, the shader tool's, datatoc's,
   wayland-scanner's); kpp's converter writes them as kpp, and `kpp --check` counts what kpp cannot compile yet, fixed
   in kpp (or in this directory where kpp decided not to have a C++ feature) until there is no error.
2. Libraries: kpp calls C only. Blender's C libraries (Python's C API, zlib, zstd, libpng, JPEG, FreeType, OpenGL,
   Vulkan, X11, Wayland, FFmpeg, ...) are imported as they are. A C++ library gets a thin C interface or a port, one
   at a time: first those the core build needs (fmt, whose calls become kpp's text pieces, OpenImageIO, OpenColorIO,
   TBB, Eigen, OpenEXR and Imath), then each of `features-off.txt`'s (USD, OpenVDB, Alembic, OSL, MaterialX, ...),
   whose feature comes back on with it.
3. The whole of Blender, run headless with its Python tests against the C++ build, and its own unit tests; the kpp tree
   with `build.kpp` (the branch `converted`); the GUI, Windows and macOS. Blender's code generators (makesdna, makesrna,
   the shader tool, datatoc) become kpp programs that `build.kpp`'s steps run.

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
