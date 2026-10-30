# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Run the complete NPCC140 ANDES-versus-VeraGrid small-signal benchmark."""

from __future__ import annotations

from pathlib import Path
import time

from VeraGridEngine.enumerations import DynamicIntegrationMethod
from VeraGridEngine.enumerations import RmsInitializationMethod
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_driver import SmallSignalStabilityRmsDriver
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_options import RmsSmallSignalStabilityOptions
import VeraGridEngine.api as gce

from benchmarks.dynamics_andes.small_signal.NPCC140.npcc140_benchmark_case import build_npcc140_rms_benchmark_grid
from benchmarks.dynamics_andes.small_signal.NPCC140.npcc140_dynamic_model import get_npcc140_andes_style_state_labels
from benchmarks.dynamics_andes.small_signal.NPCC140.npcc140_dynamic_model import load_npcc140_dynamic_tables
from benchmarks.dynamics_andes.small_signal.NPCC140.npcc140_dynamic_model import Npcc140DynamicTables
from benchmarks.dynamics_andes.small_signal.small_signal_result_files import save_small_signal_result_files
from benchmarks.dynamics_andes.small_signal.small_signal_results_comparison import compare_result_folders
from benchmarks.dynamics_andes.small_signal.small_signal_timing import save_benchmark_timings


def run_npcc140_small_signal(show_figures: bool = False) -> None:
    """Calculate, save and compare the NPCC140 small-signal result.

    :param show_figures: Display figures after the PNG files have been saved.
    :return: None.
    """
    workflow_start: float = time.perf_counter()
    timings: dict[str, float] = dict()

    # 1. Import the network and attach the benchmark's RMS dynamic models.
    build_start: float = time.perf_counter()
    grid: gce.MultiCircuit = build_npcc140_rms_benchmark_grid()
    timings["case_and_model_build"] = time.perf_counter() - build_start

    # 2. Solve the operating point used to initialize the dynamic equations.
    power_flow_options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR,
        retry_with_other_methods=False,
        verbose=0,
        initialize_with_existing_solution=True,
        tolerance=1.0e-10,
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
    # The first solve initializes reusable numerical code and is not compared.
    power_flow: PowerFlowDriver = PowerFlowDriver(grid, power_flow_options)
    power_flow_warmup_start: float = time.perf_counter()
    power_flow.run()
    timings["diagnostic_power_flow_warmup"] = (
        time.perf_counter() - power_flow_warmup_start
    )
    if bool(power_flow.results.converged):
        pass
    else:
        raise RuntimeError("The NPCC140 power-flow warm-up did not converge.")

    # Only the second solve is retained as the comparable warm power flow.
    power_flow = PowerFlowDriver(grid, power_flow_options)
    power_flow_start: float = time.perf_counter()
    power_flow.run()
    timings["power_flow"] = time.perf_counter() - power_flow_start
    if bool(power_flow.results.converged):
        pass
    else:
        raise RuntimeError("The warm NPCC140 power flow did not converge.")

    # 3. Initialize the RMS problem and calculate its complete modal spectrum.
    rms_options: RmsOptions = RmsOptions(
        time_step=0.001,
        simulation_time=10.0,
        tolerance=1.0e-6,
        integration_method=DynamicIntegrationMethod.DaeBackEuler,
        initialization_method=RmsInitializationMethod.Explicit,
        use_init_values=False,
        max_iter=1000,
        verbose=0,
    )
    small_signal_options: RmsSmallSignalStabilityOptions = RmsSmallSignalStabilityOptions(
        ss_assessment_time=0.0
    )
    initialization_start: float = time.perf_counter()
    driver: SmallSignalStabilityRmsDriver = SmallSignalStabilityRmsDriver(
        grid=grid,
        rms_options=rms_options,
        sss_options=small_signal_options,
        pf_results=power_flow.results,
    )
    timings["rms_problem_build_initialization_symbolic_to_numeric"] = (
        time.perf_counter() - initialization_start
    )
    # Run the complete driver once before measurement so Numba and numerical-
    # library caches have the same warm status as in the measured ANDES call.
    # This first call is recorded separately and excluded from both totals.
    warmup_start: float = time.perf_counter()
    driver.run()
    timings["diagnostic_small_signal_warmup"] = time.perf_counter() - warmup_start

    # Measure the second complete driver call on the same initialized problem.
    # Its results are the values exported and compared against ANDES.
    calculation_start: float = time.perf_counter()
    driver.run()
    timings["small_signal_total"] = time.perf_counter() - calculation_start

    # 4. Save only numerical results in the same state order used by ANDES.
    results_directory: Path = (
        Path(__file__).resolve().parent / "results" / "VeraGrid"
    )
    export_start: float = time.perf_counter()
    dynamic_tables: Npcc140DynamicTables = load_npcc140_dynamic_tables()
    save_small_signal_result_files(
        results=driver.results,
        power_flow_results=power_flow.results,
        output_directory=results_directory,
        state_labels=get_npcc140_andes_style_state_labels(dynamic_tables),
    )
    timings["result_export"] = time.perf_counter() - export_start
    timings["normal_workflow_total"] = (
        time.perf_counter()
        - workflow_start
        - timings["diagnostic_power_flow_warmup"]
        - timings["diagnostic_small_signal_warmup"]
    )
    save_benchmark_timings(
        output_directory=results_directory,
        engine_label="VeraGrid",
        case_label="NPCC140",
        timings=timings,
        state_count=int(driver.results.state_matrix.shape[0]),
        mode_count=int(driver.results.eigenvalues.size),
    )

    # 5. Compare the fresh result with the saved ANDES reference and create PNGs.
    compare_result_folders(
        veragrid_results_dir=results_directory,
        andes_results_dir=results_directory.parent / "ANDES",
        case_label="NPCC140",
        output_dir=results_directory.parent / "comparison",
        show_figures=show_figures,
    )


if __name__ == "__main__":
    run_npcc140_small_signal()
else:
    pass
