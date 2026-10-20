# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Sparse LU selection in the RMS Backward Euler solvers, the RMS driver and the small-signal pre-simulation."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.sparse import csc_matrix
from scipy.sparse.linalg import MatrixRankWarning, spsolve, splu

import VeraGridEngine.Simulations.Rms.numerical.back_euler_fx as back_euler_fx
import VeraGridEngine.Simulations.Rms.numerical.back_euler_fx_full_vectorized as back_euler_fx_full_vectorized
import VeraGridEngine.Simulations.Rms.numerical.back_euler_fx_vectorized as back_euler_fx_vectorized
import VeraGridEngine.Simulations.Rms.rms_driver as rms_driver
import VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_driver as small_signal_driver
import VeraGridEngine.Utils.NumericalMethods.sparse_lu_selection as sparse_selection
from tests.Base.test_dynamic_results_save_load import _build_rms_driver
from VeraGridEngine.Devices.Events.rms_event import RmsEvent
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Simulations.Rms.initialization_rms import solve_rms_newton_correction
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_driver import SmallSignalStabilityRmsDriver
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_options import RmsSmallSignalStabilityOptions
from VeraGridEngine.Utils.NumericalMethods.emt_sparse_superlu_backend import SuperLUSparseBackendProvider
from VeraGridEngine.Utils.NumericalMethods.external_sparse_solver_interface import (
    SparseLinearFactorizationHandle,
    SparseLinearSolverBackendProvider,
)
from VeraGridEngine.Utils.NumericalMethods.native_lu_runtime_backend import (
    NativeLuRuntimeBackend,
    NativeLuRuntimeBackendProvider,
)
from VeraGridEngine.basic_structures import Logger, Vec
from VeraGridEngine.enumerations import (
    DynamicIntegrationMethod,
    LogSeverity,
    RmsInitializationMethod,
    RmsProblemTypes,
    SparseSolver,
)

# Golden corrections produced by the scipy spsolve implementation of
# solve_rms_newton_correction at commit 0af0a36ad (SciPy 1.17.1, case lab
# lab_rms_problem_types), stored as float.hex for a bitwise comparison.
SQUARE_JACOBIAN: List[List[float]] = [[4.0, 1.0, 0.0], [1.0, 3.0, 0.5], [0.0, 0.5, 2.0]]
SQUARE_RESIDUAL: List[float] = [0.3, -0.2, 0.1]
SQUARE_GOLDEN_HEX: List[str] = ["-0x1.a83a83a83a83bp-4", "0x1.d41d41d41d41fp-4", "-0x1.41d41d41d41d5p-4"]
GAUGE_JACOBIAN: List[List[float]] = [[2.0e3, -1.0e3, 0.0], [-1.0e3, 2.0e3, -1.0e-2]]
GAUGE_RESIDUAL: List[float] = [1.5e-3, -2.5e-6]
GAUGE_REFERENCE_COLUMN: int = 0
GAUGE_GOLDEN_HEX: List[str] = ["0x0.0p+0", "0x1.92a737110e454p-20", "0x1.32f1a9fbe76cap-2"]

SPARSE_LU_WARNING_PREFIX: str = "Sparse LU solver"
FALLBACK_INFO: str = "Falling back to DAE-BackEuler method"


class CountingScipyLuRuntime:
    """
    SciPy-backed object implementing the native LU runtime contract and counting its solves.
    """

    __slots__ = ("solves",)

    def __init__(self) -> None:
        """
        Create the fake runtime with no solves recorded.
        """
        self.solves: int = 0

    def analyze(self, indptr: np.ndarray, indices: np.ndarray, n: int) -> Dict[str, Any]:
        """
        Remember the matrix size as the symbolic analysis.

        :param indptr: CSC column pointer.
        :param indices: CSC row indices.
        :param n: Matrix size.
        :return: Symbolic object.
        """
        return {"n": n, "nnz": int(indices.shape[0]), "columns": int(indptr.shape[0]) - 1}

    def factorize(self, indptr: np.ndarray, indices: np.ndarray, data: np.ndarray, symbolic: Dict[str, Any]) -> Any:
        """
        Factorize with SciPy SuperLU.

        :param indptr: CSC column pointer.
        :param indices: CSC row indices.
        :param data: CSC values.
        :param symbolic: Symbolic object.
        :return: SciPy SuperLU object.
        """
        return splu(csc_matrix((data.copy(), indices.copy(), indptr.copy()), shape=(symbolic["n"], symbolic["n"])))

    def refactor(self, indptr: np.ndarray, indices: np.ndarray, data: np.ndarray, symbolic: Dict[str, Any], numeric: Any) -> Any:
        """
        Refactorize by factorizing again.

        :param indptr: CSC column pointer.
        :param indices: CSC row indices.
        :param data: CSC values.
        :param symbolic: Symbolic object.
        :param numeric: Previous numeric object (unused).
        :return: New SciPy SuperLU object.
        """
        _unused_numeric: Any = numeric
        return self.factorize(indptr, indices, data, symbolic)

    def solve_into(self, numeric: Any, rhs: np.ndarray, out: np.ndarray) -> None:
        """
        Solve into the caller buffer and count the solve.

        :param numeric: SciPy SuperLU object.
        :param rhs: Right-hand side.
        :param out: Output buffer.
        :return: None.
        """
        self.solves += 1
        out[:] = numeric.solve(rhs)


