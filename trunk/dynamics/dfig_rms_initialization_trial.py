# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""DFIG RMS v5 initialization trial.

Imports the DFIG DGS model and applies, on the imported model and on the RMS
problem only, the initialization adjustments of the DFIG trial:

1. Voltage regulation at BUS2. The DGS parser now imports the ElmVac whose
   controlled node is its own terminal as a slack generator on BUS2, so the
   power flow already holds BUS2 at 1 p.u. Only verified here.
2. Algebraic initialization equations. Constant ``init_eqs`` (any expression
   without variables, such as ``-(23420000.0)`` for ``Pr0``/``Pl0``) of algebraic
   signals that have a defining equation ``signal - rhs`` are replaced by
   that ``rhs``, in every block that declares the same variable.
3. Initialization cycles and LPF states. Each LPF state starts at its input
   (``x0 = u0``) and each LPF output (``dpos``, ``qpos``, ``dneg``, ``qneg``)
   is seeded with the filter input, which breaks the output/state cycle. The
   input itself is initialized from its defining equation, which reaches the
   measurements fed by the power-flow references.
5. Reconciliation after the power flow. Explicit initialization, then the
   device algebraics are projected with the network fixed at the power-flow
   point (so the projection cannot reach another network root), the LPF states
   are re-set to the projected inputs, and a homotopy continues the device to
   its equilibrium. The result is stored in ``problem.init_guess``.
6. Backward Euler with Newton line search and step halving. A failed step
   restores the last accepted state and the procedural memories, halves the
   step and retries.

The engine is not modified: the integrator below reuses the residual,
Jacobian and linear-solve methods of ``BackEulerImplicitIntegration``.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Set, Tuple

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Injections.static_generator import StaticGenerator
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Expr, Var
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod


class DefiningEquations:
    """
    Algebraic definitions ``variable - rhs`` of one RMS model, indexed by variable UID.
    """
    __slots__ = ("_rhs_by_uid", "_state_uids")

    def __init__(self, blocks: List[Block]) -> None:
        """
        Collect the defining equations and the state variables of the model blocks.

        :param blocks: Every block of one device RMS model.
        """
        self._rhs_by_uid: Dict[int, Expr] = dict()
        self._state_uids: Set[int] = set()
        block: Block
        for block in blocks:
            # States are owned by differential equations, never by an algebraic definition.
            self._state_uids.update(variable.uid for variable in block.state_vars)
            equation: Expr
            for equation in block.algebraic_eqs:
                # Only the explicit form "signal - rhs" names the signal it produces.
                if isinstance(equation, BinOp) and equation.op == "-" and isinstance(equation.left, Var):
                    self._rhs_by_uid[equation.left.uid] = equation.right
                else:
                    pass

    def get_rhs(self, variable: Var) -> Expr | None:
        """
        Return the right-hand side that defines an algebraic variable.

        :param variable: Algebraic variable.
        :return: Defining right-hand side, or None when the variable has none.
        """
        return self._rhs_by_uid.get(variable.uid, None)

    def is_state(self, variable: Var) -> bool:
        """
        Tell whether the variable is a differential state of the model.

        :param variable: Model variable.
        :return: True for a state variable.
        """
        return variable.uid in self._state_uids


class LowPassFilter:
    """
    One LPF block of the model: its input, state and output variables.
    """
    __slots__ = ("input_var", "state_var", "output_var")

    def __init__(self, input_var: Var, state_var: Var, output_var: Var) -> None:
        """
        Store the three variables of one first-order low-pass filter.

        :param input_var: Filter input ``u``.
        :param state_var: Filter state ``x``.
        :param output_var: Filter output ``y = x``.
        """
        self.input_var: Var = input_var
        self.state_var: Var = state_var
        self.output_var: Var = output_var


class TrialReport:
    """
    Counters of the model adjustments applied by the trial.
    """
    __slots__ = ("algebraic_signals", "algebraic_entries", "filters", "filter_inputs_defined")

    def __init__(self) -> None:
        """
        Start every counter at zero.
        """
        self.algebraic_signals: int = 0
        self.algebraic_entries: int = 0
        self.filters: int = 0
        self.filter_inputs_defined: int = 0


class StepResult:
    """
    Outcome of one Backward Euler step attempt.
    """
    __slots__ = ("converged", "state", "derivatives", "iterations", "residual")

    def __init__(self, converged: bool, state: np.ndarray, derivatives: np.ndarray,
                 iterations: int, residual: float) -> None:
        """
        Store the outcome of one step attempt.

        :param converged: Whether Newton met the tolerance.
        :param state: Last Newton iterate.
        :param derivatives: Derivative-variable values of that iterate.
        :param iterations: Newton corrections taken.
        :param residual: Infinity norm of the last residual.
        """
        self.converged: bool = converged
        self.state: np.ndarray = state
        self.derivatives: np.ndarray = derivatives
        self.iterations: int = iterations
        self.residual: float = residual


def get_dfig_devices(grid: MultiCircuit) -> List[StaticGenerator]:
    """
    Return the devices that carry the imported DFIG model.

    The DGS import splits the DFIG between two static generators, the grid-side
    converter (GSC) and the stator, whose models are coupled through shared
    signals. Both must be adjusted and initialized together.

    :param grid: Imported circuit.
    :return: Static generators with an RMS model.
    """
    devices: List[StaticGenerator] = list()
    device: StaticGenerator
    for device in grid.get_static_generators():
        if device.rms_model.empty():
            pass
        else:
            devices.append(device)
    return devices


