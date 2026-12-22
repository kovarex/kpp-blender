/* Python's macros that Blender's code uses, as Python 3.13's headers give them to its build (the full C API, a 64-bit
 * target, Py_GIL_DISABLED and Py_LIMITED_API not defined), without the asserts of a build without NDEBUG. kpp's import
 * of Python's C headers has their types, functions and constants, but no function-like macro, no object-like macro
 * whose text is no constant (Py_None, PyObject_HEAD), and no static inline function whose assert is a GNU statement
 * expression (PyTuple_SET_ITEM, Py_SIZE): kpp's converter writes these out at their uses, both kinds
 * (expand-macros.txt names this file `written-out`). A macro that casts its argument and calls the function of its
 * name (Py_TYPE, Py_DECREF) calls the imported function; one whose function the import lacks reads the field. */

/* pymacro.h, as Blender's pyconfig.h has it (WITH_DOC_STRINGS): `PyDoc_STRVAR(name, "...");` is a file's own constant
 * array of the docstring. */
#define PyDoc_VAR(name) static const char name[]
#define PyDoc_STRVAR(name, str) PyDoc_VAR(name) = PyDoc_STR(str)
#define PyDoc_STR(str) str

/* pyport.h */
#define Py_LOCAL_INLINE(type) inline type
#define Py_ARRAY_LENGTH(array) (sizeof(array) / sizeof((array)[0]))

/* exports.h: Blender's modules are built in (PyImport_AppendInittab takes each PyInit_ function). */
#define PyMODINIT_FUNC PyObject *

/* object.h: an object's head; a static object's is immortal (_Py_IMMORTAL_REFCNT, UINT_MAX on a 64-bit target). */
#define PyObject_HEAD PyObject ob_base;
#define PyObject_VAR_HEAD PyVarObject ob_base;
#define PyObject_HEAD_INIT(type) { { (Py_ssize_t)4294967295u }, (type) },
#define PyVarObject_HEAD_INIT(type, size) { PyObject_HEAD_INIT(type) (size) },
#define _PyObject_CAST(op) ((PyObject *)(op))
#define Py_TYPE(ob) Py_TYPE((PyObject *)(ob))
#define Py_SIZE(ob) (((PyVarObject *)(ob))->ob_size)
#define Py_REFCNT(ob) Py_REFCNT((PyObject *)(ob))
#define Py_IS_TYPE(ob, type) Py_IS_TYPE((PyObject *)(ob), (type))
#define Py_INCREF(op) Py_INCREF((PyObject *)(op))
#define Py_DECREF(op) Py_DECREF((PyObject *)(op))
#define Py_XINCREF(op) Py_XINCREF((PyObject *)(op))
#define Py_XDECREF(op) Py_XDECREF((PyObject *)(op))
#define Py_NewRef(obj) _Py_NewRef((PyObject *)(obj))
#define Py_XNewRef(obj) _Py_XNewRef((PyObject *)(obj))
#define Py_CLEAR(op) \
  do \
  { \
    auto *_py_clear_ptr = &(op); \
    auto _py_clear_old = *_py_clear_ptr; \
    if (_py_clear_old != nullptr) \
    { \
      *_py_clear_ptr = nullptr; \
      Py_DECREF(_py_clear_old); \
    } \
  } while (false)
#define Py_None (&_Py_NoneStruct)
#define Py_RETURN_NONE return Py_None
#define Py_NotImplemented (&_Py_NotImplementedStruct)
#define Py_RETURN_NOTIMPLEMENTED return Py_NotImplemented
#define PyObject_TypeCheck(ob, type) PyObject_TypeCheck((PyObject *)(ob), (type))
#define PyType_Check(op) PyType_Check((PyObject *)(op))
#define PyType_CheckExact(op) PyType_CheckExact((PyObject *)(op))
#define PyType_FastSubclass(type, flag) PyType_HasFeature((type), (flag))

/* boolobject.h */
#define Py_False ((PyObject *)(&_Py_FalseStruct))
#define Py_True ((PyObject *)(&_Py_TrueStruct))
#define Py_RETURN_TRUE return Py_True
#define Py_RETURN_FALSE return Py_False
#define PyBool_Check(x) Py_IS_TYPE((x), &PyBool_Type)

