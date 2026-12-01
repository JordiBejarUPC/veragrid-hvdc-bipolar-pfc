"""Isolate the WECC time-domain effect of the persisted IEEEST input reduction."""

import argparse
from enum import Enum
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from threadpoolctl import threadpool_limits

from run_rms_time_series import DATA, prepare_case
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf15 import AdaptiveBdf15Integration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae_vectorized import RmsProblemDaeVec
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae_full_vectorized_numba_comp import RmsProblemDaeFullVec


class AuditMode(Enum):
    """Select the unchanged fixture or the isolated stabilizer experiment."""

    BASELINE = 'baseline'
    PSS = 'pss'
    FIXTURE = 'fixture'


def restore_pss_input(block: Block) -> int:
    """Preserve x_p2 = omega - 1 by giving both states the same derivative.

    :param block: Persisted, flattened generator model to examine.
    :returns: Number of modified stabilizer input equations.
    """
    omega_index: int | None = None
    input_index: int | None = None
    index: int
    # Locate states directly; generators without IEEEST remain unchanged.
    for index in range(len(block.state_vars)):
        if block.state_vars[index].name == 'omega':
            omega_index = index
        else:
            pass
        if block.state_vars[index].name == 'x_p2':
            input_index = index
        else:
            pass
    if input_index is not None and omega_index is not None:
        # Both seeds are consistent with omega(0)=1 and x_p2(0)=0.
        # This redundant-state realization isolates the input error without
        # changing dimensions, other controller equations, or initialization.
        block.state_eqs[input_index] = block.state_eqs[omega_index]
        return 1
    else:
        return 0


def main() -> None:
    """Run one complete five-second experiment without modifying saved fixtures.

    :returns: None; writes native bus-voltage samples to the requested directory.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('baseline', 'pss', 'fixture'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--compiled', action='store_true')
    args: argparse.Namespace = parser.parse_args()
    mode: AuditMode = AuditMode(args.mode)
    output: Path = args.output
    output.mkdir(parents=True, exist_ok=True)
    # Bound BLAS locally without changing process environment variables.
    with threadpool_limits(limits=1):
        grid: MultiCircuit
        pf: PowerFlowResults
        events: RmsEventsGroup
        options: RmsOptions
        observable: int
        if mode == AuditMode.FIXTURE:
            grid, pf, events, options, observable = prepare_case('wecc_240')
        else:
            grid, pf, events, options, observable = prepare_case(
                'wecc_240', fixture_path=DATA / 'wecc_240.veragrid')
        options.simulation_time = 5.0
        options.time_step = 0.01
        options.block_string_cache_path = str(args.cache)
        changed: int = 0
        generator: Generator
        for generator in grid.generators:
            if mode == AuditMode.PSS:
                changed += restore_pss_input(generator.rms_model)
            else:
                pass
        print(f'Modified equations: {changed}', flush=True)
        # Use the same vectorized backend and numerical controls in both modes.
        problem: RmsProblemDaeVec | RmsProblemDaeFullVec
        if args.compiled:
            problem = RmsProblemDaeFullVec(
                grid=grid, options=options, pf_results=pf, progress_signal=None)
        else:
            problem = RmsProblemDaeVec(
                grid=grid, options=options, pf_results=pf, progress_signal=None)
        problem.set_events_group(events)
        problem.reset_boundary_update_state(0.0)
        solver: AdaptiveBdf15Integration = AdaptiveBdf15Integration(
            problem=problem, t0=0.0, t_end=5.0, h=0.01, max_iter=1000,
            tolerance=1e-10, absolute_tolerance=1e-10, relative_tolerance=1e-7,
            maximum_order=5, maximum_step=0.001, linear_solver='sparse')
        times: NDArray[np.float64]
        values: NDArray[np.float64]
        initialized: bool
        converged: bool
        times, values, initialized, converged = solver.simulate()
        if initialized and converged and abs(times[-1] - 5.0) < 1e-9 and np.all(np.isfinite(values)):
            observed: NDArray[np.float64] = values[:, problem.uid2idx_vars[observable]]
            suffix: str = '_compiled' if args.compiled else ''
            np.savetxt(output / f'{mode.value}{suffix}.csv', np.column_stack((times, observed)),
                       delimiter=',', header='time,value', comments='')
            print(f'Completed {mode.value}: {len(times)} finite-time samples', flush=True)
        else:
            print(f'FAILED {mode.value}: initialized={initialized}, '
                  f'converged={converged}, last_failure={solver.last_failure}', flush=True)


if __name__ == '__main__':
    main()
else:
    pass
