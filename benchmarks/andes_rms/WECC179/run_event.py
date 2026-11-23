"""Run the WECC179 event once in each engine using the existing RMS benchmark."""

import sys
import time

import numpy as np

# Select the local ANDES checkout used by this audit before importing the runner.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')

from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import run_andes_rms
from benchmarks.dynamics_andes.RMS.rms_simulation import run_veragrid_rms_benchmark
from benchmarks.dynamics_andes.fixtures import load_benchmark_grid
from benchmarks.dynamics_andes.small_signal.WECC179.wecc179_dynamic_model import get_wecc179_andes_style_state_labels
from benchmarks.dynamics_andes.small_signal.WECC179.wecc179_dynamic_model import load_wecc179_dynamic_tables
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
import VeraGridEngine.api as gce


def main() -> None:
    """Run the event once per engine with the benchmark's documented settings.

    :return: None.
    """
    # The runners write their trajectories to the existing benchmark results tree.
    andes_timings: np.ndarray = run_andes_rms(
        system_name='WECC179', scenario_name='event', simulation_time=2.0,
        speed_perturbation_pu=0.0, event_time=0.2, event_state_step_pu=1e-4,
    )
    workflow_start: float = time.perf_counter()
    grid: gce.MultiCircuit = load_benchmark_grid('WECC179')
    build_seconds: float = time.perf_counter() - workflow_start
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False,
        verbose=0, initialize_with_existing_solution=True, tolerance=1e-9,
        max_iter=50, control_q=False, control_taps_modules=False,
        control_taps_phase=False, control_remote_voltage=False,
        orthogonalize_controls=True, apply_temperature_correction=False,
        branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False,
        trust_radius=1.0, backtracking_parameter=0.05, use_stored_guess=False,
        initialize_angles=False, generate_report=False,
    )
    veragrid_timings: np.ndarray = run_veragrid_rms_benchmark(
        grid=grid, power_flow_options=options, system_name='WECC179',
        scenario_name='event', case_build_seconds=build_seconds,
        canonical_state_labels=get_wecc179_andes_style_state_labels(load_wecc179_dynamic_tables()),
        workflow_start=workflow_start, simulation_time=2.0,
        speed_perturbation_pu=0.0, event_time=0.2, event_state_step_pu=1e-4,
    )
    print('ANDES timing:', andes_timings)
    print('VeraGrid timing:', veragrid_timings)


if __name__ == '__main__':
    main()
else:
    pass
