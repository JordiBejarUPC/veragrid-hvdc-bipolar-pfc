"""Profile independent current-backend WECC solves with explicit fixture selection."""

import argparse
import ast
import cProfile
import csv
import hashlib
import json
from enum import Enum
from pathlib import Path
from time import perf_counter
from typing import Any, TextIO

import numpy as np
from numpy.typing import NDArray
from numba.core.event import Event, Listener, install_listener
from numba.core.registry import CPUDispatcher
from threadpoolctl import threadpool_limits

from run_rms_time_series import DATA, prepare_case
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.Rms.numerical.rms_category_ad_numba_comp import CategoryAdPlan
from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf15 import AdaptiveBdf15Integration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae_full_vectorized_numba_comp import RmsProblemDaeFullVec


class Fixture(Enum):
    """Select a persisted fixture without changing its equations."""

    OLD = 'old'
    CORRECTED = 'corrected'


class CompilationTrace(Listener):
    """Flush compiler events so even a long first compilation remains inspectable."""

    __slots__ = ('stream', 'started')

    def __init__(self, stream: TextIO) -> None:
        """Bind one process-local diagnostic stream.

        :param stream: Open JSON-lines destination.
        :returns: None.
        """
        self.stream: TextIO = stream
        self.started: float = perf_counter()

    def on_start(self, event: Event) -> None:
        """Record the source identity and compiler phase before work starts.

        :param event: Numba compile or pass notification.
        :returns: None.
        """
        dispatcher: CPUDispatcher | None = event.data.get('dispatcher', None)
        name: str = str(event.data.get('name', ''))
        source: str = ''
        if isinstance(dispatcher, CPUDispatcher):
            name = dispatcher.py_func.__name__
            source = dispatcher.py_func.__code__.co_filename
        else:
            pass
        self.stream.write(json.dumps(dict(action='start', kind=event.kind,
            elapsed=perf_counter()-self.started, name=name, source=source,
            function=str(event.data.get('qualname', ''))))+'\n')
        self.stream.flush()

    def on_end(self, event: Event) -> None:
        """Record completion without changing the compiled dispatcher.

        :param event: Numba compile or pass notification.
        :returns: None.
        """
        dispatcher: CPUDispatcher | None = event.data.get('dispatcher', None)
        name: str = str(event.data.get('name', ''))
        if isinstance(dispatcher, CPUDispatcher):
            name = dispatcher.py_func.__name__
        else:
            pass
        self.stream.write(json.dumps(dict(action='end', kind=event.kind,
            elapsed=perf_counter()-self.started, name=name,
            function=str(event.data.get('qualname', ''))))+'\n')
        self.stream.flush()


def main() -> None:
    """Measure identical five-second solves, separating construction and integration.

    :returns: None; saves profiles, compiler events, phases and voltage samples.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', choices=('old', 'corrected'))
    parser.add_argument('--output', type=Path, required=True)
    args: argparse.Namespace = parser.parse_args()
    fixture: Fixture = Fixture(args.fixture)
    output: Path = args.output
    output.mkdir(parents=True, exist_ok=True)
    path: Path = DATA / ('wecc_240.veragrid' if fixture == Fixture.OLD
                         else 'wecc_240_time_domain.veragrid')
    profile: cProfile.Profile = cProfile.Profile()
    stream: TextIO
    with threadpool_limits(limits=1), (output/'compiler.jsonl').open('w') as stream:
        listener: CompilationTrace = CompilationTrace(stream)
        started: float = perf_counter()
        grid: MultiCircuit
        pf: PowerFlowResults
        events: RmsEventsGroup
        options: RmsOptions
        observable: int
        grid, pf, events, options, observable = prepare_case('wecc_240', fixture_path=path)
        options.simulation_time = 5.0
        options.time_step = 0.01
        setup: float = perf_counter()-started
        print(f'{fixture.value}: setup {setup:.3f}s; constructing current compiled backend', flush=True)
        started = perf_counter()
        # Observe the existing compiler through its event API; no monkeypatching.
        with install_listener('numba:compile', listener), install_listener('numba:run_pass', listener):
            profile.enable()
            problem: RmsProblemDaeFullVec = RmsProblemDaeFullVec(
                grid=grid, options=options, pf_results=pf, progress_signal=None)
            constructor: float = perf_counter()-started
            print(f'{fixture.value}: constructor {constructor:.3f}s; binding events and AD', flush=True)
            started = perf_counter()
            problem.set_events_group(events)
            event_build: float = perf_counter()-started
            profile.disable()
            profile.dump_stats(str(output/'build.prof'))
        print(f'{fixture.value}: event/AD build {event_build:.3f}s; integrating', flush=True)
        # Inspect immutable generated sources and confirmed dispatcher cache counters.
        category_stream: TextIO
        with (output/'categories.csv').open('w', newline='') as category_stream:
            writer: Any = csv.writer(category_stream, lineterminator='\n')
            writer.writerow(('uid', 'kernel', 'instances', 'equations', 'variables',
                             'colors', 'source_bytes', 'ast_nodes', 'cache_hits', 'cache_misses'))
            plan: CategoryAdPlan
            for plan in problem.get_category_ad_backend()._plans:
                source_path: Path = Path(plan.compiler.kernel.py_func.__code__.co_filename)
                source_text: str = source_path.read_text()
                writer.writerow((plan.spec.uid, plan.compiler.kernel.py_func.__name__,
                    plan.spec.variable_indices.shape[1], len(plan.spec.equations),
                    len(plan.spec.variables), plan.compiler.seeds.shape[0],
                    len(source_text.encode()), sum(1 for node in ast.walk(ast.parse(source_text))),
                    sum(plan.compiler.kernel._cache_hits.values()),
                    sum(plan.compiler.kernel._cache_misses.values())))
        problem.reset_boundary_update_state(0.0)
        solver: AdaptiveBdf15Integration = AdaptiveBdf15Integration(
            problem=problem, t0=0.0, t_end=5.0, h=0.01, max_iter=1000,
            tolerance=1e-10, absolute_tolerance=1e-10, relative_tolerance=1e-7,
            maximum_order=5, maximum_step=0.001, linear_solver='sparse')
        started = perf_counter()
        times: NDArray[np.float64]
        values: NDArray[np.float64]
        initialized: bool
        converged: bool
        times, values, initialized, converged = solver.simulate()
        integration: float = perf_counter()-started
        complete: bool = bool(initialized and converged and abs(times[-1]-5.0) < 1e-9
                              and np.all(np.isfinite(values)))
        np.savetxt(output/'trajectory.csv', np.column_stack((times,
            values[:, problem.uid2idx_vars[observable]])), delimiter=',',
            header='time,value', comments='')
        (output/'summary.json').write_text(json.dumps(dict(fixture=fixture.value,
            fixture_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            setup_seconds=setup, constructor_seconds=constructor,
            event_ad_build_seconds=event_build, integration_seconds=integration,
            complete=complete, initialized=bool(initialized), converged=bool(converged),
            states=problem.get_states_number(), output_samples=len(times),
            accepted_steps=solver.accepted_steps, rejected_steps=solver.rejected_steps,
            atol=1e-10, rtol=1e-7, maximum_step=0.001, projection_tolerance=1e-10,
            blas_threads=1, profiling='cProfile during build, Numba compiler events',
            cache_policy='Existing shared content-addressed disk cache; fresh process'), indent=2)+'\n')
        print(f'{fixture.value}: complete={complete}; integration {integration:.3f}s', flush=True)


if __name__ == '__main__':
    main()
else:
    pass
