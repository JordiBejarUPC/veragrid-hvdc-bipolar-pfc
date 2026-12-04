# SPDX-License-Identifier: MPL-2.0
"""T4 trial: damped Backward Euler with a DC midpoint reference and rollback."""
from __future__ import annotations

import csv
from copy import copy, deepcopy
from pathlib import Path

import numpy as np
from scipy.linalg import lstsq
from scipy.sparse import csc_matrix

from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Utils.procedural_logic import BlockProceduralLogicUpdater, ProceduralLogicBase
from VeraGridEngine.enumerations import VarPowerFlowReferenceType as Ref


def centered_correction(matrix: csc_matrix, residual: np.ndarray,
                        poles: np.ndarray, midpoint_error: float) -> np.ndarray:
    """Solve Newton equations with the historical common-mode reference.

    :param matrix: Original Backward Euler Jacobian.
    :param residual: Original implicit residuals, used unchanged for acceptance.
    :param poles: Two physical DC pole voltage columns.
    :param midpoint_error: Deviation of the sum of pole voltages from startup.
    :return: Column-scaled, rank-revealing least-squares correction.
    """
    dense: np.ndarray = matrix.toarray()
    row: np.ndarray = np.zeros(dense.shape[1])
    row[poles] = 1.0
    dense = np.vstack((dense, row))
    rhs: np.ndarray = np.append(residual, midpoint_error)
    scale: np.ndarray = 1.0 / np.maximum(np.linalg.norm(dense, axis=0), 1e-12)
    dense *= scale
    correction: np.ndarray = lstsq(dense, -rhs, cond=1e-10,
                                   lapack_driver='gelsy', check_finite=False)[0]
    return correction * scale


def simulate(problem: RmsProblemDae, seed: np.ndarray, output: Path,
             end: float, time_step: float, tolerance: float) -> tuple[np.ndarray, np.ndarray, bool]:
    """Integrate T4 and save every attempt while preserving procedural memories.

    :param problem: Explicitly initialized and reconciled RMS problem.
    :param seed: Consistent initial states and algebraics.
    :param output: Directory for the accepted trajectory and step log.
    :param end: End time in seconds, measured from zero.
    :param time_step: Nominal output and integration step in seconds.
    :param tolerance: Acceptance tolerance for the original implicit equations.
    :return: Accepted macro times, vectors and completion flag.
    """
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem, t0=0.0, t_end=end, h=time_step, max_iter=100, tolerance=tolerance)
    poles: np.ndarray = np.array(tuple(problem.uid2idx_vars[
        bus.rms_model.external_mapping[Ref.Vdc].uid]
        for bus in problem.grid.buses if bus.name in ('DC+', 'DC-')), dtype=int)
    assert poles.size == 2
    midpoint: float = float(np.sum(seed[poles]))
    steps: int = int(np.ceil(end / time_step))
    times: np.ndarray = np.minimum(np.arange(steps + 1) * time_step, end)
    values: np.ndarray = np.empty((steps + 1, seed.size))
    values[0] = seed
    previous: np.ndarray = seed.copy()
    dx_previous: np.ndarray = problem.get_dx0()
    updater: BlockProceduralLogicUpdater = problem._block_boundary_updater
    # This local reproduction handles the imported DSL, without external FMUs.
    assert updater._compiled_plan is None and updater.runtime_session is None
    assert not problem._fmu_me_adapters and not problem._fmu_cs_adapters
    completed: int = 0
    time: float = 0.0
    successful: bool = True
    with (output / 'steps.csv').open('w', newline='') as stream:
        writer: csv.writer = csv.writer(stream)
        writer.writerow(('from_s', 'to_s', 'step_s', 'accepted', 'iterations', 'max_residual'))
        macro: int
        for macro in range(1, steps + 1):
            target: float = float(times[macro])
            retry_step: float = target - time
            while time < target - 1e-12 and successful:
                h: float = min(retry_step, target - time)
                next_time: float = time + h
                # Restore all mutable DSL memories if Newton rejects this trial.
                parameters: np.ndarray = problem._variable_parameters_values.copy()
                memories: list[ProceduralLogicBase] = list(copy(entry) for entry in updater.logic_entries)
                cursor: dict = deepcopy(problem._mode_event_cursor)
                modes: set[int] = problem._mode_runtime_initialized_uids.copy()
                problem.update_variable_params(t=next_time, x_snapshot=previous, scheduled_t=time)
                problem.update_with_current_parameters(next_time, previous)
                x: np.ndarray = previous.copy()
                accepted: bool = False
                norm: float = float('inf')
                iteration: int
                dx: np.ndarray = dx_previous.copy()
                for iteration in range(101):
                    dx = problem.get_dx(x, previous, dx_previous, h)
                    residual: np.ndarray = solver._rhs_implicit(x, dx, previous, h).copy()
                    norm = float(np.linalg.norm(residual, np.inf))
                    if np.isfinite(norm) and norm <= tolerance:
                        accepted = True
                        break
                    elif not np.isfinite(norm) or iteration == 100:
                        break
                    else:
                        try:
                            jacobian: csc_matrix = solver._jacobian_implicit(x, dx, h)
                            delta: np.ndarray = centered_correction(
                                jacobian, residual, poles, float(np.sum(x[poles]) - midpoint))
                        except (ValueError, RuntimeError, ArithmeticError):
                            break
                        else:
                            pass
                        exponent: int
                        for exponent in range(18):
                            trial: np.ndarray = x + (0.5 ** exponent) * delta
                            trial_dx: np.ndarray = problem.get_dx(trial, previous, dx_previous, h)
                            trial_norm: float = float(np.linalg.norm(
                                solver._rhs_implicit(trial, trial_dx, previous, h), np.inf))
                            if np.isfinite(trial_norm) and trial_norm < norm:
                                x = trial
                                break
                            else:
                                pass
                        else:
                            break
                writer.writerow((time, next_time, h, accepted, iteration, norm))
                if accepted:
                    problem.resolve_manufacturer_native_boundary(next_time, x)
                    previous = x
                    dx_previous = dx
                    time = next_time
                    retry_step = min(time_step, 2.0 * h)
                else:
                    problem._variable_parameters_values[:] = parameters
                    updater.logic_entries[:] = memories
                    problem._mode_event_cursor = cursor
                    problem._mode_runtime_initialized_uids = modes
                    retry_step = 0.5 * h
                    successful = retry_step >= time_step / 2 ** 14
            if successful:
                values[macro] = previous
                completed = macro
                if macro % 100 == 0:
                    print(f'RMS {time:.3f}/{end:g} s |residual|={norm:.3g}', flush=True)
                else:
                    pass
            else:
                # Preserve the last accepted substep even after a failed macro.
                times[macro] = time
                values[macro] = previous
                completed = macro
                break
    return times[:completed + 1], values[:completed + 1], successful