class BoundFactorizationCounter:
    """
    Counting call of NativeLuRuntimeBackend.factorize bound to one backend.
    """

    __slots__ = ("_counter", "_backend")

    def __init__(self, counter: FactorizationCounter, backend: NativeLuRuntimeBackend) -> None:
        """
        Bind the counter to a backend.

        :param counter: Shared counter.
        :param backend: Backend whose factorize is called.
        """
        self._counter: FactorizationCounter = counter
        self._backend: NativeLuRuntimeBackend = backend

    def __call__(self, matrix: csc_matrix, analysis_handle: Any | None) -> SparseLinearFactorizationHandle:
        """
        Count and delegate one factorization.

        :param matrix: Matrix argument of factorize.
        :param analysis_handle: Analysis argument of factorize.
        :return: Factorization handle.
        """
        self._counter.count += 1
        return self._counter.original(self._backend, matrix, analysis_handle)


class FactorizationCounter:
    """
    Descriptor installed in place of NativeLuRuntimeBackend.factorize to count native factorizations.
    """

    __slots__ = ("original", "count")

    def __init__(self, original: Any) -> None:
        """
        Wrap the original factorize function.

        :param original: Original NativeLuRuntimeBackend.factorize.
        """
        self.original: Any = original
        self.count: int = 0

    def __get__(self, instance: NativeLuRuntimeBackend | None, owner: type) -> Any:
        """
        Bind the counter to a backend instance.

        :param instance: Backend instance, or None on class access.
        :param owner: Owner class.
        :return: Bound counting call, or this descriptor on class access.
        """
        if instance is None:
            result: Any = self
        else:
            result = BoundFactorizationCounter(self, instance)
        return result


class CorrectionCounter:
    """
    Wrapper of solve_rms_newton_correction that classifies and forwards every Newton correction.
    """

    __slots__ = ("direct", "other", "providers")

    def __init__(self) -> None:
        """
        Create the counter with no corrections recorded.
        """
        self.direct: int = 0
        self.other: int = 0
        self.providers: List[SparseLinearSolverBackendProvider | None] = list()

    def __call__(self, jacobian: csc_matrix, residual: Vec, reference_column: int | None,
                 sparse_solver_backend_provider: SparseLinearSolverBackendProvider | None = None) -> Vec:
        """
        Classify the correction and forward every argument to the real function.

        :param jacobian: Newton Jacobian.
        :param residual: Newton residual.
        :param reference_column: Optional gauge column.
        :param sparse_solver_backend_provider: Sparse LU provider received from the fx solver.
        :return: Newton correction.
        """
        rows: int = int(jacobian.shape[0])
        columns: int = int(jacobian.shape[1])
        is_gauge: bool = rows + 1 == columns and reference_column is not None and 0 <= reference_column < columns
        if rows == columns or is_gauge:
            self.direct += 1
        else:
            self.other += 1
        self.providers.append(sparse_solver_backend_provider)
        return solve_rms_newton_correction(jacobian=jacobian, residual=residual, reference_column=reference_column,
                                           sparse_solver_backend_provider=sparse_solver_backend_provider)


