# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Run the DFIG RMS v5 trial of ``run_dfig_rms.py`` with general initialization rules.

Run this file with the repository root and ``src`` configured as Python source
roots, as ``run_dfig_rms.py``.

``run_dfig_rms.prepare_model`` selects what it changes with a hand-written audit
file, block names (``LPF``, ``dpos``/``qpos``) and device identifiers. This
script replaces that selection by two rules read from the equations of every
RMS model of the circuit; the reconciliation and the simulation are those of
``run_dfig_rms.py``, unchanged.

Rule 2, declared-at-rest lag: a state whose derivative is ``(u - x) / T``,
with ``u`` a variable and ``T`` free of ``x``, and whose declared initial value
is its own output (``inc(x) = y`` with ``y = x`` among the model equations),
starts at ``u``. The declaration says the lag is at rest but closes a cycle;
the input breaks it. A lag with a literal declared value keeps it: forcing the
two ``1/(1+sT)`` lags of the GSC inner loop (``inc = 0``) to their inputs made
the first integration step fail.

Rule 1, the equation wins: an algebraic variable with a declared initial value
and a direct assignment ``v - expression = 0`` (``v`` absent from the
expression) starts at the expression. The declared value is kept only when the
substitution would close a cycle in the initialization graph.

The changes are made in memory on ``init_eqs``. This validates the rules before
any of them is written in the engine.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Set, Tuple

import numpy as np
import matplotlib.pyplot as plt

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Parents.injection_parent import InjectionParent
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Const, Expr, Var
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod
from trunk.dynamics.dgs_DFIG_T4_results.dfig_trial_backward_euler import BackEulerImplicitIntegration
from trunk.dynamics.dgs_DFIG_T4_results.run_dfig_rms import TrialProblem, reconcile


def get_model_blocks(grid: MultiCircuit) -> List[Block]:
    """
    Return every block of every injection RMS model of the circuit.

    :param grid: Imported circuit.
    :return: Blocks in device and model order.
    """
    blocks: List[Block] = list()
    device: InjectionParent
    for device in grid.get_injection_devices_iter():
        if device.rms_model.empty():
            pass
        else:
            block: Block
            for block in device.rms_model.get_all_blocks():
                blocks.append(block)
    return blocks


def get_init_owners(blocks: List[Block]) -> Dict[int, List[Tuple[Block, Var]]]:
    """
    Map each variable with declared initial values to the blocks that declare them.

    :param blocks: Model blocks.
    :return: Declaring block and variable key per variable uid.
    """
    owners: Dict[int, List[Tuple[Block, Var]]] = dict()
    block: Block
    for block in blocks:
        variable: Var
        for variable in block.init_eqs:
            entries: List[Tuple[Block, Var]] | None = owners.get(variable.uid, None)
            if entries is None:
                owners[variable.uid] = list(((block, variable),))
            else:
                entries.append((block, variable))
    return owners


def get_lag_input(state: Var, derivative: Expr) -> Var | None:
    """
    Return the input of a first-order lag, or None when the derivative has another form.

    :param state: State variable.
    :param derivative: Its derivative, expected as ``(u - x) / T``.
    :return: The input ``u`` when it is a variable and ``T`` is free of the state.
    """
    inlet: Var | None = None
    if isinstance(derivative, BinOp) and derivative.op == '/' and isinstance(derivative.left, BinOp):
        difference: BinOp = derivative.left
        if (difference.op == '-' and isinstance(difference.right, Var) and difference.right.uid == state.uid
                and isinstance(difference.left, Var) and not derivative.right.contains_var(state)):
            inlet = difference.left
        else:
            pass
    else:
        pass
    return inlet


