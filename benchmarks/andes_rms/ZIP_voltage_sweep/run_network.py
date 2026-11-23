"""Run a saved IEEE14 network with a ZIP load after a generator speed step."""
from pathlib import Path
import shutil
import time

import numpy as np

from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Templates.Rms.load_characteristics.load_zip_template import ZIPLoadBuild
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.fixtures import load_benchmark_grid
from benchmarks.dynamics_andes.RMS.rms_simulation import engine_results_directory, run_veragrid_rms_benchmark
from benchmarks.dynamics_andes.small_signal.IEEE14.ieee14_dynamic_model import get_ieee14_andes_style_state_labels


def main() -> None:
    """Save, reopen, and run a ZIP-equipped benchmark network.

    :return: None.
    """
    start: float = time.perf_counter()
    destination: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = load_benchmark_grid('IEEE14')
    load = grid.loads[0]
    load.rms_model = ZIPLoadBuild(grid.var_factory, Pl0=-load.P / grid.Sbase,
                                  Ql0=-load.Q / grid.Sbase).block
    case_path: Path = destination / 'ieee14_zip.veragrid'
    logger = FileSave(circuit=grid, file_name=str(case_path)).save()
    assert not logger.has_errors()
    grid = gce.open_file(str(case_path))
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-14, max_iter=25,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=False, orthogonalize_controls=False,
        apply_temperature_correction=False,
        branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False,
        trust_radius=1.0, backtracking_parameter=0.05, use_stored_guess=True,
        initialize_angles=False, generate_report=False,
    )
    timings: np.ndarray = run_veragrid_rms_benchmark(
        grid=grid, power_flow_options=options, system_name='IEEE14',
        scenario_name='event_zip_capture', case_build_seconds=time.perf_counter() - start,
        workflow_start=start, canonical_state_labels=get_ieee14_andes_style_state_labels(),
        simulation_time=1.0, speed_perturbation_pu=0.0, event_time=0.2, event_state_step_pu=0.01,
    )
    source: Path = engine_results_directory('IEEE14', 'VeraGrid', 'event_zip_capture')
    shutil.copytree(source, destination / 'VeraGrid', dirs_exist_ok=True)
    print('VeraGrid timings:', timings)


if __name__ == '__main__':
    main()
else:
    pass