class ResolverCounter:
    """
    Wrapper of resolve_sparse_lu_provider counting calls and optionally injecting a provider.
    """

    __slots__ = ("calls", "injected")

    def __init__(self, injected: SparseLinearSolverBackendProvider | None) -> None:
        """
        Create the counter.

        :param injected: Provider returned instead of the resolved one, or None to resolve normally.
        """
        self.calls: int = 0
        self.injected: SparseLinearSolverBackendProvider | None = injected

    def __call__(self, solver_type: SparseSolver, logger: Logger | None) -> SparseLinearSolverBackendProvider:
        """
        Count the call and return the injected or the resolved provider.

        :param solver_type: Requested sparse solver.
        :param logger: Logger receiving fallback warnings.
        :return: Provider.
        """
        self.calls += 1
        if self.injected is None:
            result: SparseLinearSolverBackendProvider = sparse_selection.resolve_sparse_lu_provider(solver_type, logger)
        else:
            result = self.injected
        return result


class RecordingSolver:
    """
    Stand-in for a Backward Euler solver that records its constructor arguments.
    """

    __slots__ = ("arguments",)

    def __init__(self, **arguments: Any) -> None:
        """
        Record the constructor arguments.

        :param arguments: Keyword arguments received from the driver.
        """
        self.arguments: Dict[str, Any] = arguments


class RecordingScalarSolver(RecordingSolver):
    """Recording stand-in for BackEulerImplicitIntegration."""

    __slots__ = ()


class RecordingVectorizedSolver(RecordingSolver):
    """Recording stand-in for BackEulerImplicitIntegrationVec."""

    __slots__ = ()


class RecordingFullVectorizedSolver(RecordingSolver):
    """Recording stand-in for BackEulerImplicitIntegrationFullVec."""

    __slots__ = ()


class RecordingBackEuler(BackEulerImplicitIntegration):
    """
    Backward Euler solver that records the provider it receives in the small-signal pre-simulation.
    """

    __slots__ = ()

    received_providers: List[SparseLinearSolverBackendProvider | None] = list()

    def __init__(self, problem: Any, t0: float, t_end: float, h: float, max_iter: int,
                 sparse_solver_backend_provider: SparseLinearSolverBackendProvider | None = None) -> None:
        """
        Record the provider and build the real solver.

        :param problem: RMS problem.
        :param t0: Initial time.
        :param t_end: Final time.
        :param h: Time step.
        :param max_iter: Maximum Newton corrections.
        :param sparse_solver_backend_provider: Provider passed by the small-signal driver.
        """
        RecordingBackEuler.received_providers.append(sparse_solver_backend_provider)
        BackEulerImplicitIntegration.__init__(self, problem=problem, t0=t0, t_end=t_end, h=h, max_iter=max_iter,
                                              sparse_solver_backend_provider=sparse_solver_backend_provider)


def _klu_provider_or_skip() -> SparseLinearSolverBackendProvider:
    """
    Return the native KLU provider, skipping the test with the reason when it is not installed.

    :return: Native KLU provider.
    """
    provider, reason = sparse_selection.get_sparse_lu_provider_status(SparseSolver.KLU)
    if provider is None:
        pytest.skip("native KLU unavailable: " + reason)
    else:
        pass
    return provider


def _fake_native_provider() -> Tuple[NativeLuRuntimeBackendProvider, CountingScipyLuRuntime]:
    """
    Build a native provider over the SciPy-backed counting runtime.

    :return: Provider and its runtime.
    """
    runtime: CountingScipyLuRuntime = CountingScipyLuRuntime()
    return NativeLuRuntimeBackendProvider("fake_native", SparseSolver.KLU, runtime, ""), runtime


def _install_correction_counter(monkeypatch: pytest.MonkeyPatch) -> CorrectionCounter:
    """
    Install one correction counter in the namespace of the three fx solver modules.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: Installed counter.
    """
    counter: CorrectionCounter = CorrectionCounter()
    monkeypatch.setattr(back_euler_fx, "solve_rms_newton_correction", counter)
    monkeypatch.setattr(back_euler_fx_vectorized, "solve_rms_newton_correction", counter)
    monkeypatch.setattr(back_euler_fx_full_vectorized, "solve_rms_newton_correction", counter)
    return counter


def _install_factorization_counter(monkeypatch: pytest.MonkeyPatch) -> FactorizationCounter:
    """
    Install a class-level counter of native factorizations.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: Installed counter.
    """
    counter: FactorizationCounter = FactorizationCounter(NativeLuRuntimeBackend.factorize)
    monkeypatch.setattr(NativeLuRuntimeBackend, "factorize", counter)
    return counter


