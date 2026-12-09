# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Consistent steady-state initialization for RMS DAE problems."""

from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple, Protocol
import warnings

import numpy as np
import scipy.optimize as spo

from VeraGridEngine.Utils.Sparse.csc_numba import (
    Csc,
    as_csc,
    csc_diags_numba,
    csc_from_coo,
    csc_lsqr,
    csc_vstack_numba,
)

from VeraGridEngine.Utils.Sparse.sparse_solve import (
    CluNumbaSparseBackendProvider,
    SparseProviderLinearSolver,
    resolve_sparse_lu_provider,
)
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.basic_structures import Vec, Logger
from VeraGridEngine.Utils.Symbolic.compiled_functions import SymbolicJacobian, SymbolicVector
from VeraGridEngine.Utils.NumericalMethods.external_sparse_solver_interface import SparseLinearSolverBackendProvider
from VeraGridEngine.Utils.Sparse.sparse_solve import solve_sparse_system_once
from VeraGridEngine.Utils.Symbolic.symbolic import CmpOp, Const, Expr, Var
from VeraGridEngine.enumerations import RmsInitializationMethod, VarPowerFlowReferenceType, SparseSolver


class RmsInitializationProblem(Protocol):
    """Static view of an assembled RMS problem consumed by reduced Newton.

    Concrete problems retain ownership of their equations, UID mappings and
    numerical guesses. This protocol introduces no runtime model or dispatch.
    """

    __slots__ = ()

    options: RmsOptions
    grid: MultiCircuit | None
    sys_block: Block
    state_vars: List[Var]
    state_eqs: List[Expr]
    algebraic_vars: List[Var]
    algebraic_eqs: List[Expr]
    variable_parameters: List[Var]
    event_parameters_eqs: List[Expr | Const]
    event_parameters_eqs0: List[Expr | Const]
    uid2idx_vars: Dict[int, int]
    uid2idx_event_params: Dict[int, int]
    init_guess: Dict[int, float | int | complex | None]
    VARS_NAME: str
    DIFF_NAME: str
    VARIABLE_PARAMS_NAME: str
    CONSTANT_PARAMS_NAME: str

    def get_sparse_solver_backend_provider(
            self, sparse_solver: SparseSolver | None = None) -> SparseLinearSolverBackendProvider | None:
        """Read the assembled problem's provider binding without owning factors.

        :param sparse_solver: Requested enum, or None to read the current binding.
        :return: Matching resolved provider, or None when the problem is unconfigured.
        """
        ...

    def get_x0(self) -> np.ndarray:
        """Return startup variables in the assembled global UID order.

        :return: Dense real state and algebraic startup vector.
        """
        ...

    def get_dx0(self) -> np.ndarray:
        """Return the problem's existing startup derivative convention.

        :return: Dense real derivative vector in derivative UID order.
        """
        ...

    def get_eventparams0(self) -> np.ndarray:
        """Return the fixed initial event snapshot used by consistency.

        :return: Dense real parameter vector in global event UID order.
        """
        ...

    def get_parameters_values(self) -> List[Const]:
        """Return constants in the compiled parameter array order.

        :return: Existing ordered constant expressions.
        """
        ...

    def get_compiler_names_dict(self) -> Dict[int, str]:
        """Return UID bindings for the assembled numerical arrays.

        :return: Existing compiler UID mapping.
        """
        ...

    def get_alias_names_dict(self) -> Dict[int, str]:
        """Return the assembled readable aliases for compiled expressions.

        :return: Existing compiler alias mapping.
        """
        ...


    def get_states_number(self) -> int:
        """Locate algebraic coordinates after the fixed differential states.

        :return: Number of state coordinates preceding the algebraic variables.
        """
        ...

    def rhs_algebraic(self, x: Vec, dx: Vec, /) -> Vec:
        """Evaluate the original compiled algebraic rows at a fixed snapshot.

        :param x: Ordered state and algebraic values.
        :param dx: Ordered derivative values held fixed during projection.
        :return: Unscaled native algebraic residual vector.
        """
        ...

    def get_j22(self, x: Vec, dx: Vec, h: float, /) -> Csc:
        """Evaluate the compiled algebraic Jacobian for the native projection.

        :param x: Ordered state and algebraic values.
        :param dx: Ordered derivative values held fixed during projection.
        :param h: Native Jacobian time-step argument; projection uses one.
        :return: Jacobian of algebraic residuals with respect to algebraic values.
        """
        ...

    def get_small_signal_reference_indices(self) -> tuple[int, int] | None:
        """Identify the existing electrical angle gauge when one is declared.

        :return: Augmented-Jacobian reference row and global variable column,
            or ``None`` when the problem has no explicit gauge coordinate.
        """
        ...


