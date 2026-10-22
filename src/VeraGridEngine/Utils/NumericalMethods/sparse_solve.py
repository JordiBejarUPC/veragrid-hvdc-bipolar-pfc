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
  runtime takes effect after restarting VeraGrid.
"""

from __future__ import annotations

import warnings
from functools import lru_cache
from types import ModuleType

import numpy as np
from enum import Enum
from typing import Tuple, Union
from collections.abc import Callable
from scipy.sparse import csr_matrix, csc_matrix, spmatrix
from scipy.sparse.linalg import MatrixRankWarning
from VeraGridEngine.basic_structures import CscMat, Logger, Vec, Mat
from VeraGridEngine.enumerations import SparseSolver
from VeraGridEngine.Utils.optional_dependencies import optional_dependency_failure
from VeraGridEngine.Utils.NumericalMethods.emt_sparse_superlu_backend import SuperLUSparseBackendProvider
from VeraGridEngine.Utils.NumericalMethods.external_sparse_solver_interface import (
    SparseLinearFactorizationHandle,
    SparseLinearSolverBackend,
    SparseLinearSolverBackendProvider,
)
from VeraGridEngine.Utils.NumericalMethods.native_lu_runtime_backend import (
    NativeLuRuntimeBackendProvider,
    load_native_lu_runtime,
)


# list of available linear algebra frameworks
available_sparse_solvers = list()


# Optional native solvers can fail with ABI errors; register them only after the API loads successfully.
# SciPy remains available when CVXOPT/KLU or Pardiso cannot be imported.
try:
    import cvxopt
except (ImportError, AttributeError, OSError, RuntimeError, ValueError, TypeError) as error:
    optional_dependency_failure("cvxopt", error)
else:
    try:
        from cvxoptklu import klu
        spsolve = klu.linsolve
        available_sparse_solvers.append(SparseSolver.KLU)
    except (ImportError, AttributeError, OSError, RuntimeError, ValueError, TypeError) as error:
        optional_dependency_failure("cvxoptklu", error)


try:
    from scipy.sparse.linalg import spsolve as scipy_spsolve, splu, spilu, gmres, spsolve_triangular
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

    :return: List of available sparse solver enum values.
    """
    solver_types: list[SparseSolver] = list()
    for solver_type in available_sparse_solvers:
        solver_types.append(solver_type)
    return solver_types


def get_sparse_type(solver_type: SparseSolver = preferred_type):
    """
    GEt sparse matrix type matching the selected sparse linear systems solver
    :param solver_type:
    :return: sparse matrix type
    """
    if solver_type in [SparseSolver.Pardiso, SparseSolver.GMRES]:
        return csr_matrix

    elif solver_type in [SparseSolver.KLU, SparseSolver.SuperLU, SparseSolver.ILU, SparseSolver.UMFPACK]:
        return csc_matrix

    else:
        raise Exception('Unknown solver' + str(solver_type))


def super_lu_linsolver(A: csc_matrix, b: Union[Vec, Mat]) -> Union[Vec, Mat]:
    """
    SuperLU wrapper function for linear system solve A x = b
    :param A: System matrix
    :param b: right hand side
    :return: solution
    """
    return splu(A).solve(b)


def ilu_linsolver(A: csc_matrix, b: Union[Vec, Mat]) -> Union[Vec, Mat]:
    """
    ILU wrapper function for linear system solve A x = b
    :param A: System matrix
    :param b: right hand side
    :return: solution
    """
    return spilu(A).solve(b)


def klu_linsolve(A: csc_matrix, b: Union[Vec, Mat]) -> Union[Vec, Mat]:
    """
    KLU wrapper function for linear system solve A x = b
    :param A: System matrix
    :param b: right hand side
    :return: solution
    """
    A2 = A.tocoo()
    A_cvxopt = cvxopt.spmatrix(A2.data, A2.row, A2.col, A2.shape, 'd')
    x = cvxopt.matrix(b)
    klu.linsolve(A_cvxopt, x)
    return np.array(x)[:, 0]


def gmres_linsolve(A: csc_matrix, b: Union[Vec, Mat]) -> Union[Vec, Mat]:
    """

    :param A:
    :param b:
    :return:
    """
    x, info = gmres(A, b)
    return x


def get_linear_solver(solver_type: SparseSolver = preferred_type) -> Callable[[csc_matrix, Union[Vec, Mat]], Union[Vec, Mat]]:
    """
    Provide the chosen linear solver_type function pointer to
    solver_type linear systems of the type A x = b, with x = f(A,b)
    :param solver_type: SparseSolver option
    :return: function pointer f(A, b)
    """
    if solver_type in available_sparse_solvers:

        if solver_type == SparseSolver.UMFPACK:
            return scipy_spsolve

        elif solver_type == SparseSolver.UMFPACKTriangular:
            return spsolve_triangular

        elif solver_type == SparseSolver.KLU:
            return klu_linsolve

        elif solver_type == SparseSolver.SuperLU:
            return super_lu_linsolver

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
        system: CscMat = csc_matrix(matrix).astype(np.float64, copy=True)
        system.sum_duplicates()
        system.sort_indices()
        n_rows: int = int(system.shape[0])
        backend: SparseLinearSolverBackend = provider.create_backend(system, system.data)
        right_hand_side: Vec = np.ascontiguousarray(rhs, dtype=np.float64).ravel()
        solution = np.zeros(n_rows, dtype=np.float64)
        try:
            handle: SparseLinearFactorizationHandle = backend.factorize(system, None)
            handle.solve_into(right_hand_side, solution)
        except RuntimeError:
            warnings.warn("Matrix is exactly singular", MatrixRankWarning, stacklevel=2)
            solution = np.full(n_rows, np.nan, dtype=np.float64)
    return solution