def _messages(logger: Logger, severity: LogSeverity, prefix: str) -> List[str]:
    """
    Return the logger messages of one severity starting with a prefix.

    :param logger: Logger.
    :param severity: Severity to keep.
    :param prefix: Message prefix.
    :return: Matching messages.
    """
    return [entry.msg for entry in logger.entries if entry.severity == severity and entry.msg.startswith(prefix)]


def _driver_for_problem_type(problem_type: RmsProblemTypes) -> RmsSimulationDriver:
    """
    Build an unrun RMS driver for helper tests.

    :param problem_type: RMS problem type in the options.
    :return: Driver that has not been run.
    """
    return RmsSimulationDriver(grid=MultiCircuit(), options=RmsOptions(problem_type=problem_type), pf_results=None)


def test_solve_once_superlu_or_none_is_exactly_spsolve() -> None:
    """
    The default provider and a SuperLU provider return exactly spsolve.

    :return: None.
    """
    matrix: csc_matrix = csc_matrix(np.array(SQUARE_JACOBIAN))
    rhs: Vec = np.array(SQUARE_RESIDUAL)
    expected: Vec = spsolve(matrix.copy(), rhs)
    assert np.array_equal(sparse_selection.solve_sparse_system_once(matrix.copy(), rhs, None), expected)
    assert np.array_equal(sparse_selection.solve_sparse_system_once(matrix.copy(), rhs, SuperLUSparseBackendProvider()), expected)


def test_solve_once_native_provider_copies_noncanonical_input() -> None:
    """
    A native provider solves a non-canonical int64 matrix with duplicates and leaves it untouched.

    :return: None.
    """
    data: Vec = np.array([3.0, 1.0, 1.0, 1.0, 4.0, 2.0])
    indices: np.ndarray = np.array([1, 0, 0, 2, 1, 2], dtype=np.int64)
    indptr: np.ndarray = np.array([0, 3, 5, 6], dtype=np.int64)
    matrix: csc_matrix = csc_matrix((data.copy(), indices.copy(), indptr.copy()), shape=(3, 3))
    stacked: csc_matrix = sp.vstack((matrix[:2, :], sp.diags([1.0], offsets=[2], shape=(1, 3), format="csc")), format="csc")
    rhs: Vec = np.array([1.0, -2.0, 0.5])
    provider, runtime = _fake_native_provider()
    data_before: Vec = matrix.data.copy()
    indices_before: np.ndarray = matrix.indices.copy()
    assert not matrix.has_canonical_format

    solution: Vec = sparse_selection.solve_sparse_system_once(matrix, rhs, provider)

    assert runtime.solves == 1
    assert solution.dtype == np.float64 and solution.shape == (3,)
    assert np.allclose(solution, spsolve(csc_matrix(matrix.toarray()), rhs), rtol=0.0, atol=1e-12)
    assert np.array_equal(matrix.data, data_before) and np.array_equal(matrix.indices, indices_before)
    assert np.allclose(sparse_selection.solve_sparse_system_once(stacked, rhs, provider),
                       spsolve(csc_matrix(stacked.toarray()), rhs), rtol=0.0, atol=1e-12)


def test_solve_once_native_contract_violation_propagates() -> None:
    """
    Contract violations of the native backend propagate instead of being reported as singular.

    :return: None.
    """
    provider, ignored_runtime = _fake_native_provider()
    with pytest.raises(ValueError):
        sparse_selection.solve_sparse_system_once(csc_matrix(np.ones((2, 3))), np.ones(2), provider)


@pytest.mark.parametrize("dense", [[[1.0, 0.0], [2.0, 0.0]], [[1.0, 2.0], [2.0, 4.0]]])
def test_solve_once_real_klu_singular_matches_spsolve(dense: List[List[float]]) -> None:
    """
    Real KLU on singular systems reports like spsolve: MatrixRankWarning and an all-NaN vector.

    :param dense: Exactly singular (zero column) or rank-deficient matrix.
    :return: None.
    """
    provider: SparseLinearSolverBackendProvider = _klu_provider_or_skip()
    matrix: csc_matrix = csc_matrix(np.array(dense))
    with pytest.warns(MatrixRankWarning, match="Matrix is exactly singular"):
        reference: Vec = spsolve(matrix.copy(), np.ones(2))
    with pytest.warns(MatrixRankWarning, match="Matrix is exactly singular"):
        solution: Vec = sparse_selection.solve_sparse_system_once(matrix, np.ones(2), provider)
    assert solution.dtype == np.float64 and solution.shape == (2,)
    assert np.all(np.isnan(solution)) and np.all(np.isnan(reference))


