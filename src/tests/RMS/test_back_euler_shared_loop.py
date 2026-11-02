"""Backward Euler formulations use one integration and Newton policy."""

import numpy as np
from scipy import sparse
from unittest.mock import Mock
from VeraGridEngine.Simulations.Rms.numerical import back_euler_fx

from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import (
    BackEulerImplicitIntegration,
)
from VeraGridEngine.Simulations.Rms.problems.rms_problem_template import (
    CompiledScalarRmsProblem,
    CompiledFullVectorizedRmsProblem,
)


class _ScalarCompiledProblem(CompiledScalarRmsProblem):
    def __init__(self):
        self._variable_parameters_values = np.array([2.0])
        self._constant_params = np.array([3.0])
        self.evaluator = Mock()
        self.evaluator.evaluate_residual.return_value = np.array([4.0])
        self.evaluator.evaluate_jacobian.return_value = sparse.csc_matrix([[5.0]])

    def get_backward_euler_ad_evaluator(self):
        return self.evaluator

    def evaluate_backward_euler_residual(self, x, dx, xn, h):
        return self.evaluator.evaluate_residual(x, dx, xn, self._variable_parameters_values,
                                                self._constant_params, h)

    def get_jacobian(self, x, dx, h):
        return self.evaluator.evaluate_jacobian(x, dx, x, self._variable_parameters_values,
                                                self._constant_params, h)


class _FullVectorizedCompiledProblem(CompiledFullVectorizedRmsProblem):
    def __init__(self):
        self.evaluate_implicit_residual_numba = Mock(return_value=np.array([4.0]))
        self.evaluate_newton_matrix_numba = Mock(return_value=sparse.csc_matrix([[5.0]]))

    def evaluate_backward_euler_residual(self, x, dx, xn, h):
        self.last_x, self.last_dx = x, dx
        return self.evaluate_implicit_residual_numba(x, dx, xn, h)

    def get_jacobian(self, x, dx, h):
        reuse = x is getattr(self, "last_x", None) and dx is getattr(self, "last_dx", None)
        self.last_x = self.last_dx = None
        return self.evaluate_newton_matrix_numba(x, dx, h, reuse_gather=reuse)


def test_compiled_scalar_uses_problem_evaluator_in_shared_solver():
    problem = _ScalarCompiledProblem()
    solver = BackEulerImplicitIntegration.__new__(BackEulerImplicitIntegration)
    solver.problem = problem
    solver._timings = {"rhs_evaluation_time": 0.0, "jacobian_blocks_time": 0.0}
    x, dx, previous = np.array([1.0]), np.array([0.1]), np.array([0.9])

    np.testing.assert_array_equal(solver._rhs_implicit(x, dx, previous, 0.01), [4.0])
    np.testing.assert_array_equal(solver._jacobian_implicit(x, dx, 0.01).toarray(), [[5.0]])
    problem.evaluator.evaluate_residual.assert_called_once_with(
        x, dx, previous, problem._variable_parameters_values, problem._constant_params, 0.01,
    )
    problem.evaluator.evaluate_jacobian.assert_called_once_with(
        x, dx, x, problem._variable_parameters_values, problem._constant_params, 0.01,
    )


def test_compiled_full_vectorized_reuses_residual_gather_in_shared_solver():
    problem = _FullVectorizedCompiledProblem()
    solver = BackEulerImplicitIntegration.__new__(BackEulerImplicitIntegration)
    solver.problem = problem
    solver._timings = {"rhs_evaluation_time": 0.0, "jacobian_blocks_time": 0.0}
    x, dx, previous = np.array([1.0]), np.array([0.1]), np.array([0.9])

    np.testing.assert_array_equal(solver._rhs_implicit(x, dx, previous, 0.01), [4.0])
    np.testing.assert_array_equal(solver._jacobian_implicit(x, dx, 0.01).toarray(), [[5.0]])
    problem.evaluate_newton_matrix_numba.assert_called_once_with(x, dx, 0.01, reuse_gather=True)
    solver._jacobian_implicit(x, dx, 0.01)
    assert problem.evaluate_newton_matrix_numba.call_args.kwargs == {"reuse_gather": False}
def test_linear_fallback_reaches_lsqr_after_failed_direct_and_regularized_solves(monkeypatch):
    calls = Mock()
    direct = Mock(side_effect=RuntimeError("singular"))
    regularized = Mock(return_value=np.array([np.nan]))
    least_squares = Mock(return_value=(np.array([2.0]),))
    calls.attach_mock(direct, "direct")
    calls.attach_mock(regularized, "regularized")
    calls.attach_mock(least_squares, "lsqr")

    monkeypatch.setattr(back_euler_fx, "solve_rms_newton_correction", direct)
    monkeypatch.setattr(back_euler_fx.sp.linalg, "spsolve", regularized)
    monkeypatch.setattr(back_euler_fx.sp.linalg, "lsqr", least_squares)
    solver = BackEulerImplicitIntegration.__new__(BackEulerImplicitIntegration)
    solver._sparse_solver_backend_provider = None
    correction = solver._solve_linear_correction(sparse.csc_matrix([[1.0]]), np.array([1.0]), None)
    np.testing.assert_array_equal(correction, [2.0])
    assert [call[0] for call in calls.mock_calls] == ["direct", "regularized", "regularized", "lsqr"]
