"""Compare VeraGrid BDF1--5 tolerance choices with saved Julia IDA trajectories.

Run from the repository root:
    PYTHONPATH=src .venv/bin/python trunk/dynamics/solvers/compare_bdf15_julia.py
"""

import argparse
import csv
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "benchmarks" / "powersystems_julia"))

from run_rms_time_series import DATA, julia_timing, prepare_case  # noqa: E402
from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf15 import AdaptiveBdf15Integration  # noqa: E402
from VeraGridEngine.Simulations.Rms.rms_problem_factory import build_rms_problem  # noqa: E402


def run(case: str, atol: float, rtol: float, duration: float | None = None) -> None:
    grid, pf, group, options, observable = prepare_case(case)
    options.time_step = 0.01
    if duration is not None:
        options.simulation_time = min(duration, options.simulation_time)
    problem = build_rms_problem(grid=grid, options=options, pf_results=pf,
                                progress_signal=None)
    problem.set_events_group(group)
    problem.reset_boundary_update_state(0.0)
    solver = AdaptiveBdf15Integration(
        problem=problem, t0=0.0, t_end=options.simulation_time,
        h=options.time_step, max_iter=options.max_iter,
        tolerance=options.tolerance, absolute_tolerance=atol,
        relative_tolerance=rtol,
    )
    start = perf_counter()
    times, values, initialized, converged = solver.simulate()
    elapsed = perf_counter() - start
    if not initialized or not converged:
        raise RuntimeError(f"{case}: BDF failed at atol={atol}, rtol={rtol}; "
                           f"last_failure={solver.last_failure}, "
                           f"steps={solver.accepted_steps}/{solver.rejected_steps}, "
                           f"orders={solver.order_counts.tolist()}")
    observed = values[:, problem.uid2idx_vars[observable]]
    with (DATA / f"{case}_rms_time_series.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    reference_times = np.array([float(row["time"]) for row in rows])
    reference_values = np.array([float(row["value"]) for row in rows])
    keep = reference_times <= options.simulation_time + 1e-12
    reference_times = reference_times[keep]
    reference_values = reference_values[keep]
    error = np.interp(reference_times, times, observed) - reference_values
    julia_seconds = julia_timing(case)["compute_seconds"]
    print(f"{case:8} t_end={options.simulation_time:g}s atol={atol:.0e} rtol={rtol:.0e} "
          f"BDF={elapsed:.3f}s Julia={julia_seconds:.3f}s "
          f"RMSE={np.sqrt(np.mean(error**2)):.6g} "
          f"max={np.max(np.abs(error)):.6g} "
          f"steps={solver.accepted_steps}/{solver.rejected_steps} "
          f"orders={solver.order_counts.tolist()} "
          f"jacobians={solver.jacobian_refreshes} "
          f"reuses={solver.jacobian_reuses}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("2_bus", "3_bus", "ieee9", "wecc_240"),
                        action="append", help="Default: 2_bus, 3_bus, ieee9")
    parser.add_argument("--duration", type=float,
                        help="Compare only the saved Julia trajectory through this time")
    args = parser.parse_args()
    for case in args.case or ("2_bus", "3_bus", "ieee9"):
        for atol, rtol in ((1e-6, 1e-3), (1e-5, 1e-2), (1e-4, 1e-1)):
            run(case, atol, rtol, args.duration)