def set_init_everywhere(blocks: List[Block], variable: Var, expression: Expr) -> int:
    """
    Replace the initialization of a variable in every block that declares it.

    Blocks that share a variable UID must agree on its initial value; otherwise
    the explicit initialization keeps whichever block it visits last.

    :param blocks: Every block of the model.
    :param variable: Variable to initialize.
    :param expression: New initialization expression.
    :return: Number of declarations replaced.
    """
    replaced: int = 0
    block: Block
    for block in blocks:
        if variable in block.init_eqs:
            block.init_eqs[variable] = expression
            replaced += 1
        else:
            pass
    return replaced


def substitute_algebraic_initializations(blocks: List[Block], definitions: DefiningEquations,
                                         report: TrialReport) -> None:
    """
    Step 2: use the defining equation instead of a constant initial value.

    A constant ``inc()`` for an algebraic signal is only a guess; its defining
    equation evaluated on the power-flow point is the consistent value.

    :param blocks: Every block of the model.
    :param definitions: Defining equations of the model.
    :param report: Counters to update.
    :return: None.
    """
    # Collect first: the same variable can be declared in several blocks.
    candidates: Dict[int, Var] = dict()
    block: Block
    for block in blocks:
        for variable, expression in block.init_eqs.items():
            # A constant is any expression without variables: 0.8, but also -(23420000.0).
            if (len(expression.get_vars()) == 0 and not definitions.is_state(variable)
                    and definitions.get_rhs(variable) is not None):
                candidates[variable.uid] = variable
            else:
                pass

    variable: Var
    for variable in candidates.values():
        rhs: Expr | None = definitions.get_rhs(variable)
        if rhs is not None:
            report.algebraic_entries += set_init_everywhere(blocks, variable, rhs)
            report.algebraic_signals += 1
        else:
            pass


def find_low_pass_filters(blocks: List[Block]) -> List[LowPassFilter]:
    """
    Locate the LPF blocks with one input, one state and one output.

    :param blocks: Every block of the model.
    :return: Filters found.
    """
    filters: List[LowPassFilter] = list()
    block: Block
    for block in blocks:
        if (block.name == "LPF" and len(block.in_vars) == 1 and len(block.state_vars) == 1
                and len(block.out_vars) == 1):
            filters.append(LowPassFilter(input_var=block.in_vars[0], state_var=block.state_vars[0],
                                         output_var=block.out_vars[0]))
        else:
            pass
    return filters


def seed_low_pass_filters(blocks: List[Block], definitions: DefiningEquations,
                          filters: List[LowPassFilter], report: TrialReport) -> None:
    """
    Step 3: start every LPF in steady state and break the output/state cycle.

    The declared ``inc(x) = dpos`` and the definition ``dpos = x`` form a cycle.
    Seeding the state and the output with the filter input removes it.

    :param blocks: Every block of the model.
    :param definitions: Defining equations of the model.
    :param filters: Filters of the model.
    :param report: Counters to update.
    :return: None.
    """
    lpf: LowPassFilter
    for lpf in filters:
        owner: Block = next(block for block in blocks if lpf.state_var in block.state_vars)

        # The input needs its own initialization so the explicit pass can evaluate it.
        input_rhs: Expr | None = definitions.get_rhs(lpf.input_var)
        if input_rhs is not None and set_init_everywhere(blocks, lpf.input_var, input_rhs) == 0:
            owner.init_eqs[lpf.input_var] = input_rhs
            report.filter_inputs_defined += 1
        else:
            pass

        # Steady state: x0 = u0, and the output equals the state.
        set_init_everywhere(blocks, lpf.state_var, lpf.input_var)
        owner.init_eqs[lpf.state_var] = lpf.input_var
        set_init_everywhere(blocks, lpf.output_var, lpf.input_var)
        report.filters += 1


def get_full_residual(problem: RmsProblemDae, x: np.ndarray) -> float:
    """
    Return the steady-state residual of the whole DAE at one point.

    :param problem: RMS problem.
    :param x: State and algebraic vector.
    :return: Infinity norm of the residual with zero derivatives.
    """
    dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
    return float(np.linalg.norm(problem.evaluate_equations(x, dx), np.inf))


class DeviceSubsystem:
    """
    Rows and columns of the RMS problem that belong to one device model.

    Indices are positions in the full residual ``[f; g]`` and in the full vector
    ``[x; y]``. The network (buses, branches, other devices) stays outside.
    """
    __slots__ = ("state_rows", "state_cols", "algebraic_rows", "algebraic_cols")

    def __init__(self, state_rows: np.ndarray, state_cols: np.ndarray,
                 algebraic_rows: np.ndarray, algebraic_cols: np.ndarray) -> None:
        """
        Store the device rows and columns.

        :param state_rows: Residual rows of the device state equations.
        :param state_cols: Vector positions of the device states.
        :param algebraic_rows: Residual rows of the device algebraic equations.
        :param algebraic_cols: Vector positions of the device algebraic variables.
        """
        self.state_rows: np.ndarray = state_rows
        self.state_cols: np.ndarray = state_cols
        self.algebraic_rows: np.ndarray = algebraic_rows
        self.algebraic_cols: np.ndarray = algebraic_cols


