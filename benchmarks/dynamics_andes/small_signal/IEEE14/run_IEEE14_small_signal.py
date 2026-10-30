# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Run the complete IEEE14 ANDES-versus-VeraGrid small-signal benchmark."""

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

from benchmarks.dynamics_andes.small_signal.IEEE14.ieee14_benchmark_case import build_ieee14_rms_benchmark_grid
from benchmarks.dynamics_andes.small_signal.IEEE14.ieee14_dynamic_model import get_ieee14_andes_style_state_labels
from benchmarks.dynamics_andes.small_signal.small_signal_result_files import save_small_signal_result_files
from benchmarks.dynamics_andes.small_signal.small_signal_results_comparison import compare_result_folders
from benchmarks.dynamics_andes.small_signal.small_signal_timing import save_benchmark_timings


def run_ieee14_small_signal(show_figures: bool = False) -> None:
    """Calculate, save and compare the IEEE14 small-signal result.

    :param show_figures: Display figures after the PNG files have been saved.
    :return: None.
    """
    workflow_start: float = time.perf_counter()
    timings: dict[str, float] = dict()

    # 1. Build the physical network and attach its RMS dynamic models.
    build_start: float = time.perf_counter()
    grid: gce.MultiCircuit = build_ieee14_rms_benchmark_grid()
    timings["case_and_model_build"] = time.perf_counter() - build_start

    # 2. Solve the operating point used to initialize the dynamic equations.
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
        raise RuntimeError("The IEEE14 power-flow warm-up did not converge.")

    # Only the second solve is retained as the comparable warm power flow.
    power_flow = PowerFlowDriver(grid, power_flow_options)
    power_flow_start: float = time.perf_counter()
    power_flow.run()
    timings["power_flow"] = time.perf_counter() - power_flow_start
    if bool(power_flow.results.converged):
        pass
    else:
        raise RuntimeError("The warm IEEE14 power flow did not converge.")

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
    save_small_signal_result_files(
        results=driver.results,
        power_flow_results=power_flow.results,
        output_directory=results_directory,
        state_labels=get_ieee14_andes_style_state_labels(),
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
        case_label="IEEE14",
        timings=timings,
        state_count=int(driver.results.state_matrix.shape[0]),
        mode_count=int(driver.results.eigenvalues.size),
    )

    # 5. Compare the fresh result with the saved ANDES reference and create PNGs.
    compare_result_folders(
        veragrid_results_dir=results_directory,
        andes_results_dir=results_directory.parent / "ANDES",
        case_label="IEEE14",
        output_dir=results_directory.parent / "comparison",
        show_figures=show_figures,
    )


if __name__ == "__main__":
    run_ieee14_small_signal()
else:
    pass
