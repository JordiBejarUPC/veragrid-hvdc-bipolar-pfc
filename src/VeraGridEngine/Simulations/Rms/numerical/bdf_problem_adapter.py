# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Problem-specific evaluations shared by the adaptive RMS BDF solvers."""

from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae_vectorized import RmsProblemDaeVec
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae_full_vectorized import RmsProblemDaeFullVec


class BdfProblemAdapter:
    def __init__(self, problem):
        self.problem = problem
        self.vectorized = isinstance(problem, (RmsProblemDaeVec, RmsProblemDaeFullVec))
        self.full_vectorized = isinstance(problem, RmsProblemDaeFullVec)

    def residual_parts(self, y, dx, state_count):
        if self.vectorized:
            self.problem.update_input_matrices_by_model(y, dx)
            algebraic = self.problem.rhs_algebraic_vec(y, dx)
            state = self.problem.rhs_state_vec() if state_count else None
        else:
            algebraic = self.problem.rhs_algebraic(y, dx)
            state = self.problem.rhs_state(y, dx) if state_count else None
        return state, algebraic

    def jacobian_blocks(self, y, dx, state_count, alpha=1.0):
        problem = self.problem
        if not self.vectorized:
            if not state_count:
                return None, None, None, problem.get_gy_ct(y, dx)
            return (problem.get_fx_ct(y, dx), problem.get_fy_ct(y, dx),
                    problem.get_gx_ct(y, dx), problem.get_gy_ct(y, dx))

        problem.update_input_matrices_by_model(y, dx)
        # The compiled vectorized Jacobians apply the derivative-variable
        # chain rule with coefficient 1/h. BDF needs that coefficient to be
        # alpha = d(yp)/d(y), including in algebraic rows.
        h = 1.0 / alpha if alpha else 1.0e15
        if not state_count:
            return None, None, None, problem.get_j22_vec(y, dx, h)
        j11 = problem.get_j11_vec(h)
        j12 = problem.get_j12_vec(h)
        j21 = (problem.get_j21_vec(y, dx, h) if self.full_vectorized
               else problem.get_j21_vec(h))
        j22 = problem.get_j22_vec(y, dx, h)
        return j11, j12, j21, j22
