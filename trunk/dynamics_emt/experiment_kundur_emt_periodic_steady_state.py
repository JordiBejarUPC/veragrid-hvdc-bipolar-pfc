# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Experimentally audit the Kundur EMT periodic steady state.

An AC EMT steady state is periodic, not static: synchronous-frame machine
quantities should remain constant while phase-domain quantities repeat after
one fundamental cycle.  This script runs an undisturbed Kundur simulation and
checks both properties independently.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import numpy as np


KUNDUR_SCRIPT = Path(__file__).with_name("emt_kundur.py")
DQ_NAMES = {
    "omega_", "psi_d_", "psi_q_", "psi_0_", "e_qp_", "e_dp_",
    "psi_pp_d_", "psi_pp_q_", "v_d_", "v_q_", "v_0_", "i_d_", "i_q_", "i_0_",
    "Vf", "Tm", "Te",
    # Grid-following PV/DC and synchronous-frame controller quantities.
    "v_dc", "v_dc_bus_pv_l1", "p_pv_l1", "P", "Q", "v_d", "v_q", "i_d", "i_q",
    "omega_pll", "xi_pll", "xi_vdc", "i_q_ref", "i_q_ref_u", "P_ref", "Q_ref", "Vdc_ref",
}
ANGLE_NAMES = {"theta_pll"}


def _interpolate_columns(time: np.ndarray, values: np.ndarray, sample_time: float) -> np.ndarray:
    """Linearly interpolate every solution column at one time."""
    right = int(np.searchsorted(time, sample_time, side="left"))
    right = min(max(right, 1), len(time) - 1)
    left = right - 1
    width = float(time[right] - time[left])
    weight = 0.0 if width == 0.0 else float((sample_time - time[left]) / width)
    return values[left] + weight * (values[right] - values[left])


def _relative_error(difference: np.ndarray, reference: np.ndarray) -> np.ndarray:
    scale = np.maximum(np.abs(reference), 1.0)
    return np.abs(difference) / scale