def build_device_subsystem(problem: RmsProblemDae, blocks: List[Block]) -> DeviceSubsystem:
    """
    Locate the device equations and variables inside the compiled problem.

    The compiled equations keep the UIDs of the block equations, so rows are
    matched by identity rather than by position.

    :param problem: RMS problem.
    :param blocks: Every block of the device model.
    :return: Device rows and columns.
    """
    state_eq_uids: Set[int] = set(equation.uid for block in blocks for equation in block.state_eqs)
    algebraic_eq_uids: Set[int] = set(equation.uid for block in blocks for equation in block.algebraic_eqs)
    state_var_uids: Set[int] = set(variable.uid for block in blocks for variable in block.state_vars)
    algebraic_var_uids: Set[int] = set(variable.uid for block in blocks for variable in block.algebraic_vars)
    n_states: int = problem.get_states_number()

    # State row i is the rate of state i; algebraic rows follow the states.
    state_rows: List[int] = list()
    algebraic_rows: List[int] = list()
    row: int
    equation: Expr
    for row, equation in enumerate(problem._state_eqs):
        if equation.uid in state_eq_uids:
            state_rows.append(row)
        else:
            pass
    for row, equation in enumerate(problem._algebraic_eqs):
        if equation.uid in algebraic_eq_uids:
            algebraic_rows.append(n_states + row)
        else:
            pass

    state_cols: List[int] = list()
    algebraic_cols: List[int] = list()
    variable: Var
    for variable in problem._state_vars:
        if variable.uid in state_var_uids:
            state_cols.append(problem.uid2idx_vars[variable.uid])
        else:
            pass
    for variable in problem._algebraic_vars:
        if variable.uid in algebraic_var_uids and variable.uid in problem.uid2idx_vars:
            algebraic_cols.append(problem.uid2idx_vars[variable.uid])
        else:
            pass

    return DeviceSubsystem(state_rows=np.array(state_rows, dtype=int), state_cols=np.array(state_cols, dtype=int),
                           algebraic_rows=np.array(algebraic_rows, dtype=int),
                           algebraic_cols=np.array(algebraic_cols, dtype=int))


def solve_square(jacobian: sp.csc_matrix, residual: np.ndarray) -> np.ndarray:
    """
    Solve ``J d = -r`` directly, falling back to least squares if J is singular.

    :param jacobian: Square sparse matrix.
    :param residual: Residual vector.
    :return: Newton correction, possibly non-finite when both solves fail.
    """
    delta: np.ndarray
    try:
        delta = spla.spsolve(jacobian.tocsc(), -residual)
    except (RuntimeError, ValueError):
        delta = np.full(residual.size, np.nan)
    if np.all(np.isfinite(delta)):
        pass
    else:
        delta = spla.lsqr(jacobian, -residual)[0]
    return delta


def get_bus_magnitude_indices(problem: RmsProblemDae, devices: List[StaticGenerator]) -> np.ndarray:
    """
    Return the solver indices of the voltage magnitudes of the DFIG buses.

    :param problem: RMS problem.
    :param devices: DFIG host devices.
    :return: Indices of ``Vm`` of every bus that hosts a DFIG device.
    """
    indices: List[int] = list()
    device: StaticGenerator
    for device in devices:
        block: Block
        for block in device.bus.rms_model.get_all_blocks():
            variable: Var
            for variable in block.algebraic_vars:
                index: int | None = problem.uid2idx_vars.get(variable.uid, None)
                if variable.name == "Vm" and index is not None and index not in indices:
                    indices.append(index)
                else:
                    pass
    return np.array(indices, dtype=int)


def build_algebraic_subsystem(problem: RmsProblemDae, device: DeviceSubsystem) -> DeviceSubsystem:
    """
    Return the device states together with every algebraic row and variable.

    :param problem: RMS problem.
    :param device: Device rows and columns, whose state part is kept.
    :return: Subsystem with the device states and the whole algebraic system.
    """
    n_states: int = problem.get_states_number()
    algebraic_cols: List[int] = list()
    variable: Var
    for variable in problem._algebraic_vars:
        if variable.uid in problem.uid2idx_vars:
            algebraic_cols.append(problem.uid2idx_vars[variable.uid])
        else:
            pass
    algebraic_rows: np.ndarray = np.arange(n_states, n_states + len(problem._algebraic_eqs), dtype=int)
    return DeviceSubsystem(state_rows=device.state_rows, state_cols=device.state_cols,
                           algebraic_rows=algebraic_rows, algebraic_cols=np.array(algebraic_cols, dtype=int))