def solve_rms_newton_correction(
        jacobian: Csc,
        residual: Vec,
        reference_column: int | None,
        sparse_solver_backend_provider: SparseLinearSolverBackendProvider | None = None,
        linear_solver: SparseProviderLinearSolver | None = None) -> Vec:
    """Solve one RMS Newton system while fixing an explicit gauge coordinate.

    AC RMS systems can retain one global voltage-angle coordinate while exposing
    one fewer independent residual. Appending a zero-correction constraint for
    the recorded reference angle makes that Newton system square without
    discarding any physical equation or moving the accepted reference frame.

    :param jacobian: Newton Jacobian for the current residual vector.
    :param residual: Residual vector whose correction is required.
    :param reference_column: Optional Jacobian column of the fixed gauge value.
    :param sparse_solver_backend_provider: Sparse LU provider for the direct
        solves; None keeps SciPy spsolve without a resident session.
    :param linear_solver: Phase-owned resident factors, or None for the exact one-shot API.
    :return: Finite direct correction when the system is square or has one known
        gauge coordinate; otherwise the minimum-norm least-squares correction.
    """
    row_count: int = int(jacobian.shape[0])
    column_count: int = int(jacobian.shape[1])
    correction: Vec

    if row_count == column_count:
        correction = solve_sparse_system_once(jacobian, -residual, sparse_solver_backend_provider, linear_solver=linear_solver)
    else:
        has_single_reference_coordinate: bool = (
            row_count + 1 == column_count
            and reference_column is not None
            and 0 <= reference_column < column_count
        )
        jac_csc: Csc = as_csc(jacobian)
        if has_single_reference_coordinate:
            reference_row: Csc = csc_from_coo(
                1,
                column_count,
                np.zeros(1, dtype=np.int32),
                np.array([reference_column], dtype=np.int32),
                np.ones(1, dtype=np.float64),
                dtype=np.float64,
            )
            augmented_jacobian: Csc = csc_vstack_numba([jac_csc, reference_row])
            augmented_residual: Vec = np.concatenate(
                (residual, np.zeros(1, dtype=float))
            )
            # Native controller equations mix gains, per-unit network balances,
            # and time identities over several orders of magnitude. Symmetric
            # row/column equilibration keeps the reference-augmented solve from
            # losing the small time and controller residuals to pivot scaling.
            row_magnitudes: Vec = np.zeros(augmented_jacobian.shape[0], dtype=np.float64)
            np.maximum.at(row_magnitudes, augmented_jacobian.indices, np.abs(augmented_jacobian.data))
            row_magnitudes[row_magnitudes < 1.0e-14] = 1.0
            row_scaling: Vec = 1.0 / row_magnitudes
            row_scaled_jacobian: Csc = csc_diags_numba(row_scaling) @ augmented_jacobian
            column_magnitudes: Vec = np.zeros(row_scaled_jacobian.shape[1], dtype=np.float64)
            for col in range(row_scaled_jacobian.shape[1]):
                col_vals: Vec = np.abs(
                    row_scaled_jacobian.data[row_scaled_jacobian.indptr[col]:row_scaled_jacobian.indptr[col + 1]]
                )
                if col_vals.size > 0:
                    column_magnitudes[col] = float(np.max(col_vals))
            column_magnitudes[column_magnitudes < 1.0e-14] = 1.0
            column_scaling: Vec = 1.0 / column_magnitudes
            equilibrated_jacobian: Csc = row_scaled_jacobian @ csc_diags_numba(column_scaling)
            equilibrated_residual: Vec = augmented_residual * row_scaling

            equilibrated_correction: Vec = solve_sparse_system_once(
                equilibrated_jacobian,
                -equilibrated_residual,
                sparse_solver_backend_provider,
                linear_solver=linear_solver)
            if linear_solver is not None:
                linear_solver._last_gauge_scales = (row_scaling, column_scaling)
            correction = column_scaling * equilibrated_correction
        else:
            # Rectangular imported controller systems can mix very small
            # machine constraints with high-gain controller equations. LSQR's
            # default tolerances can stop before the Newton correction satisfies
            # those constraints, stalling otherwise consistent initialization.
            # Row scaling preserves the exact solution set and the minimum-norm
            # choice for underdetermined systems; do not move fixed state values.
            row_magnitudes = np.zeros(jac_csc.shape[0], dtype=np.float64)
            np.maximum.at(row_magnitudes, jac_csc.indices, np.abs(jac_csc.data))
            row_magnitudes[row_magnitudes < 1.0e-14] = 1.0
            row_scaling = 1.0 / row_magnitudes
            correction = csc_lsqr(
                csc_diags_numba(row_scaling) @ jac_csc,
                -residual * row_scaling,
                tol=1.0e-12,
                max_iter=max(1000, 10 * min(row_count, column_count)),
            )

    return correction


