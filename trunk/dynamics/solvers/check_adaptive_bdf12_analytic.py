"""Check the adaptive BDF solver on x'=-x, z=x², with an exact solution.

Run from the repository root:
    PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/check_adaptive_bdf12_analytic.py
"""

import numpy as np
import scipy.sparse as sp

from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf12 import AdaptiveBdf12Integration


class AnalyticDae:
    """Semi-explicit index-one DAE with x=exp(-t), z=exp(-2t)."""

    def __init__(self):
        self.logger = None
        self._variable_parameters_values = np.empty(0)
        self._fmu_cs_adapters = []
        self._fmu_me_adapters = []
        self._manufacturer_native_runtime_session = None

    def get_forced_event_times(self): return []

    def get_all_vars_number(self):
        return 2

    def get_states_number(self):
        return 1

    def get_diff_var_number(self):
        return 0

    def get_x0(self):
        return np.array([1.0, 1.0])

    def get_dx0(self):
        return np.empty(0)

    def update_variable_params(self, *_args, **_kwargs):
        pass

    def update(self, *_args):
        pass

    def get_next_forced_event_time(self, *_args):
        return None

    def report_progress2(self, *_args):
        pass

    def rhs_state(self, y, _dx):
        return np.array([-y[0]])

    def rhs_algebraic(self, y, _dx):
        return np.array([y[1] - y[0] ** 2])

    def get_fx_ct(self, _y, _dx):
        return sp.csc_matrix([[-1.0]])

    def get_fy_ct(self, _y, _dx):
        return sp.csc_matrix([[0.0]])

    def get_gx_ct(self, y, _dx):
        return sp.csc_matrix([[-2.0 * y[0]]])

    def get_gy_ct(self, _y, _dx):
        return sp.csc_matrix([[1.0]])

    def get_j22(self, y, dx, _h):
        return self.get_gy_ct(y, dx)

    def get_small_signal_reference_indices(self):
        return None


class ScaledAlgebraicDae(AnalyticDae):
    """The algebraic equation has a tiny scale but the same solution."""

    def rhs_algebraic(self, y, dx):
        return 1e-12 * super().rhs_algebraic(y, dx)

    def get_gx_ct(self, y, dx):
        return 1e-12 * super().get_gx_ct(y, dx)

    def get_gy_ct(self, y, dx):
        return 1e-12 * super().get_gy_ct(y, dx)


def run(h, atol, rtol):
    problem = AnalyticDae()
    solver = AdaptiveBdf12Integration(problem, 0.0, 1.0, h, 12,
                                      tolerance=1e-12,
                                      absolute_tolerance=atol,
                                      relative_tolerance=rtol)
    trial = np.array([0.8, 0.64])
    beta = np.array([-5.0, -5.0])
    residual = solver._residual(trial, 5.0, beta)
    jacobian = solver._jacobian(trial, 5.0).toarray()
    finite_difference = np.column_stack([
        (solver._residual(trial + 1e-7 * np.eye(2)[j], 5.0, beta) -
         solver._residual(trial - 1e-7 * np.eye(2)[j], 5.0, beta)) / 2e-7
        for j in range(2)
    ])
    np.testing.assert_allclose(jacobian, finite_difference, rtol=1e-8, atol=1e-8)
    assert residual.shape == (2,)

    t, y, initialized, converged = solver.simulate()
    assert initialized and converged
    np.testing.assert_allclose(t, np.linspace(0.0, 1.0, len(t)), atol=1e-14)
    exact = np.column_stack((np.exp(-t), np.exp(-2.0 * t)))
    error = float(np.max(np.abs(y - exact)))
    constraint = float(np.max(np.abs(y[:, 1] - y[:, 0] ** 2)))
    assert constraint < 1e-11
    return error, solver.accepted_steps, solver.rejected_steps


if __name__ == "__main__":
    scaled = AdaptiveBdf12Integration(ScaledAlgebraicDae(), 0.0, 0.1, 0.1, 12,
                                      tolerance=1e-6)
    corrected = scaled._solve(1.0, np.array([-2.0, 0.0]), np.array([1.0, 2.0]))
    assert corrected is not None
    np.testing.assert_allclose(corrected, [1.0, 1.0], atol=1e-12)
    coarse = run(0.1, 2e-3, 2e-3)
    tight = run(0.1, 2e-5, 2e-5)
    print(f"Loose: error={coarse[0]:.3g}, accepted={coarse[1]}, rejected={coarse[2]}")
    print(f"Tight: error={tight[0]:.3g}, accepted={tight[1]}, rejected={tight[2]}")
    assert tight[0] < coarse[0]
    assert tight[1] > coarse[1]
    print("Analytic semi-explicit DAE: PASS")