def project_anchored(problem: RmsProblemDae, rows: np.ndarray, free_cols: np.ndarray, x: np.ndarray,
                     guard_cols: np.ndarray, guard_min: float, tolerance: float,
                     max_iter: int) -> Tuple[np.ndarray, bool, float]:
    """
    Levenberg-Marquardt projection of the algebraic rows over a set of free variables.

    The system may be rectangular (more rows than free variables, when some
    voltages are anchored); the result is then its least-squares point. The
    damping keeps each step close to the start, and a step that drops any
    guarded voltage below ``guard_min`` is rejected, so the projection cannot
    reach the collapsed root where a bus voltage is zero.

    :param problem: RMS problem.
    :param rows: Residual rows to satisfy.
    :param free_cols: Vector positions allowed to move.
    :param x: Start vector.
    :param guard_cols: Voltage magnitudes that must stay above ``guard_min``.
    :param guard_min: Smallest accepted guarded voltage, in p.u.
    :param tolerance: Infinity-norm tolerance of the residual.
    :param max_iter: Iteration budget.
    :return: Projected vector, convergence flag and final residual norm.
    """
    dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
    values: np.ndarray = x.copy()
    residual: np.ndarray = problem.evaluate_equations(values, dx)[rows]
    cost: float = float(residual @ residual)
    norm: float = float(np.linalg.norm(residual, np.inf))
    damping: float = 1e-3
    iteration: int = 0

    while norm > tolerance and iteration < max_iter and damping < 1e12:
        jacobian: sp.csr_matrix = problem.evaluate_equation_jacobian(values, dx).tocsr()[rows, :][:, free_cols]
        normal: sp.csc_matrix = (jacobian.T @ jacobian).tocsc()
        gradient: np.ndarray = jacobian.T @ residual
        # Marquardt scaling: damp each variable relative to its own curvature.
        scale: np.ndarray = np.maximum(normal.diagonal(), 1e-12)
        delta: np.ndarray = solve_square(normal + damping * sp.diags(scale, format="csc"), gradient)
        trial: np.ndarray = values.copy()
        if np.all(np.isfinite(delta)):
            trial[free_cols] += delta
        else:
            pass
        trial_residual: np.ndarray = problem.evaluate_equations(trial, dx)[rows]
        trial_cost: float = float(trial_residual @ trial_residual)
        guard_ok: bool = bool(np.all(trial[guard_cols] >= guard_min))
        if np.all(np.isfinite(delta)) and np.isfinite(trial_cost) and trial_cost < cost and guard_ok:
            # Accepted: move and trust the linear model more.
            values = trial
            residual = trial_residual
            cost = trial_cost
            norm = float(np.linalg.norm(residual, np.inf))
            damping = max(damping / 3.0, 1e-12)
        else:
            # Rejected: shorten the step towards steepest descent.
            damping *= 4.0
        iteration += 1

    return values, bool(norm <= tolerance), norm


def project_without_collapse(problem: RmsProblemDae, subsystem: DeviceSubsystem, anchors: np.ndarray,
                             x: np.ndarray, tolerance: float) -> Tuple[np.ndarray, bool, float]:
    """
    Project the whole algebraic system in two stages that avoid the zero-voltage root.

    Stage A anchors the DFIG bus magnitudes at their current values and solves
    the rest in least squares. Stage B frees them and solves the full system
    from the stage A point, with the magnitudes guarded above 0.5 p.u.

    :param problem: RMS problem.
    :param subsystem: Whole algebraic system (rows and columns).
    :param anchors: Vector positions of the DFIG bus magnitudes.
    :param x: Start vector.
    :param tolerance: Residual tolerance.
    :return: Projected vector, convergence flag and final residual norm.
    """
    free_a: np.ndarray = np.setdiff1d(subsystem.algebraic_cols, anchors)
    stage_a: np.ndarray
    converged_a: bool
    norm_a: float
    stage_a, converged_a, norm_a = project_anchored(
        problem, subsystem.algebraic_rows, free_a, x, guard_cols=anchors, guard_min=0.5,
        tolerance=tolerance, max_iter=200)
    stage_b: np.ndarray
    converged_b: bool
    norm_b: float
    stage_b, converged_b, norm_b = project_anchored(
        problem, subsystem.algebraic_rows, subsystem.algebraic_cols, stage_a, guard_cols=anchors,
        guard_min=0.5, tolerance=tolerance, max_iter=200)
    print(f"    anchored |g|={norm_a:.3e}, free |g|={norm_b:.3e} (converged={converged_b}), "
          f"DFIG bus Vm {np.array2string(stage_b[anchors], precision=4)}")
    return stage_b, converged_b, norm_b