def project_initial_algebraic_state(
        problem: RmsInitializationProblem,
        initial_values: Vec,
        differential_values: Vec,
        tolerance: float,
        max_iter: int,
        sparse_solver_backend_provider: SparseLinearSolverBackendProvider | None = None) -> Tuple[Vec, bool, float]:
    """Project an RMS initial vector onto its algebraic constraint manifold.

    Explicit ``inc(...)`` equations seed controller states, while the remaining
    algebraic variables still need a zero-time network solve. Performing that
    solve before the first accepted sample prevents an artificial algebraic
    jump from entering derivative history on the second integration step.

    :param problem: Compiled RMS problem that owns the algebraic residual.
    :param initial_values: Explicitly seeded state and algebraic vector.
    :param differential_values: Initial differential-variable values.
    :param tolerance: Required infinity norm of the algebraic residual.
    :param max_iter: Maximum Newton projection iterations.
    :param sparse_solver_backend_provider: Optional resolved LU provider; inherit the matching problem binding before the existing SuperLU default.
    :return: Projected vector, convergence flag, and final residual norm.
    """
    projected_values: Vec = initial_values.copy()
    algebraic_offset: int = problem.get_states_number()
    residual: Vec = problem.rhs_algebraic(projected_values, differential_values)

    if residual.size == 0:
        return projected_values, True, 0.0
    else:
        pass

    # Direct helpers inherit selection, while every phase owns separate factors.
    if sparse_solver_backend_provider is None:
        sparse_solver_backend_provider = problem.get_sparse_solver_backend_provider()
    else:
        pass
    projection_provider: SparseLinearSolverBackendProvider = (
        CluNumbaSparseBackendProvider() if sparse_solver_backend_provider is None
        else sparse_solver_backend_provider)
    linear_solver: SparseProviderLinearSolver = SparseProviderLinearSolver(projection_provider)
    residual_inf: float = float(np.linalg.norm(residual, np.inf))
    iteration: int = 0

    while residual_inf > tolerance and iteration < max_iter:
        jacobian: Csc = as_csc(problem.get_j22(
            projected_values,
            differential_values,
            1.0,
        ))
        reference_indices: tuple[int, int] | None = (
            problem.get_small_signal_reference_indices()
        )
        algebraic_reference_column: int | None
        if reference_indices is not None:
            algebraic_reference_column = reference_indices[1] - algebraic_offset
        else:
            algebraic_reference_column = None
        delta: Vec = solve_rms_newton_correction(
            jacobian=jacobian,
            residual=residual,
            reference_column=algebraic_reference_column,
            sparse_solver_backend_provider=projection_provider, linear_solver=linear_solver)

        if np.all(np.isfinite(delta)):
            pass
        else:
            delta = csc_lsqr(jacobian, -residual)

        if np.all(np.isfinite(delta)):
            pass
        else:
            return projected_values, False, residual_inf

        step_scale: float = 1.0
        accepted: bool = False
        while step_scale >= 1.0e-4 and not accepted:
            trial_values: Vec = projected_values.copy()
            trial_values[algebraic_offset:] += step_scale * delta
            trial_residual: Vec = problem.rhs_algebraic(
                trial_values,
                differential_values,
            )
            trial_residual_inf: float = float(
                np.linalg.norm(trial_residual, np.inf)
            )
            if np.isfinite(trial_residual_inf) and trial_residual_inf < residual_inf:
                projected_values = trial_values
                residual = trial_residual
                residual_inf = trial_residual_inf
                accepted = True
            else:
                step_scale *= 0.5

        if accepted:
            iteration += 1
        else:
            return projected_values, False, residual_inf

    converged: bool = bool(np.isfinite(residual_inf) and residual_inf <= tolerance)
    return projected_values, converged, residual_inf


def _build_state_equation_lookup(problem: Any) -> Dict[int, Expr]:
    """Map each RMS state UID to its differential right-hand side."""
    return {
        state_var.uid: state_eq
        for state_var, state_eq in zip(problem.state_vars, problem.state_eqs)
    }


def _collect_fixed_pf_bus_voltage_uids(problem: RmsInitializationProblem) -> Set[int]:
    """Select declared algebraic voltage coordinates without freezing nodal power.

    :param problem: Native problem that owns canonical bus models and PF seeds.
    :return: Algebraic bus-voltage UIDs eligible for the existing fixed-PF option.
    """
    fixed_uids: Set[int] = set()
    grid: MultiCircuit | None = problem.grid
    bus: Bus
    bus_model: Block | None
    bus_var: Var
    voltage_references: tuple[VarPowerFlowReferenceType, ...] = (
        VarPowerFlowReferenceType.Vm, VarPowerFlowReferenceType.Va,
        VarPowerFlowReferenceType.Vr, VarPowerFlowReferenceType.Vi,
        VarPowerFlowReferenceType.Vdc,
    )
    if grid is None:
        pass
    else:
        for bus in grid.buses:
            bus_model = bus.rms_model
            if bus_model is None:
                pass
            else:
                for bus_var in bus_model.algebraic_vars:
                    # A capacitive DC bus owns algebraic P, which must remain solvable.
                    if bus_var.ref in voltage_references:
                        fixed_uids.add(bus_var.uid)
                    else:
                        pass
    return fixed_uids


def _collect_initialization_problem(
        problem: Any,
        fix_pf_bus_voltages: bool,
) -> Tuple[List[Var], List[Expr], np.ndarray] | None:
    """Collect unresolved states, free algebraics, and consistency residuals."""
    state_eq_lookup = _build_state_equation_lookup(problem)
    init_eq_lookup: Dict[Var, Expr] = problem.sys_block.init_eqs
    state_unknown_vars: List[Var] = []
    state_residual_eqs: List[Expr] = []
    state_equilibrium_flags: List[float] = []

    for state_var in problem.state_vars:
        if state_var.uid in problem.init_guess:
            continue
        state_unknown_vars.append(state_var)
        if state_var in init_eq_lookup:
            state_residual_eqs.append(state_var - init_eq_lookup[state_var])
            state_equilibrium_flags.append(0.0)
        elif state_var.uid in state_eq_lookup:
            state_residual_eqs.append(state_eq_lookup[state_var.uid])
            state_equilibrium_flags.append(1.0)
        else:
            state_residual_eqs.append(state_var)
            state_equilibrium_flags.append(0.0)

    algebraic_vars: List[Var] = list(problem.algebraic_vars)
    algebraic_eqs: List[Expr] = list(problem.algebraic_eqs)
    fixed_uids = (
        _collect_fixed_pf_bus_voltage_uids(problem)
        if fix_pf_bus_voltages
        else set()
    )
    algebraic_unknown_vars = [
        var for var in algebraic_vars if var.uid not in fixed_uids
    ]

    # Fixed seeded states can already anchor the physical voltage frame.
    # Keep every original power balance row in the reduced initialization system.
    unknown_vars = state_unknown_vars + algebraic_unknown_vars
    residual_eqs = state_residual_eqs + algebraic_eqs
    state_equilibrium_mask = np.asarray(
        state_equilibrium_flags + [0.0] * len(algebraic_unknown_vars),
        dtype=np.float64,
    )
    if not unknown_vars:
        return None
    return unknown_vars, residual_eqs, state_equilibrium_mask