/* objimpl.h, pymem.h */
#define PyObject_New(type, typeobj) ((type *)_PyObject_New(typeobj))
#define PyObject_NEW(type, typeobj) PyObject_New(type, (typeobj))
#define PyObject_NewVar(type, typeobj, n) ((type *)_PyObject_NewVar((typeobj), (n)))
#define PyObject_GC_New(type, typeobj) ((type *)_PyObject_GC_New(typeobj))
#define PyObject_GC_NewVar(type, typeobj, n) ((type *)_PyObject_GC_NewVar((typeobj), (n)))
#define PyObject_Del PyObject_Free
#define PyObject_DEL PyObject_Free
#define PyType_IS_GC(t) PyType_HasFeature((t), Py_TPFLAGS_HAVE_GC)
#define Py_VISIT(op) \
  do \
  { \
    if (op) \
    { \
      int vret = visit((PyObject *)(op), arg); \
      if (vret != 0) \
        return vret; \
    } \
  } while (false)
#define PyMem_MALLOC(n) PyMem_Malloc((n))
#define PyMem_REALLOC(p, n) PyMem_Realloc((p), (n))
#define PyMem_FREE(p) PyMem_Free((p))
#define PyMem_New(type, n) \
  (((size_t)(n) > (size_t)0x7fffffffffffffff / sizeof(type)) ? nullptr : ((type *)PyMem_Malloc((n) * sizeof(type))))

/* tupleobject.h, listobject.h, dictobject.h, setobject.h, abstract.h */
#define PyTuple_Check(op) PyType_FastSubclass(Py_TYPE(op), Py_TPFLAGS_TUPLE_SUBCLASS)
#define PyTuple_CheckExact(op) Py_IS_TYPE((op), &PyTuple_Type)
#define PyTuple_GET_SIZE(op) Py_SIZE(op)
#define PyTuple_GET_ITEM(op, index) (((PyTupleObject *)(op))->ob_item[(index)])
#define PyTuple_SET_ITEM(op, index, value) (((PyTupleObject *)(op))->ob_item[(index)] = (PyObject *)(value))
#define PyList_Check(op) PyType_FastSubclass(Py_TYPE(op), Py_TPFLAGS_LIST_SUBCLASS)
#define PyList_CheckExact(op) Py_IS_TYPE((op), &PyList_Type)
#define PyList_GET_SIZE(op) Py_SIZE(op)
#define PyList_GET_ITEM(op, index) (((PyListObject *)(op))->ob_item[(index)])
#define PyList_SET_ITEM(op, index, value) (((PyListObject *)(op))->ob_item[(index)] = (PyObject *)(value))
#define PyDict_Check(op) PyType_FastSubclass(Py_TYPE(op), Py_TPFLAGS_DICT_SUBCLASS)
#define PyDict_CheckExact(op) Py_IS_TYPE((op), &PyDict_Type)
#define PyDict_GET_SIZE(op) (((PyDictObject *)(op))->ma_used)
#define PySet_Check(ob) (Py_IS_TYPE((ob), &PySet_Type) || PyType_IsSubtype(Py_TYPE(ob), &PySet_Type))
#define PyAnySet_Check(ob) \
  (Py_IS_TYPE((ob), &PySet_Type) || Py_IS_TYPE((ob), &PyFrozenSet_Type) || \
   PyType_IsSubtype(Py_TYPE(ob), &PySet_Type) || PyType_IsSubtype(Py_TYPE(ob), &PyFrozenSet_Type))
#define PySet_GET_SIZE(so) (((PySetObject *)(so))->used)
#define PySequence_Fast_GET_SIZE(o) (PyList_Check(o) ? PyList_GET_SIZE(o) : PyTuple_GET_SIZE(o))
#define PySequence_Fast_GET_ITEM(o, i) (PyList_Check(o) ? PyList_GET_ITEM((o), (i)) : PyTuple_GET_ITEM((o), (i)))
#define PySequence_Fast_ITEMS(sf) \
  (PyList_Check(sf) ? ((PyListObject *)(sf))->ob_item : ((PyTupleObject *)(sf))->ob_item)
#define PyMapping_Length PyMapping_Size
#define PyObject_DelAttr(O, A) PyObject_SetAttr((O), (A), nullptr)