def continue_to_device_equilibrium(problem: RmsProblemDae, subsystem: DeviceSubsystem, x: np.ndarray,
                                   guard_cols: np.ndarray, tolerance: float,
                                   max_iter: int) -> Tuple[np.ndarray, float]:
    """
    Step 5, option 3: homotopy from the current states to the device equilibrium.

    Solve for the device states and every algebraic variable

        H(u, lambda) = [ lambda * f_dev(u) + (1 - lambda) * (x_dev - x_dev0) ]
                       [ g_dev(u)                                           ] = 0

    from lambda = 0 (states held where they are) to lambda = 1 (zero rates).
    lambda advances while Newton converges and its increment is halved when
    Newton fails. The last converged point is returned even if lambda < 1.

    :param problem: RMS problem.
    :param subsystem: Device states and the whole algebraic system.
    :param x: Consistent start vector.
    :param guard_cols: DFIG bus magnitudes; a Newton iterate below 0.5 p.u. fails the step.
    :param tolerance: Newton tolerance of the homotopy residual.
    :param max_iter: Newton iterations per lambda step.
    :return: Last converged vector and the lambda it reached.
    """
    dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
    unknowns: np.ndarray = np.concatenate((subsystem.state_cols, subsystem.algebraic_cols))
    rows: np.ndarray = np.concatenate((subsystem.state_rows, subsystem.algebraic_rows))
    n_dev_states: int = subsystem.state_rows.size
    states0: np.ndarray = x[subsystem.state_cols].copy()
    # The homotopy term is the identity on the state block of the unknowns.
    identity_block: sp.csc_matrix = sp.diags(
        np.concatenate((np.ones(n_dev_states), np.zeros(subsystem.algebraic_cols.size))), format="csc")

    accepted_x: np.ndarray = x.copy()
    reached: float = 0.0
    step: float = 0.1

    while reached < 1.0 and step >= 1e-4:
        target: float = min(1.0, reached + step)
        values: np.ndarray = accepted_x.copy()
        converged: bool = False
        failed: bool = False
        iteration: int = 0
        while not converged and not failed:
            full: np.ndarray = problem.evaluate_equations(values, dx)
            residual: np.ndarray = full[rows].copy()
            residual[:n_dev_states] = (target * residual[:n_dev_states]
                                       + (1.0 - target) * (values[subsystem.state_cols] - states0))
            norm: float = float(np.linalg.norm(residual, np.inf))
            if not np.isfinite(norm) or iteration >= max_iter or np.any(values[guard_cols] < 0.5):
                failed = True
            elif norm < tolerance:
                converged = True
            else:
                full_jacobian: sp.csr_matrix = problem.evaluate_equation_jacobian(values, dx).tocsr()
                jacobian: sp.csc_matrix = full_jacobian[rows, :][:, unknowns].tocsc()
                # Scale the state rows by lambda and add (1 - lambda) on their diagonal.
                row_scale: np.ndarray = np.concatenate((np.full(n_dev_states, target),
                                                        np.ones(subsystem.algebraic_rows.size)))
                jacobian = (sp.diags(row_scale) @ jacobian + (1.0 - target) * identity_block).tocsc()
                delta: np.ndarray = solve_square(jacobian, residual)
                if np.all(np.isfinite(delta)):
                    values[unknowns] += delta
                    iteration += 1
                else:
                    failed = True
        if converged:
            accepted_x = values
            reached = target
            step = min(0.25, 2.0 * step)
        else:
            step *= 0.5

    return accepted_x, reached


def reconcile_initial_point(problem: RmsProblemDae, subsystem: DeviceSubsystem, anchors: np.ndarray,
                            filters: List[LowPassFilter], rounds: int, tolerance: float) -> Tuple[float, float]:
    """
    Step 5: reconcile the explicit initialization with the power-flow point.

    1. Project the algebraics without the zero-voltage collapse (DFIG bus
       magnitudes first anchored, then freed and guarded).
    2. Re-set the LPF states to their projected inputs and project again.
    3. Continue the device states to their equilibrium (zero rates).

    The final point is stored in ``problem.init_guess``.

    :param problem: RMS problem built with explicit initialization.
    :param subsystem: Device states and the whole algebraic system.
    :param anchors: Vector positions of the DFIG bus magnitudes.
    :param filters: Filters whose states follow their inputs.
    :param rounds: Number of projection and re-seeding rounds.
    :param tolerance: Projection tolerance.
    :return: Residual before and after the reconciliation.
    """
    x: np.ndarray = problem.get_x0()
    initial_residual: float = get_full_residual(problem, x)

    # Resolve the filter indices once; a filter without both indices cannot be re-set.
    pairs: List[Tuple[int, int]] = list()
    lpf: LowPassFilter
    for lpf in filters:
        state_index: int | None = problem.uid2idx_vars.get(lpf.state_var.uid, None)
        input_index: int | None = problem.uid2idx_vars.get(lpf.input_var.uid, None)
        if state_index is not None and input_index is not None:
            pairs.append((state_index, input_index))
        else:
            print(f"  LPF without solver index: {lpf.state_var.name} / {lpf.input_var.name}")

    projected: bool = False
    projection_residual: float
    round_index: int
    for round_index in range(rounds):
        print(f"  round {round_index + 1}:")
        x, projected, projection_residual = project_without_collapse(problem, subsystem, anchors, x, tolerance)
        # Filters in steady state with the inputs that the projection produced.
        state_index: int
        input_index: int
        for state_index, input_index in pairs:
            x[state_index] = x[input_index]
    print("  after LPF re-seeding:")
    x, projected, projection_residual = project_without_collapse(problem, subsystem, anchors, x, tolerance)

    if projected:
        reached: float
        x, reached = continue_to_device_equilibrium(problem, subsystem, x, guard_cols=anchors,
                                                    tolerance=tolerance, max_iter=30)
        print(f"  continuation reached lambda={reached:.4f} (1 = device equilibrium)")
    else:
        print("  projection did not converge; continuation skipped")
    print_subsystem_residuals(problem, subsystem, x)

    # get_x0 rebuilds the start vector from init_guess, so store the point there.
    uid: int
    index: int
    for uid, index in problem.uid2idx_vars.items():
        problem.init_guess[uid] = float(x[index])
    print_largest_state_rates(problem, x, count=8)
    return initial_residual, get_full_residual(problem, x)