def _build_constant_param_array(problem: Any) -> np.ndarray:
    """Build the constant-parameter vector used by compiled RMS expressions."""
    return np.asarray(
        [float(item.value) for item in problem.get_parameters_values()],
        dtype=np.float64,
    )


def _extract_unknown_vector(
        problem: Any,
        unknown_vars: List[Var],
        x: np.ndarray,
) -> np.ndarray:
    """Extract reduced unknown values from the complete RMS variable vector."""
    return np.asarray(
        [float(x[problem.uid2idx_vars[var.uid]]) for var in unknown_vars],
        dtype=np.float64,
    )


def _scatter_unknown_vector(
        problem: Any,
        unknown_vars: List[Var],
        x: np.ndarray,
        reduced_x: np.ndarray,
) -> None:
    """Scatter reduced unknown values into the complete RMS variable vector."""
    for idx, var in enumerate(unknown_vars):
        x[problem.uid2idx_vars[var.uid]] = float(reduced_x[idx])


# Largest reduced system for which the dense hybr root fallback is allowed (a 128 MB float64 Jacobian).
DENSE_ROOT_MAX_UNKNOWNS: int = 4096


def _max_abs_value(values: np.ndarray) -> float:
    """Return a dense vector's infinity norm."""
    return 0.0 if values.size == 0 else float(np.max(np.abs(values)))


def _solve_square_linear_system(
        matrix: Csc,
        rhs: np.ndarray,
        linear_solver: SparseProviderLinearSolver | None = None) -> np.ndarray:
    """Solve current coefficients without changing the established dense threshold.

    :param matrix: Square real reduced Jacobian.
    :param rhs: Current scaled right-hand side.
    :param linear_solver: This initialization's resident sparse phase, if supplied.
    :return: Dense/direct correction or the existing LSQR singular recovery.
    """
    if matrix.shape[0] <= 48:
        try:
            return np.linalg.solve(matrix.toarray(), rhs)
        except np.linalg.LinAlgError:
            return np.linalg.lstsq(matrix.toarray(), rhs, rcond=None)[0]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            return solve_sparse_system_once(matrix, rhs, None, linear_solver)
    except Exception:
        return np.asarray(csc_lsqr(matrix, rhs), dtype=np.float64)


def _solve_equilibrated_linear_system(
        matrix: Csc,
        rhs: np.ndarray,
        linear_solver: SparseProviderLinearSolver | None = None) -> np.ndarray:
    """Retain L2 row/column scaling around the same initialization's LU session.

    :param matrix: Original reduced square coefficients.
    :param rhs: Original reduced right-hand side.
    :param linear_solver: Resident sparse phase, without changing dense fallback.
    :return: Correction descaled into the original reduced coordinates.
    """
    mat: Csc = as_csc(matrix)
    row_sq: Vec = np.bincount(mat.indices, weights=mat.data * mat.data, minlength=mat.shape[0])
    row_scale = np.maximum(np.sqrt(row_sq), 1.0e-12)
    row_scaled: Csc = csc_diags_numba(1.0 / row_scale) @ mat
    col_sq: Vec = np.zeros(row_scaled.shape[1], dtype=np.float64)
    for col in range(row_scaled.shape[1]):
        col_vals: Vec = row_scaled.data[row_scaled.indptr[col]:row_scaled.indptr[col + 1]]
        col_sq[col] = float(np.sum(col_vals * col_vals))
    column_scale = np.maximum(np.sqrt(col_sq), 1.0e-12)
    equilibrated: Csc = row_scaled @ csc_diags_numba(1.0 / column_scale)
    scaled_step: np.ndarray = _solve_square_linear_system(equilibrated, rhs / row_scale, linear_solver=linear_solver)
    return scaled_step / column_scale


