"""Check the compiled ST2CUT state Jacobian against finite differences."""
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
import VeraGridEngine.api as gce

sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Check the three stabilizer-state derivatives in both saved fixtures.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    cases: tuple[str, ...] = ('ieee14_st2cut_zero_t3.veragrid', 'ieee14_st2cut_andes_form.veragrid')
    records: list[tuple[str, str, str, float, float]] = list()
    full_records: list[tuple[str, int, str, int, str, float, float, float]] = list()
    summaries: list[tuple[str, int, int, int, int, float]] = list()
    for case in cases:
        grid: gce.MultiCircuit = gce.open_file(str(root / case))
        options: PowerFlowOptions = PowerFlowOptions(
            solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
            initialize_with_existing_solution=True, tolerance=1e-14, max_iter=25,
            control_q=False, control_taps_modules=False, control_taps_phase=False,
            control_remote_voltage=False, orthogonalize_controls=False,
            apply_temperature_correction=False, branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
            distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
            backtracking_parameter=0.05, use_stored_guess=True, initialize_angles=False, generate_report=False)
        power_flow, _, _ = run_power_flow_twice(grid=grid, options=options)
        problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.01, 1.0, 1e-10, 1000),
                                               pf_results=power_flow)
        problem.set_events_group(RmsEventsGroup(name='ST2CUT compiled Jacobian'))
        problem.reset_boundary_update_state(0.0)
        pss: Block = next(child for child in grid.generators[1].rms_model.children if any(
            variable.name == 'WO_x' for variable in child.state_vars))
        names: tuple[str, ...] = ('L1_y', 'WO_x', 'LL1_x')
        variables: list[Var] = list(next(variable for variable in pss.state_vars if variable.name == name) for name in names)
        indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in variables)
        state: np.ndarray = problem.get_x0().copy()
        derivative: np.ndarray = problem.get_dx0().copy()
        jacobian: np.ndarray = problem.get_fx_ct(state, derivative).toarray()
        full_jacobian: np.ndarray = problem.evaluate_equation_jacobian(state, derivative).toarray()
        baseline: np.ndarray = problem.evaluate_equations(state, derivative).copy()
        columns: list[Var] = list(problem.state_vars)
        columns.extend(problem.algebraic_vars)
        assert len(columns) == state.size and full_jacobian.shape == (baseline.size, state.size)
        worst: float = 0.0
        count: int = 0
        non_smooth: int = 0
        for column_index, variable in enumerate(columns):
            full_step: float = 1e-6 * max(1.0, abs(float(state[column_index])))
            upper_full: np.ndarray = state.copy()
            lower_full: np.ndarray = state.copy()
            upper_full[column_index] += full_step
            lower_full[column_index] -= full_step
            upper_rhs: np.ndarray = problem.evaluate_equations(upper_full, derivative).copy()
            lower_rhs: np.ndarray = problem.evaluate_equations(lower_full, derivative).copy()
            central: np.ndarray = (upper_rhs - lower_rhs) / (2.0 * full_step)
            left: np.ndarray = (baseline - lower_rhs) / full_step
            right: np.ndarray = (upper_rhs - baseline) / full_step
            delta: np.ndarray = np.abs(full_jacobian[:, column_index] - central)
            threshold: np.ndarray = 1e-5 * (1.0 + np.abs(full_jacobian[:, column_index]) + np.abs(central))
            suspect: np.ndarray = np.flatnonzero(delta > threshold)
            worst = max(worst, float(np.max(delta)))
            for row_index in suspect:
                left_right: float = float(abs(left[row_index] - right[row_index]))
                if row_index < len(problem.state_vars):
                    row_name: str = problem.state_vars[int(row_index)].name
                else:
                    row_name = 'algebraic equation'
                if left_right > 1e-5 * (1.0 + abs(left[row_index]) + abs(right[row_index])):
                    non_smooth += 1
                else:
                    pass
                count += 1
                full_records.append((case, int(row_index), row_name, column_index, variable.name,
                                     float(full_jacobian[row_index, column_index]), float(central[row_index]), left_right))
        summaries.append((case, baseline.size, state.size, count, non_smooth, worst))
        increment: float = 1e-6
        for column, variable in enumerate(variables):
            upper: np.ndarray = state.copy()
            lower: np.ndarray = state.copy()
            upper[indices[column]] += increment
            lower[indices[column]] -= increment
            finite: np.ndarray = (problem.rhs_state(upper, derivative).copy() -
                                  problem.rhs_state(lower, derivative).copy()) / (2.0 * increment)
            for row, output in enumerate(variables):
                analytic: float = float(jacobian[indices[row], indices[column]])
                numerical: float = float(finite[indices[row]])
                records.append((case, output.name, variable.name, analytic, numerical))
    frame: pd.DataFrame = pd.DataFrame(records, columns=['case', 'equation', 'variable', 'compiled', 'finite_difference'])
    assert np.max(np.abs(frame['compiled'] - frame['finite_difference'])) < 1e-7
    observed: pd.DataFrame = frame[(frame['equation'] == 'LL1_x') & (frame['variable'] == 'WO_x')]
    assert np.allclose(observed['compiled'].to_numpy(dtype=float), [0.0, 10.0])
    frame.to_csv(root / 'compiled_jacobian_check.csv', index=False)
    pd.DataFrame(full_records, columns=['case', 'equation_row', 'state_name_if_state_row', 'variable_column', 'variable_name',
                                        'compiled', 'finite_difference', 'left_right_difference']).to_csv(
        root / 'full_jacobian_discrepancies.csv', index=False)
    pd.DataFrame(summaries, columns=['case', 'equation_count', 'variable_count', 'discrepant_entries',
                                     'with_left_right_difference', 'max_absolute_difference']).to_csv(
        root / 'full_jacobian_summary.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(1, 2, figsize=(8, 4))
    for index, case in enumerate(cases):
        selected: pd.DataFrame = frame[frame['case'] == case]
        matrix: np.ndarray = selected.pivot(index='equation', columns='variable', values='compiled').reindex(
            index=names, columns=names).to_numpy(dtype=float)
        image = axes[index].imshow(matrix, cmap='coolwarm', vmin=-10, vmax=10)
        axes[index].set_xticks(range(3), names, rotation=45)
        axes[index].set_yticks(range(3), names)
        axes[index].set_title('Original' if index == 0 else 'Controlled')
    figure.colorbar(image, ax=axes.tolist(), label='State derivative Jacobian')
    figure.savefig(root / 'compiled_jacobian_check.png', dpi=160, bbox_inches='tight')
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
