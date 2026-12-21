"""Run IEEE39 with the ten ANDES frequency meters attached to its buses."""
from pathlib import Path
import shutil
import sys
import time

import numpy as np
import pandas as pd

from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Templates.Rms.excitation_systems.ieeex1_ieeest_rms_template import _get_bus_frequency_measurement_block
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.enumerations import VarPowerFlowReferenceType
import VeraGridEngine.api as gce

sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
from benchmarks.dynamics_andes.RMS.rms_simulation import engine_results_directory, run_veragrid_rms_benchmark


def main() -> None:
    """Save and reopen the augmented fixture, then run its base scenario.

    :return: None.
    """
    started: float = time.perf_counter()
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'ieee39.veragrid'))
    meters: pd.DataFrame = pd.read_excel(root / 'ieee39_full.xlsx', sheet_name='BusFreq')
    assert len(meters) == 10 and np.allclose(meters['Tf'], 0.02) and np.allclose(meters['Tw'], 0.02)
    for _, row in meters.iterrows():
        bus_number: int = int(row['bus'])
        bus = grid.buses[bus_number - 1]
        meter: Block = _get_bus_frequency_measurement_block(grid.var_factory, f'BusFreq_{bus_number}')
        angle: Var = bus.rms_model.external_mapping[VarPowerFlowReferenceType.Va]
        meter.update_equations_bulk(dict([(meter.in_vars[0], angle)]))
        bus.rms_model.children.append(meter)
    case_path: Path = root / 'ieee39_coupled_meters.veragrid'
    logger = FileSave(circuit=grid, file_name=str(case_path)).save()
    assert not logger.has_errors()
    grid = gce.open_file(str(case_path))
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-12, max_iter=25,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=True, orthogonalize_controls=True,
        apply_temperature_correction=False, branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=False, initialize_angles=False, generate_report=False,
    )
    timing: np.ndarray = run_veragrid_rms_benchmark(
        grid=grid, power_flow_options=options, system_name='IEEE39_coupled_meters', scenario_name='base',
        case_build_seconds=time.perf_counter() - started, workflow_start=started,
        simulation_time=1.0, speed_perturbation_pu=1e-4,
    )
    source: Path = engine_results_directory('IEEE39_coupled_meters', 'VeraGrid', 'base')
    shutil.copytree(source, root / 'base_coupled_meters' / 'VeraGrid', dirs_exist_ok=True)
    print('VeraGrid timings:', timing)


if __name__ == '__main__':
    main()
else:
    pass