def _solve_initialization_problem(
        problem: Any,
        unknown_vars: List[Var],
        residual_eqs: List[Expr],
        state_equilibrium_mask: np.ndarray,
        x: np.ndarray,
        dx: np.ndarray,
        runtime_params: np.ndarray,
        constant_params: np.ndarray,
        linear_solver: SparseProviderLinearSolver | None = None,
        ptc_linear_solver: SparseProviderLinearSolver | None = None,
        logger: Logger | None = None) -> bool:
    """Compile and solve the RMS consistency equations.

    The residual and Jacobian are evaluated a few dozen times at most, so they are built without numba, whose
    compile time dominates at system size.

    :param linear_solver: Optional sparse LU session for the Newton corrections; None resolves one from the options.
    :param ptc_linear_solver: Optional sparse LU session for the pseudo-transient corrections, whose pattern differs
        from the Newton one; None resolves one from the options.
    :param logger: Optional caller-owned diagnostics; receives one warning when the dense root fallback is skipped.
    """
    if linear_solver is None:
        # Direct helper callers receive the same option policy as the public entry.
        linear_solver = SparseProviderLinearSolver(
            resolve_sparse_lu_provider(problem.options.sparse_solver, None))
    else:
        pass
    if ptc_linear_solver is None:
        ptc_linear_solver = SparseProviderLinearSolver(
            resolve_sparse_lu_provider(problem.options.sparse_solver, None))
    else:
        pass
    residual_fn = SymbolicVector(
        eqs=residual_eqs,
        compiler_names_dict=problem.get_compiler_names_dict(),
        alias_names_dict=problem.get_alias_names_dict(),
        VARS_NAME=problem.VARS_NAME,
        DIFF_NAME=problem.DIFF_NAME,
        EVENT_PARAMS_NAME=problem.VARIABLE_PARAMS_NAME,
        PARAMS_NAME=problem.CONSTANT_PARAMS_NAME,
        use_jit=False,
    )
    jacobian_fn = SymbolicJacobian(
        eqs=residual_eqs,
        variables=unknown_vars,
        compiler_names_dict=problem.get_compiler_names_dict(),
        alias_names_dict=problem.get_alias_names_dict(),
        VARS_NAME=problem.VARS_NAME,
        DIFF_NAME=problem.DIFF_NAME,
        EVENT_PARAMS_NAME=problem.VARIABLE_PARAMS_NAME,
        PARAMS_NAME=problem.CONSTANT_PARAMS_NAME,
        use_jit=False,
    )
    reduced_x = _extract_unknown_vector(problem, unknown_vars, x)
    seed_reduced_x = reduced_x.copy()
    max_iter = max(1, int(problem.options.max_iter))
    tol: float = float(problem.options.tolerance)
    optimizer_tolerance: float = max(min(tol * 0.01, 1.0e-12), 10.0 * np.finfo(np.float64).eps)
    dense_root_skip_reported: bool = False

    # Use inexpensive damped Newton while the system is square.
    if len(residual_eqs) == len(unknown_vars):
        for _ in range(max_iter):
            current_residual = _eval_init_residual(
                reduced_x, problem, unknown_vars, x, dx, runtime_params, constant_params, residual_fn,
            )
            residual_norm = _max_abs_value(current_residual)
            if np.all(np.isfinite(reduced_x)) and np.all(np.isfinite(current_residual)) and residual_norm <= tol:
                return True
            else:
                pass
            delta = _solve_square_linear_system(
                _eval_init_jacobian(
                    reduced_x, problem, unknown_vars, x, dx, runtime_params, constant_params, residual_fn, jacobian_fn,
                ),
                -current_residual,
                linear_solver=linear_solver)
            if not np.all(np.isfinite(delta)):
                break
            alpha = 1.0
            accepted = False
            while alpha >= 1.0e-4:
                trial_x = reduced_x + alpha * delta
                trial_res: np.ndarray = _eval_init_residual(
                    trial_x, problem, unknown_vars, x, dx, runtime_params, constant_params, residual_fn,
                )
                if _max_abs_value(trial_res) < residual_norm:
                    reduced_x = trial_x
                    accepted = True
                    break
                alpha *= 0.5
            if not accepted:
                break

    converged, final_values, dense_root_skip_reported = _finish_consistent_init(
        problem=problem,
        unknown_vars=unknown_vars,
        x=x,
        dx=dx,
        runtime_params=runtime_params,
        constant_params=constant_params,
        residual_fn=residual_fn,
        jacobian_fn=jacobian_fn,
        start_values=reduced_x,
        optimizer_tolerance=optimizer_tolerance,
        max_iter=max_iter,
        tol=tol,
        logger=logger,
        dense_root_skip_reported=dense_root_skip_reported,
    )
    if converged:
        return True
    if (problem.options.initialization_method == RmsInitializationMethod.Auto
            and len(residual_eqs) == len(unknown_vars)
            and np.any(state_equilibrium_mask > 0.5)):
        # Direct PTC uses F=[-f,g]. Only state rows sourced from equilibrium
        # equations receive the sign change and residual-scaled pseudo mass.
        row_sign = 1.0 - 2.0 * state_equilibrium_mask
        reduced_x = seed_reduced_x.copy()
        dtau = 1.0
        dtau_min = 1.0e-8
        dtau_max = 1.0e6
        for _ in range(max_iter * 4):
            steady_residual = _eval_init_residual(
                reduced_x, problem, unknown_vars, x, dx, runtime_params, constant_params, residual_fn,
            )
            ptc_residual = row_sign * steady_residual
            residual_norm = _max_abs_value(ptc_residual)
            if residual_norm <= tol:
                return True

            ptc_jacobian = csc_diags_numba(row_sign) @ _eval_init_jacobian(
                reduced_x, problem, unknown_vars, x, dx, runtime_params, constant_params, residual_fn, jacobian_fn,
            )
            mass_diagonal = (
                state_equilibrium_mask * (0.01 + np.abs(ptc_residual)) / dtau
            )
            linear_matrix = ptc_jacobian + csc_diags_numba(mass_diagonal)
            delta = _solve_equilibrated_linear_system(
                linear_matrix,
                -ptc_residual,
                linear_solver=ptc_linear_solver)
            if not np.all(np.isfinite(delta)):
                dtau = max(dtau_min, 0.5 * dtau)
                continue

            best_values: np.ndarray | None = None
            best_norm = np.inf
            for scale in (1.0, 0.5, 0.25, 0.125):
                trial_values = reduced_x + scale * delta
                trial_res_ptc: np.ndarray = _eval_init_residual(
                    trial_values, problem, unknown_vars, x, dx, runtime_params, constant_params, residual_fn,
                )
                trial_norm = _max_abs_value(row_sign * trial_res_ptc)
                if np.isfinite(trial_norm) and trial_norm < best_norm:
                    best_values = trial_values
                    best_norm = trial_norm
            if best_values is None:
                dtau = max(dtau_min, 0.5 * dtau)
                continue

            beta = float(np.clip(
                max(residual_norm, 1.0e-30) / max(best_norm, 1.0e-30),
                0.5,
                5.0,
            ))
            reduced_x = best_values
            dtau = float(np.clip(dtau * beta, dtau_min, dtau_max))

        converged, final_values, dense_root_skip_reported = _finish_consistent_init(
            problem=problem,
            unknown_vars=unknown_vars,
            x=x,
            dx=dx,
            runtime_params=runtime_params,
            constant_params=constant_params,
            residual_fn=residual_fn,
            jacobian_fn=jacobian_fn,
            start_values=reduced_x,
            optimizer_tolerance=optimizer_tolerance,
            max_iter=max_iter,
            tol=tol,
            logger=logger,
            dense_root_skip_reported=dense_root_skip_reported,
        )
        if converged:
            return True
    return False