def print_subsystem_residuals(problem: RmsProblemDae, subsystem: DeviceSubsystem, x: np.ndarray) -> None:
    """
    Print the device and network parts of the steady-state residual.

    :param problem: RMS problem.
    :param subsystem: Device rows and columns.
    :param x: State and algebraic vector.
    :return: None.
    """
    dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
    full: np.ndarray = problem.evaluate_equations(x, dx)
    n_states: int = problem.get_states_number()
    network_mask: np.ndarray = np.ones(full.size, dtype=bool)
    network_mask[:n_states] = False
    network_mask[subsystem.algebraic_rows] = False
    print(f"  device rates {np.linalg.norm(full[subsystem.state_rows], np.inf):.3e}, "
          f"algebraic {np.linalg.norm(full[subsystem.algebraic_rows], np.inf):.3e}, "
          f"rows outside the subsystem {np.linalg.norm(full[network_mask], np.inf):.3e}")


def print_largest_state_rates(problem: RmsProblemDae, x: np.ndarray, count: int) -> None:
    """
    Print the states whose steady-state rate is largest at one point.

    A non-zero rate means the point is not an equilibrium: those states drive
    the initial transient.

    :param problem: RMS problem.
    :param x: State and algebraic vector.
    :param count: Number of states to print.
    :return: None.
    """
    dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
    rates: np.ndarray = np.abs(problem.evaluate_equations(x, dx)[:problem.get_states_number()])
    order: np.ndarray = np.argsort(rates)[::-1][:count]
    name_by_index: Dict[int, str] = dict()
    for uid, index in problem.uid2idx_vars.items():
        name_by_index[index] = str(uid)
    variable: Var
    for variable in problem._state_vars:
        index_of_variable: int | None = problem.uid2idx_vars.get(variable.uid, None)
        if index_of_variable is not None:
            name_by_index[index_of_variable] = variable.name
        else:
            pass
    index: int
    for index in order:
        print(f"    rate {rates[index]:.3e}  state {name_by_index.get(int(index), '?')}  value {x[index]:.6g}")


def try_backward_euler_step(problem: RmsProblemDae, integrator: BackEulerImplicitIntegration,
                            x_prev: np.ndarray, dx_prev: np.ndarray, h: float, first_step: bool,
                            max_iter: int, tolerance: float) -> StepResult:
    """
    Step 6: one Backward Euler step solved by damped Newton.

    The correction is halved until the residual norm decreases (Armijo test).

    :param problem: RMS problem.
    :param integrator: Integrator whose residual, Jacobian and linear solve are reused.
    :param x_prev: Last accepted state and algebraic vector.
    :param dx_prev: Last accepted derivative-variable values.
    :param h: Step size.
    :param first_step: The first step keeps the steady-state derivatives.
    :param max_iter: Newton correction budget.
    :param tolerance: Residual tolerance.
    :return: Step outcome.
    """
    x_new: np.ndarray = x_prev.copy()
    dx: np.ndarray = dx_prev.copy()
    residual: float = np.inf
    iterations: int = 0
    converged: bool = False
    failed: bool = False
    reference: Tuple[int, int] | None = problem.get_small_signal_reference_indices()
    reference_column: int | None = None if reference is None else reference[1]

    while not converged and not failed:
        if first_step:
            dx = np.zeros(problem.get_diff_var_number(), dtype=float)
        else:
            dx = problem.get_dx(x_new, x_prev, dx_prev, h)
        rhs: np.ndarray = integrator._rhs_implicit(x_new, dx, x_prev, h).copy()
        residual = float(np.linalg.norm(rhs, np.inf))

        if not np.isfinite(residual):
            failed = True
        elif residual < tolerance:
            converged = True
        elif iterations >= max_iter:
            failed = True
        else:
            jacobian: sp.csc_matrix = integrator._jacobian_implicit(x_new, dx, h)
            delta: np.ndarray = integrator._solve_linear_correction(jacobian, rhs, reference_column)
            if not np.all(np.isfinite(delta)):
                failed = True
            else:
                # Line search: accept the first damping that lowers the residual.
                alpha: float = 1.0
                accepted: bool = False
                while not accepted and alpha >= 1.0 / 1024.0:
                    trial: np.ndarray = x_new + alpha * delta
                    if first_step:
                        trial_dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
                    else:
                        trial_dx = problem.get_dx(trial, x_prev, dx_prev, h)
                    trial_residual: float = float(np.linalg.norm(
                        integrator._rhs_implicit(trial, trial_dx, x_prev, h), np.inf))
                    if np.isfinite(trial_residual) and trial_residual <= (1.0 - 1e-4 * alpha) * residual:
                        x_new = trial
                        accepted = True
                    else:
                        alpha *= 0.5
                if accepted:
                    iterations += 1
                else:
                    failed = True

    return StepResult(converged=converged, state=x_new, derivatives=dx,
                      iterations=iterations, residual=residual)


