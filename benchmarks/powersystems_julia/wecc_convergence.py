"""Five-second WECC240 convergence and integration-cost study on upstream VeraGrid."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from numpy.typing import NDArray
from threadpoolctl import threadpool_limits

from run_rms_time_series import DATA, prepare_case
from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf15 import AdaptiveBdf15Integration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae_full_vectorized_numba_comp import RmsProblemDaeFullVec


class Configuration:
    """Numerical settings for one solve of the unchanged model."""
    __slots__ = ('name', 'atol', 'rtol', 'maximum_step', 'projection_tolerance')

    def __init__(self, name: str, atol: float, rtol: float, maximum_step: float,
                 projection_tolerance: float = 1e-6) -> None:
        """Store solver settings.

        :param name: Artifact identifier.
        :param atol: Absolute local-error tolerance.
        :param rtol: Relative local-error tolerance.
        :param maximum_step: Maximum internal step in seconds.
        :param projection_tolerance: Algebraic projection residual threshold.
        :returns: None.
        """
        self.name: str = name
        self.atol: float = atol
        self.rtol: float = rtol
        self.maximum_step: float = maximum_step
        self.projection_tolerance: float = projection_tolerance


def solve(problem: RmsProblemDaeFullVec, observable: int, settings: Configuration,
          initial_parameters: NDArray[np.float64], reference: NDArray[np.float64],
          output: Path) -> tuple:
    """Reset all event state, create a fresh solver and record native samples.

    :param problem: Compiled, unchanged WECC model.
    :param observable: Bus 1101 voltage variable UID.
    :param settings: Step and error controls.
    :param initial_parameters: Original pre-trip parameter vector.
    :param reference: Committed Julia reference through five seconds.
    :param output: Artifact directory.
    :returns: Settings, integration time, work counters and reference errors.
    """
    problem.reset_boundary_update_state(0.0)
    if not np.array_equal(initial_parameters, problem._variable_parameters_values):
        raise RuntimeError('Event parameters were not restored before the next solve')
    else:
        started: float = perf_counter()
    solver: AdaptiveBdf15Integration = AdaptiveBdf15Integration(
        problem=problem, t0=0., t_end=5., h=.01, max_iter=1000,
        tolerance=settings.projection_tolerance, absolute_tolerance=settings.atol,
        relative_tolerance=settings.rtol, maximum_order=5,
        maximum_step=settings.maximum_step, linear_solver='sparse')
    solver_setup: float = perf_counter()-started
    started = perf_counter()
    times, values, initialized, converged = solver.simulate()
    seconds: float = perf_counter()-started
    if not initialized or not converged:
        raise RuntimeError(f'{settings.name}: initialized={initialized}, converged={converged}; {solver.last_failure}')
    else:
        observed: NDArray[np.float64] = values[:, problem.uid2idx_vars[observable]]
    if abs(times[-1]-5.) > 1e-9 or not np.all(np.isfinite(observed)):
        raise RuntimeError('Simulation did not cover the complete finite five-second response')
    else:
        error: NDArray[np.float64] = np.interp(reference[:, 0], times, observed)-reference[:, 1]
    np.savetxt(output/f'{settings.name}.csv', np.column_stack((times, observed)),
               delimiter=',', header='time,value', comments='')
    return (settings.name, settings.atol, settings.rtol, settings.maximum_step,
            settings.projection_tolerance, solver_setup, seconds,
            solver.accepted_steps, solver.rejected_steps, solver.jacobian_refreshes,
            float(np.sqrt(np.mean(error**2))), float(np.max(abs(error))))


def main() -> None:
    """Build once, warm up and solve independent tolerance/step combinations.

    :returns: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args: argparse.Namespace = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    settings: tuple[Configuration, ...] = (
        Configuration('warmup', 1e-6, 1e-3, .01),
        Configuration('baseline', 1e-6, 1e-3, .01),
        Configuration('tolerance_only', 1e-8, 1e-5, .01),
        Configuration('step_only', 1e-6, 1e-3, .0025),
        Configuration('combined', 1e-8, 1e-5, .0025),
        Configuration('tight', 1e-10, 1e-7, .001, 1e-10),
        Configuration('finest', 1e-11, 1e-8, .0005, 1e-11),
        Configuration('baseline_repeat', 1e-6, 1e-3, .01))
    reference: NDArray[np.float64] = np.loadtxt(DATA/'wecc_240_rms_time_series.csv', delimiter=',', skiprows=1)
    reference = reference[reference[:, 0] <= 5.+1e-12]
    with threadpool_limits(limits=1):
        print('Preparing and compiling WECC240 once', flush=True)
        started: float = perf_counter()
        grid, pf, events, options, observable = prepare_case('wecc_240')
        options.simulation_time = 5.
        options.time_step = .01
        setup_seconds: float = perf_counter()-started
        started = perf_counter()
        problem: RmsProblemDaeFullVec = RmsProblemDaeFullVec(
            grid=grid, options=options, pf_results=pf, progress_signal=None)
        problem.set_events_group(events)
        problem.reset_boundary_update_state(0.)
        build_seconds: float = perf_counter()-started
        initial_parameters: NDArray[np.float64] = problem._variable_parameters_values.copy()
        (args.output/'build.json').write_text(json.dumps(dict(setup_seconds=setup_seconds,
            shared_problem_build_seconds=build_seconds, output_step=.01, duration=5.,
            blas_threads=1, reuse='One compiled model; fresh solver and event reset for each solve'), indent=2)+'\n')
        with (args.output/'veragrid.csv').open('w', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\n')
            writer.writerow(('case', 'atol', 'rtol', 'maximum_step', 'projection_tolerance',
                             'solver_setup_s', 'integration_s', 'accepted_steps', 'rejected_steps',
                             'jacobian_refreshes', 'saved_julia_rmse', 'saved_julia_max_error'))
            stream.flush()
            configuration: Configuration
            for configuration in settings:
                print(f'Running {configuration.name}: atol={configuration.atol:g}, rtol={configuration.rtol:g}, maxstep={configuration.maximum_step:g}', flush=True)
                row: tuple = solve(problem, observable, configuration, initial_parameters, reference, args.output)
                writer.writerow(row)
                stream.flush()
                print(f'{configuration.name}: {row[6]:.3f}s, RMSE={row[10]:.6g}, max={row[11]:.6g}, steps={row[7]}', flush=True)
    baseline: NDArray[np.float64] = np.loadtxt(args.output/'baseline.csv', delimiter=',', skiprows=1)
    repeat: NDArray[np.float64] = np.loadtxt(args.output/'baseline_repeat.csv', delimiter=',', skiprows=1)
    reset_error: float = float(np.max(abs(baseline-repeat)))
    if reset_error > 1e-12:
        raise RuntimeError(f'Reset baseline changed by {reset_error}')
    else:
        root: Path = Path(__file__).resolve().parents[2]
    digest = hashlib.sha256()
    path: Path
    for path in sorted((root/'src/VeraGridEngine').rglob('*.py')):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(b'\0')
        digest.update(path.read_bytes())
        digest.update(b'\0')
    (args.output/'verification.json').write_text(json.dumps(dict(status='passed',
        baseline_reset_error=reset_error, engine_source_sha256=digest.hexdigest(),
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()), indent=2)+'\n')


if __name__ == '__main__':
    main()
else:
    pass
