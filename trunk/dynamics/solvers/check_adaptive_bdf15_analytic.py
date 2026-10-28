"""Check variable-order BDF1--5 on analytic semi-explicit DAEs.

Run from the repository root:
    PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/check_adaptive_bdf15_analytic.py
"""

import numpy as np
import scipy.sparse as sp

from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf15 import (
    AdaptiveBdf15Integration, bdf_weights, ida_error_coefficient,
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
    for order in range(1, 6):
        nodes = -np.arange(order + 1, dtype=float)
        weights = bdf_weights(nodes)
        for degree in range(order + 1):
            expected = 1.0 if degree == 1 else 0.0
            np.testing.assert_allclose(weights @ nodes ** degree, expected,
                                       atol=1e-10)
    # Current step 0.2, previous step 0.1: variable-step BDF2.
    np.testing.assert_allclose(
        bdf_weights(np.array([0.0, -0.2, -0.3])),
        [5.0 / 0.6, -15.0, 4.0 / 0.6], atol=1e-12,
    )
    for order in range(1, 6):
        times = list(-np.arange(order + 1, dtype=float))
        np.testing.assert_allclose(
            ida_error_coefficient(1.0, times, order),
            1.0 / (order + 1), atol=1e-12,
        )
    np.testing.assert_allclose(
        ida_error_coefficient(0.0, [-0.2, -0.3, -0.4], 2),
        2.0 / 3.0, atol=1e-12,
    )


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
    np.testing.assert_allclose(y[:, 1], y[:, 0] ** 2, rtol=0, atol=1e-5)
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
    np.testing.assert_allclose(y[:, 1], y[:, 0] ** 2, rtol=0, atol=1e-5)
    print(f"stiff: max error={error:.3g}, orders={solver.order_counts.tolist()}")


if __name__ == "__main__":
    check_coefficients()
    check_exponential()
    check_fifth_order()
    check_stiff()
    print("Adaptive BDF1--5 analytic checks: PASS")
