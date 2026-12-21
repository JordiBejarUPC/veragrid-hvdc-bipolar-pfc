"""Verify saved ST2CUT observable columns against compiled algebraic UIDs."""
from pathlib import Path
import sys

import pandas as pd

from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
import VeraGridEngine.api as gce

sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main(case: str, scenario: str, metrics_path: Path, output_file: str, count: int, algebraic_count: int) -> None:
    """Check each observable UID and saved algebraic-vector position.

    :param case: Saved case filename.
    :param scenario: Saved scenario directory.
    :param metrics_path: Observable comparison CSV path.
    :param output_file: Output binding CSV filename.
    :param count: Expected number of observable algebraic variables.
    :param algebraic_count: Expected total number of algebraic variables.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / case))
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
    pf, _, _ = run_power_flow_twice(grid=grid, options=options)
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.001, 2.0, 1e-6, 1000), pf_results=pf)
    directory: Path = root / scenario
    columns: list[str] = list(pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv', nrows=0).columns[1:])
    assert len(columns) == len(problem.algebraic_vars) == algebraic_count
    metrics: pd.DataFrame = pd.read_csv(metrics_path, dtype={'veragrid_uid': str})
    rows: list[dict[str, str | int]] = list()
    for _, row in metrics.iterrows():
        uid: int = int(row['veragrid_uid'])
        position: int = next(index for index, variable in enumerate(problem.algebraic_vars) if variable.uid == uid)
        assert columns[position] == row['veragrid_column']
        rows.append(dict(andes_variable=str(row['andes_variable']), bus=int(row['bus']), uid=str(uid),
                         saved_column=columns[position], algebraic_index=position))
    assert len(set(row['uid'] for row in rows)) == count
    pd.DataFrame(rows).to_csv(directory / output_file, index=False)


if __name__ == '__main__':
    root: Path = Path(__file__).resolve().parent
    main('wecc179_stabilizer_observables.veragrid', 'event_stabilizer_observables',
         root / 'event_stabilizer_observables/stabilizer_observable_metrics.csv', 'observable_bindings.csv', 35, 2648)
    main('wecc179_input_observables.veragrid', 'event_input_observables',
         root / 'event_input_observables/input_observable_metrics.csv', 'observable_bindings.csv', 29, 2677)
    main('wecc179_input_observables.veragrid', 'event_input_observables',
         root / 'event_stabilizer_observables/stabilizer_observable_metrics.csv', 'earlier_observable_bindings.csv', 35, 2677)
else:
    pass