def test_newton_correction_default_square_is_exactly_spsolve() -> None:
    """
    The default square Newton correction equals spsolve bit for bit.

    :return: None.
    """
    jacobian: csc_matrix = csc_matrix(np.array(SQUARE_JACOBIAN))
    residual: Vec = np.array(SQUARE_RESIDUAL)
    correction: Vec = solve_rms_newton_correction(jacobian, residual, None)
    assert np.array_equal(correction, spsolve(csc_matrix(np.array(SQUARE_JACOBIAN)), -residual))
    assert [float(value).hex() for value in correction] == SQUARE_GOLDEN_HEX


def test_newton_correction_default_gauge_matches_golden() -> None:
    """
    The default gauge-augmented Newton correction equals the golden vector bit for bit.

    :return: None.
    """
    correction: Vec = solve_rms_newton_correction(csc_matrix(np.array(GAUGE_JACOBIAN)), np.array(GAUGE_RESIDUAL), GAUGE_REFERENCE_COLUMN)
    assert [float(value).hex() for value in correction] == GAUGE_GOLDEN_HEX


def test_newton_correction_native_provider_routes_both_branches() -> None:
    """
    A native provider performs one runtime solve per square or gauge-augmented correction.

    :return: None.
    """
    provider, runtime = _fake_native_provider()
    square: Vec = solve_rms_newton_correction(csc_matrix(np.array(SQUARE_JACOBIAN)), np.array(SQUARE_RESIDUAL), None,
                                              sparse_solver_backend_provider=provider)
    assert runtime.solves == 1
    gauge: Vec = solve_rms_newton_correction(csc_matrix(np.array(GAUGE_JACOBIAN)), np.array(GAUGE_RESIDUAL), GAUGE_REFERENCE_COLUMN,
                                             sparse_solver_backend_provider=provider)
    assert runtime.solves == 2
    assert np.allclose(square, [float.fromhex(value) for value in SQUARE_GOLDEN_HEX], rtol=0.0, atol=1e-12)
    assert np.allclose(gauge, [float.fromhex(value) for value in GAUGE_GOLDEN_HEX], rtol=0.0, atol=1e-12)


@pytest.mark.parametrize(
    "problem_type, recording_class",
    [
        (RmsProblemTypes.PowerBalance, RecordingScalarSolver),
        (RmsProblemTypes.PowerBalanceVectorized, RecordingVectorizedSolver),
        (RmsProblemTypes.PowerBalanceFullVectorized, RecordingFullVectorizedSolver),
    ],
)
def test_build_back_euler_solver_selects_class_and_passes_provider(monkeypatch: pytest.MonkeyPatch,
                                                                   problem_type: RmsProblemTypes,
                                                                   recording_class: type) -> None:
    """
    The driver helper builds the solver class of the problem type with the same arguments plus the provider.

    :param monkeypatch: Pytest monkeypatch fixture.
    :param problem_type: RMS problem type.
    :param recording_class: Recording stand-in expected for the problem type.
    :return: None.
    """
    monkeypatch.setattr(rms_driver, "BackEulerImplicitIntegration", RecordingScalarSolver)
    monkeypatch.setattr(rms_driver, "BackEulerImplicitIntegrationVec", RecordingVectorizedSolver)
    monkeypatch.setattr(rms_driver, "BackEulerImplicitIntegrationFullVec", RecordingFullVectorizedSolver)
    driver: RmsSimulationDriver = _driver_for_problem_type(problem_type)
    problem: object = object()
    provider: SuperLUSparseBackendProvider = SuperLUSparseBackendProvider()

    solver: Any = driver._build_back_euler_solver(problem=problem, provider=provider)

    assert type(solver) is recording_class
    assert solver.arguments == dict(problem=problem, t0=0, t_end=driver.options.simulation_time, h=driver.options.time_step,
                                    max_iter=driver.options.max_iter, tolerance=driver.options.tolerance,
                                    cancel_checker=driver.is_cancel, sparse_solver_backend_provider=provider)


