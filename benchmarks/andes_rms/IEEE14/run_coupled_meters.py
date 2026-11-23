"""Attach frequency-meter states to IEEE14 buses and rerun the speed event."""
from pathlib import Path
import shutil
import sys
import time

import numpy as np

from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Templates.Rms.excitation_systems.ieeex1_ieeest_rms_template import _get_bus_frequency_measurement_block
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.enumerations import VarPowerFlowReferenceType
import VeraGridEngine.api as gce
sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
from benchmarks.dynamics_andes.fixtures import load_benchmark_grid
from benchmarks.dynamics_andes.RMS.rms_simulation import engine_results_directory, run_veragrid_rms_benchmark


def main() -> None:
    """Save the modified case and run its coupled IEEE14 event.

    :return: None.
    """
    started: float = time.perf_counter()
    grid: gce.MultiCircuit = load_benchmark_grid('IEEE14')
    for bus_index in (2, 0, 1):
        bus = grid.buses[bus_index]
        meter: Block = _get_bus_frequency_measurement_block(grid.var_factory, f'BusFreq_{bus_index + 1}')
        angle: Var = bus.rms_model.external_mapping[VarPowerFlowReferenceType.Va]
        meter.update_equations_bulk(dict([(meter.in_vars[0], angle)]))
        bus.rms_model.children.append(meter)
    destination: Path = Path(__file__).resolve().parent
    logger = FileSave(circuit=grid, file_name=str(destination / 'ieee14_coupled_meters.veragrid')).save()
    assert not logger.has_errors()
    grid = gce.open_file(str(destination / 'ieee14_coupled_meters.veragrid'))
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-14, max_iter=25,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=False, orthogonalize_controls=False,
        apply_temperature_correction=False, branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=True, initialize_angles=False, generate_report=False,
    )
    timing: np.ndarray = run_veragrid_rms_benchmark(
        grid=grid, power_flow_options=options, system_name='IEEE14', scenario_name='event_coupled_meters',
        case_build_seconds=time.perf_counter() - started, workflow_start=started,
        simulation_time=2.0, speed_perturbation_pu=0.0, event_time=0.2, event_state_step_pu=1e-4,
    )
    source: Path = engine_results_directory('IEEE14', 'VeraGrid', 'event_coupled_meters')
    shutil.copytree(source, destination / 'event_coupled_meters' / 'VeraGrid', dirs_exist_ok=True)
    print('VeraGrid timings:', timing)


if __name__ == '__main__':
    main()
else:
    pass
