# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Import, explicitly initialize and simulate the DFIG RMS v5 for five seconds.

Run this file with the repository root and ``src`` configured as Python source
roots, as in the project IDE. ``main(output_directory=...)`` can redirect the
artifacts; the default is ``DFIG_RMS_v5_no_events`` beside this script.

The current parser supplies ElmVac terminal regulation. Initialization applies
the original audit's 47 declarations for 34 signals, eight dpos/qpos seeds and
sixteen LPF state seeds. A consistent algebraic projection and a row-scaled
hybr continuation reconcile the filters before starting the transient.

The companion numerical snapshot preserves the validated Backward Euler trial:
Armijo damping down to 2**-40, full procedural rollback and step halving after
a failed attempt. No procedural initial value is imposed from PowerFactory.
The source DGS, audit and general engine integrator are left unchanged.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Tuple

import numpy as np
import scipy.optimize as spo
import matplotlib.pyplot as plt

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Simulations.Rms.initialization_rms import project_initial_algebraic_state
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Utils.procedural_logic import GradientLimiterLogic, SampledValueLogic, ProceduralLogicBase
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Var
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod
from trunk.dynamics.dgs_DFIG_T4_results.dfig_trial_backward_euler import BackEulerImplicitIntegration


class TrialProblem(RmsProblemDae):
    """Report progress without changing the model or procedural memories."""

    __slots__ = ()

    def report_progress2(self, index: int, total: int) -> None:
        """Print sparse progress updates during the five-second trajectory.

        :param index: Current macro step.
        :param total: Number of macro steps.
        :return: None.
        """
        if index % 1000 == 0:
            print(f'PROGRESS {index}/{total}', flush=True)
        else:
            pass


class FilterConstraint:
    """Provide the historical row-scaled residual and Jacobian to MINPACK hybr."""

    __slots__ = ('problem', 'seed', 'pairs', 'dx', 'fraction', 'weights', 'offset')

    def __init__(self, problem: RmsProblemDae, seed: np.ndarray, pairs: np.ndarray) -> None:
        """Bind fixed non-filter states and the sixteen filter/input column pairs.

        :param problem: Explicitly initialized RMS problem.
        :param seed: Best consistent projection before continuation.
        :param pairs: State and input vector columns.
        """
        self.problem: RmsProblemDae = problem
        self.seed: np.ndarray = seed.copy()
        self.pairs: np.ndarray = pairs
        self.dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
        self.fraction: float = 0.0
        self.offset: int = problem.get_states_number()
        self.weights: np.ndarray = np.ones(seed.size - self.offset, dtype=float)
        # Use the same fixed row weights as the original successful continuation.
        jacobian: np.ndarray = self.jacobian(seed[self.offset:])
        self.weights[:] = 1.0 / np.maximum(np.max(np.abs(jacobian), axis=1), 1.0)

    def constrain(self, algebraic: np.ndarray) -> np.ndarray:
        """Set each LPF state to the current continuation blend.

        :param algebraic: Algebraic unknowns supplied by MINPACK.
        :return: Full vector with all non-filter states retained.
        """
        values: np.ndarray = self.seed.copy()
        values[self.offset:] = algebraic
        values[self.pairs[:, 0]] = ((1.0 - self.fraction) * self.seed[self.pairs[:, 0]]
                                   + self.fraction * values[self.pairs[:, 1]])
        return values

    def __call__(self, algebraic: np.ndarray) -> np.ndarray:
        """Evaluate the scaled algebraic residual at the constrained states.

        :param algebraic: Current algebraic candidate.
        :return: Fixed row-scaled residual.
        """
        values: np.ndarray = self.constrain(algebraic)
        residual: np.ndarray = self.problem.rhs_algebraic(values, self.dx)
        return self.weights * residual

    def jacobian(self, algebraic: np.ndarray) -> np.ndarray:
        """Apply the LPF state/input chain rule to the algebraic Jacobian.

        :param algebraic: Current algebraic candidate.
        :return: Scaled dense reduced Jacobian expected by hybr.
        """
        values: np.ndarray = self.constrain(algebraic)
        full: np.ndarray = self.problem.evaluate_equation_jacobian(values, self.dx).toarray()[self.offset:, :]
        reduced: np.ndarray = full[:, self.offset:].copy()
        state_column: int
        input_column: int
        for state_column, input_column in self.pairs:
            reduced[:, input_column - self.offset] += self.fraction * full[:, state_column]
        return self.weights[:, None] * reduced


