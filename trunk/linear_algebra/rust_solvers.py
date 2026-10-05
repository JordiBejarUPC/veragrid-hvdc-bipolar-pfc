"""
ctypes wrappers for the Rust sparse LU solvers, via the `lu_pyshim` cdylib.

Backends:
  * klu-rs  -- `suitesparse_klu`, a Rust rewrite of SuiteSparse KLU. Built
               without the `parallel` feature, so always single-threaded.
  * cktlu   -- `cktlu::lu::CktLu`, zero-dependency sparse LU. Thread count is a
               runtime argument.

scipy's `indptr`/`indices` are int32 and `data` is float64, which is exactly
what both Rust APIs take, so the pointers are handed over with no conversion
and no copy. The only per-solve allocation is the copy of `b`, which both
backends overwrite in place -- scipy's `spsolve` likewise returns a fresh
array, so that cost is matched.

Two shapes, mirroring how the benchmark is structured:
  * `*Full`  -- analyze + factor + solve on every call. This is the same work
                scipy's `spsolve` does per call, so it is directly comparable.
  * `*Reuse` -- symbolic analysis done once in __init__; every call does
                refactor + solve. This is the Newton inner-loop pattern.

Matrix preparation happens in __init__, matching the benchmark's own
`J2 = sparse(J)` hoist outside the timed loop.
"""

import ctypes
import os

import numpy as np
import scipy.sparse as sp

_SO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "liblu_pyshim.so")

if not os.path.exists(_SO):
    raise ImportError(
        f"{_SO} not found. Build it and copy it here with:\n"
        f"    cd ../../lu_pyshim && cargo build --release\n"
        f"    cp ../../lu_pyshim/target/release/liblu_pyshim.so {_SO}"
    )

_lib = ctypes.CDLL(_SO)

_I32P = ctypes.POINTER(ctypes.c_int32)
_F64P = ctypes.POINTER(ctypes.c_double)
_VP = ctypes.c_void_p
_I = ctypes.c_int32

_lib.lushim_klu_solve_once.argtypes = [_I, _I32P, _I32P, _F64P, _F64P]
_lib.lushim_klu_solve_once.restype = _I
_lib.lushim_klu_analyze_factor.argtypes = [_I, _I32P, _I32P, _F64P]
_lib.lushim_klu_analyze_factor.restype = _VP
_lib.lushim_klu_refactor.argtypes = [_VP, _F64P]
_lib.lushim_klu_refactor.restype = _I
_lib.lushim_klu_solve.argtypes = [_VP, _F64P]
_lib.lushim_klu_solve.restype = _I
_lib.lushim_klu_free.argtypes = [_VP]
_lib.lushim_klu_free.restype = None

_lib.lushim_cktlu_solve_once.argtypes = [_I, _I32P, _I32P, _F64P, _F64P, _I]
_lib.lushim_cktlu_solve_once.restype = _I
_lib.lushim_cktlu_analyze_factor.argtypes = [_I, _I32P, _I32P, _F64P, _I]
_lib.lushim_cktlu_analyze_factor.restype = _VP
_lib.lushim_cktlu_refactor.argtypes = [_VP, _F64P]
_lib.lushim_cktlu_refactor.restype = _I
_lib.lushim_cktlu_solve.argtypes = [_VP, _F64P]
_lib.lushim_cktlu_solve.restype = _I
_lib.lushim_cktlu_free.argtypes = [_VP]
_lib.lushim_cktlu_free.restype = None


def _prep(A):
    """CSC with int32 indices and float64 data, row indices sorted per column."""
    A = sp.csc_matrix(A)
    if not A.has_sorted_indices:
        A.sort_indices()
    n, m = A.shape
    if n != m:
        raise ValueError(f"matrix must be square, got {A.shape}")
    return (
        n,
        np.ascontiguousarray(A.indptr, dtype=np.int32),
        np.ascontiguousarray(A.indices, dtype=np.int32),
        np.ascontiguousarray(A.data, dtype=np.float64),
    )


