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
ANGLE_NAMES = {"theta", "theta_abs_", "theta_pll"}


def audit_trajectory(
    time: np.ndarray, values: np.ndarray, names: np.ndarray, frequency: float,
) -> dict[str, float | str]:
    """Measure recurrence from the first cycle, including every solution column.

    Compare the complete overlapping waveforms one period apart. A comparison
    of only the last two cycle boundaries can hide an initialization transient
    or a transient that happens to cross zero at those boundaries. Normalize
    each column by its first-cycle peak (at least one), and account explicitly
    for electrical angles that advance by 2*pi each cycle.
    """
    if (not np.isfinite(frequency) or frequency <= 0.0 or len(time) < 3
            or not np.all(np.isfinite(time)) or not np.all(np.diff(time) > 0.0)
            or values.shape != (len(time), len(names))
            or not np.all(np.isfinite(values))):
        raise ValueError("The audit requires finite, increasing times and a finite solution matrix")
    period = 1.0 / frequency
    if time[-1] - time[0] < 2.0 * period - 1e-12:
        raise ValueError("The audit requires at least two complete fundamental cycles")

    sample_indices = np.flatnonzero(time + period <= time[-1] + 1e-12)
    sample_times = np.minimum(time[sample_indices] + period, time[-1])
    right = np.clip(np.searchsorted(time, sample_times), 1, len(time) - 1)
    left = right - 1
    weights = ((sample_times - time[left]) / (time[right] - time[left]))[:, None]
    shifted = values[left] + weights * (values[right] - values[left])
    difference = shifted - values[sample_indices]
    angle_mask = np.isin(names, list(ANGLE_NAMES))
    difference[:, angle_mask] -= 2.0 * np.pi
    periodic_mask = ~angle_mask
    if not np.any(periodic_mask):
        raise ValueError("No periodic variables were found in the snapshot")
    first_cycle = time <= time[0] + period + 1e-12
    scale = np.maximum(np.max(np.abs(values[first_cycle]), axis=0), 1.0)
    errors = np.abs(difference[:, periodic_mask]) / scale[periodic_mask]
    row, column = np.unravel_index(np.argmax(errors), errors.shape)
    actual_column = int(np.flatnonzero(periodic_mask)[column])

    stationary_mask = np.asarray([
        name in DQ_NAMES or name.startswith(("y_gov", "y_exciter", "y_stabilizer"))
        or name == "y2_3_gov" for name in names
    ])
    stationary_drift = (
        float(np.max(np.abs(values[:, stationary_mask] - values[0, stationary_mask])
                     / scale[stationary_mask])) if np.any(stationary_mask) else 0.0
    )
    return {
        "initial_cycle_error": float(np.max(errors[0])),
        "waveform_error": float(np.max(errors)),
        "stationary_drift": stationary_drift,
        "angle_error": float(np.max(np.abs(difference[:, angle_mask]))) if np.any(angle_mask) else 0.0,
        "worst_variable": f"{names[actual_column]} (column {actual_column})",
        "worst_time": float(time[sample_indices[row]]),
    }