def prepare_model(grid: MultiCircuit, audit_path: Path, output: Path) -> List[Tuple[Var, Var]]:
    """Apply audited algebraic equations, eight output seeds and sixteen LPF seeds.

    :param grid: Fresh model from the current DGS parser.
    :param audit_path: Original DFIG audit with the selected algebraic equations.
    :param output: Directory for the exact substitutions applied.
    :return: LPF state/input pairs in imported model order.
    """
    blocks: List[Block] = list(block for device in grid.get_injection_devices_iter()
                               if device.idtag in ('965', '966')
                               for block in device.rms_model.get_all_blocks())
    assert len(blocks) > 0
    owners: dict[int, List[Tuple[Block, Var]]] = dict()
    block: Block
    variable: Var
    owner: Block
    for block in blocks:
        for variable in block.init_eqs:
            entries: List[Tuple[Block, Var]] | None = owners.get(variable.uid, None)
            if entries is None:
                owners[variable.uid] = list(((block, variable),))
            else:
                entries.append((block, variable))
    audit: str = audit_path.read_text()
    section: str = audit.split('## Ecuaciones del modelo en los 61 casos')[1].split('## Prueba RMS')[0]
    expressions: set[str] = set(line.split('|')[4].strip().strip('`')
                                for line in section.splitlines() if '| algebraica |' in line)
    selected: dict[int, BinOp] = dict()
    equation: BinOp
    for block in blocks:
        for equation in block.algebraic_eqs:
            if (isinstance(equation, BinOp) and equation.op == '-' and isinstance(equation.left, Var)
                    and equation.left.uid in owners and not equation.right.contains_var(equation.left)
                    and str(equation) in expressions):
                selected[equation.left.uid] = equation
            else:
                pass
    declaration_count: int = 0
    uid: int
    lines: List[str] = list(('uid\tvariable\tblock\tprevious\treplacement',))
    for uid, equation in selected.items():
        for block, variable in owners[uid]:
            lines.append(f'{uid}\t{variable.name}\t{block.name}\t{block.init_eqs[variable]}\t{equation.right}')
            block.init_eqs[variable] = equation.right
            declaration_count += 1
    (output / 'substitutions.tsv').write_text('\n'.join(lines) + '\n')
    print(f'AUDIT SUBSTITUTIONS signals={len(selected)}, entries={declaration_count}', flush=True)
    assert len(selected) == 34 and declaration_count == 47, 'The DFIG audit selection has changed'
    # Break only the eight positive-sequence output/state cycles selected in the trial.
    output_count: int = 0
    pairs: List[Tuple[Var, Var]] = list()
    for block in blocks:
        if block.name == 'LPF' and len(block.state_vars) == len(block.in_vars) == 1:
            state: Var = block.state_vars[0]
            inlet: Var = block.in_vars[0]
            for owner, variable in owners.get(state.uid, list()):
                owner.init_eqs[variable] = inlet
            block.init_eqs[state] = inlet
            pairs.append((state, inlet))
            if len(block.out_vars) == 1 and block.out_vars[0].name in ('dpos', 'qpos'):
                for owner, variable in owners[block.out_vars[0].uid]:
                    owner.init_eqs[variable] = inlet
                output_count += 1
            else:
                pass
        else:
            pass
    assert output_count == 8 and len(pairs) == 16
    print(f'FILTER SEEDS positive_outputs={output_count}, states={len(pairs)}', flush=True)
    return pairs