/* longobject.h, floatobject.h, bytesobject.h, unicodeobject.h */
#define PyLong_Check(op) PyType_FastSubclass(Py_TYPE(op), Py_TPFLAGS_LONG_SUBCLASS)
#define PyLong_CheckExact(op) Py_IS_TYPE((op), &PyLong_Type)
#define PyLong_AS_LONG(op) PyLong_AsLong(op)
#define PyFloat_Check(op) PyObject_TypeCheck(op, &PyFloat_Type)
#define PyFloat_CheckExact(op) Py_IS_TYPE((op), &PyFloat_Type)
#define PyFloat_AS_DOUBLE(op) (((PyFloatObject *)(op))->ob_fval)
#define PyBytes_Check(op) PyType_FastSubclass(Py_TYPE(op), Py_TPFLAGS_BYTES_SUBCLASS)
#define PyBytes_CheckExact(op) Py_IS_TYPE((op), &PyBytes_Type)
#define PyBytes_GET_SIZE(op) Py_SIZE(op)
#define PyBytes_AS_STRING(op) (((PyBytesObject *)(op))->ob_sval)
#define PyUnicode_Check(op) PyType_FastSubclass(Py_TYPE(op), Py_TPFLAGS_UNICODE_SUBCLASS)
#define PyUnicode_CheckExact(op) Py_IS_TYPE((op), &PyUnicode_Type)
#define Py_UNICODE_ISALPHA(ch) _PyUnicode_IsAlpha(ch)

/* sliceobject.h, funcobject.h, classobject.h, methodobject.h, descrobject.h, pycapsule.h, weakrefobject.h */
#define PySlice_Check(op) Py_IS_TYPE((op), &PySlice_Type)
#define PyFunction_Check(op) Py_IS_TYPE((op), &PyFunction_Type)
#define PyFunction_GET_CODE(func) (((PyFunctionObject *)(func))->func_code)
#define PyMethod_Check(op) Py_IS_TYPE((op), &PyMethod_Type)
#define PyMethod_GET_FUNCTION(meth) (((PyMethodObject *)(meth))->im_func)
#define PyCFunction_CheckExact(op) Py_IS_TYPE((op), &PyCFunction_Type)
#define PyCFunction_GET_FUNCTION(func) (((PyCFunctionObject *)(func))->m_ml->ml_meth)
#define PyDescr_NAME(x) (((PyDescrObject *)(x))->d_name)
#define PyCapsule_CheckExact(op) Py_IS_TYPE((op), &PyCapsule_Type)
#define PyWeakref_CheckRef(op) PyObject_TypeCheck((op), &_PyWeakref_RefType)

/* structseq.h, moduleobject.h, modsupport.h (PYTHON_API_VERSION 1013) */
#define PyStructSequence_SET_ITEM PyStructSequence_SetItem
#define PyStructSequence_GET_ITEM PyStructSequence_GetItem
#define PyModuleDef_HEAD_INIT { PyObject_HEAD_INIT(nullptr) nullptr, 0, nullptr, }
#define PyModule_Create(module) PyModule_Create2((module), 1013)

/* ceval.h, pystate.h, pyhash.h, warnings.h, pythonrun.h */
#define Py_BEGIN_ALLOW_THREADS { PyThreadState *_save = PyEval_SaveThread();
#define Py_BLOCK_THREADS PyEval_RestoreThread(_save);
#define Py_UNBLOCK_THREADS _save = PyEval_SaveThread();
#define Py_END_ALLOW_THREADS PyEval_RestoreThread(_save); }
#define _PyThreadState_UncheckedGet PyThreadState_GetUnchecked
#define _Py_HashPointer Py_HashPointer
#define PyErr_Warn(category, msg) PyErr_WarnEx((category), (msg), 1)
#define PyRun_String(str, s, g, l) PyRun_StringFlags((str), (s), (g), (l), nullptr)
#define PyRun_File(fp, p, s, g, l) PyRun_FileExFlags((fp), (p), (s), (g), (l), 0, nullptr)
#define PyRun_SimpleString(s) PyRun_SimpleStringFlags((s), nullptr)
#define Py_CompileString(str, p, s) Py_CompileStringExFlags((str), (p), (s), nullptr, -1)

/* internal/pycore_code.h */
#define _Py_OPCODE(word) ((word).op.code)

/* numpy/__multiarray_api.h: numpy's array type, an entry of the table that import_array1 fills, which returns from the
 * function that calls it where numpy cannot be imported (its functions: overrides/added's c_library_macros.kpp) */
#define PyArray_Type (*(PyTypeObject *)PyArray_API[2])
#define import_array1(ret) { \
  if (_import_array() < 0) { \
    PyErr_Print(); \
    PyErr_SetString(PyExc_ImportError, "numpy._core.multiarray failed to import"); \
    return ret; \
  } \
}
