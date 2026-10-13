#!/usr/bin/env python3
"""Compare two system-wide pseudo-transient iterations on a two-bus RMS grid.

The comparison starts both methods from the same power-flow/explicit seed:

1. Direct pseudo-transient continuation (Coffey/Kelley/Keyes):
       (J(z) + D/dtau) step = -F(z)
2. Backward-Euler residual variant:
       (J(z) + D/dtau) step = -[F(z) + D(z-z_prev)/dtau]

Run from the repository root, for example:

    python trunk/dynamics/pseudotransient/compare_systemwide_residual_term.py
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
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


def infinity_norm(values: np.ndarray) -> float:
    """Return the infinity norm of a dense vector."""
    return 0.0 if values.size == 0 else float(np.linalg.norm(values, np.inf))


def build_problem(removed_init_names: set[str]) -> RmsProblemDae:
    """Build the common two-bus problem without invoking a global initializer."""
    grid, removed = build_grid(removed_init_names=removed_init_names)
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
    print(f"Removed initialization equations: {removed or 'none'}")
    return RmsProblemDae(
        grid=grid,
        options=gce.RmsOptions(
            tolerance=1.0e-9,
            max_iter=100,
            initialization_method=RmsInitializationMethod.Explicit,
        ),
        pf_results=power_flow,
    )


def compile_reduced_problem(problem: RmsProblemDae):
    """Compile the same reduced residual used by global consistent initialization."""
    payload = _collect_initialization_problem(problem, fix_pf_bus_voltages=False)
    if payload is None:
        raise RuntimeError("The reduced initialization problem is empty")
    unknown_vars, residual_eqs = payload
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
    return seed, state_mask, residual, jacobian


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
                iteration_norm, rejected, history,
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
        iteration_norm, rejected, history,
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

    problem = build_problem(set(args.remove_init))
    seed, state_mask, residual, jacobian = compile_reduced_problem(problem)
    print(f"Reduced unknowns: {seed.size}")
    print(f"Pseudo-time state rows: {int(np.count_nonzero(state_mask))}")

    direct = run_iteration(
        name="Direct PTC: residual F(z)",
        seed=seed,
        state_mask=state_mask,
        residual=residual,
        jacobian=jacobian,
        add_residual_term=False,
        tolerance=float(args.tolerance),
        max_iterations=int(args.max_iterations),
    )
    backward_euler = run_iteration(
        name="Backward-Euler variant: residual F(z) + D(z-z_prev)/dtau",
        seed=seed,
        state_mask=state_mask,
        residual=residual,
        jacobian=jacobian,
        add_residual_term=True,
        tolerance=float(args.tolerance),
        max_iterations=int(args.max_iterations),
    )
    print_result(direct, bool(args.history))
    print_result(backward_euler, bool(args.history))

    winner = min((direct, backward_euler), key=lambda item: item.final_steady_norm)
    print(f"\nLower final steady residual: {winner.name}")
    if direct.converged != backward_euler.converged:
        return
    if direct.converged and backward_euler.converged:
        faster = min((direct, backward_euler), key=lambda item: item.iterations)
        print(f"Fewer accepted/rejected iterations: {faster.name}")


if __name__ == "__main__":
    main()
