# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Solve the steady state of the ideal-source DFIG with the network held at the power flow.

Run this file with the repository root and ``src`` configured as Python source
roots, as ``run_dfig_rms.py``.

The circuit is ``DFIG_RMS_v5_ideal_sources.veragrid`` (GSC and stator as slack
Generators, ``prepare_model`` adjustments stored in ``init_eqs``).

1. Power flow, then the RMS problem with ``RmsInitializationMethod.Explicit``;
   its start vector is the first guess.
2. One steady-state system for the GSC and stator models together:

   - unknowns: every state and algebraic variable of the two models, plus the
     freed DSL parameters (``FREED_PARAMETERS``, the slip first);
   - held fixed: the whole network at the power-flow point, the P and Q of the
     two sources, every other parameter, and the FRT timer states (``x. = 1``,
     never at equilibrium);
   - equations: zero derivative for every DFIG state but the timers, and every
     algebraic equation that reads a DFIG unknown.

3. Row-scaled least squares (scipy) from the explicit point. The Jacobian with
   respect to the variables is the RMS problem's own; with respect to the
   freed parameters it is a central finite difference.

The freed parameters are only solved for and reported; nothing is written
back to the model or the file.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Set, Tuple

import numpy as np
from scipy.optimize import OptimizeResult, least_squares

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Parents.injection_parent import InjectionParent
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.enumerations import RmsInitializationMethod

# DGS identifiers of the GSC and stator.
DFIG_SOURCE_IDS: Tuple[str, ...] = ("965", "966")

# DSL set points solved as unknowns, by the name suffix of the parameter they
# are (or of the parent parameter they reference): the slip, the held rotor
# d-current reference (the rate limiter output selected by Op_state = 0) and the
# reference of the rotor-side LV voltage regulator (rotor q-current). Freeing
# also the GSC voltage reference and the DC-link voltage reference drove them to
# meaningless values (-4.9e3 pu, 6.6e8 V), so they stay at their DSL values.
FREED_PARAMETERS: Tuple[str, ...] = ("Rotor State and Internal Voltage__slip_def",
                                     "Rate limiter ;p}__proc_gradlim_const_0",
                                     "LV Volt Regulator__ULV_ref")

# Source powers fixed by the power flow and timer states left out.
FIXED_VARIABLE_NAMES: Tuple[str, ...] = ("Pg", "Qg")
TIMER_STATE_NAMES: Tuple[str, ...] = ("FRT__x",)