@pytest.mark.parametrize("problem_type", [RmsProblemTypes.CurrentBalance, RmsProblemTypes.Multilinear])
def test_build_back_euler_solver_rejects_types_without_back_euler(problem_type: RmsProblemTypes) -> None:
    """
    Problem types without a Backward Euler solver raise ValueError naming the type.

    :param problem_type: RMS problem type without a Backward Euler solver.
    :return: None.
    """
    driver: RmsSimulationDriver = _driver_for_problem_type(problem_type)
    with pytest.raises(ValueError, match=problem_type.value):
        driver._build_back_euler_solver(problem=object(), provider=SuperLUSparseBackendProvider())


@pytest.mark.parametrize("problem_type", [RmsProblemTypes.PowerBalance, RmsProblemTypes.PowerBalanceVectorized,
                                          RmsProblemTypes.PowerBalanceFullVectorized])
def test_driver_forwards_provider_in_every_fx_class(monkeypatch: pytest.MonkeyPatch, problem_type: RmsProblemTypes) -> None:
    """
    Every fx solver forwards the resolved provider to its Newton corrections (fake runtime, any venv).

    :param monkeypatch: Pytest monkeypatch fixture.
    :param problem_type: RMS problem type.
    :return: None.
    """
    reference: RmsSimulationDriver = _build_rms_driver(problem_type=problem_type)
    provider, runtime = _fake_native_provider()
    resolver: ResolverCounter = ResolverCounter(provider)
    monkeypatch.setattr(rms_driver, "resolve_sparse_lu_provider", resolver)

    driver: RmsSimulationDriver = _build_rms_driver(problem_type=problem_type)

    assert resolver.calls == 1
    assert runtime.solves > 0
    assert np.allclose(driver.results.values, reference.results.values, rtol=0.0, atol=1e-8)


@pytest.mark.parametrize("problem_type", [RmsProblemTypes.PowerBalance, RmsProblemTypes.PowerBalanceVectorized,
                                          RmsProblemTypes.PowerBalanceFullVectorized])
def test_driver_real_klu_per_problem_type(monkeypatch: pytest.MonkeyPatch, problem_type: RmsProblemTypes) -> None:
    """
    With real KLU every direct Newton correction is factorized natively (101 observed in the case lab).

    :param monkeypatch: Pytest monkeypatch fixture.
    :param problem_type: RMS problem type.
    :return: None.
    """
    _klu_provider_or_skip()
    reference: RmsSimulationDriver = _build_rms_driver(problem_type=problem_type)
    factorizations: FactorizationCounter = _install_factorization_counter(monkeypatch)
    corrections: CorrectionCounter = _install_correction_counter(monkeypatch)

    driver: RmsSimulationDriver = _build_rms_driver(sparse_solver=SparseSolver.KLU, problem_type=problem_type)

    assert factorizations.count == corrections.direct
    assert factorizations.count > 0
    assert _messages(driver.logger, LogSeverity.Warning, SPARSE_LU_WARNING_PREFIX) == []
    assert np.allclose(driver.results.values, reference.results.values, rtol=0.0, atol=1e-8)


def test_fallback_branch_uses_the_selected_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    The non-BackEuler fallback branch builds its solver through the helper with the selected provider.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    _klu_provider_or_skip()
    back_euler_run: RmsSimulationDriver = _build_rms_driver(sparse_solver=SparseSolver.KLU)
    factorizations: FactorizationCounter = _install_factorization_counter(monkeypatch)
    corrections: CorrectionCounter = _install_correction_counter(monkeypatch)

    driver: RmsSimulationDriver = _build_rms_driver(sparse_solver=SparseSolver.KLU,
                                                    integration_method=DynamicIntegrationMethod.DaeTrapezoidal)

    assert len(_messages(driver.logger, LogSeverity.Information, FALLBACK_INFO)) == 1
    assert factorizations.count == corrections.direct
    assert factorizations.count > 0
    assert np.array_equal(driver.results.values, back_euler_run.results.values)