def reaches(start: Expr, target_uid: int, dependencies: Dict[int, Expr]) -> bool:
    """
    Tell whether an initialization expression depends on a variable.

    :param start: Expression whose dependencies are followed.
    :param target_uid: Variable looked for.
    :param dependencies: Current initialization expression per variable uid.
    :return: True when the variable is reached through the initialization graph.
    """
    found: bool = False
    seen: Set[int] = set()
    pending: List[Var] = list(start.get_vars())
    while len(pending) > 0 and not found:
        variable: Var = pending.pop()
        if variable.uid == target_uid:
            found = True
        elif variable.uid in seen:
            pass
        else:
            seen.add(variable.uid)
            expression: Expr | None = dependencies.get(variable.uid, None)
            if expression is None or isinstance(expression, Const):
                pass
            else:
                pending.extend(expression.get_vars())
    return found


def apply_general_rules(grid: MultiCircuit, output: Path) -> List[Tuple[Var, Var]]:
    """
    Apply the lag-at-rest rule and the equation-wins rule to every RMS model in memory.

    :param grid: Fresh model from the current DGS parser.
    :param output: Directory for the list of substitutions applied.
    :return: Lag state and input pairs, in model order.
    """
    blocks: List[Block] = get_model_blocks(grid)
    owners: Dict[int, List[Tuple[Block, Var]]] = get_init_owners(blocks)
    lines: List[str] = list(('rule\tuid\tvariable\tblock\tprevious\treplacement',))
    block: Block
    owner: Block
    variable: Var
    equation: Expr

    # Direct assignments of the model: v - expression = 0 without v in the expression.
    assignments: Dict[int, Expr] = dict()
    for block in blocks:
        for equation in block.algebraic_eqs:
            if (isinstance(equation, BinOp) and equation.op == '-' and isinstance(equation.left, Var)
                    and not equation.right.contains_var(equation.left)):
                assignments[equation.left.uid] = equation.right
            else:
                pass

    # Rule 2: a lag declared at its own output starts at its input.
    pairs: List[Tuple[Var, Var]] = list()
    for block in blocks:
        position: int
        for position in range(len(block.state_vars)):
            state: Var = block.state_vars[position]
            inlet: Var | None = get_lag_input(state, block.state_eqs[position])
            declared_at_output: bool = False
            for owner, variable in owners.get(state.uid, list()):
                declared: Expr = owner.init_eqs[variable]
                if isinstance(declared, Const):
                    pass
                elif reaches(declared, state.uid, assignments):
                    declared_at_output = True
                else:
                    pass
            if inlet is None or not declared_at_output:
                pass
            else:
                for owner, variable in owners.get(state.uid, list()):
                    lines.append(f'lag\t{state.uid}\t{state.name}\t{owner.name}\t{owner.init_eqs[variable]}\t{inlet}')
                    owner.init_eqs[variable] = inlet
                lines.append(f'lag\t{state.uid}\t{state.name}\t{block.name}\t{block.init_eqs.get(state, None)}\t{inlet}')
                block.init_eqs[state] = inlet
                pairs.append((state, inlet))

    # Initialization graph after rule 2: one expression per variable uid.
    dependencies: Dict[int, Expr] = dict()
    for block in blocks:
        expression: Expr
        for variable, expression in block.init_eqs.items():
            dependencies[variable.uid] = expression

    # Rule 1: a direct algebraic assignment replaces the declared initial value,
    # unless that would close a cycle.
    replaced: int = 0
    entries: int = 0
    kept: int = 0
    for block in blocks:
        for equation in block.algebraic_eqs:
            if (isinstance(equation, BinOp) and equation.op == '-' and isinstance(equation.left, Var)
                    and equation.left.uid in owners and not equation.right.contains_var(equation.left)):
                target: Var = equation.left
                if reaches(equation.right, target.uid, dependencies):
                    kept += 1
                    lines.append(f'kept\t{target.uid}\t{target.name}\t{block.name}\t'
                                 f'{dependencies.get(target.uid, None)}\t{equation.right}')
                else:
                    for owner, variable in owners[target.uid]:
                        lines.append(f'equation\t{target.uid}\t{target.name}\t{owner.name}\t'
                                     f'{owner.init_eqs[variable]}\t{equation.right}')
                        owner.init_eqs[variable] = equation.right
                        entries += 1
                    dependencies[target.uid] = equation.right
                    replaced += 1
            else:
                pass
    (output / 'substitutions.tsv').write_text('\n'.join(lines) + '\n')
    print(f'GENERAL RULES lag_states={len(pairs)}, equation_signals={replaced}, entries={entries}, '
          f'kept_declared_to_avoid_cycle={kept}', flush=True)
    return pairs