def simulate_with_step_halving(problem: RmsProblemDae, subsystem: DeviceSubsystem, anchors: np.ndarray,
                               t_end: float, h: float, h_min: float, max_iter: int, tolerance: float) -> Tuple[np.ndarray, np.ndarray, float, bool]:
    """
    Step 6: integrate with step halving after each failed step.

    A failed attempt restores the last accepted state and the variable parameters
    (procedural memories), halves the step and retries. After an accepted step
    the step grows back towards the nominal one.

    :param problem: RMS problem.
    :param subsystem: Device states and the whole algebraic system.
    :param anchors: Vector positions of the DFIG bus magnitudes.
    :param t_end: Final time.
    :param h: Nominal step size.
    :param h_min: Smallest step before giving up.
    :param max_iter: Newton correction budget per attempt.
    :param tolerance: Residual tolerance.
    :return: Accepted times, accepted vectors, smallest step used and success flag.
    """
    integrator: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=t_end, h=h, max_iter=max_iter, tolerance=tolerance)

    # Start from the reconciled point, projected once more like the stock integrator,
    # but without the stock projection, which collapses the stator bus voltage to zero.
    x: np.ndarray = problem.get_x0()
    dx: np.ndarray = np.zeros(problem.get_diff_var_number(), dtype=float)
    problem.update_variable_params(t=0.0, x_snapshot=x, scheduled_t=0.0)
    problem.update_with_current_parameters(0.0, x)
    projected: bool
    projection_residual: float
    x, projected, projection_residual = project_without_collapse(problem, subsystem, anchors, x, tolerance)
    print(f"  initial projection converged={projected} (|g|={projection_residual:.3e})")

    times: List[float] = list((0.0,))
    states: List[np.ndarray] = list((x.copy(),))
    t: float = 0.0
    h_try: float = h
    h_smallest: float = h
    first_step: bool = True
    success: bool = True

    while success and t < t_end - 1e-12:
        h_eff: float = min(h_try, t_end - t)
        saved_parameters: np.ndarray = problem._variable_parameters_values.copy()
        problem.update_variable_params(t=t + h_eff, x_snapshot=x, scheduled_t=t)
        problem.update_with_current_parameters(t + h_eff, x)
        result: StepResult = try_backward_euler_step(
            problem=problem, integrator=integrator, x_prev=x, dx_prev=dx, h=h_eff,
            first_step=first_step, max_iter=max_iter, tolerance=tolerance)

        if result.converged:
            # Commit procedural memories only for an accepted step.
            problem.resolve_manufacturer_native_boundary(t=t + h_eff, x=result.state)
            t += h_eff
            x = result.state
            dx = result.derivatives
            first_step = False
            times.append(t)
            states.append(x.copy())
            h_smallest = min(h_smallest, h_eff)
            h_try = min(h, 2.0 * h_eff)
        else:
            # Roll back to the last accepted boundary and retry with half the step.
            problem._variable_parameters_values[:] = saved_parameters
            h_try = 0.5 * h_eff
            if h_try < h_min:
                print(f"  step below {h_min:g} s at t={t:g} s (residual {result.residual:.3e}); stopping")
                rhs: np.ndarray = integrator._rhs_implicit(result.state, result.derivatives, x, h_eff).copy()
                print_largest_residual_rows(problem, rhs, count=8)
                success = False
            else:
                pass

    return np.array(times), np.array(states), h_smallest, success


def print_largest_residual_rows(problem: RmsProblemDae, rhs: np.ndarray, count: int) -> None:
    """
    Print the residual rows that keep a step from converging.

    State rows are labelled with their state; algebraic rows with the algebraic
    variable at the same position, which is the variable the row solves for.

    :param problem: RMS problem.
    :param rhs: Discretized residual of the failed step.
    :param count: Number of rows to print.
    :return: None.
    """
    n_states: int = problem.get_states_number()
    order: np.ndarray = np.argsort(np.abs(rhs))[::-1][:count]
    row: int
    for row in order:
        label: str
        if row < n_states:
            label = "state " + problem._state_vars[int(row)].name
        elif row - n_states < len(problem._algebraic_vars):
            label = "algebraic " + problem._algebraic_vars[int(row) - n_states].name
        else:
            label = "row " + str(int(row))
        print(f"    residual {rhs[row]: .3e}  {label}")


def compare_power_flow(grid: MultiCircuit, results: gce.PowerFlowResults, reference_path: Path) -> None:
    """
    Step 1: print bus voltages next to the PowerFactory balanced load flow.

    :param grid: Imported circuit.
    :param results: VeraGrid power-flow results.
    :param reference_path: PowerFactory ``02_power_flow.json``.
    :return: None.
    """
    reference: dict = json.loads(reference_path.read_text())["0"]["power_flow"]
    index_by_name: Dict[str, int] = dict((bus.name, index) for index, bus in enumerate(grid.buses))
    worst: float = 0.0
    for terminal in reference["ElmTerm"]:
        index: int | None = index_by_name.get(terminal["name"], None)
        if index is not None:
            expected: complex = terminal["values"]["m:u"] * np.exp(1j * np.radians(terminal["values"]["m:phiu"]))
            worst = max(worst, abs(results.voltage[index] - expected))
            if terminal["name"] == "BUS2":
                print(f"  BUS2: VeraGrid {abs(results.voltage[index]):.6f}"
                      f"<{np.degrees(np.angle(results.voltage[index])):.4f} deg, "
                      f"PowerFactory {terminal['values']['m:u']:.6f}<{terminal['values']['m:phiu']:.4f} deg")
            else:
                pass
        else:
            pass
    print(f"  largest bus-voltage difference against PowerFactory: {worst:.2e} p.u.")