def _eval_init_residual(
    values: np.ndarray,
    problem: RmsInitializationProblem,
    unknown_vars: list[Any],
    x: np.ndarray,
    dx: np.ndarray,
    runtime_params: np.ndarray,
    constant_params: np.ndarray,
    residual_fn: SymbolicVector,
    jacobian_fn: SymbolicJacobian | None = None,
) -> np.ndarray:
    """Scatter unknowns and evaluate the initialization residual vector.

    :param values: Candidate unknown vector.
    :param problem: RMS initialization problem instance.
    :param unknown_vars: Ordered list of unknown variables.
    :param x: Full variable buffer.
    :param dx: Derivative buffer.
    :param runtime_params: Runtime parameter vector.
    :param constant_params: Constant parameter vector.
    :param residual_fn: Compiled residual evaluator.
    :param jacobian_fn: Optional unused Jacobian evaluator for shared scipy args.
    :return: Residual vector copy.
    """
    _unused: SymbolicJacobian | None = jacobian_fn
    _scatter_unknown_vector(problem, unknown_vars, x, values)
    return residual_fn(x, dx, runtime_params, constant_params).copy()


def _eval_init_jacobian(
    values: np.ndarray,
    problem: RmsInitializationProblem,
    unknown_vars: list[Any],
    x: np.ndarray,
    dx: np.ndarray,
    runtime_params: np.ndarray,
    constant_params: np.ndarray,
    residual_fn: SymbolicVector,
    jacobian_fn: SymbolicJacobian,
) -> Csc:
    """Scatter unknowns and evaluate the sparse initialization Jacobian.

    :param values: Candidate unknown vector.
    :param problem: RMS initialization problem instance.
    :param unknown_vars: Ordered list of unknown variables.
    :param x: Full variable buffer.
    :param dx: Derivative buffer.
    :param runtime_params: Runtime parameter vector.
    :param constant_params: Constant parameter vector.
    :param residual_fn: Compiled residual evaluator.
    :param jacobian_fn: Compiled Jacobian evaluator.
    :return: Sparse CSC Jacobian matrix.
    """
    _eval_init_residual(values, problem, unknown_vars, x, dx, runtime_params, constant_params, residual_fn)
    return as_csc(jacobian_fn(x, dx, runtime_params, constant_params, 1.0)).copy()


def _eval_init_dense_jacobian(
    values: np.ndarray,
    problem: RmsInitializationProblem,
    unknown_vars: list[Any],
    x: np.ndarray,
    dx: np.ndarray,
    runtime_params: np.ndarray,
    constant_params: np.ndarray,
    residual_fn: SymbolicVector,
    jacobian_fn: SymbolicJacobian,
) -> np.ndarray:
    """Evaluate the dense initialization Jacobian for root polishing.

    :param values: Candidate unknown vector.
    :param problem: RMS initialization problem instance.
    :param unknown_vars: Ordered list of unknown variables.
    :param x: Full variable buffer.
    :param dx: Derivative buffer.
    :param runtime_params: Runtime parameter vector.
    :param constant_params: Constant parameter vector.
    :param residual_fn: Compiled residual evaluator.
    :param jacobian_fn: Compiled Jacobian evaluator.
    :return: Dense Jacobian matrix.
    """
    return _eval_init_jacobian(
        values, problem, unknown_vars, x, dx, runtime_params, constant_params, residual_fn, jacobian_fn,
    ).toarray()


