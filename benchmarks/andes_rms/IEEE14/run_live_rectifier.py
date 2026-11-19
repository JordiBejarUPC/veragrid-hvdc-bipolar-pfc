"""Run IEEE14 with one ESST3A source computed as a live algebraic variable."""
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
from benchmarks.dynamics_andes.RMS.rms_simulation import engine_results_directory, run_veragrid_rms_benchmark
from benchmarks.dynamics_andes.small_signal.IEEE14.ieee14_dynamic_model import get_ieee14_andes_style_state_labels


def main() -> None:
    """Modify only generator 1's ESST3A VE and run the event benchmark.

    :return: None.
    """
    start: float = time.perf_counter()
    grid: gce.MultiCircuit = load_benchmark_grid('IEEE14')
    first: Block = next(block for generator in grid.generators for block in generator.rms_model.children
                        if block.name == 'ieee14_gen_1_ESST3A')
    source: Var = next(variable for variable in first.event_dict if variable.name == 'VE')
    source_expression: Expr = first.event_dict.pop(source)
    first.algebraic_vars.append(source)
    first.algebraic_eqs.append(source - source_expression)
    first.init_eqs[source] = source_expression
    build_seconds: float = time.perf_counter() - start
    destination: Path = Path(__file__).resolve().parent
    logger = FileSave(circuit=grid, file_name=str(destination / 'ieee14_live_rectifier.veragrid')).save()
    assert not logger.has_errors()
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
        scenario_name='event_live_rectifier', case_build_seconds=build_seconds,
        workflow_start=start, canonical_state_labels=get_ieee14_andes_style_state_labels(),
        simulation_time=2.0, speed_perturbation_pu=0.0, event_time=0.2, event_state_step_pu=1e-4,
    )
    source_directory: Path = engine_results_directory('IEEE14', 'VeraGrid', 'event_live_rectifier')
    shutil.copytree(source_directory, destination / 'event_live_rectifier' / 'VeraGrid', dirs_exist_ok=True)
    print('VeraGrid timing:', timings)


if __name__ == '__main__':
    main()
else:
    pass
