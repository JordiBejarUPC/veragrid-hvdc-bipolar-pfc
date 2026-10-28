"""Check variable-order BDF1--5 on analytic semi-explicit DAEs.

Run from the repository root:
    PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/check_adaptive_bdf15_analytic.py
"""

import numpy as np
import scipy.sparse as sp

from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf15 import (
    AdaptiveBdf15Integration, predict,
)
from check_adaptive_bdf12_analytic import AnalyticDae


class PolynomialDae(AnalyticDae):
    """x=1+t^5, z=x²: order five differentiates x exactly."""

    def __init__(self):
        super().__init__()
        self.time = 0.0

    def update(self, time, *_args):
        self.time = time

    def rhs_state(self, _y, _dx):
        return np.array([5.0 * self.time ** 4])

    def get_fx_ct(self, _y, _dx):
        return sp.csc_matrix([[0.0]])


class StiffDae(AnalyticDae):
    """x=cos(t), z=x² with a decaying fast mode of rate 50."""

    def __init__(self):
        super().__init__()
        self.time = 0.0

    def update(self, time, *_args):
        self.time = time

    def rhs_state(self, y, _dx):
        return np.array([-50.0 * (y[0] - np.cos(self.time)) - np.sin(self.time)])

    def get_fx_ct(self, _y, _dx):
        return sp.csc_matrix([[-50.0]])


def check_coefficients():
    # Constant-step divided differences predict and differentiate polynomials
    # through degree k exactly. Exercise the actual FLC coefficients.
    for order in range(1, 6):
        for degree in range(order + 1):
            solver = AdaptiveBdf15Integration(AnalyticDae(), 0., 1., 1., 12)
            solver._initialize_history(0., np.ones(2), 1.)
            samples = np.array([np.full(2, (-float(i))**degree) for i in range(6)])
            solver._phi[0] = samples[0]
            for level in range(1, 6):
                samples = samples[:-1] - samples[1:]
                solver._phi[level] = samples[0]
            solver._psi[:] = np.arange(1, 7)
            solver._step_size, solver.used_h = 1., 1.
            solver.order, solver.used_order, solver.ns = order, order, 0
            coefficient = solver._coefficients()
            prediction, derivative = predict(solver._phi, solver._gamma, order)
            np.testing.assert_allclose(prediction, 1., atol=1e-12)
            np.testing.assert_allclose(derivative, float(degree), atol=1e-12)
            np.testing.assert_allclose(solver.cj, sum(1/i for i in range(1, order+1)))
            np.testing.assert_allclose(coefficient, 1/(order+1), atol=1e-12)


def check_exponential():
    errors = []
    for tolerance in (2e-3, 2e-5):
        solver = AdaptiveBdf15Integration(AnalyticDae(), 0.0, 1.0, 0.1, 12,
                                          tolerance=1e-12,
                                          absolute_tolerance=tolerance,
                                          relative_tolerance=tolerance)
        t, y, initialized, converged = solver.simulate()
        assert initialized and converged
        error = np.max(np.abs(y[:, 0] - np.exp(-t)))
        np.testing.assert_allclose(y[:, 1], y[:, 0] ** 2, rtol=0,
                                   atol=tolerance)
        errors.append(error)
        print(f"exp: tol={tolerance:g}, error={error:.3g}, "
              f"orders={solver.order_counts.tolist()}")
    assert errors[1] < errors[0]


def check_fifth_order():
    solver = AdaptiveBdf15Integration(PolynomialDae(), 0.0, 1.0, 0.02, 12,
                                      tolerance=1e-12,
                                      absolute_tolerance=1e-5,
                                      relative_tolerance=1e-5)
    t, y, initialized, converged = solver.simulate()
    assert initialized and converged
    assert solver.order_counts[4] > 0, solver.order_counts
    np.testing.assert_allclose(y[:, 0], 1.0 + t ** 5, atol=5e-5)
    np.testing.assert_allclose(y[:, 1], y[:, 0] ** 2, rtol=1e-5, atol=1e-5)
    print(f"polynomial: max error={np.max(np.abs(y[:, 0] - (1.0 + t ** 5))):.3g}, "
          f"orders={solver.order_counts.tolist()}")


def check_stiff():
    solver = AdaptiveBdf15Integration(StiffDae(), 0.0, 1.0, 0.02, 12,
                                      tolerance=1e-12,
                                      absolute_tolerance=1e-5,
                                      relative_tolerance=1e-5)
    t, y, initialized, converged = solver.simulate()
    assert initialized and converged
    error = np.max(np.abs(y[:, 0] - np.cos(t)))
    assert error < 1e-3, error
    np.testing.assert_allclose(y[:, 1], y[:, 0] ** 2, rtol=1e-5, atol=1e-5)
    print(f"stiff: max error={error:.3g}, orders={solver.order_counts.tolist()}")


if __name__ == "__main__":
    check_coefficients()
    check_exponential()
    check_fifth_order()
    check_stiff()
    print("Adaptive BDF1--5 analytic checks: PASS")