def print_trajectory(problem: RmsProblemDae, times: np.ndarray, states: np.ndarray, anchors: np.ndarray) -> None:
    """
    Print the DFIG bus magnitudes and the DC-link integrator at a few instants.

    The DC-link voltage is the integrator state ``1/s__x`` with the largest value.

    :param problem: RMS problem.
    :param times: Accepted times.
    :param states: Accepted vectors, one row per time.
    :param anchors: Vector positions of the DFIG bus magnitudes.
    :return: None.
    """
    dc_index: int = -1
    variable: Var
    for variable in problem._state_vars:
        index: int = problem.uid2idx_vars[variable.uid]
        if variable.name == "1/s__x" and (dc_index < 0 or abs(states[0, index]) > abs(states[0, dc_index])):
            dc_index = index
        else:
            pass
    print("      t [s]   DFIG bus Vm [p.u.]       Vdc")
    target: float
    for target in (0.0, 0.001, 0.005, 0.01, 0.02, 0.05, 0.1):
        row: int = int(np.argmin(np.abs(times - target)))
        dc_text: str = f"{states[row, dc_index]:.2f}" if dc_index >= 0 else "-"
        print(f"    {times[row]:7.4f}   {np.array2string(states[row, anchors], precision=5)}   {dc_text}")


def main() -> None:
    """
    Run the DFIG initialization trial.

    :return: None.
    """
    repository: Path = Path(__file__).resolve().parents[2]
    dgs_path: Path = repository / "trunk" / "dynamics" / "DFIG_RMS_v5_powerfactory_reference" / "DFIG_RMS_v5_Export.dgs"
    reference_path: Path = (repository / "trunk" / "dynamics" / "DFIG_RMS_v5_powerfactory_reference"
                            / "02_power_flow.json")
    t_end: float = 0.1
    h: float = 0.001
    h_min: float = 1e-9
    # Default RmsOptions tolerance: absolute 1e-8 is below the round-off floor of
    # rows that carry powers in W (about 1e7) and stalls at about 5e-6.
    tolerance: float = 1e-6

    logger: Logger = Logger()
    grid: MultiCircuit = dgs_to_circuit(str(dgs_path), use_dynamic_information=True,
                                        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)

    # 2 and 3 change the symbolic model, so they precede the RMS problem.
    devices: List[StaticGenerator] = get_dfig_devices(grid)
    if len(devices) == 0:
        raise ValueError("The DFIG model was not found in the imported circuit")
    else:
        pass
    blocks: List[Block] = list()
    device: StaticGenerator
    for device in devices:
        blocks.extend(device.rms_model.get_all_blocks())
    definitions: DefiningEquations = DefiningEquations(blocks)
    report: TrialReport = TrialReport()
    substitute_algebraic_initializations(blocks, definitions, report)
    filters: List[LowPassFilter] = find_low_pass_filters(blocks)
    seed_low_pass_filters(blocks, definitions, filters, report)
    print(f"Step 2: {report.algebraic_signals} signals, {report.algebraic_entries} init_eqs entries replaced "
          f"on devices {', '.join(device.name for device in devices)}")
    print(f"Step 3: {report.filters} LPF filters seeded, {report.filter_inputs_defined} filter inputs given "
          f"their defining equation")

    print("Step 1: power flow")
    pf: gce.PowerFlowResults = gce.power_flow(
        grid, options=gce.PowerFlowOptions(tolerance=1e-9, max_iter=100))
    print(f"  converged={bool(pf.converged)}")
    compare_power_flow(grid, pf, reference_path)

    print("Step 5: explicit initialization and reconciliation")
    options: RmsOptions = RmsOptions(time_step=h, simulation_time=t_end, tolerance=tolerance,
                                     initialization_method=RmsInitializationMethod.Explicit)
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=options, pf_results=pf, logger=logger)
    problem.set_events_group(None)
    before: float
    after: float
    subsystem: DeviceSubsystem = build_algebraic_subsystem(problem, build_device_subsystem(problem, blocks))
    anchors: np.ndarray = get_bus_magnitude_indices(problem, devices)
    print(f"  {subsystem.state_rows.size} device states, {subsystem.algebraic_rows.size} algebraic rows / "
          f"{subsystem.algebraic_cols.size} algebraic variables, {anchors.size} DFIG bus magnitudes anchored")
    before, after = reconcile_initial_point(problem, subsystem, anchors, filters, rounds=3, tolerance=tolerance)
    print(f"  full steady-state residual: {before:.3e} after explicit init, {after:.3e} kept")

    print("Step 6: Backward Euler with line search and step halving")
    times: np.ndarray
    states: np.ndarray
    h_smallest: float
    success: bool
    times, states, h_smallest, success = simulate_with_step_halving(
        problem, subsystem, anchors, t_end=t_end, h=h, h_min=h_min, max_iter=50, tolerance=tolerance)
    print(f"  reached t={times[-1]:g} s of {t_end:g} s in {len(times) - 1} accepted steps; "
          f"smallest step {h_smallest:.3g} s; success={success}")
    print(f"  all values finite: {bool(np.all(np.isfinite(states)))}")
    print_trajectory(problem, times, states, anchors)


if __name__ == "__main__":
    main()
