# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Run the IEEE 14-bus VeraGrid RMS time-domain benchmark from PyCharm."""

from __future__ import annotations

import time

from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
import VeraGridEngine.api as gce

from benchmarks.dynamics_andes.RMS.rms_simulation import run_veragrid_rms_benchmark
from benchmarks.dynamics_andes.RMS.rms_results_comparison import compare_rms_case
from benchmarks.dynamics_andes.small_signal.IEEE14.ieee14_dynamic_model import get_ieee14_andes_style_state_labels
from benchmarks.dynamics_andes.small_signal.IEEE14.ieee14_benchmark_case import build_ieee14_rms_benchmark_grid


def main() -> None:
    """Build, run and compare the IEEE14 base and event RMS scenarios.

    :return: None.
    """
    # 1. Keep the complete power-flow setup visible in the executable file.
    power_flow_options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR,
        retry_with_other_methods=False,
        verbose=0,
        initialize_with_existing_solution=True,
        tolerance=1.0e-14,
        max_iter=25,
        control_q=False,
        control_taps_modules=False,
        control_taps_phase=False,
        control_remote_voltage=False,
        orthogonalize_controls=False,
        apply_temperature_correction=False,
        branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False,
        ignore_single_node_islands=False,
        trust_radius=1.0,
        backtracking_parameter=0.05,
        use_stored_guess=True,
        initialize_angles=False,
        generate_report=False,
    )

    # 2. Run and compare the one-second base scenario.
    workflow_start: float = time.perf_counter()
    build_start: float = time.perf_counter()
    grid: gce.MultiCircuit = build_ieee14_rms_benchmark_grid()
    build_seconds: float = time.perf_counter() - build_start
    run_veragrid_rms_benchmark(
        grid=grid,
        power_flow_options=power_flow_options,
        system_name="IEEE14",
        scenario_name="base",
        case_build_seconds=build_seconds,
        workflow_start=workflow_start,
        canonical_state_labels=get_ieee14_andes_style_state_labels(),
    )
    compare_rms_case(system_name="IEEE14", scenario_name="base")

    # 3. Build a fresh grid, run the event scenario and compare it.
    workflow_start = time.perf_counter()
    build_start = time.perf_counter()
    grid = build_ieee14_rms_benchmark_grid()
    build_seconds = time.perf_counter() - build_start
    run_veragrid_rms_benchmark(
        grid=grid,
        power_flow_options=power_flow_options,
        system_name="IEEE14",
        scenario_name="event",
        case_build_seconds=build_seconds,
        workflow_start=workflow_start,
        canonical_state_labels=get_ieee14_andes_style_state_labels(),
        simulation_time=2.0,
        speed_perturbation_pu=0.0,
        event_time=0.2,
        event_state_step_pu=1.0e-4,
    )
    compare_rms_case(system_name="IEEE14", scenario_name="event")


if __name__ == "__main__":
    main()
else:
    pass
