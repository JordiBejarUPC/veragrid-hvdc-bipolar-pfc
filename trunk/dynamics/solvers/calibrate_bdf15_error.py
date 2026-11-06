"""Compare BDF1--5 local error estimates with exact one-step errors.

Each trial starts from exact accepted history. Run from the repository root:
    PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/calibrate_bdf15_error.py
"""

from collections import defaultdict

import numpy as np
import scipy.sparse as sp

from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf15 import AdaptiveBdf15Integration, predict
from check_adaptive_bdf12_analytic import AnalyticDae
from check_adaptive_bdf15_analytic import PolynomialDae, StiffDae
from sweep_adaptive_bdf15 import VeryStiffDae


class OscillatoryDae(AnalyticDae):
    """x=sin(8t), z=x², to exercise changing higher derivatives."""

    def __init__(self):
        super().__init__()
        self.time = 0.0

    def update(self, time, *_args):
        self.time = time

    def rhs_state(self, _y, _dx):
        return np.array([8.0 * np.cos(8.0 * self.time)])

    def get_fx_ct(self, _y, _dx):
        return sp.csc_matrix([[0.0]])


def calibrate():
    models = (
        ("exponential", AnalyticDae, lambda t: np.exp(-t)),
        ("polynomial", PolynomialDae, lambda t: 1.0 + t ** 5),
        ("stiff50", StiffDae, np.cos),
        ("stiff1000", VeryStiffDae, np.cos),
        ("oscillatory", OscillatoryDae, lambda t: np.sin(8.0 * t)),
    )
    ratios = defaultdict(list)
    underestimated = []
    false_accepts = defaultdict(list)
    count = 0
    for name, problem_class, exact in models:
        for order in range(1, 6):
            for h in (0.001, 0.005, 0.01):
                for step_ratio in (0.5, 1.0, 1.5):
                    target = 0.4
                    previous_h = h / step_ratio
                    times = [target - h - i * previous_h
                             for i in range(6)]
                    values = [np.array([exact(t), exact(t) ** 2]) for t in times]
                    problem = problem_class()
                    solver = AdaptiveBdf15Integration(
                        problem, 0.0, 1.0, h, 12,
                        tolerance=1e-12,
                        absolute_tolerance=1e-8,
                        relative_tolerance=1e-8,
                    )
                    solver._initialize_history(times[0], values[0], target)
                    # Uniform accepted history is represented by backward
                    # differences. Coefficient rescaling then handles h/previous_h.
                    differences = np.array(values)
                    solver._phi[0] = differences[0]
                    for level in range(1, 6):
                        differences = differences[:-1] - differences[1:]
                        solver._phi[level] = differences[0]
                    solver._psi[:] = previous_h * np.arange(1, 7)
                    solver._step_size, solver.order = h, order
                    solver.used_h, solver.used_order, solver.ns = previous_h, order, 0
                    solver.weights = solver._weights(values[0])
                    problem.update(target)
                    coefficient = solver._coefficients()
                    prediction, derivative = predict(solver._phi, solver._gamma, order)
                    correction = solver._newton(target, prediction, derivative)
                    assert correction is not None
                    candidate = prediction + correction
                    estimate = solver._test_error(correction, coefficient)[0]
                    true_value = np.array([exact(target), exact(target) ** 2])
                    actual = solver.norm(candidate - true_value, mask=True)
                    count += 1
                    for tolerance in (1e-3, 5e-5, 1e-5, 1e-7):
                        factor = 1e-8 / tolerance
                        if estimate * factor <= 1.0 < actual * factor:
                            false_accepts[tolerance].append(
                                (name, order, h, step_ratio, actual * factor)
                            )
                    if actual > 1e-5:
                        ratio = estimate / actual
                        ratios[order].append(ratio)
                        if ratio < 1.0:
                            underestimated.append((ratio, name, order, h,
                                                   step_ratio, actual))
    for order in range(1, 6):
        values = np.array(ratios[order])
        print(f"BDF{order}: calibrated={len(values):2d}, "
              f"estimate/actual min={values.min():.3g}, "
              f"median={np.median(values):.3g}, max={values.max():.3g}")
    print(f"Underestimates: {len(underestimated)} / {sum(map(len, ratios.values()))}")
    for ratio, name, order, h, step_ratio, actual in sorted(underestimated)[:12]:
        print(f"  {name:11} BDF{order} h={h:g} ratio={step_ratio:g} "
              f"estimate/actual={ratio:.3g}, actual_norm={actual:.3g}")
    for tolerance in (1e-3, 5e-5, 1e-5, 1e-7):
        print(f"False accepts at atol=rtol={tolerance:g}: "
              f"{len(false_accepts[tolerance])}")
        for name, order, h, step_ratio, actual in false_accepts[tolerance][:3]:
            print(f"  {name} BDF{order} h={h:g} ratio={step_ratio:g} "
                  f"actual_norm={actual:.3g}")
    print(f"One-step calibration: {count} solves")


if __name__ == "__main__":
    calibrate()
