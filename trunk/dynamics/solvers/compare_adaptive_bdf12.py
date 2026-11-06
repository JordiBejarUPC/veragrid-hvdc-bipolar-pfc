"""Compare VeraGrid's in-house adaptive BDF1/2 against Backward Euler.

Run from the repository root:

    PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/compare_adaptive_bdf12.py
"""

import argparse
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "benchmarks" / "powersystems_julia"))

from run_rms_time_series import prepare_case  # noqa: E402
from VeraGridEngine.enumerations import DynamicIntegrationMethod  # noqa: E402
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver  # noqa: E402


def run(case: str, method: DynamicIntegrationMethod) -> np.ndarray:
    grid, pf, _group, options, observable = prepare_case(case)
    grid.rms_events[0].time = 1.003  # force a local step between output samples
    options.integration_method = method
    options.simulation_time = 1.05
    options.time_step = 0.01
    driver = RmsSimulationDriver(grid=grid, options=options, pf_results=pf)
    start = perf_counter()
    driver.run()
    elapsed = perf_counter() - start
    if driver.results is None or driver.problem is None:
        raise RuntimeError(f"{method}: no RMS results")
    results = driver.results
    if not results.well_initialized[0] or not results.converged[0]:
        raise RuntimeError(f"{method}: RMS integration failed")
    values = results.values[:, driver.problem.uid2idx_vars[observable], 0]
    if not np.all(np.isfinite(values)):
        raise RuntimeError(f"{method}: non-finite output")
    print(f"{method.value}: {elapsed:.3f} s, {len(values)} output points, "
          f"post-event change {values[-1] - values[100]:.6g}")
    return values


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("2_bus", "3_bus", "ieee9", "wecc_240"), default="2_bus")
    parser.add_argument("--order", type=int, choices=(2, 5), default=2,
                        help="Maximum adaptive BDF order")
    args = parser.parse_args()
    reference = run(args.case, DynamicIntegrationMethod.DaeBackEuler)
    adaptive_method = (DynamicIntegrationMethod.DaeAdaptiveBdf15 if args.order == 5
                       else DynamicIntegrationMethod.DaeAdaptiveBdf12)
    adaptive = run(args.case, adaptive_method)
    if abs(adaptive[-1] - adaptive[100]) < 1e-8:
        raise RuntimeError("Adaptive BDF did not respond to the event")
    print(f"Maximum observable difference: {np.max(np.abs(reference - adaptive)):.6g}")
