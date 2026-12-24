/* Python's internal code header as bpy_driver_bytecode.cc includes it, after Python.h, with Py_BUILD_CORE defined:
 * kpp's C import of it (c-libraries.txt, tools/c-imports.py), which has no defines of its own. */
#define Py_BUILD_CORE
#include <internal/pycore_code.h>
#undef Py_BUILD_CORE
