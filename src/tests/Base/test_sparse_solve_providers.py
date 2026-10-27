# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""One-shot sparse solves derived from the factorisation-reusing providers (SuperLU and KLU), and CLU falling back to SuperLU."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.sparse.linalg import MatrixRankWarning, spsolve, splu

from VeraGridEngine.basic_structures import CscMat, Vec
from VeraGridEngine.enumerations import SparseSolver
from VeraGridEngine.Utils.NumericalMethods.emt_sparse_superlu_backend import SuperLUSparseBackend
from VeraGridEngine.Utils.NumericalMethods.external_sparse_solver_interface import SparseLinearSolverBackend, SparseLinearSolverBackendProvider
from VeraGridEngine.Utils.NumericalMethods.sparse_solve import (
    CluLinearSolver,
    SparseProviderLinearSolver,
    clu_linsolver,
    get_available_sparse_solvers,
    get_linear_solver,
    get_sparse_lu_provider_status,
    get_sparse_type,
    solve_sparse_system_once,
)


class _DefaultOneShotProvider(SparseLinearSolverBackendProvider):
    """Provider that keeps the inherited solve_once, backed by the SuperLU backend."""

    __slots__ = []

    def get_name(self) -> str:
        """
        :return: Provider name.
        """
        return "default_one_shot"

    def get_solver_type(self) -> SparseSolver:
        """
        :return: A type other than SuperLU, so solve_sparse_system_once goes through solve_once.
        """
        return SparseSolver.ILU

    def is_available(self) -> bool:
        """
        :return: Always available.
        """
        return True

    def create_backend(self, base_matrix: CscMat, base_data: Vec) -> SparseLinearSolverBackend:
        """
        :param base_matrix: CSC shell.
        :param base_data: Numeric buffer.
        :return: SuperLU backend.
        """
        return SuperLUSparseBackend(base_matrix=base_matrix, base_data=base_data)


def _well_conditioned_system() -> tuple[CscMat, Vec]:
    """
    Build a reproducible, diagonally dominant sparse system.

    :return: Matrix and right-hand side.
    """
    rng: np.random.Generator = np.random.default_rng(5)
    matrix: CscMat = sp.random(80, 80, density=0.06, random_state=7, format="csc") + sp.eye(80, format="csc") * 6.0
    matrix = sp.csc_matrix(matrix)
    rhs: Vec = rng.standard_normal(80)
    return matrix, rhs


def _singular_system() -> tuple[CscMat, Vec]:
    """
    Build an exactly singular 2x2 system.

    :return: Matrix and right-hand side.
    """
    matrix: CscMat = sp.csc_matrix(np.array([[1.0, 2.0], [2.0, 4.0]]))
    rhs: Vec = np.array([1.0, 0.0])
    return matrix, rhs


def test_superlu_one_shot_is_the_provider_splu_call() -> None:
    """SuperLU one-shot is derived from its provider and equals splu(A).solve(b) bit for bit."""
    matrix: CscMat
    rhs: Vec
    matrix, rhs = _well_conditioned_system()
    solver: Callable[[CscMat, Vec], Vec] = get_linear_solver(SparseSolver.SuperLU)
    assert isinstance(solver, SparseProviderLinearSolver)
    assert np.array_equal(solver(matrix, rhs), splu(matrix).solve(rhs))


def test_superlu_one_shot_raises_on_a_singular_matrix() -> None:
    """The one-shot keeps raising RuntimeError for a singular matrix, as callers expect."""
    matrix: CscMat
    rhs: Vec
    matrix, rhs = _singular_system()
    with pytest.raises(RuntimeError):
        get_linear_solver(SparseSolver.SuperLU)(matrix, rhs)


def test_klu_one_shot_follows_its_provider() -> None:
    """KLU one-shot uses the native provider when available and SciPy spsolve otherwise."""
    provider: SparseLinearSolverBackendProvider | None
    reason: str
    provider, reason = get_sparse_lu_provider_status(SparseSolver.KLU)
    solver: Callable[[CscMat, Vec], Vec] = get_linear_solver(SparseSolver.KLU)
    matrix: CscMat
    rhs: Vec
    matrix, rhs = _well_conditioned_system()
    if provider is None:
        assert len(reason) > 0
        assert solver is spsolve
    else:
        assert isinstance(solver, SparseProviderLinearSolver)
        reference: Vec = spsolve(matrix.copy(), rhs)
        solution: Vec = solver(matrix, rhs)
        assert float(np.max(np.abs(solution - reference))) <= 1e-10 * float(np.max(np.abs(reference)))
        singular_matrix: CscMat
        singular_rhs: Vec
        singular_matrix, singular_rhs = _singular_system()
        with pytest.raises(RuntimeError):
            solver(singular_matrix, singular_rhs)