def test_driver_resolves_the_provider_once_per_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    The provider is resolved, and an unavailable selection reported, once per run with two event groups.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    first_run: RmsSimulationDriver = _build_rms_driver()
    grid: MultiCircuit = first_run.grid
    template_event: RmsEvent = grid.rms_events[0]
    second_group: RmsEventsGroup = RmsEventsGroup(name="simulation2")
    grid.add_rms_events_group(second_group)
    grid.add_rms_event(RmsEvent(device=template_event.device, parameter=template_event.parameter, time=0.15,
                                value=-0.098, group=second_group))
    resolver: ResolverCounter = ResolverCounter(None)
    monkeypatch.setattr(rms_driver, "resolve_sparse_lu_provider", resolver)
    options: RmsOptions = RmsOptions(time_step=1.0e-3, simulation_time=0.2, tolerance=1.0e-6,
                                     integration_method=DynamicIntegrationMethod.DaeBackEuler,
                                     initialization_method=RmsInitializationMethod.Explicit,
                                     use_init_values=False, max_iter=1000, verbose=0, sparse_solver=SparseSolver.Pardiso)
    driver: RmsSimulationDriver = RmsSimulationDriver(grid=grid, options=options, pf_results=first_run.pf_results)

    driver.run()

    assert len([group for group in grid.rms_events_groups if group.active]) == 2
    assert resolver.calls == 1
    assert len(_messages(driver.logger, LogSeverity.Warning, "Sparse LU solver Pardiso is unavailable")) == 1


def _small_signal_eigenvalues(monkeypatch: pytest.MonkeyPatch, grid: MultiCircuit, pf_results: Any,
                              sparse_solver: SparseSolver) -> Tuple[Vec, Logger, ResolverCounter]:
    """
    Run the small-signal driver with a pre-simulation and a recording Backward Euler solver.

    :param monkeypatch: Pytest monkeypatch fixture.
    :param grid: Grid with RMS models.
    :param pf_results: Power-flow results of the grid.
    :param sparse_solver: Sparse LU selected through the RMS options.
    :return: Eigenvalues, driver logger and resolver counter.
    """
    resolver: ResolverCounter = ResolverCounter(None)
    monkeypatch.setattr(small_signal_driver, "resolve_sparse_lu_provider", resolver)
    options: RmsOptions = RmsOptions(time_step=1.0e-3, simulation_time=0.2, tolerance=1.0e-6,
                                     integration_method=DynamicIntegrationMethod.DaeBackEuler,
                                     initialization_method=RmsInitializationMethod.Explicit,
                                     use_init_values=False, max_iter=1000, verbose=0, sparse_solver=sparse_solver)
    driver: SmallSignalStabilityRmsDriver = SmallSignalStabilityRmsDriver(
        grid=grid,
        rms_options=options,
        sss_options=RmsSmallSignalStabilityOptions(ss_assessment_time=0.05),
        pf_results=pf_results,
    )
    driver.integration_methods_dict[DynamicIntegrationMethod.DaeBackEuler] = RecordingBackEuler
    driver.run()
    return np.sort_complex(driver.results.eigenvalues), driver.logger, resolver


@pytest.mark.parametrize("sparse_solver, expected_type, warnings_expected",
                         [(SparseSolver.SuperLU, SparseSolver.SuperLU, 0),
                          (SparseSolver.Pardiso, SparseSolver.SuperLU, 1),
                          (SparseSolver.KLU, SparseSolver.KLU, 0)])
def test_small_signal_pre_simulation_receives_the_provider(monkeypatch: pytest.MonkeyPatch, sparse_solver: SparseSolver,
                                                           expected_type: SparseSolver, warnings_expected: int) -> None:
    """
    The small-signal pre-simulation resolves the provider once and passes it to its solver.

    The spectrum contains infinite eigenvalues, so it is compared with exact equality.

    :param monkeypatch: Pytest monkeypatch fixture.
    :param sparse_solver: Sparse LU selected through the RMS options.
    :param expected_type: Solver type of the provider the pre-simulation must receive.
    :param warnings_expected: Number of sparse LU fallback warnings expected.
    :return: None.
    """
    if sparse_solver == SparseSolver.KLU:
        _klu_provider_or_skip()
    else:
        pass
    built: RmsSimulationDriver = _build_rms_driver()
    monkeypatch.setattr(RecordingBackEuler, "received_providers", list())
    reference, ignored_logger, ignored_resolver = _small_signal_eigenvalues(monkeypatch, built.grid, built.pf_results, SparseSolver.SuperLU)
    monkeypatch.setattr(RecordingBackEuler, "received_providers", list())

    eigenvalues, logger, resolver = _small_signal_eigenvalues(monkeypatch, built.grid, built.pf_results, sparse_solver)

    assert resolver.calls == 1
    assert len(RecordingBackEuler.received_providers) == 1
    assert RecordingBackEuler.received_providers[0].get_solver_type() == expected_type
    assert len(_messages(logger, LogSeverity.Warning, SPARSE_LU_WARNING_PREFIX)) == warnings_expected
    assert np.array_equal(eigenvalues, reference)
