"""Check the compiled BDF derivative kernel for semi-explicit DAEs."""

import numpy as np

from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf12 import (
    evaluate_bdf_derivatives,
    prepare_bdf_history,
)


def check(y_new, y_previous, y_older, a0, a1, a2, expected):
    history = np.empty_like(y_new)
    yp = np.empty_like(y_new)
    prepare_bdf_history(y_previous, y_older, a1, a2, history)
    evaluate_bdf_derivatives(y_new, a0, history, yp)
    np.testing.assert_allclose(yp, expected, rtol=0, atol=1e-12)


if __name__ == "__main__":
    h = 0.2
    current = np.array([0.09, 1.09, 2.09])
    previous = np.array([0.01, 1.01, 2.01])
    older = np.array([0.0, 1.0, 2.0])
    check(current, previous, older, 1 / h, -1 / h, 0,
          np.full(3, 0.4))

    # Unequal steps: t_n=0.3, t_(n-1)=0.1, t_(n-2)=0.0. BDF2 is exact for
    # the quadratic y(t)=offset+t², hence its derivative is 0.6 at t_n.
    ratio = 2.0
    check(current, previous, older,
          (1 + 2 * ratio) / (h * (1 + ratio)),
          -(1 + ratio) / h,
          ratio * ratio / (h * (1 + ratio)),
          np.full(3, 0.6))
    print("Compiled BDF1/BDF2 derivatives: PASS")
