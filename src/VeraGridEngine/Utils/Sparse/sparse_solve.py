# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""
Selection of sparse linear solvers by SparseSolver.

Two faces share this single selection point:

- One-shot solves: get_linear_solver returns a stateless f(A, b). Power flow
  and OPF use it.
- Factorisation-reusing providers: resolve_sparse_lu_provider returns a
  provider whose backends analyse a pattern once and refactorise its values.
  EMT, RMS and small-signal use it. The selected provider is used when it is
  available; otherwise the reason is reported and the SciPy SuperLU provider is
  used. Native runtimes are imported lazily, by name only, the first time a
  selection needs them, and the result is cached for the process; installing a
  runtime takes effect after restarting VeraGrid. pygslv CLU is the exception: the
  GSLV activation module checks it when this module is imported.
"""

from __future__ import annotations

import warnings
from functools import lru_cache
from types import ModuleType

import numpy as np
from enum import Enum
from typing import Tuple, Union
from threading import Lock
from collections.abc import Callable
from scipy.sparse import csr_matrix, csc_matrix, spmatrix
from scipy.sparse.linalg import MatrixRankWarning, spsolve
from VeraGridEngine.basic_structures import CscMat, Logger, Vec, Mat, CxVec
from VeraGridEngine.enumerations import SparseSolver
from VeraGridEngine.Compilers.Gslv.activation import GSLV_AVAILABLE, pg
from VeraGridEngine.Utils.optional_dependencies import optional_dependency_failure
from VeraGridEngine.Utils.NumericalMethods.emt_sparse_superlu_backend import SuperLUSparseBackendProvider
from VeraGridEngine.Utils.NumericalMethods.external_sparse_solver_interface import SparseLinearSolverBackendProvider
from VeraGridEngine.Utils.NumericalMethods.native_lu_runtime_backend import (
    NativeLuRuntimeBackendProvider,
    load_native_lu_runtime,
)


# list of available linear algebra frameworks
available_sparse_solvers = list()


# KLU availability comes from its factorisation-reusing provider (get_available_sparse_solvers).
# Optional native solvers can fail with ABI errors; register Pardiso only after the API loads successfully.
# SciPy remains available when Pardiso cannot be imported.
try:
    from scipy.sparse.linalg import spsolve as scipy_spsolve, spilu, gmres, spsolve_triangular
    available_sparse_solvers.append(SparseSolver.UMFPACK)  # default linsolve solver
    available_sparse_solvers.append(SparseSolver.ILU)
    available_sparse_solvers.append(SparseSolver.SuperLU)
    available_sparse_solvers.append(SparseSolver.GMRES)
    available_sparse_solvers.append(SparseSolver.UMFPACKTriangular)
except ImportError:
    pass
    # print(SparseSolver.BLAS_LAPACK.value + ' failed')


try:
    from pypardiso import spsolve as pardiso_spsolve

    available_sparse_solvers.append(SparseSolver.Pardiso)  # pypardiso
except (ImportError, AttributeError, OSError, RuntimeError, ValueError, TypeError) as error:
    optional_dependency_failure("pypardiso", error)


# Activation owns pygslv version and license checks; older builds may lack CLU.
if GSLV_AVAILABLE:
    try:
        pg.clu.Factorizer
    except AttributeError as error:
        optional_dependency_failure("pygslv.clu", error)
    else:
        available_sparse_solvers.append(SparseSolver.CLU)
else:
    pass


preferred_type = SparseSolver.SuperLU

if preferred_type not in available_sparse_solvers:
    if len(available_sparse_solvers) > 0:
        preferred_type = available_sparse_solvers[0]
        # print('Falling back to', preferred_type)
    else:
        raise Exception('No linear algebra solver!!!! VeraGrid cannot work without one.')
# print('Using', preferred_type)


def get_available_sparse_solvers() -> list[SparseSolver]:
    """
    Return a copy of the sparse solvers that are available in the current runtime.

    :return: List of available sparse solver enum values (KLU first when its provider is available).
    """
    solver_types: list[SparseSolver] = list()
    klu_provider: SparseLinearSolverBackendProvider | None
    klu_reason: str
    klu_provider, klu_reason = get_sparse_lu_provider_status(SparseSolver.KLU)
    if klu_provider is not None:
        solver_types.append(SparseSolver.KLU)
    else:
        pass
    for solver_type in available_sparse_solvers:
        solver_types.append(solver_type)
    return solver_types


def get_default_sparse_lu_solver() -> SparseSolver:
    """
    Return the default factorisation-reusing sparse LU solver: KLU when its native provider is
    available, otherwise SciPy SuperLU, so the default never triggers an unavailability warning.

    :return: Default sparse LU solver.
    """
    klu_provider: SparseLinearSolverBackendProvider | None
    klu_reason: str
    klu_provider, klu_reason = get_sparse_lu_provider_status(SparseSolver.KLU)
    if klu_provider is not None:
        result: SparseSolver = SparseSolver.KLU
    else:
        result = SparseSolver.SuperLU
    return result


def get_sparse_type(solver_type: SparseSolver = preferred_type):
    """
    GEt sparse matrix type matching the selected sparse linear systems solver
    :param solver_type:
    :return: sparse matrix type
    """
    if solver_type in [SparseSolver.Pardiso, SparseSolver.GMRES]:
        return csr_matrix

    elif solver_type in [SparseSolver.KLU, SparseSolver.CLU, SparseSolver.SuperLU, SparseSolver.ILU, SparseSolver.UMFPACK]:
        return csc_matrix

    else:
        raise Exception('Unknown solver' + str(solver_type))


class CluLinearSolver:
    """Retain serial CLU factors for one stream of sparse linear systems.

    Calls detect in-place edits using owned CSC snapshots. One instance serializes
    concurrent calls because the native factorizer owns mutable scratch storage.
    """

    __slots__ = ("_matrix", "_factorizer", "_lock")

    def __init__(self) -> None:
        """Initialize an empty factorization cache.

        :return: None.
        """
        self._matrix: CscMat | None = None
        self._factorizer: pg.clu.Factorizer | None = None
        self._lock: Lock = Lock()

    def solve(self, A: CscMat, b: Union[Vec, Mat]) -> Union[Vec, Mat]:
        """Solve with resident factors, replaying analysis when values change.

        :param A: Square CSC system matrix; caller storage is never modified.
        :param b: Right hand side vector or matrix.
        :return: Newly allocated solution with the RHS shape.
        :raises ValueError: If dimensions do not match.
        :raises numpy.linalg.LinAlgError: If factorization or solving fails.
        """
        if np.iscomplexobj(A.data) or np.iscomplexobj(b):
            # Serial CLU is real-only; retain complex system support through SuperLU.
            return get_linear_solver(SparseSolver.SuperLU)(A.astype(np.complex128, copy=False), b)
        else:
            rhs: np.ndarray = np.asarray(b, dtype=np.float64)
            if A.shape[0] != A.shape[1] or rhs.ndim not in (1, 2) or rhs.shape[0] != A.shape[0]:
                raise ValueError("CLU requires a square matrix and matching RHS dimensions")
            else:
                matrix: CscMat = A.astype(np.float64, copy=False)
                if not matrix.has_canonical_format or np.any(matrix.data == 0.0):
                    # Canonicalize private storage so zeros/duplicates do not inflate analysis.
                    matrix = matrix.copy()
                    matrix.sum_duplicates()
                    matrix.eliminate_zeros()
                    matrix.sort_indices()
                else:
                    pass

                with self._lock:
                    status: pg.clu.Status = pg.clu.Status.success
                    if (self._matrix is None or self._factorizer is None
                            or self._matrix.shape != matrix.shape
                            or not np.array_equal(self._matrix.indptr, matrix.indptr)
                            or not np.array_equal(self._matrix.indices, matrix.indices)):
                        # Analyze each new pattern once, with a verified symmetry guarantee.
                        self._factorizer = None
                        self._matrix = matrix.copy()
                        pattern: CscMat = self._matrix.copy()
                        pattern.data.fill(1.0)
                        options: pg.clu.Options = pg.clu.Options()
                        options.symmetric_pattern = (pattern != pattern.T).nnz == 0
                        self._factorizer = pg.clu.Factorizer(pg.clu.MatrixView(self._matrix), options)
                        status = self._factorizer.factorize()
                    elif not np.array_equal(self._matrix.data, matrix.data):
                        # factorize replays retained pivots and repivots if replay fails.
                        np.copyto(self._matrix.data, matrix.data)
                        status = self._factorizer.factorize()
                    else:
                        # Identical coefficients need only triangular solves with resident factors.
                        pass

                    if status != pg.clu.Status.success:
                        # Never leave a failed factorization eligible for a resident solve.
                        self._matrix = None
                        self._factorizer = None
                        raise np.linalg.LinAlgError("CLU factorization failed: " + pg.clu.status_name(status))
                    else:
                        rhs_columns: np.ndarray = rhs.reshape((A.shape[0], 1)) if rhs.ndim == 1 else rhs
                        solution: np.ndarray = np.empty(rhs_columns.shape, dtype=np.float64, order="F")
                        column: int
                        for column in range(rhs_columns.shape[1]):
                            # Write directly into the result, avoiding a native output allocation/copy.
                            status = self._factorizer.solve(
                                np.ascontiguousarray(rhs_columns[:, column]), solution[:, column])
                            if status != pg.clu.Status.success:
                                raise np.linalg.LinAlgError("CLU solve failed: " + pg.clu.status_name(status))
                            else:
                                pass
                        return solution.reshape(rhs.shape)


def clu_linsolver(A: CscMat, b: Union[Vec, Mat]) -> Union[Vec, Mat]:
    """Solve once with serial CLU, or SuperLU when it is unavailable; use get_linear_solver(CLU) for retained factors.

    :param A: Square CSC system matrix.
    :param b: Right hand side vector or matrix.
    :return: Solution with the RHS shape.
    """
    return get_linear_solver(SparseSolver.CLU)(A, b)


def ilu_linsolver(A: CscMat, b: Union[Vec, Mat]) -> Union[Vec, Mat]:
    """
    ILU wrapper function for linear system solve A x = b
    :param A: System matrix
    :param b: right hand side
    :return: solution
    """
    return spilu(A).solve(b)


def gmres_linsolve(A: CscMat, b: Union[Vec, Mat]) -> Union[Vec, Mat]:
    """

    :param A:
    :param b:
    :return:
    """
    x, info = gmres(A, b)
    return x


class SparseProviderLinearSolver:
    """
    One-shot linear solver f(A, b) bound to a factorisation-reusing provider.

    get_linear_solver returns it for the solvers that have a provider, so each of them
    has a single integration: the call delegates to the provider's solve_once, which
    raises RuntimeError when the matrix cannot be factorised.
    """

    __slots__ = ("_provider",)

    def __init__(self, provider: SparseLinearSolverBackendProvider) -> None:
        """
        Bind the one-shot solver to a provider.

        :param provider: Available factorisation-reusing provider.
        """
        self._provider: SparseLinearSolverBackendProvider = provider

    def __call__(self, A: spmatrix, b: Vec) -> Vec:
        """
        Solve A x = b once.

        :param A: Square sparse system matrix.
        :param b: Right-hand side vector.
        :return: Solution vector.
        """
        return self._provider.solve_once(A, b)


def get_linear_solver(solver_type: SparseSolver = preferred_type) -> Callable[[CscMat, Union[Vec, Mat]], Union[Vec, Mat]]:
    """
    Provide the chosen linear solver_type function pointer to
    solver_type linear systems of the type A x = b, with x = f(A,b)
    SuperLU and KLU are derived from their factorisation-reusing providers.
    Retain the returned CLU callable to reuse its analysis and numeric factors;
    CLU falls back to SuperLU when pygslv CLU is unavailable.
    :param solver_type: SparseSolver option
    :return: function pointer f(A, b)
    """
    if solver_type == SparseSolver.SuperLU or solver_type == SparseSolver.KLU:
        provider: SparseLinearSolverBackendProvider | None
        reason: str
        provider, reason = get_sparse_lu_provider_status(solver_type)
        if provider is not None:
            return SparseProviderLinearSolver(provider)
        else:
            return scipy_spsolve

    elif solver_type == SparseSolver.CLU:
        if solver_type in available_sparse_solvers:
            return CluLinearSolver().solve
        else:
            return get_linear_solver(SparseSolver.SuperLU)

    elif solver_type in available_sparse_solvers:

        if solver_type == SparseSolver.UMFPACK:
            return scipy_spsolve

        elif solver_type == SparseSolver.UMFPACKTriangular:
            return spsolve_triangular

        elif solver_type == SparseSolver.Pardiso:
            return pardiso_spsolve

        elif solver_type == SparseSolver.ILU:
            return ilu_linsolver

        elif solver_type == SparseSolver.GMRES:
            return gmres_linsolve

        else:
            raise Exception('Unrecognized LU solver')

    else:
        return scipy_spsolve


def report_sparse_solver_warning(message: str, logger: Logger | None) -> None:
    """
    Report a sparse solver selection warning.

    :param message: Warning text.
    :param logger: Logger receiving the warning; a RuntimeWarning attributed to the caller of the reporting function is emitted when None.
    :return: None.
    """
    if logger is None:
        warnings.warn(message, RuntimeWarning, stacklevel=3)
    else:
        logger.add_warning(message)


@lru_cache(maxsize=1)
def _load_klu_provider() -> NativeLuRuntimeBackendProvider:
    """
    Load the native KLU runtime once per process.

    :return: KLU provider, available or carrying its unavailability reason.
    """
    runtime: ModuleType | None
    reason: str
    runtime, reason = load_native_lu_runtime("cvxoptklu._klu_native", "cvxoptklu", "veragrid-cvxoptklu")
    return NativeLuRuntimeBackendProvider("native_klu", SparseSolver.KLU, runtime, reason)


def get_sparse_lu_provider_status(solver_type: SparseSolver) -> Tuple[SparseLinearSolverBackendProvider | None, str]:
    """
    Return the factorisation-reusing provider registered for a sparse solver, without any fallback.

    :param solver_type: Requested sparse solver.
    :return: The available provider and an empty reason, or None and the reason it cannot be used.
    """
    if solver_type == SparseSolver.SuperLU:
        result: Tuple[SparseLinearSolverBackendProvider | None, str] = (SuperLUSparseBackendProvider(), "")
    elif solver_type == SparseSolver.KLU:
        native: NativeLuRuntimeBackendProvider = _load_klu_provider()
        if native.is_available():
            result = (native, "")
        else:
            result = (None, native.get_unavailable_reason())
    else:
        result = (None, "no factorisation-reusing provider is registered for " + solver_type.value)
    return result


def resolve_sparse_lu_provider(solver_type: SparseSolver, logger: Logger | None) -> SparseLinearSolverBackendProvider:
    """
    Resolve the selected factorisation-reusing provider, falling back to SciPy SuperLU with a reported reason.

    :param solver_type: Requested sparse solver.
    :param logger: Logger receiving the fallback warning; a RuntimeWarning is emitted when None.
    :return: The selected provider when available, otherwise the SciPy SuperLU provider.
    """
    provider: SparseLinearSolverBackendProvider | None
    reason: str
    provider, reason = get_sparse_lu_provider_status(solver_type)
    if provider is not None:
        result: SparseLinearSolverBackendProvider = provider
    else:
        report_sparse_solver_warning(f"Sparse LU solver {solver_type.value} is unavailable: {reason}. Using SciPy SuperLU.", logger)
        result = SuperLUSparseBackendProvider()
    return result


def solve_sparse_system_once(matrix: spmatrix, rhs: Vec, provider: SparseLinearSolverBackendProvider | None) -> Vec:
    """
    Solve one sparse linear system with the selected LU provider, keeping no state.

    A provider that is None or reports SparseSolver.SuperLU solves exactly with
    scipy.sparse.linalg.spsolve, including its in-place canonicalisation of
    ``matrix``. Any other provider factorizes a canonical float64 copy, so
    ``matrix`` is left untouched. A RuntimeError raised by the provider (for
    example, KLU on a singular system) is reported as spsolve reports it: a
    MatrixRankWarning and an all-NaN solution. Other exceptions propagate.

    :param matrix: Square sparse system matrix.
    :param rhs: Right-hand side vector.
    :param provider: Selected sparse LU provider, or None for SciPy SuperLU.
    :return: Solution vector.
    """
    if provider is None or provider.get_solver_type() == SparseSolver.SuperLU:
        solution: Vec = scipy_spsolve(matrix, rhs)
    else:
        try:
            solution = provider.solve_once(matrix, rhs)
        except RuntimeError:
            warnings.warn("Matrix is exactly singular", MatrixRankWarning, stacklevel=2)
            solution = np.full(int(matrix.shape[0]), np.nan, dtype=np.float64)
    return solution



def safe_spsolve(system_matrix: csc_matrix,
                 rhs: CxVec,
                 logger: Logger | None,
                 context: str,
                 fault_impedance: complex) -> CxVec | None:
    """
    Solve a sparse linear system and report singular/non-finite states as errors.

    :param system_matrix: Sparse system matrix.
    :param rhs: Right-hand side vector.
    :param logger: Logger where the numerical error must be reported.
    :param context: Text identifying the short-circuit solve stage.
    :param fault_impedance: Fault impedance used for the case.
    :return: Solution vector, or ``None`` when the solve is unusable.
    """
    solution: CxVec | None

    with warnings.catch_warnings():
        warnings.filterwarnings("error", category=MatrixRankWarning)

        try:
            solution = np.asarray(spsolve(system_matrix, rhs), dtype=complex)
        except MatrixRankWarning:
            solution = None
        except RuntimeError:
            solution = None
        except ValueError:
            solution = None

    if solution is None:
        if logger is not None:
            logger.add_error(msg="Short-circuit matrix is singular",
                             device=context,
                             value=fault_impedance,
                             expected_value="Non-singular matrix and valid fault impedance")
        else:
            pass
        return None
    else:
        if np.all(np.isfinite(solution)):
            return solution
        else:
            if logger is not None:
                logger.add_error(msg="Short-circuit solve produced non-finite values",
                                 device=context,
                                 value=fault_impedance,
                                 expected_value="Finite solution")
            else:
                pass
            return None