def reconcile(problem: RmsProblemDae, filter_vars: List[Tuple[Var, Var]], output: Path) -> np.ndarray:
    """Reproduce the first-projection, best-gap selection and hybr continuation.

    :param problem: Explicitly initialized current RMS problem.
    :param filter_vars: The sixteen filter state/input identities.
    :param output: Directory for startup diagnostics.
    :return: Best algebraically consistent initial vector stored in init_guess.
    """
    x0: np.ndarray = problem.get_x0()
    dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
    problem.reset_boundary_update_state(0.0)
    problem.update_variable_params(0.0, x_snapshot=x0, scheduled_t=0.0)
    problem.update_with_current_parameters(0.0, x0)
    before: float = float(np.max(np.abs(problem.rhs_algebraic(x0, dx))))
    sample: np.ndarray
    initialized: bool
    residual: float
    sample, initialized, residual = project_initial_algebraic_state(
        problem, initial_values=x0, differential_values=dx, tolerance=1e-6, max_iter=80)
    print(f'INITIAL PROJECTION before={before:.12g}, after={residual:.12g}, converged={initialized}', flush=True)
    assert initialized
    pairs: np.ndarray = np.array([(problem.uid2idx_vars[state.uid], problem.uid2idx_vars[inlet.uid])
                                  for state, inlet in filter_vars], dtype=int)
    best: np.ndarray = sample.copy()
    best_gap: float = float(np.max(np.abs(best[pairs[:, 0]] - best[pairs[:, 1]])))
    history: list[dict] = list()
    rounds: int = 0
    failed: bool = False
    while rounds < 12 and not failed and best_gap >= 1e-8:
        candidate: np.ndarray = sample.copy()
        candidate[pairs[:, 0]] = sample[pairs[:, 1]]
        sample, initialized, residual = project_initial_algebraic_state(
            problem, initial_values=candidate, differential_values=dx, tolerance=1e-6, max_iter=80)
        gap: float = float(np.max(np.abs(sample[pairs[:, 0]] - sample[pairs[:, 1]])))
        history.append(dict(converged=bool(initialized), residual=residual, gap=gap))
        print(f'RESEED PROJECTION converged={initialized}, residual={residual:.12g}, gap={gap:.12g}', flush=True)
        if initialized and gap < best_gap:
            best = sample.copy()
            best_gap = gap
        else:
            pass
        failed = not initialized
        rounds += 1
    constraint: FilterConstraint = FilterConstraint(problem, best, pairs)
    z: np.ndarray = best[constraint.offset:].copy()
    reached: float = 0.0
    increment: float = 0.125
    attempts: list[dict] = list()
    while reached < 1.0 and increment >= 1e-6 and len(attempts) < 120:
        constraint.fraction = min(1.0, reached + increment)
        solution: spo.OptimizeResult = spo.root(
            constraint, z, jac=constraint.jacobian, method='hybr', options=dict(maxfev=500, xtol=1e-10))
        joint_residual: float = float(np.max(np.abs(problem.rhs_algebraic(constraint.constrain(solution.x), dx))))
        accepted: bool = joint_residual < 1e-6
        attempts.append(dict(fraction=constraint.fraction, residual=joint_residual, accepted=accepted))
        print(f'CONTINUATION lambda={constraint.fraction:.9g}, residual={joint_residual:.9g}, accepted={accepted}', flush=True)
        if accepted:
            reached = constraint.fraction
            z = solution.x.copy()
            increment = min(0.25, increment * 1.5)
        else:
            increment *= 0.5
    constraint.fraction = reached
    best = constraint.constrain(z)
    uid: int
    index: int
    for uid, index in problem.uid2idx_vars.items():
        problem.init_guess[uid] = float(best[index])
    report: dict = dict(initial_residual_before=before, projected_residual=float(np.max(np.abs(problem.rhs_algebraic(best, dx)))),
                        continuation_fraction=reached, reconciliation=history, attempts=attempts,
                        max_state_rate=float(np.max(np.abs(problem.rhs_state(best, dx)))))
    (output / 'initialization.json').write_text(json.dumps(report, indent=2))
    print(f'RECONCILED lambda={reached:.9g}, |g|={report["projected_residual"]:.12g}', flush=True)
    return best