def _ip(a):
    return a.ctypes.data_as(_I32P)


def _dp(a):
    return a.ctypes.data_as(_F64P)


class _Base:
    def __init__(self, A):
        self.n, self.ap, self.ai, self.ax = _prep(A)

    def _rhs(self, b):
        x = np.array(b, dtype=np.float64, copy=True)
        if x.shape != (self.n,):
            raise ValueError(f"rhs must have shape ({self.n},), got {x.shape}")
        return x

    def __call__(self, A, b):
        """Signature-compatible with VeraGrid's `solver(A, b)`; `A` is ignored
        because the prepared copy from __init__ is used."""
        return self.solve(b)


class KluRsFull(_Base):
    """klu-rs: analyze + factor + solve on every call."""

    label = "klu-rs (full solve)"

    def solve(self, b):
        x = self._rhs(b)
        rc = _lib.lushim_klu_solve_once(
            self.n, _ip(self.ap), _ip(self.ai), _dp(self.ax), _dp(x))
        if rc != 0:
            raise RuntimeError(f"lushim_klu_solve_once failed (rc={rc})")
        return x


class KluRsReuse(_Base):
    """klu-rs: symbolic analysis reused; refactor + solve per call."""

    label = "klu-rs (refactor+solve)"

    def __init__(self, A):
        super().__init__(A)
        self._h = _lib.lushim_klu_analyze_factor(
            self.n, _ip(self.ap), _ip(self.ai), _dp(self.ax))
        if not self._h:
            raise RuntimeError("lushim_klu_analyze_factor returned null")

    def solve(self, b):
        x = self._rhs(b)
        rc = _lib.lushim_klu_refactor(self._h, _dp(self.ax))
        if rc != 0:
            raise RuntimeError(f"lushim_klu_refactor failed (rc={rc})")
        rc = _lib.lushim_klu_solve(self._h, _dp(x))
        if rc != 0:
            raise RuntimeError(f"lushim_klu_solve failed (rc={rc})")
        return x

    def __del__(self):
        h = getattr(self, "_h", None)
        if h:
            _lib.lushim_klu_free(h)
            self._h = None


class CktLuFull(_Base):
    """cktlu: analyze + factor + solve on every call."""

    def __init__(self, A, threads=1):
        super().__init__(A)
        self.threads = threads
        self.label = f"cktlu t={threads} (full solve)"

    def solve(self, b):
        x = self._rhs(b)
        rc = _lib.lushim_cktlu_solve_once(
            self.n, _ip(self.ap), _ip(self.ai), _dp(self.ax), _dp(x), self.threads)
        if rc != 0:
            raise RuntimeError(f"lushim_cktlu_solve_once failed (rc={rc})")
        return x


class CktLuReuse(_Base):
    """cktlu: symbolic analysis reused; refactor + solve per call."""

    def __init__(self, A, threads=1):
        super().__init__(A)
        self.threads = threads
        self.label = f"cktlu t={threads} (refactor+solve)"
        self._h = _lib.lushim_cktlu_analyze_factor(
            self.n, _ip(self.ap), _ip(self.ai), _dp(self.ax), threads)
        if not self._h:
            raise RuntimeError("lushim_cktlu_analyze_factor returned null")

    def solve(self, b):
        x = self._rhs(b)
        rc = _lib.lushim_cktlu_refactor(self._h, _dp(self.ax))
        if rc != 0:
            raise RuntimeError(f"lushim_cktlu_refactor failed (rc={rc})")
        rc = _lib.lushim_cktlu_solve(self._h, _dp(x))
        if rc != 0:
            raise RuntimeError(f"lushim_cktlu_solve failed (rc={rc})")
        return x

    def __del__(self):
        h = getattr(self, "_h", None)
        if h:
            _lib.lushim_cktlu_free(h)
            self._h = None