def _finish_consistent_init(
    problem: RmsInitializationProblem,
    unknown_vars: list[Any],
    x: np.ndarray,
    dx: np.ndarray,
    runtime_params: np.ndarray,
    constant_params: np.ndarray,
    residual_fn: SymbolicVector,
    jacobian_fn: SymbolicJacobian,
    start_values: np.ndarray,
    optimizer_tolerance: float,
    max_iter: int,
    tol: float,
    logger: Logger | None,
    dense_root_skip_reported: bool = False,
) -> Tuple[bool, np.ndarray, bool]:
    """Run sparse least-squares and optional dense root polishing on the initialization residual.

    :param problem: RMS initialization problem instance.
    :param unknown_vars: Ordered list of unknown variables.
    :param x: Full variable buffer.
    :param dx: Derivative buffer.
    :param runtime_params: Runtime parameter vector.
    :param constant_params: Constant parameter vector.
    :param residual_fn: Compiled residual evaluator.
    :param jacobian_fn: Compiled Jacobian evaluator.
    :param start_values: Starting unknown vector.
    :param optimizer_tolerance: Optimizer stopping tolerance.
    :param max_iter: Maximum iteration budget multiplier.
    :param tol: Acceptance residual tolerance.
    :param logger: Optional logger for diagnostics.
    :param dense_root_skip_reported: Whether the dense root skip warning was already logged.
    :return: Tuple of convergence flag, final unknown vector, and updated skip-report flag.
    """
    res_args: tuple[Any, ...] = (problem, unknown_vars, x, dx, runtime_params, constant_params, residual_fn)
    jac_args: tuple[Any, ...] = (problem, unknown_vars, x, dx, runtime_params, constant_params, residual_fn, jacobian_fn)
    start_residual: np.ndarray = _eval_init_residual(start_values, *res_args)
    if np.all(np.isfinite(start_values)) and np.all(np.isfinite(start_residual)):
        pass
    else:
        return False, start_values, dense_root_skip_reported
    try:
        least_squares_result = spo.least_squares(
            fun=_eval_init_residual,
            x0=start_values,
            jac=_eval_init_dense_jacobian,
            args=jac_args,
            x_scale="jac",
            ftol=optimizer_tolerance,
            xtol=optimizer_tolerance,
            gtol=optimizer_tolerance,
            max_nfev=max_iter * 50,
        )
    except IndexError:
        # Installed sparse TRF has a one-variable subspace edge; fail without installing a trial.
        if start_values.size == 1:
            return False, start_values, dense_root_skip_reported
        else:
            raise
    final_values: np.ndarray = least_squares_result.x
    final_residual: np.ndarray = _eval_init_residual(final_values, *res_args)
    # The hybr fallback works on a dense Jacobian; above the limit it would need gigabytes (about 9 GB at
    # 33 850 unknowns), so the candidate is left to the acceptance check unconverged instead.
    if (len(final_residual) == len(final_values)
            and len(final_values) > DENSE_ROOT_MAX_UNKNOWNS
            and _max_abs_value(final_residual) > tol):
        if logger is not None and not dense_root_skip_reported:
            logger.add_warning(
                msg="RMS consistent initialization: dense root fallback skipped above DENSE_ROOT_MAX_UNKNOWNS.",
                device_class="RMS",
                device_property="initialization",
                value=len(final_values),
                expected_value=f"Unknowns <= {DENSE_ROOT_MAX_UNKNOWNS}",
            )
        else:
            pass
        dense_root_skip_reported = True
    elif (len(final_residual) == len(final_values)
          and _max_abs_value(final_residual) > tol):
        root_result = spo.root(
            fun=_eval_init_residual,
            x0=final_values,
            jac=_eval_init_dense_jacobian,
            args=jac_args,
            method="hybr",
            options={
                "xtol": min(tol * 0.01, 1.0e-12),
                "maxfev": max_iter * 50,
            },
        )
        if np.all(np.isfinite(root_result.x)):
            final_values = root_result.x
            final_residual = _eval_init_residual(final_values, *res_args)
    converged: bool = bool(
        np.all(np.isfinite(final_values))
        and np.all(np.isfinite(final_residual))
        and _max_abs_value(final_residual) <= tol
    )
    return converged, final_values, dense_root_skip_reported


def _apply_solution(problem: Any, x: np.ndarray) -> None:
    """Persist the complete solved RMS vector into the initial-guess map."""
    for var in list(problem.state_vars) + list(problem.algebraic_vars):
        problem.init_guess[var.uid] = float(x[problem.uid2idx_vars[var.uid]])