def main(output_directory: Path | None = None) -> None:
    """Import the DFIG with the current parser and run the historical no-event trial.

    :param output_directory: Artifact destination, or None for the local no-event result folder.
    :return: None. Import diagnostics, initialization, trajectory and figure are saved.
    """
    repository: Path = Path(__file__).resolve().parents[3]
    output: Path = (Path(__file__).resolve().parent / 'DFIG_RMS_v5_no_events'
                    if output_directory is None else output_directory.resolve())
    output.mkdir(parents=True, exist_ok=True)
    reference: Path = repository / 'trunk/dynamics/DFIG_RMS_v5_powerfactory_reference'
    logger: Logger = Logger()
    grid: MultiCircuit = dgs_to_circuit(str(reference / 'DFIG_RMS_v5_Export_complete.dgs'),
        use_dynamic_information=True, dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    print(f'CURRENT ENGINE {gce.__file__}', flush=True)
    filters: List[Tuple[Var, Var]] = prepare_model(
        grid, repository / 'trunk/dynamics/DFIG_RMS_v5_initialization_audit.md', output)
    # ElmVac terminal regulation is supplied by the current parser without adjustment.
    pf: gce.PowerFlowResults = gce.power_flow(grid)
    bus2: int = next(index for index, bus in enumerate(grid.buses) if bus.name == 'BUS2')
    print(f'POWER FLOW converged={bool(pf.converged)}, BUS2={pf.voltage[bus2]}', flush=True)
    assert pf.converged and abs(abs(pf.voltage[bus2]) - 1.0) < 1e-6
    options: RmsOptions = RmsOptions(time_step=0.001, simulation_time=5.0, tolerance=1e-6,
        use_block_string_cache=False, initialization_method=RmsInitializationMethod.Explicit)
    problem: TrialProblem = TrialProblem(grid, options, pf, logger=logger)
    problem.set_events_group(RmsEventsGroup(name='DFIG without events'))
    sample: np.ndarray = reconcile(problem, filters, output)
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem, t0=0.0, t_end=5.0, h=0.001, max_iter=80, tolerance=1e-6)
    solver.macro_times = np.concatenate((np.arange(11) * 1e-3,
        0.01 + np.arange(1, 901) * 1e-4, 0.1 + np.arange(1, 9001) * 1e-4,
        1.0 + np.arange(1, 4001) * 1e-3))
    solver.steps = solver.macro_times.size - 1
    solver.t = np.empty(solver.steps + 1, dtype=float)
    solver.y = np.empty((solver.steps + 1, problem.get_all_vars_number()), dtype=float)
    solver.retries = list()
    solver.accepted_substeps = 0
    solver.first_accepted_step = 0.0
    memories: list[dict] = list()
    logic: ProceduralLogicBase
    for logic in problem._procedural_logic_updater.logic_entries:
        if (isinstance(logic, (SampledValueLogic, GradientLimiterLogic))
                and ('__proc_lastvalue_' in logic.output_var_name
                     or '__proc_gradlim_const_' in logic.output_var_name)):
            memories.append(dict(name=logic.output_var_name,
                                 value=float(problem._variable_parameters_values[logic.output_idx])))
        else:
            pass
    print(f'NATURAL MEMORIES {memories}', flush=True)
    times: np.ndarray
    states: np.ndarray
    initialized: bool
    converged: bool
    times, states, initialized, converged = solver.simulate()
    np.savez_compressed(output / 'trajectory.npz', time=times, values=states)
    # Resolve the DC-link state by its initialized value rather than a historical index.
    dc_candidates: List[int] = list(problem.uid2idx_vars[variable.uid]
        for variable in problem._state_vars if variable.name == '1/s__x')
    dc_column: int = dc_candidates[int(np.argmax(np.abs(sample[dc_candidates])))]
    power_columns: List[int] = list(problem.uid2idx_vars[variable.uid]
        for variable in problem._algebraic_vars if variable.name in ('Pl0', 'Pr0'))
    columns: List[int] = list((dc_column,))
    columns.extend(power_columns)
    names: List[str] = list(('time_s', 'Vdc_V'))
    names.extend(variable.name for variable in problem._algebraic_vars if variable.name in ('Pl0', 'Pr0'))
    np.savetxt(output / 'trajectory.csv', np.column_stack((times, states[:, columns])),
               delimiter=',', header=','.join(names), comments='')
    report: dict = dict(initialized=bool(initialized), converged=bool(converged), last_time=float(times[-1]),
        samples=int(times.size), accepted_substeps=solver.accepted_substeps, retries=solver.retries,
        first_accepted_step=solver.first_accepted_step, finite=bool(np.all(np.isfinite(states))),
        initial_difference=float(np.max(np.abs(states[0] - sample))),
        Vdc_min=float(np.min(states[:, dc_column])), Vdc_max=float(np.max(states[:, dc_column])),
        Vdc_final=float(states[-1, dc_column]), natural_memories=memories,
        bus2_vm=float(abs(pf.voltage[bus2])), source_compensation_applied=False)
    (output / 'result.json').write_text(json.dumps(report, indent=2))
    logger.to_csv(output / 'diagnostics.csv')
    figure: plt.Figure
    axis: plt.Axes
    figure, axis = plt.subplots(figsize=(9, 4))
    axis.plot(times, states[:, dc_column], linewidth=1.2)
    axis.set(xlabel='Tiempo [s]', ylabel='Vdc [V]', title='DFIG RMS — parser actual, sin eventos')
    axis.grid(True, alpha=0.3)
    figure.tight_layout()
    figure.savefig(output / 'Vdc.png', dpi=160)
    plt.close(figure)
    print(f'RESULT {json.dumps(report)}', flush=True)


if __name__ == '__main__':
    main()
