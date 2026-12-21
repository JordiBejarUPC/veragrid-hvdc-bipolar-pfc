"""Sweep BDF1--5 accuracy over tolerances, stiffness, and event boundaries.

Run from the repository root:
    PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/sweep_adaptive_bdf15.py
"""

import numpy as np
import scipy.sparse as sp

from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf15 import AdaptiveBdf15Integration
from check_adaptive_bdf12_analytic import AnalyticDae
from check_adaptive_bdf15_analytic import PolynomialDae, StiffDae


class VeryStiffDae(StiffDae):
    """The same known solution with a fast decay rate of 1000."""

    def rhs_state(self, y, _dx):
        return np.array([-1000.0 * (y[0] - np.cos(self.time)) - np.sin(self.time)])

    def get_fx_ct(self, _y, _dx):
        return sp.csc_matrix([[-1000.0]])


class StepEventDae(AnalyticDae):
    """x'=-x+u(t), with u switching from zero to one at t=0.37."""

    def __init__(self):
        super().__init__()
        self.time = 0.0

    def update(self, time, *_args):
        self.time = time

    def get_next_forced_event_time(self, now, boundary):
        event_time = 0.37
        return event_time if now < event_time - 1e-12 and event_time <= boundary else None

    def rhs_state(self, y, _dx):
        return np.array([-y[0] + float(self.time >= 0.37)])

    @staticmethod
    def exact(t):
        before = np.exp(-t)
        after = 1.0 + (np.exp(-0.37) - 1.0) * np.exp(-(t - 0.37))
        return np.where(t <= 0.37, before, after)


def run_sweep():
    models = (
        ("exponential", AnalyticDae, lambda t: np.exp(-t)),
        ("polynomial", PolynomialDae, lambda t: 1.0 + t ** 5),
        ("stiff50", StiffDae, np.cos),
        ("stiff1000", VeryStiffDae, np.cos),
        ("step_event", StepEventDae, StepEventDae.exact),
    )
    total = 0
    for name, problem_class, exact in models:
        for output_step in (0.01, 0.005, 0.001):
            errors = []
            orders_seen = np.zeros(5, dtype=int)
            for tolerance in (1e-3, 1e-5, 1e-7):
                solver = AdaptiveBdf15Integration(
                    problem_class(), 0.0, 1.0, output_step, 12,
                    tolerance=1e-12, absolute_tolerance=tolerance,
                    relative_tolerance=tolerance,
                )
                t, y, initialized, converged = solver.simulate()
                assert initialized and converged, (name, output_step, tolerance)
                assert np.all(np.isfinite(y)), (name, output_step, tolerance)
                # Dense polynomial output does not exactly project nonlinear
                # algebraic constraints. Check both coordinates against the
                # analytic trajectory and compare global errors across tolerances.
                expected = np.column_stack((exact(t), exact(t)**2))
                error = float(np.max(np.abs(y - expected)))
                errors.append(error)
                orders_seen += solver.order_counts
                total += 1
            assert errors[2] <= errors[0] + 1e-12, (name, output_step, errors)
            print(f"{name:11} output_h={output_step:g} "
                  f"max_errors={[round(value, 9) for value in errors]} "
                  f"orders={orders_seen.tolist()}")
    print(f"Adaptive BDF1--5 sweep: PASS ({total} runs)")


if __name__ == "__main__":
    run_sweep()