def run_experiment(args: argparse.Namespace) -> int:
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    snapshot = output_dir / "kundur_periodic_steady_state.npz"
    log_file = output_dir / "kundur_periodic_steady_state.log"
    simulation_time = args.cycles / args.frequency

    environment = os.environ.copy()
    environment.update({
        "VERAGRID_KUNDUR_EMT_INITIALIZATION_METHOD": args.initialization_method,
        "VERAGRID_KUNDUR_EMT_SIMULATION_TIME": str(simulation_time),
        "VERAGRID_KUNDUR_EMT_PLOTS": "0",
        "VERAGRID_KUNDUR_EMT_SHOW_PLOTS": "0",
        "VERAGRID_KUNDUR_EMT_VERBOSE": "0",
        "VERAGRID_KUNDUR_EMT_RESULT_SNAPSHOT": str(snapshot),
        "VERAGRID_EMT_INIT_CACHE_DIR": str(output_dir / "initialization_cache"),
        "VERAGRID_KUNDUR_PV_GENERATORS": args.pv_generators,
    })
    completed = subprocess.run(
        [sys.executable, str(KUNDUR_SCRIPT)],
        cwd=KUNDUR_SCRIPT.parents[2],
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    log_file.write_text(completed.stdout, encoding="utf-8")
    if completed.returncode != 0 or not snapshot.exists():
        print(f"Kundur run failed; see {log_file}")
        return 2

    with np.load(snapshot) as data:
        time = data["time"]
        values = data["values"]
        names = data["variable_names"].astype(str)
        well_initialized = bool(data["well_initialized"])
        converged = bool(data["converged"])
        frequency = float(data["frequency_hz"])

    period = 1.0 / frequency
    # The electrical period is generally not an integer multiple of the EMT
    # timestep. Compare interpolated values at exact nominal cycle boundaries;
    # using the raw final grid point can turn phase-grid offset into false drift.
    completed_cycles = int(np.floor((float(time[-1]) + 0.5 * float(time[1] - time[0])) / period))
    comparison_time = completed_cycles * period
    end = _interpolate_columns(time, values, comparison_time)
    previous_cycle = _interpolate_columns(time, values, comparison_time - period)
    cycle_difference = end - previous_cycle

    abc_mask = np.asarray([
        name.endswith(("_A", "_B", "_C")) or name in {"v_A", "v_B", "v_C", "i_A", "i_B", "i_C"}
        for name in names
    ])
    dq_mask = np.asarray([name in DQ_NAMES for name in names])
    angle_mask = np.asarray([name in ANGLE_NAMES for name in names])
    abc_relative = _relative_error(cycle_difference[abc_mask], previous_cycle[abc_mask])
    dq_relative = _relative_error(cycle_difference[dq_mask], previous_cycle[dq_mask])

    abc_max = float(np.max(abc_relative)) if np.any(abc_mask) else float("nan")
    dq_max = float(np.max(dq_relative)) if np.any(dq_mask) else float("nan")
    angle_advance_error = (
        float(np.max(np.abs(cycle_difference[angle_mask] - 2.0 * np.pi)))
        if np.any(angle_mask)
        else 0.0
    )
    finite = bool(np.all(np.isfinite(values)))
    audited_mask = abc_mask | dq_mask
    bounded_ratio = float(
        np.max(np.abs(end[audited_mask]))
        / max(np.max(np.abs(previous_cycle[audited_mask])), 1.0)
    )
    passed = (
        well_initialized
        and converged
        and finite
        and abc_max <= args.periodic_tolerance
        and dq_max <= args.dq_tolerance
        and angle_advance_error <= args.angle_tolerance
        and bounded_ratio <= args.max_growth_ratio
    )

    print("Kundur EMT periodic steady-state audit")
    print(f"  initialization method:       {args.initialization_method}")
    print(f"  PV replacement generators:  {args.pv_generators or 'none'}")
    print(f"  simulated cycles:            {args.cycles}")
    print(f"  well initialized/converged:  {well_initialized}/{converged}")
    print(f"  all values finite:           {finite}")
    print(f"  ABC one-cycle relative error:{abc_max: .12e} (limit {args.periodic_tolerance:.3e})")
    print(f"  dq one-cycle relative drift: {dq_max: .12e} (limit {args.dq_tolerance:.3e})")
    print(f"  PLL cycle-angle error:       {angle_advance_error: .12e} (limit {args.angle_tolerance:.3e})")
    print(f"  audited magnitude ratio:     {bounded_ratio: .12e} (limit {args.max_growth_ratio:.3e})")
    print(f"  verdict:                     {'PASS' if passed else 'FAIL'}")
    print(f"  raw snapshot:                {snapshot}")
    print(f"  full log:                    {log_file}")
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycles", type=int, default=3, help="Undisturbed 60-Hz cycles to simulate.")
    parser.add_argument("--frequency", type=float, default=60.0, help="Frequency used to choose run duration.")
    parser.add_argument("--initialization-method", default="ConsistentNewton")
    parser.add_argument(
        "--pv-generators",
        default="1",
        help="Comma-separated one-based generator numbers replaced by Level-1 PV models (default: 1).",
    )
    parser.add_argument("--periodic-tolerance", type=float, default=1e-4)
    parser.add_argument("--dq-tolerance", type=float, default=1e-5)
    parser.add_argument("--angle-tolerance", type=float, default=1e-4)
    parser.add_argument("--max-growth-ratio", type=float, default=2.0)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).with_name("kundur_periodic_steady_state_results"),
    )
    args = parser.parse_args()
    if args.cycles < 2:
        parser.error("--cycles must be at least 2 for a one-cycle comparison")
    if args.frequency <= 0.0:
        parser.error("--frequency must be positive")
    return run_experiment(args)


if __name__ == "__main__":
    raise SystemExit(main())