class SteadyStateSystem:
    """
    Row-scaled steady-state residual of the DFIG models with freed parameters.
    """
    __slots__ = ("problem", "x0", "dx", "columns", "parameter_groups", "state_rows", "algebraic_rows",
                 "weights", "n_states")

    def __init__(self, problem: RmsProblemDae, x0: np.ndarray, columns: np.ndarray,
                 parameter_groups: List[np.ndarray], state_rows: np.ndarray, algebraic_rows: np.ndarray) -> None:
        """
        Bind the unknowns and the equations of the steady state.

        :param problem: Explicitly initialized RMS problem.
        :param x0: Start vector; entries outside ``columns`` stay at these values.
        :param columns: Positions in the variable vector of the unknown variables.
        :param parameter_groups: For each freed parameter, its positions in the runtime parameter vector.
        :param state_rows: State equations whose derivative must vanish.
        :param algebraic_rows: Algebraic equations kept in the system.
        """
        self.problem: RmsProblemDae = problem
        self.x0: np.ndarray = x0.copy()
        self.dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
        self.columns: np.ndarray = columns
        self.parameter_groups: List[np.ndarray] = parameter_groups
        self.state_rows: np.ndarray = state_rows
        self.algebraic_rows: np.ndarray = algebraic_rows
        self.n_states: int = problem.get_states_number()
        self.weights: np.ndarray = np.ones(state_rows.size + algebraic_rows.size, dtype=float)

    def set_point(self, z: np.ndarray) -> np.ndarray:
        """
        Write a candidate into the variable vector and the runtime parameters.

        :param z: Unknown variables followed by the freed parameter values.
        :return: Full variable vector.
        """
        x: np.ndarray = self.x0.copy()
        x[self.columns] = z[:self.columns.size]
        position: int
        for position in range(len(self.parameter_groups)):
            self.problem._variable_parameters_values[self.parameter_groups[position]] = z[self.columns.size + position]
        return x

    def raw_residual(self, z: np.ndarray) -> np.ndarray:
        """
        Evaluate the unscaled steady-state residual.

        :param z: Unknown variables followed by the freed parameter values.
        :return: State derivatives, then algebraic residuals, of the kept rows.
        """
        x: np.ndarray = self.set_point(z)
        rates: np.ndarray = self.problem.rhs_state(x, self.dx)
        algebraic: np.ndarray = self.problem.rhs_algebraic(x, self.dx)
        return np.concatenate((rates[self.state_rows], algebraic[self.algebraic_rows]))

    def residual(self, z: np.ndarray) -> np.ndarray:
        """
        Evaluate the row-scaled residual minimized by least squares.

        :param z: Unknown variables followed by the freed parameter values.
        :return: Weighted residual.
        """
        return self.weights * self.raw_residual(z)

    def raw_jacobian(self, z: np.ndarray) -> np.ndarray:
        """
        Evaluate the unscaled Jacobian of ``raw_residual``.

        :param z: Unknown variables followed by the freed parameter values.
        :return: Dense Jacobian, variable columns first, parameter columns last.
        """
        x: np.ndarray = self.set_point(z)
        full = self.problem.evaluate_equation_jacobian(x, self.dx).tocsr()
        rows: np.ndarray = np.concatenate((self.state_rows, self.n_states + self.algebraic_rows))
        variable_part: np.ndarray = full[rows][:, self.columns].toarray()
        parameter_part: np.ndarray = np.zeros((rows.size, len(self.parameter_groups)), dtype=float)
        position: int
        for position in range(len(self.parameter_groups)):
            value: float = float(z[self.columns.size + position])
            step: float = 1e-6 * max(1.0, abs(value))
            upper: np.ndarray = z.copy()
            lower: np.ndarray = z.copy()
            upper[self.columns.size + position] = value + step
            lower[self.columns.size + position] = value - step
            parameter_part[:, position] = (self.raw_residual(upper) - self.raw_residual(lower)) / (2.0 * step)
        # Leave the parameters at the evaluated candidate.
        self.set_point(z)
        return np.hstack((variable_part, parameter_part))

    def jacobian(self, z: np.ndarray) -> np.ndarray:
        """
        Evaluate the row-scaled Jacobian.

        :param z: Unknown variables followed by the freed parameter values.
        :return: Weighted dense Jacobian.
        """
        return self.weights[:, None] * self.raw_jacobian(z)


def get_dfig_devices(grid: MultiCircuit) -> List[InjectionParent]:
    """
    Return the GSC and stator devices.

    :param grid: Circuit.
    :return: DFIG devices in circuit order.
    """
    devices: List[InjectionParent] = list()
    device: InjectionParent
    for device in grid.get_injection_devices_iter():
        if device.idtag in DFIG_SOURCE_IDS:
            devices.append(device)
        else:
            pass
    return devices


def get_unknown_columns(problem: RmsProblemDae, devices: List[InjectionParent]) -> Tuple[np.ndarray, np.ndarray]:
    """
    Select the DFIG variables solved for and the DFIG states whose derivative must vanish.

    :param problem: RMS problem.
    :param devices: DFIG devices.
    :return: Unknown variable positions and kept state rows.
    """
    columns: Set[int] = set()
    state_rows: Set[int] = set()
    device: InjectionParent
    for device in devices:
        block: Block
        for block in device.rms_model.get_all_blocks():
            variable: Var
            for variable in block.state_vars:
                index: int | None = problem.uid2idx_vars.get(variable.uid, None)
                if index is not None and variable.name not in TIMER_STATE_NAMES:
                    columns.add(index)
                    state_rows.add(index)
                else:
                    pass
            for variable in block.algebraic_vars:
                index = problem.uid2idx_vars.get(variable.uid, None)
                if index is not None and variable.name not in FIXED_VARIABLE_NAMES:
                    columns.add(index)
                else:
                    pass
    return np.array(sorted(columns), dtype=int), np.array(sorted(state_rows), dtype=int)


