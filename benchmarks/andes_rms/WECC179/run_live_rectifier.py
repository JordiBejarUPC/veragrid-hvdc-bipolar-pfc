"""Run an isolated WECC fixture variant with one live ESST3A source."""
from pathlib import Path
import shutil
import time

import numpy as np

from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.fixtures import load_benchmark_grid
from benchmarks.dynamics_andes.RMS.rms_simulation import engine_results_directory
from benchmarks.dynamics_andes.RMS.rms_simulation import run_veragrid_rms_benchmark
from benchmarks.dynamics_andes.small_signal.WECC179.wecc179_dynamic_model import get_wecc179_andes_style_state_labels
from benchmarks.dynamics_andes.small_signal.WECC179.wecc179_dynamic_model import load_wecc179_dynamic_tables


def main() -> None:
    """Change only the first exciter's source from initialized parameter to algebraic.

    :return: None.
    """
    start: float = time.perf_counter()
    grid: gce.MultiCircuit = load_benchmark_grid('WECC179')
    first: Block = next(block for generator in grid.generators for block in generator.rms_model.children
                        if block.name == 'GENROU_1 ESST3A')
    source: Var = next(variable for variable in first.event_dict if variable.name == 'VE')
    live_expression: Expr = first.event_dict.pop(source)
    # Preserve its original initial expression but solve it at every runtime step.
    first.algebraic_vars.append(source)
    first.algebraic_eqs.append(source - live_expression)
    first.init_eqs[source] = live_expression
    build_seconds: float = time.perf_counter() - start
    destination: Path = Path(__file__).resolve().parent
    logger = FileSave(circuit=grid, file_name=str(destination / 'wecc179_live_rectifier.veragrid')).save()
    assert not logger.has_errors()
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
    timings: np.ndarray = run_veragrid_rms_benchmark(
        grid=grid, power_flow_options=options, system_name='WECC179',
        scenario_name='event_live_rectifier', case_build_seconds=build_seconds,
        canonical_state_labels=get_wecc179_andes_style_state_labels(load_wecc179_dynamic_tables()),
        workflow_start=start, simulation_time=2.0, speed_perturbation_pu=0.0,
        event_time=0.2, event_state_step_pu=1e-4,
    )
    source_directory: Path = engine_results_directory('WECC179', 'VeraGrid', 'event_live_rectifier')
    shutil.copytree(source_directory, destination / 'event_live_rectifier' / 'VeraGrid', dirs_exist_ok=True)
    print('VeraGrid timing:', timings)


if __name__ == '__main__':
    main()
else:
    pass
