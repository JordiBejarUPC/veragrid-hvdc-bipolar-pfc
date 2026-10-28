# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Run the WECC 179-bus VeraGrid RMS time-domain benchmark from PyCharm."""

from __future__ import annotations

import time

from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
import VeraGridEngine.api as gce

from benchmarks.dynamics_andes.RMS.rms_simulation import run_veragrid_rms_benchmark
from benchmarks.dynamics_andes.RMS.rms_results_comparison import compare_rms_case
from benchmarks.dynamics_andes.small_signal.WECC179.wecc179_benchmark_case import build_wecc179_rms_benchmark_grid
from benchmarks.dynamics_andes.small_signal.WECC179.wecc179_dynamic_model import get_wecc179_andes_style_state_labels
from benchmarks.dynamics_andes.small_signal.WECC179.wecc179_dynamic_model import load_wecc179_dynamic_tables
from benchmarks.dynamics_andes.small_signal.WECC179.wecc179_dynamic_model import Wecc179DynamicTables


def main() -> None:
    """Build, run and compare the WECC179 base and event RMS scenarios.

    :return: None.
    """
    # 1. Keep the model labels and power-flow options beside the run sequence.
    dynamic_tables: Wecc179DynamicTables = load_wecc179_dynamic_tables()
    power_flow_options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR,
        retry_with_other_methods=False,
        verbose=0,
        initialize_with_existing_solution=True,
        tolerance=1.0e-9,
        max_iter=50,
        control_q=False,
        control_taps_modules=False,
        control_taps_phase=False,
        control_remote_voltage=False,
        orthogonalize_controls=True,
        apply_temperature_correction=False,
        branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False,
        ignore_single_node_islands=False,
        trust_radius=1.0,
        backtracking_parameter=0.05,
        use_stored_guess=False,
        initialize_angles=False,
        generate_report=False,
    )

    # 2. Run and compare the one-second base scenario.
    workflow_start: float = time.perf_counter()
    build_start: float = time.perf_counter()
    grid: gce.MultiCircuit = build_wecc179_rms_benchmark_grid()
    build_seconds: float = time.perf_counter() - build_start
    run_veragrid_rms_benchmark(
        grid=grid,
        power_flow_options=power_flow_options,
        system_name="WECC179",
        scenario_name="base",
        case_build_seconds=build_seconds,
        workflow_start=workflow_start,
        canonical_state_labels=get_wecc179_andes_style_state_labels(dynamic_tables),
    )
    compare_rms_case(system_name="WECC179", scenario_name="base")

    # 3. Build a fresh grid, run the event scenario and compare it.
    workflow_start = time.perf_counter()
    build_start = time.perf_counter()
    grid = build_wecc179_rms_benchmark_grid()
    build_seconds = time.perf_counter() - build_start
    run_veragrid_rms_benchmark(
        grid=grid,
        power_flow_options=power_flow_options,
        system_name="WECC179",
        scenario_name="event",
        case_build_seconds=build_seconds,
        workflow_start=workflow_start,
        canonical_state_labels=get_wecc179_andes_style_state_labels(dynamic_tables),
        simulation_time=2.0,
        speed_perturbation_pu=0.0,
        event_time=0.2,
        event_state_step_pu=1.0e-4,
    )
    compare_rms_case(system_name="WECC179", scenario_name="event")


if __name__ == "__main__":
    main()
else:
    pass