def run_experiment(args: argparse.Namespace) -> int:
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    snapshot = args.snapshot.resolve() if args.snapshot else output_dir / "kundur_periodic_steady_state.npz"
    log_file = output_dir / "kundur_periodic_steady_state.log"
    script = args.script.resolve()
    if args.snapshot is None:
        environment = os.environ.copy()
        environment.update({
            "VERAGRID_KUNDUR_EMT_INITIALIZATION_METHOD": args.initialization_method,
            "VERAGRID_KUNDUR_EMT_SIMULATION_TIME": str(args.cycles / args.frequency),
            "VERAGRID_KUNDUR_EMT_PLOTS": "0",
            "VERAGRID_KUNDUR_EMT_SHOW_PLOTS": "0",
            "VERAGRID_KUNDUR_EMT_VERBOSE": "0",
            "VERAGRID_KUNDUR_EMT_RESULT_SNAPSHOT": str(snapshot),
            "VERAGRID_EMT_INIT_CACHE_DIR": str(output_dir / "initialization_cache"),
            "MPLCONFIGDIR": str(output_dir / "matplotlib"),
            "VERAGRID_KUNDUR_PV_GENERATORS": args.pv_generators,
        })
        if args.unbalanced:
            environment["VERAGRID_KUNDUR_EMT_UNBALANCED"] = "1"
        if args.time_step is not None:
            environment["VERAGRID_KUNDUR_EMT_TIME_STEP"] = str(args.time_step)
        completed = subprocess.run(
            [sys.executable, str(script)], cwd=output_dir, env=environment,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False,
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
        unbalanced = bool(data["unbalanced"]) if "unbalanced" in data else (
            args.unbalanced or script.name == "emt_kundur_unbalanced.py"
            or os.environ.get("VERAGRID_KUNDUR_EMT_UNBALANCED") == "1"
        )
    try:
        audit = audit_trajectory(time, values, names, frequency)
    except ValueError as error:
        print(f"Kundur periodic audit failed: {error}")
        return 1

    # Under unbalance, synchronous-frame quantities may contain 2*f ripple.
    # They must still repeat each cycle; constancy applies only to balanced runs.
    stationary_ok = unbalanced or audit["stationary_drift"] <= args.dq_tolerance
    passed = (well_initialized and converged and stationary_ok
              and audit["waveform_error"] <= args.periodic_tolerance
              and audit["angle_error"] <= args.angle_tolerance)
    print("Kundur EMT periodic steady-state audit")
    print(f"  snapshot:                    {snapshot}")
    print(f"  simulated cycles:            {(time[-1] - time[0]) * frequency:.6f}")
    print(f"  well initialized/converged:  {well_initialized}/{converged}")
    print(f"  initial-to-first-cycle error:{audit['initial_cycle_error']: .12e}")
    print(f"  full-waveform cycle error:   {audit['waveform_error']: .12e} (limit {args.periodic_tolerance:.3e})")
    print(f"  worst variable/time:         {audit['worst_variable']} at {audit['worst_time']:.9f} s")
    print(f"  stationary whole-run drift:  {audit['stationary_drift']: .12e}"
          + (" (constancy not required under unbalance)" if unbalanced else f" (limit {args.dq_tolerance:.3e})"))
    print(f"  cycle-angle advance error:   {audit['angle_error']: .12e} (limit {args.angle_tolerance:.3e})")
    print(f"  verdict:                     {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycles", type=int, default=3, help="Undisturbed 60-Hz cycles to simulate.")
    parser.add_argument("--frequency", type=float, default=60.0, help="Frequency used to choose run duration.")
    parser.add_argument("--initialization-method", default="Explicit")
    parser.add_argument("--script", type=Path, default=KUNDUR_SCRIPT, help="Kundur example to execute.")
    parser.add_argument("--snapshot", type=Path, help="Audit an existing result snapshot without rerunning.")
    parser.add_argument("--unbalanced", action="store_true", help="Use unbalanced loads; audit dq periodicity without requiring constancy.")
    parser.add_argument("--time-step", type=float, help="Override the example time step.")
    parser.add_argument(
        "--pv-generators",
        default="",
        help="Comma-separated one-based generator numbers replaced by Level-1 PV models (default: none).",
    )
    parser.add_argument("--periodic-tolerance", type=float, default=1e-6)
    parser.add_argument("--dq-tolerance", type=float, default=1e-5)
    parser.add_argument("--angle-tolerance", type=float, default=1e-4)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).with_name("kundur_periodic_steady_state_results"),
    )
    args = parser.parse_args()
    if args.cycles < 2:
        parser.error("--cycles must be at least 2 for a one-cycle comparison")
    if args.time_step is not None and args.time_step <= 0.0:
        parser.error("--time-step must be positive")
    if args.frequency <= 0.0:
        parser.error("--frequency must be positive")
    return run_experiment(args)


if __name__ == "__main__":
    raise SystemExit(main())
