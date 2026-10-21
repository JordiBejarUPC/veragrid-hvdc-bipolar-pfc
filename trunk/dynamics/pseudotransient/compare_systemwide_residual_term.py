#!/usr/bin/env python3
"""Compare system-wide pseudo-transient iterations on a two-bus RMS grid.

The comparison starts both methods from the same power-flow/explicit seed:

1. Direct pseudo-transient continuation (Coffey/Kelley/Keyes):
       (J(z) + D/dtau) step = -F(z)
2. Backward-Euler residual variant:
       (J(z) + D/dtau) step = -[F(z) + D(z-z_prev)/dtau]
3. Direct pseudo-transient continuation with safeguarded SER step control.

Run from the repository root, for example:

    python trunk/dynamics/pseudotransient/compare_systemwide_residual_term.py
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
import scipy.optimize as spo
import scipy.sparse as sp


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY_ROOT))
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

import VeraGridEngine.api as gce
from VeraGridEngine.Simulations.Rms.initialization_rms import (
    _build_constant_param_array,
    _collect_initialization_problem,
    _extract_unknown_vector,
    _scatter_unknown_vector,
    _solve_square_linear_system,
)
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Utils.Symbolic.compiled_functions import SymbolicJacobian, SymbolicVector
from VeraGridEngine.enumerations import RmsInitializationMethod
from trunk.dynamics.model_validation.rms_consistent_newton_two_bus import build_grid


@dataclass
class IterationResult:
    """Result and diagnostics for one pseudo-transient formulation."""

    name: str
    converged: bool
    iterations: int
    initial_steady_norm: float
    final_steady_norm: float
    final_iteration_norm: float
    rejected_steps: int
    history: list[tuple[int, float, float, float, float]]
    solution: np.ndarray


def infinity_norm(values: np.ndarray) -> float:
    """Return the infinity norm of a dense vector."""
    return 0.0 if values.size == 0 else float(np.linalg.norm(values, np.inf))


def build_problem(
        removed_init_names: set[str],
) -> tuple[RmsProblemDae, dict[int, float]]:
    """Build the common grid, then unseed selected states after explicit init."""
    grid, _ = build_grid(removed_init_names=set())
    power_flow = gce.power_flow(
        grid,
        options=gce.PowerFlowOptions(
            solver_type=gce.SolverType.NR,
            retry_with_other_methods=False,
            verbose=0,
            tolerance=1.0e-8,
            max_iter=25,
            control_q=False,
            distributed_slack=False,
        ),
    )
    if not bool(power_flow.converged):
        raise RuntimeError("The two-bus power flow did not converge")
    problem = RmsProblemDae(
        grid=grid,
        options=gce.RmsOptions(
            tolerance=1.0e-9,
            max_iter=100,
            initialization_method=RmsInitializationMethod.Explicit,
        ),
        pf_results=power_flow,
    )
    removed: list[str] = []
    state_seed_values: dict[int, float] = {}
    for state_var in problem.state_vars:
        if state_var.name not in removed_init_names:
            continue
        state_seed_values[state_var.uid] = float(problem.init_guess[state_var.uid])
        problem.init_guess.pop(state_var.uid, None)
        matching_init_var = next(
            (
                init_var for init_var in problem.sys_block.init_eqs
                if init_var.uid == state_var.uid
            ),
            None,
        )
        if matching_init_var is not None:
            del problem.sys_block.init_eqs[matching_init_var]
        removed.append(state_var.name)
    print(f"States unseeded after explicit initialization: {removed or 'none'}")
    return problem, state_seed_values


def compile_reduced_problem(
        problem: RmsProblemDae,
        state_seed_values: dict[int, float],
):
    """Compile the same reduced residual used by global consistent initialization."""
    payload = _collect_initialization_problem(problem, fix_pf_bus_voltages=False)
    if payload is None:
        raise RuntimeError("The reduced initialization problem is empty")
    unknown_vars, residual_eqs, _ = payload
    if len(unknown_vars) != len(residual_eqs):
        raise RuntimeError(
            f"Comparison requires a square problem; got "
            f"{len(residual_eqs)} equations and {len(unknown_vars)} unknowns"
        )

    residual_fn = SymbolicVector(
        eqs=residual_eqs,
        compiler_names_dict=problem.get_compiler_names_dict(),
        alias_names_dict=problem.get_alias_names_dict(),
        VARS_NAME=problem.VARS_NAME,
        DIFF_NAME=problem.DIFF_NAME,
        EVENT_PARAMS_NAME=problem.VARIABLE_PARAMS_NAME,
        PARAMS_NAME=problem.CONSTANT_PARAMS_NAME,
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
    )
    full_state_fn = SymbolicVector(
        eqs=list(problem.state_eqs),
        compiler_names_dict=problem.get_compiler_names_dict(),
        alias_names_dict=problem.get_alias_names_dict(),
        VARS_NAME=problem.VARS_NAME,
        DIFF_NAME=problem.DIFF_NAME,
        EVENT_PARAMS_NAME=problem.VARIABLE_PARAMS_NAME,
        PARAMS_NAME=problem.CONSTANT_PARAMS_NAME,
    )
    full_algebraic_fn = SymbolicVector(
        eqs=list(problem.algebraic_eqs),
        compiler_names_dict=problem.get_compiler_names_dict(),
        alias_names_dict=problem.get_alias_names_dict(),
        VARS_NAME=problem.VARS_NAME,
        DIFF_NAME=problem.DIFF_NAME,
        EVENT_PARAMS_NAME=problem.VARIABLE_PARAMS_NAME,
        PARAMS_NAME=problem.CONSTANT_PARAMS_NAME,
    )
    full_x = problem.get_x0()
    dx = problem.get_dx0()
    runtime_params = problem.get_eventparams0()
    constant_params = _build_constant_param_array(problem)
    state_uids = {var.uid for var in problem.state_vars}
    state_mask = np.asarray(
        [1.0 if var.uid in state_uids else 0.0 for var in unknown_vars],
        dtype=np.float64,
    )

    def residual(reduced_x: np.ndarray) -> np.ndarray:
        _scatter_unknown_vector(problem, unknown_vars, full_x, reduced_x)
        return residual_fn(full_x, dx, runtime_params, constant_params).copy()

    def jacobian(reduced_x: np.ndarray) -> sp.csc_matrix:
        residual(reduced_x)
        return jacobian_fn(
            full_x, dx, runtime_params, constant_params, 1.0
        ).tocsc(copy=True)

    seed = _extract_unknown_vector(problem, unknown_vars, full_x)
    for index, variable in enumerate(unknown_vars):
        if variable.uid in state_seed_values:
            seed[index] = state_seed_values[variable.uid]
        if variable.name.lower().startswith("delta"):
            seed[index] += 0.01
    def full_dae_residual(reduced_x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        _scatter_unknown_vector(problem, unknown_vars, full_x, reduced_x)
        return (
            full_state_fn(full_x, dx, runtime_params, constant_params).copy(),
            full_algebraic_fn(full_x, dx, runtime_params, constant_params).copy(),
        )

    return seed, state_mask, residual, jacobian, full_dae_residual, residual_eqs


def project_algebraic_manifold(
        seed: np.ndarray,
        state_mask: np.ndarray,
        residual,
        jacobian,
) -> np.ndarray:
    """Make the starting algebraic variables consistent for fixed state values."""
    state_rows = state_mask.astype(bool)
    algebraic_rows = ~state_rows
    projected = seed.copy()
    algebraic_seed = projected[algebraic_rows].copy()

    def algebraic_residual(values: np.ndarray) -> np.ndarray:
        projected[algebraic_rows] = values
        return residual(projected)[algebraic_rows]

    def algebraic_jacobian(values: np.ndarray) -> sp.csc_matrix:
        projected[algebraic_rows] = values
        return jacobian(projected)[algebraic_rows, :][:, algebraic_rows].tocsc()

    result = spo.least_squares(
        fun=algebraic_residual,
        x0=algebraic_seed,
        jac=algebraic_jacobian,
        x_scale="jac",
        ftol=1.0e-13,
        xtol=1.0e-13,
        gtol=1.0e-13,
        max_nfev=5000,
    )
    projected[algebraic_rows] = result.x
    root_result = spo.root(
        fun=algebraic_residual,
        x0=result.x,
        jac=lambda values: algebraic_jacobian(values).toarray(),
        method="hybr",
        options={"xtol": 1.0e-12, "maxfev": 5000},
    )
    if np.all(np.isfinite(root_result.x)):
        projected[algebraic_rows] = root_result.x
    final_norm = infinity_norm(algebraic_residual(projected[algebraic_rows]))
    if not np.isfinite(final_norm) or final_norm > 1.0e-8:
        raise RuntimeError(
            f"Could not project the PTC seed onto g(x,y)=0; residual={final_norm:.3e}"
        )
    return projected


def run_iteration(
        name: str,
        seed: np.ndarray,
        state_mask: np.ndarray,
        residual,
        jacobian,
        add_residual_term: bool,
        tolerance: float,
        max_iterations: int,
) -> IterationResult:
    """Run either direct PTC or the backward-Euler residual variant."""
    current = seed.copy()
    previous = current.copy()
    dtau = 1.0
    dtau_min = 1.0e-8
    dtau_max = 1.0e6
    rejected = 0
    steady = residual(current)
    initial_norm = infinity_norm(steady)
    iteration_norm = initial_norm
    history: list[tuple[int, float, float, float, float]] = []

    for iteration in range(max_iterations + 1):
        steady = residual(current)
        steady_norm = infinity_norm(steady)
        pseudo_term = state_mask * ((current - previous) / dtau)
        iteration_residual = steady + pseudo_term if add_residual_term else steady
        iteration_norm = infinity_norm(iteration_residual)
        history.append((iteration, steady_norm, iteration_norm, dtau, 0.0))
        if steady_norm <= tolerance:
            return IterationResult(
                name, True, iteration, initial_norm, steady_norm,
                iteration_norm, rejected, history, current.copy(),
            )
        if iteration == max_iterations:
            break

        matrix = (
            jacobian(current)
            + sp.diags(state_mask / dtau, format="csc")
        ).tocsc()
        step = _solve_square_linear_system(matrix, -iteration_residual)
        if not np.all(np.isfinite(step)):
            dtau = max(dtau_min, 0.5 * dtau)
            rejected += 1
            continue

        accepted = False
        alpha = 1.0
        base_merit = iteration_norm if add_residual_term else steady_norm
        for _ in range(14):
            trial = current + alpha * step
            trial_steady = residual(trial)
            trial_term = state_mask * ((trial - previous) / dtau)
            trial_iteration_residual = (
                trial_steady + trial_term if add_residual_term else trial_steady
            )
            trial_merit = infinity_norm(trial_iteration_residual)
            if np.isfinite(trial_merit) and trial_merit < base_merit:
                old_current = current
                current = trial
                if add_residual_term:
                    previous = old_current.copy()
                dtau = min(dtau_max, 2.0 * dtau)
                history[-1] = (
                    iteration, steady_norm, iteration_norm, dtau / 2.0, alpha
                )
                accepted = True
                break
            alpha *= 0.5

        if not accepted:
            dtau = max(dtau_min, 0.5 * dtau)
            rejected += 1

    final_steady_norm = infinity_norm(residual(current))
    return IterationResult(
        name, False, max_iterations, initial_norm, final_steady_norm,
        iteration_norm, rejected, history, current.copy(),
    )


def run_direct_ser(
        seed: np.ndarray,
        state_mask: np.ndarray,
        residual,
        jacobian,
        tolerance: float,
        max_iterations: int,
) -> IterationResult:
    """Run direct PTC with safeguarded switched evolution relaxation."""
    name = "Direct PTC with safeguarded SER"
    current = seed.copy()
    dtau = 1.0
    dtau_min = 1.0e-8
    dtau_max = 1.0e6
    growth_min = 0.25
    growth_max = 4.0
    rejection_factor = 1.2
    residual_floor = 1.0e-30
    rejected = 0
    steady = residual(current)
    initial_norm = infinity_norm(steady)
    history: list[tuple[int, float, float, float, float]] = []

    for iteration in range(max_iterations + 1):
        steady = residual(current)
        steady_norm = infinity_norm(steady)
        history.append((iteration, steady_norm, steady_norm, dtau, 0.0))
        if steady_norm <= tolerance:
            return IterationResult(
                name, True, iteration, initial_norm, steady_norm,
                steady_norm, rejected, history, current.copy(),
            )
        if iteration == max_iterations:
            break

        matrix = (
            jacobian(current)
            + sp.diags(state_mask / dtau, format="csc")
        ).tocsc()
        step = _solve_square_linear_system(matrix, -steady)
        if not np.all(np.isfinite(step)):
            dtau = max(dtau_min, growth_min * dtau)
            rejected += 1
            continue

        trial = current + step
        trial_steady = residual(trial)
        trial_norm = infinity_norm(trial_steady)
        if (not np.isfinite(trial_norm)
                or trial_norm > rejection_factor * steady_norm):
            # Recompute the direction with stronger pseudo-time regularization.
            dtau = max(dtau_min, growth_min * dtau)
            rejected += 1
            continue

        old_dtau = dtau
        current = trial
        ratio = max(steady_norm, residual_floor) / max(trial_norm, residual_floor)
        growth = float(np.clip(ratio, growth_min, growth_max))
        dtau = float(np.clip(dtau * growth, dtau_min, dtau_max))
        history[-1] = (iteration, steady_norm, steady_norm, old_dtau, 1.0)

    final_norm = infinity_norm(residual(current))
    return IterationResult(
        name, False, max_iterations, initial_norm, final_norm,
        final_norm, rejected, history, current.copy(),
    )


def solve_equilibrated(matrix: sp.csc_matrix, rhs: np.ndarray) -> np.ndarray:
    """Solve after two-sided row and column equilibration."""
    dense = matrix.toarray()
    row_scale = np.maximum(np.linalg.norm(dense, axis=1), 1.0e-12)
    row_scaled = dense / row_scale[:, None]
    column_scale = np.maximum(np.linalg.norm(row_scaled, axis=0), 1.0e-12)
    equilibrated = row_scaled / column_scale[None, :]
    scaled_step = np.linalg.lstsq(
        equilibrated,
        rhs / row_scale,
        rcond=None,
    )[0]
    return scaled_step / column_scale


def run_residual_scaled_ptc(
        seed: np.ndarray,
        state_mask: np.ndarray,
        residual,
        jacobian,
        tolerance: float,
        max_iterations: int,
        adapt_dtau: bool,
        scale_mass_by_residual: bool = True,
) -> IterationResult:
    """Run direct PTC with model-wise residual-based state time scales."""
    if scale_mass_by_residual:
        name = (
            "Direct PTC with residual-scaled state mass and SER"
            if adapt_dtau
            else "Direct PTC with residual-scaled state mass and fixed dtau"
        )
    else:
        name = "Direct PTC with identity mass, equilibration, and fixed dtau"
    current = seed.copy()
    dtau = 1.0
    dtau_min = 1.0e-8
    dtau_max = 1.0e6
    rejected = 0
    steady = residual(current)
    initial_norm = infinity_norm(steady)
    history: list[tuple[int, float, float, float, float]] = []

    for iteration in range(max_iterations + 1):
        steady = residual(current)
        steady_norm = infinity_norm(steady)
        history.append((iteration, steady_norm, steady_norm, dtau, 0.0))
        if steady_norm <= tolerance:
            return IterationResult(
                name, True, iteration, initial_norm, steady_norm,
                steady_norm, rejected, history, current.copy(),
            )
        if iteration == max_iterations:
            break

        if scale_mass_by_residual:
            # This matches the model-wise state-tau rule with dtau scaling:
            # tau_i = dtau / (0.01 + |f_i|), hence mass_i = 1/tau_i.
            mass_diagonal = state_mask * (0.01 + np.abs(steady)) / dtau
        else:
            mass_diagonal = state_mask / dtau
        matrix = (jacobian(current) + sp.diags(mass_diagonal, format="csc")).tocsc()
        step = solve_equilibrated(matrix, -steady)
        if not np.all(np.isfinite(step)):
            dtau = max(dtau_min, 0.5 * dtau)
            rejected += 1
            continue

        best_trial: np.ndarray | None = None
        best_norm = np.inf
        best_scale = 0.0
        for scale in (1.0, 0.5, 0.25, 0.125):
            trial = current + scale * step
            trial_norm = infinity_norm(residual(trial))
            if np.isfinite(trial_norm) and trial_norm < best_norm:
                best_trial = trial
                best_norm = trial_norm
                best_scale = scale

        if best_trial is None:
            dtau = max(dtau_min, 0.5 * dtau)
            rejected += 1
            continue

        old_norm = steady_norm
        old_dtau = dtau
        current = best_trial
        if adapt_dtau:
            beta = float(np.clip(
                max(old_norm, 1.0e-30) / max(best_norm, 1.0e-30),
                0.5,
                5.0,
            ))
            dtau = float(np.clip(dtau * beta, dtau_min, dtau_max))
        history[-1] = (iteration, steady_norm, steady_norm, old_dtau, best_scale)

    final_norm = infinity_norm(residual(current))
    return IterationResult(
        name, False, max_iterations, initial_norm, final_norm,
        final_norm, rejected, history, current.copy(),
    )


def print_result(result: IterationResult, show_history: bool) -> None:
    """Print a compact result and optionally its complete iteration history."""
    print(f"\n{result.name}")
    print(f"  converged: {result.converged}")
    print(f"  iterations: {result.iterations}")
    print(f"  rejected steps: {result.rejected_steps}")
    print(f"  initial ||F||inf: {result.initial_steady_norm:.6e}")
    print(f"  final   ||F||inf: {result.final_steady_norm:.6e}")
    print(f"  final iteration residual: {result.final_iteration_norm:.6e}")
    if show_history:
        print("  iter       ||F||inf       ||R||inf          dtau      alpha")
        for iteration, steady_norm, iteration_norm, dtau, alpha in result.history:
            print(
                f"  {iteration:4d}  {steady_norm:14.6e}  "
                f"{iteration_norm:14.6e}  {dtau:12.4e}  {alpha:8.4f}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--remove-init",
        nargs="*",
        default=["omega", "delta"],
        metavar="VARIABLE",
        help="Generator initialization equations to remove (default: omega delta).",
    )
    parser.add_argument("--tolerance", type=float, default=1.0e-8)
    parser.add_argument("--max-iterations", type=int, default=100)
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args()

    problem, state_seed_values = build_problem(set(args.remove_init))
    seed, state_mask, residual, jacobian, full_dae_residual, residual_eqs = compile_reduced_problem(
        problem,
        state_seed_values,
    )
    seed = project_algebraic_manifold(seed, state_mask, residual, jacobian)
    print(f"Reduced unknowns: {seed.size}")
    print(f"Pseudo-time state rows: {int(np.count_nonzero(state_mask))}")
    initial_residual = residual(seed)
    state_rows = state_mask.astype(bool)
    print(f"Initial state ||F||inf: {infinity_norm(initial_residual[state_rows]):.6e}")
    print(f"Initial algebraic ||F||inf: {infinity_norm(initial_residual[~state_rows]):.6e}")

    # RMS stores state equations as xdot=f(x,y). PTC uses F=[-f,g], so its
    # state residual and state-equation Jacobian rows need the opposite sign.
    row_sign = 1.0 - 2.0 * state_mask

    def ptc_residual(values: np.ndarray) -> np.ndarray:
        return row_sign * residual(values)

    def ptc_jacobian(values: np.ndarray) -> sp.csc_matrix:
        return (sp.diags(row_sign, format="csc") @ jacobian(values)).tocsc()

    direct = run_iteration(
        name="Direct PTC with doubling/halving: residual F(z)",
        seed=seed,
        state_mask=state_mask,
        residual=ptc_residual,
        jacobian=ptc_jacobian,
        add_residual_term=False,
        tolerance=float(args.tolerance),
        max_iterations=int(args.max_iterations),
    )
    direct_ser = run_direct_ser(
        seed=seed,
        state_mask=state_mask,
        residual=ptc_residual,
        jacobian=ptc_jacobian,
        tolerance=float(args.tolerance),
        max_iterations=int(args.max_iterations),
    )
    identity_equilibrated = run_residual_scaled_ptc(
        seed=seed,
        state_mask=state_mask,
        residual=ptc_residual,
        jacobian=ptc_jacobian,
        tolerance=float(args.tolerance),
        max_iterations=int(args.max_iterations),
        adapt_dtau=False,
        scale_mass_by_residual=False,
    )
    residual_scaled_fixed = run_residual_scaled_ptc(
        seed=seed,
        state_mask=state_mask,
        residual=ptc_residual,
        jacobian=ptc_jacobian,
        tolerance=float(args.tolerance),
        max_iterations=int(args.max_iterations),
        adapt_dtau=False,
    )
    residual_scaled_ser = run_residual_scaled_ptc(
        seed=seed,
        state_mask=state_mask,
        residual=ptc_residual,
        jacobian=ptc_jacobian,
        tolerance=float(args.tolerance),
        max_iterations=int(args.max_iterations),
        adapt_dtau=True,
    )
    backward_euler = run_iteration(
        name="Backward-Euler variant: residual F(z) + D(z-z_prev)/dtau",
        seed=seed,
        state_mask=state_mask,
        residual=ptc_residual,
        jacobian=ptc_jacobian,
        add_residual_term=True,
        tolerance=float(args.tolerance),
        max_iterations=int(args.max_iterations),
    )
    print_result(direct, bool(args.history))
    print_result(direct_ser, bool(args.history))
    print_result(identity_equilibrated, bool(args.history))
    print_result(residual_scaled_fixed, bool(args.history))
    print_result(residual_scaled_ser, bool(args.history))
    print_result(backward_euler, bool(args.history))

    print("\nComplete DAE residual check")
    for result in (
            direct,
            direct_ser,
            identity_equilibrated,
            residual_scaled_fixed,
            residual_scaled_ser,
            backward_euler,
    ):
        state_rhs, algebraic_rhs = full_dae_residual(result.solution)
        print(
            f"  {result.name}: "
            f"||f_all||inf={infinity_norm(state_rhs):.6e}, "
            f"||g_all||inf={infinity_norm(algebraic_rhs):.6e}"
        )

    direct_residual = ptc_residual(direct.solution)
    dominant = np.argsort(np.abs(direct_residual), kind="stable")[::-1][:8]
    print("\nDominant residuals for stalled direct PTC")
    for index in dominant:
        print(
            f"  row {int(index):3d}: {direct_residual[index]:+.6e} | "
            f"{residual_eqs[int(index)]}"
        )

    results = (
        direct,
        direct_ser,
        identity_equilibrated,
        residual_scaled_fixed,
        residual_scaled_ser,
        backward_euler,
    )
    winner = min(results, key=lambda item: item.final_steady_norm)
    print(f"\nLower final steady residual: {winner.name}")
    converged = tuple(result for result in results if result.converged)
    if converged:
        faster = min(converged, key=lambda item: item.iterations)
        print(f"Fewer accepted/rejected iterations: {faster.name}")


if __name__ == "__main__":
    main()