def test_klu_is_available_exactly_when_its_provider_is() -> None:
    """KLU availability comes from its provider; SuperLU stays available."""
    provider: SparseLinearSolverBackendProvider | None
    reason: str
    provider, reason = get_sparse_lu_provider_status(SparseSolver.KLU)
    available: list[SparseSolver] = get_available_sparse_solvers()
    assert (SparseSolver.KLU in available) == (provider is not None)
    assert SparseSolver.SuperLU in available


def test_default_solve_once_factorises_a_canonical_copy() -> None:
    """The inherited solve_once solves through create_backend and factorize and leaves the matrix untouched."""
    matrix: CscMat
    rhs: Vec
    matrix, rhs = _well_conditioned_system()
    before: CscMat = matrix.copy()
    solution: Vec = _DefaultOneShotProvider().solve_once(matrix, rhs)
    assert float(np.max(np.abs(matrix @ solution - rhs))) <= 1e-10 * max(1.0, float(np.max(np.abs(rhs))))
    assert (matrix != before).nnz == 0
    singular_matrix: CscMat
    singular_rhs: Vec
    singular_matrix, singular_rhs = _singular_system()
    with pytest.raises(RuntimeError):
        _DefaultOneShotProvider().solve_once(singular_matrix, singular_rhs)


def test_solve_once_through_the_rms_helper_reports_singular_as_nan() -> None:
    """solve_sparse_system_once keeps its contract over solve_once: a singular matrix warns and returns NaN."""
    matrix: CscMat
    rhs: Vec
    matrix, rhs = _singular_system()
    with pytest.warns(MatrixRankWarning):
        solution: Vec = solve_sparse_system_once(matrix, rhs, _DefaultOneShotProvider())
    assert np.all(np.isnan(solution))


def _complex_system() -> tuple[CscMat, Vec]:
    """
    Build a reproducible complex sparse system from the well-conditioned real one.

    :return: Complex matrix and right-hand side.
    """
    matrix: CscMat
    rhs: Vec
    matrix, rhs = _well_conditioned_system()
    complex_matrix: CscMat = sp.csc_matrix(matrix * (1.0 + 0.5j))
    complex_rhs: Vec = rhs * (1.0 - 0.25j)
    return complex_matrix, complex_rhs


def test_clu_uses_csc_storage() -> None:
    """CLU works on CSC matrices."""
    assert get_sparse_type(SparseSolver.CLU) is sp.csc_matrix


def test_clu_falls_back_to_superlu_when_unavailable() -> None:
    """Without pygslv CLU, get_linear_solver(CLU) solves through the SuperLU provider."""
    if SparseSolver.CLU in get_available_sparse_solvers():
        pytest.skip("pygslv CLU is installed; test_clu_solves_real_and_complex_systems covers it")
    else:
        matrix: CscMat
        rhs: Vec
        matrix, rhs = _well_conditioned_system()
        solver: Callable[[CscMat, Vec], Vec] = get_linear_solver(SparseSolver.CLU)
        assert isinstance(solver, SparseProviderLinearSolver)
        assert np.array_equal(solver(matrix, rhs), splu(matrix).solve(rhs))


def test_clu_solves_complex_systems_through_superlu() -> None:
    """CLU is real-only, so CluLinearSolver solves complex systems through SuperLU, with or without pygslv."""
    matrix: CscMat
    rhs: Vec
    matrix, rhs = _complex_system()
    solution: Vec = CluLinearSolver().solve(matrix, rhs)
    assert np.array_equal(solution, splu(matrix).solve(rhs))


def test_clu_solves_real_and_complex_systems() -> None:
    """With pygslv CLU installed, the retained-factor CLU solver matches SuperLU on real and complex systems."""
    if SparseSolver.CLU not in get_available_sparse_solvers():
        pytest.skip("pygslv CLU is not installed")
    else:
        solver: Callable[[CscMat, Vec], Vec] = get_linear_solver(SparseSolver.CLU)
        matrix: CscMat
        rhs: Vec
        for matrix, rhs in (_well_conditioned_system(), _complex_system()):
            reference: Vec = splu(matrix).solve(rhs)
            solution: Vec = solver(matrix, rhs)
            assert float(np.max(np.abs(solution - reference))) <= 1e-10 * float(np.max(np.abs(reference)))


def test_clu_one_shot_falls_back_to_superlu_when_unavailable() -> None:
    """Without pygslv CLU, clu_linsolver solves a real system through the SuperLU provider."""
    if SparseSolver.CLU in get_available_sparse_solvers():
        pytest.skip("pygslv CLU is installed; test_clu_solves_real_and_complex_systems covers it")
    else:
        matrix: CscMat
        rhs: Vec
        matrix, rhs = _well_conditioned_system()
        assert np.array_equal(clu_linsolver(matrix, rhs), splu(matrix).solve(rhs))