def run_rms_consistent_initialization(
        problem: RmsInitializationProblem,
        options: RmsOptions,
        logger: Logger | None = None,
        sparse_solver_backend_provider: SparseLinearSolverBackendProvider | None = None) -> bool:
    """Accept RMS consistency only against the original finite prepared snapshot.

    Seeded differential coordinates remain fixed. Missing-state equations retain
    the existing reduced initialization target; this is not a universal f=0 claim.
    The gauge-conditioned solve cannot replace acceptance of original nodal rows.

    :param problem: Assembled native problem after its startup parameter replay.
    :param options: Selected ConsistentNewton/Auto/PTC mode and required tolerance.
        PTC retains its existing PF anchors and finite seeded states.
    :param logger: Optional caller-owned diagnostics for rejected initialization.
    :param sparse_solver_backend_provider: Optional explicit provider; inherit a matching problem binding before resolving unavailable selection and logging.
    :return: True for a finite accepted candidate; False for Auto failure without writeback.
    :raises RuntimeError: If strict consistency or initial finiteness fails.
    :raises ValueError: If the selected method is unsupported.
    """
    resolved_provider: SparseLinearSolverBackendProvider | None = sparse_solver_backend_provider
    if resolved_provider is None:
        resolved_provider = problem.get_sparse_solver_backend_provider(options.sparse_solver)
    else:
        pass
    if resolved_provider is None:
        resolved_provider = resolve_sparse_lu_provider(options.sparse_solver, logger)
    else:
        pass
    # Newton and pseudo-transient corrections have different patterns, so each keeps its own factors.
    linear_solver: SparseProviderLinearSolver = SparseProviderLinearSolver(resolved_provider)
    ptc_linear_solver: SparseProviderLinearSolver = SparseProviderLinearSolver(resolved_provider)
    if options.initialization_method not in (
            RmsInitializationMethod.ConsistentNewton, RmsInitializationMethod.Auto,
            RmsInitializationMethod.PseudoTransient):
        raise ValueError("run_rms_consistent_initialization requires ConsistentNewton, Auto or PseudoTransient")
    else:
        pass

    if np.isfinite(options.tolerance) and options.tolerance > 0.0:
        pass
    else:
        raise ValueError("RMS consistent initialization requires a finite positive tolerance")

    # Isolate numerical working arrays without replaying any parameter expression.
    x: np.ndarray = problem.get_x0().copy()
    dx: np.ndarray = problem.get_dx0().copy()
    runtime_params: np.ndarray = problem.get_eventparams0().copy()
    constant_params: np.ndarray = _build_constant_param_array(problem)
    finite_snapshot: bool = bool(
        np.all(np.isfinite(x)) and np.all(np.isfinite(dx))
        and np.all(np.isfinite(runtime_params)) and np.all(np.isfinite(constant_params)))
    if finite_snapshot:
        pass
    elif options.initialization_method == RmsInitializationMethod.Auto:
        return False
    else:
        raise RuntimeError("RMS consistent initialization requires finite initial values")

    # PTC already freezes PF anchors while solving device copies. Global
    # acceptance must preserve those anchors and seeded differential states;
    # the existing collector still owns which algebraic coordinates are voltage.
    fix_pf_bus_voltages: bool = (
        options.initialization_method == RmsInitializationMethod.PseudoTransient
        or bool(options.init_fix_pf_bus_voltages))
    payload: Tuple[List[Var], List[Expr], np.ndarray] | None = _collect_initialization_problem(
        problem=problem, fix_pf_bus_voltages=fix_pf_bus_voltages)
    converged: bool
    if payload is None:
        converged = True
    else:
        unknown_vars: List[Var]
        residual_eqs: List[Expr]
        unknown_vars, residual_eqs, state_equilibrium_mask = payload
        converged = _solve_initialization_problem(
            problem=problem, unknown_vars=unknown_vars, residual_eqs=residual_eqs,
            state_equilibrium_mask=state_equilibrium_mask, x=x, dx=dx, runtime_params=runtime_params, constant_params=constant_params,
            linear_solver=linear_solver, ptc_linear_solver=ptc_linear_solver, logger=logger)

    # The caller has prepared this exact runtime snapshot and assembled full-g evaluator.
    # Reuse its original rows after the gauge-conditioned solve; do not compile a second copy.
    original_residual: np.ndarray = problem.rhs_algebraic(x, dx).copy()
    original_residual_norm: float = _max_abs_value(original_residual)
    accepted: bool = bool(
        converged and np.all(np.isfinite(x)) and np.all(np.isfinite(original_residual))
        and original_residual_norm <= options.tolerance)
    exc_ac3a_outside_bounds: bool = False
    if accepted:
        # The AC3A field and amplifier stops are operating-point constraints.
        # Check the solved candidate before it replaces the prepared snapshot.
        exc_ac3a_blocks: List[Block] = list()
        for runtime_block in problem.sys_block.get_all_blocks():
            if runtime_block.name.startswith('ExcAC3A_'):
                exc_ac3a_blocks.append(runtime_block)
            else:
                pass
        if len(exc_ac3a_blocks) > 0:
            bound_values: Dict[int, float] = dict()
            for variable_collection in (problem.state_vars, problem.algebraic_vars):
                for variable in variable_collection:
                    variable_index: int | None = problem.uid2idx_vars.get(variable.uid, None)
                    if variable_index is not None:
                        bound_values[variable.uid] = float(x[variable_index])
                    else:
                        pass
            for parameter_uid, parameter_index in problem.uid2idx_event_params.items():
                bound_values[parameter_uid] = float(runtime_params[parameter_index])
            for runtime_block in exc_ac3a_blocks:
                for parameter_variable, parameter_value in runtime_block.event_dict.items():
                    if isinstance(parameter_value, Const) and isinstance(parameter_value.value, (int, float)):
                        bound_values[parameter_variable.uid] = float(parameter_value.value)
                    else:
                        pass
                for parameter_variable, parameter_value in runtime_block.parameters.items():
                    if isinstance(parameter_value, Const) and isinstance(parameter_value.value, (int, float)):
                        bound_values[parameter_variable.uid] = float(parameter_value.value)
                    else:
                        pass
                for inequality in runtime_block.inequalities:
                    lhs_expression: Expr = inequality.lhs
                    rhs_expression: Expr | float = inequality.rhs
                    rhs_dependencies: List[Var] = (
                        rhs_expression.get_vars() if isinstance(rhs_expression, Expr) else list()
                    )
                    if (
                            all(variable.uid in bound_values for variable in lhs_expression.get_vars())
                            and all(variable.uid in bound_values for variable in rhs_dependencies)
                    ):
                        lhs_value: float = float(lhs_expression.eval_uid(bound_values))
                        rhs_value: float = (
                            float(rhs_expression.eval_uid(bound_values))
                            if isinstance(rhs_expression, Expr) else float(rhs_expression)
                        )
                        if not np.isfinite(lhs_value) or not np.isfinite(rhs_value):
                            exc_ac3a_outside_bounds = True
                        elif inequality.op is CmpOp.LE:
                            exc_ac3a_outside_bounds = (
                                exc_ac3a_outside_bounds or lhs_value > rhs_value + options.tolerance
                            )
                        elif inequality.op is CmpOp.GE:
                            exc_ac3a_outside_bounds = (
                                exc_ac3a_outside_bounds or lhs_value < rhs_value - options.tolerance
                            )
                        else:
                            pass
                    else:
                        exc_ac3a_outside_bounds = True
        else:
            pass
        if exc_ac3a_outside_bounds:
            accepted = False
        else:
            pass
    else:
        pass
    if accepted:
        _apply_solution(problem, x)
        return True
    elif options.initialization_method == RmsInitializationMethod.Auto:
        # Keep the prepared state on rejection; report the retained upstream diagnostic.
        if logger is None:
            pass
        else:
            logger.add_warning(
                msg=("RMS consistent initialization did not converge; "
                     "Auto mode is continuing with the prepared initialization state."),
                device_class="RMS",
                device_property="initialization",
                value=options.initialization_method,
                expected_value=f"Residual <= {options.tolerance:g}",
            )
        return False
    else:
        error_message: str = (
            "ExcAC3A operating bounds reject the initialized candidate."
            if exc_ac3a_outside_bounds else
            "RMS consistent Newton initialization did not converge; simulation construction is stopping."
        )
        if logger is None:
            pass
        else:
            logger.add_error(
                msg=error_message,
                device_class="RMS",
                device_property="initialization",
                value=options.initialization_method,
                expected_value=f"Residual <= {options.tolerance:g}",
            )
        raise RuntimeError(error_message)
