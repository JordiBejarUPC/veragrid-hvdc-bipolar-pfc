"""Expose WECC IEEEST inputs and disabled ST2CUT inputs as algebraic outputs."""
from pathlib import Path
import shutil
import sys
import time

import numpy as np
import pandas as pd

from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.api as gce

sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
from benchmarks.dynamics_andes.RMS.rms_simulation import engine_results_directory, run_veragrid_rms_benchmark


def main() -> None:
    """Save, reopen and run the fixture with 29 additional input observables.

    :return: None.
    """
    started: float = time.perf_counter()
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'wecc179_stabilizer_observables.veragrid'))
    workbook: Path = root / 'wecc_full.xlsx'
    exciters: pd.DataFrame = pd.concat(list(pd.read_excel(workbook, sheet_name=sheet)[['idx', 'syn']]
                                            for sheet in ('ESST3A', 'EXST1', 'ESDC2A')), ignore_index=True)
    machines: pd.DataFrame = pd.read_excel(workbook, sheet_name='GENROU')
    count: int = 0
    for sheet in ('ST2CUT', 'IEEEST'):
        source: pd.DataFrame = pd.read_excel(workbook, sheet_name=sheet)
        linked: pd.DataFrame = source.merge(exciters, left_on='avr', right_on='idx',
                                             validate='many_to_one', suffixes=('', '_exciter'))
        linked = linked.merge(machines[['idx', 'gen']], left_on='syn', right_on='idx',
                              validate='many_to_one', suffixes=('', '_machine'))
        for _, setting in linked.iterrows():
            ordinal: int = int(str(setting['idx']).split('_')[-1])
            generator = grid.generators[int(setting['gen']) - 1]
            block: Block = next(child for child in generator.rms_model.get_all_blocks() if child.name == f"{setting['avr']} {sheet}")
            if sheet == 'ST2CUT':
                assert int(setting['MODE2']) == 0 and float(setting['T2']) == 0.0
                output_name: str = f'obs_ST2_{ordinal}_L2_y'
                expression: Expr = Const(0.0)
            else:
                assert int(setting['MODE']) == 3
                state: Var = next(variable for variable in block.state_vars if variable.name == 'LL2_x')
                derivative: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs) if variable.uid == state.uid)
                t4: Var = next(variable for variable in block.event_dict if variable.name == 'T4')
                output_name = f'obs_IEEEST_{ordinal}_input'
                expression = state + t4 * derivative
            output: Var = grid.var_factory.add_var(output_name)
            block.algebraic_vars.append(output)
            block.algebraic_eqs.append(output - expression)
            block.init_eqs[output] = expression
            count += 1
    assert count == 29
    case_path: Path = root / 'wecc179_input_observables.veragrid'
    logger = FileSave(circuit=grid, file_name=str(case_path)).save()
    assert not logger.has_errors()
    grid = gce.open_file(str(case_path))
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
    timing: np.ndarray = run_veragrid_rms_benchmark(
        grid=grid, power_flow_options=options, system_name='WECC179_input_observables', scenario_name='event',
        case_build_seconds=time.perf_counter() - started, workflow_start=started,
        simulation_time=2.0, speed_perturbation_pu=0.0, event_time=0.2, event_state_step_pu=1e-4,
    )
    source_directory: Path = engine_results_directory('WECC179_input_observables', 'VeraGrid', 'event')
    shutil.copytree(source_directory, root / 'event_input_observables' / 'VeraGrid', dirs_exist_ok=True)
    print('VeraGrid timings:', timing)


if __name__ == '__main__':
    main()
else:
    pass