def get_parameter_groups(problem: RmsProblemDae, devices: List[InjectionParent]) -> Tuple[List[np.ndarray], List[str]]:
    """
    Find the runtime parameter positions of each freed DSL parameter.

    A freed parameter is the DSL parameter whose name ends with the suffix, plus
    every child parameter that references it.

    :param problem: RMS problem.
    :param devices: DFIG devices.
    :return: Positions per freed parameter and the names found.
    """
    position_by_uid: Dict[int, int] = dict()
    position: int
    parameter: Var
    for position, parameter in enumerate(problem._variable_parameters):
        position_by_uid[parameter.uid] = position
    groups: List[np.ndarray] = list()
    names: List[str] = list()
    suffix: str
    for suffix in FREED_PARAMETERS:
        found: Set[int] = set()
        device: InjectionParent
        for device in devices:
            block: Block
            for block in device.rms_model.get_all_blocks():
                expression: Expr
                for parameter, expression in block.event_dict.items():
                    references: bool = isinstance(expression, Var) and expression.name.endswith(suffix)
                    if (parameter.name.endswith(suffix) or references) and parameter.uid in position_by_uid:
                        found.add(position_by_uid[parameter.uid])
                        names.append(f"{block.name}.{parameter.name} = {expression}")
                    else:
                        pass
        # Process values of the DSL (such as the held rate-limiter output) are
        # runtime parameters without a block parameter entry.
        for position, parameter in enumerate(problem._variable_parameters):
            if parameter.name.endswith(suffix) and position not in found:
                found.add(position)
                names.append(f"runtime {parameter.name}")
            else:
                pass
        assert len(found) > 0, f"No runtime parameter found for {suffix}"
        groups.append(np.array(sorted(found), dtype=int))
    return groups, names


def get_algebraic_rows(problem: RmsProblemDae, x0: np.ndarray, columns: np.ndarray) -> np.ndarray:
    """
    Select the algebraic equations that read at least one unknown variable.

    :param problem: RMS problem.
    :param x0: Point where the Jacobian pattern is taken.
    :param columns: Unknown variable positions.
    :return: Algebraic equation rows.
    """
    dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
    full = problem.evaluate_equation_jacobian(x0, dx).tocsc()
    n_states: int = problem.get_states_number()
    pattern = full[n_states:][:, columns]
    reads_unknown: np.ndarray = np.asarray(abs(pattern).sum(axis=1)).ravel() > 0.0
    return np.flatnonzero(reads_unknown)


def describe_rows(problem: RmsProblemDae, system: SteadyStateSystem, residual: np.ndarray,
                  count: int) -> List[Dict[str, object]]:
    """
    Describe the rows with the largest unscaled residual.

    :param problem: RMS problem.
    :param system: Steady-state system.
    :param residual: Unscaled residual of the kept rows.
    :param count: Number of rows to describe.
    :return: Row descriptions.
    """
    rows: List[Dict[str, object]] = list()
    position: int
    for position in np.argsort(np.abs(residual))[::-1][:count]:
        if position < system.state_rows.size:
            state: Var = problem._state_vars[system.state_rows[position]]
            text: str = f"d{state.name}/dt"
        else:
            row: int = int(system.algebraic_rows[position - system.state_rows.size])
            text = str(problem._algebraic_eqs[row])[:140]
        rows.append(dict(equation=text, residual=float(residual[position])))
    return rows


