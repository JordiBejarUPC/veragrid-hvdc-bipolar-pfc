# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Accepted-step history updates and finite checks of the structural EMT solver loops."""

from __future__ import annotations

from typing import Tuple

import numpy as np
import pytest

from tests.EMT.test_discretization_verify import GenericEmtProblem, make_solver
from VeraGridEngine.enumerations import DynamicIntegrationMethod
from VeraGridEngine.Simulations.EMT.solvers.StructuralVectorizedSolver import StructuralVectorizedSolver
from VeraGridEngine.Simulations.EMT.solvers import structural_compiled_solver
from VeraGridEngine.Simulations.EMT.solvers.structural_compiled_solver import StructuralCompiledSolver
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var


@pytest.mark.parametrize("bad_value", (np.nan, np.inf, -np.inf))
@pytest.mark.parametrize("position", (0, 3, 6))
def test_all_finite_detects_every_non_finite_entry(bad_value: float, position: int) -> None:
    """
    The finite check finds a NaN or infinite entry at the start, in the middle and at the end of a vector.

    :param bad_value: Non-finite value.
    :param position: Index of the non-finite entry.
    """
    values: np.ndarray = np.linspace(-1.0e300, 1.0e300, 7)
    assert structural_compiled_solver._all_finite(values)
    values[position] = bad_value
    assert not structural_compiled_solver._all_finite(values)
    assert structural_compiled_solver._all_finite(values) == bool(np.all(np.isfinite(values)))


def test_all_finite_accepts_empty_and_extreme_finite_vectors() -> None:
    """An empty vector is finite, and so are the largest, smallest and subnormal magnitudes and signed zeros."""
    extremes: np.ndarray = np.array((np.finfo(np.float64).max, -np.finfo(np.float64).max, np.finfo(np.float64).tiny,
                                     5.0e-324, -0.0, 0.0))
    assert structural_compiled_solver._all_finite(np.empty(0))
    assert structural_compiled_solver._all_finite(extremes)


@pytest.mark.parametrize("dense_threshold", (0, 100))
@pytest.mark.parametrize("same_order", (True, False))
def test_structural_ad_trapezoidal_history_follows_the_accepted_states(dense_threshold: int, same_order: bool) -> None:
    """
    Every derivative StructuralAD publishes under the trapezoidal rule is the trapezoidal update of the accepted
    states, bit for bit, whether the derivatives are declared in the state order or in the opposite one; in the state
    order the run covers the horizon and satisfies the model.

    :param dense_threshold: Force sparse (0) or dense (100) linear solves.
    :param same_order: Declare the derivatives in the state order instead of the opposite one.
    """
    slow: Var = Var("trap_slow")
    fast: Var = Var("trap_fast")
    dslow: Var = Var("trap_dslow", base_var=slow)
    dfast: Var = Var("trap_dfast", base_var=fast)
    block: Block = Block(name="TrapHistory", state_vars=list((slow, fast)), state_eqs=list((-slow, -2.0 * fast)),
                         diff_vars=list((dslow, dfast) if same_order else (dfast, dslow)), parameters=dict())
    solver: StructuralVectorizedSolver
    problem: GenericEmtProblem
    solver, problem = make_solver(StructuralVectorizedSolver, block, 0.5, 0.01, DynamicIntegrationMethod.DaeTrapezoidal,
                                  1e-10, dense_threshold)
    pairs: Tuple[Tuple[int, int], ...] = ((problem.uid2idx_diff[dslow.uid], problem.uid2idx_vars[slow.uid]),
                                          (problem.uid2idx_diff[dfast.uid], problem.uid2idx_vars[fast.uid]))
    seed: np.ndarray = np.empty(2)
    seed[problem.uid2idx_vars[slow.uid]] = 1.0
    seed[problem.uid2idx_vars[fast.uid]] = 2.0
    slope: np.ndarray = np.empty(2)
    slope[problem.uid2idx_diff[dslow.uid]] = -1.0
    slope[problem.uid2idx_diff[dfast.uid]] = -4.0
    times: np.ndarray
    values: np.ndarray
    derivatives: np.ndarray
    well: bool
    converged: bool
    times, values, derivatives, well, converged = solver.simulate(x0=seed, dx0=slope)
    # With the opposite declaration order the run may stop early; every published row is still checked.
    assert well and times.size > 10
    step: int
    diff_index: int
    base_index: int
    for step in range(times.size - 1):
        h_eff: float = float(times[step + 1] - times[step])
        for diff_index, base_index in pairs:
            expected: float = ((2.0 / h_eff) * (values[step + 1, base_index] - values[step, base_index])
                               - derivatives[step, diff_index])
            assert derivatives[step + 1, diff_index] == expected
    if same_order:
        assert converged and times.size == 51
        np.testing.assert_allclose(derivatives[1:, pairs[0][0]] + values[1:, pairs[0][1]], 0.0, atol=1e-9, rtol=0)
        np.testing.assert_allclose(derivatives[1:, pairs[1][0]] + 2.0 * values[1:, pairs[1][1]], 0.0, atol=1e-9, rtol=0)
    else:
        pass


@pytest.mark.parametrize("solver_class", (StructuralVectorizedSolver, StructuralCompiledSolver))
@pytest.mark.parametrize("dense_threshold", (0, 100))
def test_newton_stops_on_a_non_finite_residual(solver_class: type, dense_threshold: int) -> None:
    """
    A NaN parameter makes the first residual non-finite: the structural solvers reject the step before evaluating any
    Jacobian instead of spending the correction budget.

    :param solver_class: Structural EMT solver class.
    :param dense_threshold: Force sparse (0) or dense (100) linear solves.
    """
    x: Var = Var("nan_x")
    k: Var = Var("nan_k")
    block: Block = Block(name="NanDecay", state_vars=list((x,)), state_eqs=list((-k * x,)),
                         parameters=dict({k: Const(np.nan)}))
    solver: StructuralVectorizedSolver | StructuralCompiledSolver
    problem: GenericEmtProblem
    solver, problem = make_solver(solver_class, block, 0.05, 0.01, DynamicIntegrationMethod.DaeBackEuler, 1e-10,
                                  dense_threshold)
    result: Tuple[np.ndarray, np.ndarray, np.ndarray, bool, bool] = solver.simulate(x0=np.ones(1), dx0=np.zeros(1))
    assert not result[3] and not result[4]
    assert result[0].size == 1
    assert solver.get_last_runtime_stats()["jacobian_evaluations"] == 0.0
