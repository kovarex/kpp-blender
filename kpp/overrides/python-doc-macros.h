/* Python's docstring macros (pymacro.h), as Blender's build has them (its pyconfig.h defines WITH_DOC_STRINGS):
 * kpp's converter writes them out at their uses (expand-macros.txt), `PyDoc_STRVAR(name, "...");` a file's own
 * constant array of the docstring, where kpp's import of Python's C headers has no function-like macro. */
#define PyDoc_VAR(name) static const char name[]
#define PyDoc_STRVAR(name, str) PyDoc_VAR(name) = PyDoc_STR(str)
#define PyDoc_STR(str) str