def main(output_directory: Path | None = None) -> None:
    """
    Import the DFIG, apply the general rules and run the reconciliation and trial of ``run_dfig_rms.py``.

    :param output_directory: Artifact destination, or None for the local result folder.
    :return: None. Initialization, trajectory and figure are saved.
    """
    repository: Path = Path(__file__).resolve().parents[3]
    output: Path = (Path(__file__).resolve().parent / 'DFIG_RMS_v5_general_rules'
                    if output_directory is None else output_directory.resolve())
    output.mkdir(parents=True, exist_ok=True)
    reference: Path = repository / 'trunk/dynamics/DFIG_RMS_v5_powerfactory_reference'
    logger: Logger = Logger()
    grid: MultiCircuit = dgs_to_circuit(str(reference / 'DFIG_RMS_v5_Export_complete.dgs'),
                                        use_dynamic_information=True,
                                        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)

    # The only difference with run_dfig_rms.py: rules instead of the audit selection.
    lags: List[Tuple[Var, Var]] = apply_general_rules(grid, output)

    pf: gce.PowerFlowResults = gce.power_flow(grid)
    bus2: int = next(index for index, bus in enumerate(grid.buses) if bus.name == 'BUS2')
    print(f'POWER FLOW converged={bool(pf.converged)}, BUS2={pf.voltage[bus2]}', flush=True)
    assert pf.converged and abs(abs(pf.voltage[bus2]) - 1.0) < 1e-6
    options: RmsOptions = RmsOptions(time_step=0.001, simulation_time=5.0, tolerance=1e-6,
                                     use_block_string_cache=False,
                                     initialization_method=RmsInitializationMethod.Explicit)
    problem: TrialProblem = TrialProblem(grid, options, pf, logger=logger)
    problem.set_events_group(RmsEventsGroup(name='DFIG without events'))
    sample: np.ndarray = reconcile(problem, lags, output)

    # Same integrator set-up and time grid as run_dfig_rms.py.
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
    times: np.ndarray
    states: np.ndarray
    initialized: bool
    converged: bool
    times, states, initialized, converged = solver.simulate()
    np.savez_compressed(output / 'trajectory.npz', time=times, values=states)

    dc_candidates: List[int] = list(problem.uid2idx_vars[variable.uid]
                                    for variable in problem._state_vars if variable.name == '1/s__x')
    dc_column: int = dc_candidates[int(np.argmax(np.abs(sample[dc_candidates])))]
    report: Dict[str, object] = dict(
        initialized=bool(initialized), converged=bool(converged), last_time=float(times[-1]),
        samples=int(times.size), accepted_substeps=solver.accepted_substeps, retries=solver.retries,
        first_accepted_step=solver.first_accepted_step, finite=bool(np.all(np.isfinite(states))),
        initial_difference=float(np.max(np.abs(states[0] - sample))),
        Vdc_min=float(np.min(states[:, dc_column])), Vdc_max=float(np.max(states[:, dc_column])),
        Vdc_final=float(states[-1, dc_column]), lag_states=len(lags), bus2_vm=float(abs(pf.voltage[bus2])))
    (output / 'result.json').write_text(json.dumps(report, indent=2))
    logger.to_csv(output / 'diagnostics.csv')
    figure: plt.Figure
    axis: plt.Axes
    figure, axis = plt.subplots(figsize=(9, 4))
    axis.plot(times, states[:, dc_column], linewidth=1.2)
    axis.set(xlabel='Tiempo [s]', ylabel='Vdc [V]', title='DFIG RMS — reglas generales, sin eventos')
    axis.grid(True, alpha=0.3)
    figure.tight_layout()
    figure.savefig(output / 'Vdc.png', dpi=160)
    plt.close(figure)
    print(f'RESULT {json.dumps(report)}', flush=True)


if __name__ == '__main__':
    main()