def main(output_directory: Path | None = None) -> None:
    """
    Solve the DFIG steady state with the network at the power flow and report the freed parameters.

    :param output_directory: Artifact destination, or None for the local result folder.
    :return: None. The report is printed and saved as ``steady_state.json``.
    """
    here: Path = Path(__file__).resolve().parent
    output: Path = (here / "DFIG_RMS_v5_ideal_sources_steady_state"
                    if output_directory is None else output_directory.resolve())
    output.mkdir(parents=True, exist_ok=True)

    grid: MultiCircuit = gce.open_file(str(here / "DFIG_RMS_v5_ideal_sources.veragrid"))
    pf: gce.PowerFlowResults = gce.power_flow(grid)
    print(f"POWER FLOW converged={bool(pf.converged)}", flush=True)
    assert pf.converged

    logger: Logger = Logger()
    options: RmsOptions = RmsOptions(time_step=0.001, simulation_time=5.0, tolerance=1e-6,
                                     use_block_string_cache=False,
                                     initialization_method=RmsInitializationMethod.Explicit)
    problem: RmsProblemDae = RmsProblemDae(grid, options, pf, logger=logger)
    problem.set_events_group(RmsEventsGroup(name="DFIG without events"))
    x0: np.ndarray = problem.get_x0()

    devices: List[InjectionParent] = get_dfig_devices(grid)
    columns: np.ndarray
    state_rows: np.ndarray
    columns, state_rows = get_unknown_columns(problem, devices)
    groups: List[np.ndarray]
    parameter_names: List[str]
    groups, parameter_names = get_parameter_groups(problem, devices)
    algebraic_rows: np.ndarray = get_algebraic_rows(problem, x0, columns)
    system: SteadyStateSystem = SteadyStateSystem(problem, x0, columns, groups, state_rows, algebraic_rows)

    initial_parameters: np.ndarray = np.array(
        list(float(problem._variable_parameters_values[group[0]]) for group in groups), dtype=float)
    z0: np.ndarray = np.concatenate((x0[columns], initial_parameters))
    n_equations: int = state_rows.size + algebraic_rows.size
    print(f"SYSTEM unknowns={z0.size} (variables {columns.size}, parameters {len(groups)}), "
          f"equations={n_equations} (states {state_rows.size}, algebraic {algebraic_rows.size})", flush=True)
    name: str
    for name in parameter_names:
        print(f"  freed parameter {name}", flush=True)

    # Fixed row weights: one over the norm of each row of the Jacobian with its
    # columns scaled by the size of their unknown, so that rows written in watts
    # (Pr0, Pl0 carry SB) weigh as much as rows written in per unit.
    start_jacobian: np.ndarray = system.raw_jacobian(z0)
    unknown_scale: np.ndarray = np.maximum(np.abs(z0), 1.0)
    row_norms: np.ndarray = np.linalg.norm(start_jacobian * unknown_scale[None, :], axis=1)
    system.weights = 1.0 / np.maximum(row_norms, 1e-12)
    rank: int = int(np.linalg.matrix_rank(system.weights[:, None] * start_jacobian))
    start_residual: np.ndarray = system.raw_residual(z0)
    print(f"START max |r|={np.max(np.abs(start_residual)):.3e}, Jacobian rank {rank} of {z0.size} unknowns",
          flush=True)

    result: OptimizeResult = least_squares(system.residual, z0, jac=system.jacobian, method="trf",
                                           x_scale=unknown_scale, ftol=1e-15, xtol=1e-15, gtol=1e-15, max_nfev=400)
    final_residual: np.ndarray = system.raw_residual(result.x)
    final_rank: int = int(np.linalg.matrix_rank(system.jacobian(result.x)))
    solved_parameters: List[float] = list(float(value) for value in result.x[columns.size:])
    print(f"FINAL max |r|={np.max(np.abs(final_residual)):.3e}, status={result.status} ({result.message}), "
          f"evaluations={result.nfev}, Jacobian rank {final_rank}", flush=True)
    position: int
    for position in range(len(FREED_PARAMETERS)):
        print(f"  {FREED_PARAMETERS[position]}: {initial_parameters[position]} -> {solved_parameters[position]}",
              flush=True)
    largest: List[Dict[str, object]] = describe_rows(problem, system, final_residual, count=12)
    row: Dict[str, object]
    for row in largest:
        print(f"  {row['residual']: .3e}  {row['equation']}", flush=True)

    report: Dict[str, object] = dict(
        unknowns=int(z0.size), equations=int(n_equations), start_rank=rank, final_rank=final_rank,
        freed_parameters=parameter_names, initial_parameters=initial_parameters.tolist(),
        solved_parameters=solved_parameters, start_max_residual=float(np.max(np.abs(start_residual))),
        final_max_residual=float(np.max(np.abs(final_residual))), status=int(result.status),
        message=str(result.message), largest_residuals=largest)
    (output / "steady_state.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
