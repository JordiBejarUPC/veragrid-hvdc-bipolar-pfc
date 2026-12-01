"""Bounded DGS integral states must stop windup and release on input reversal."""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.parser.blocks.dgs_to_blocks import build_block_from_parsed, parse_dgs_block_definitions_from_circuit


from pathlib import Path
import numpy as np
import pytest

import VeraGridEngine.IO.dgs.devices as dgs_dev



def limited_definition(function='limstate', initial=0.):
    definition = dgs_dev.BlkDef()
    definition.ID = 'bounded_integrator'
    definition.loc_name = 'bounded_integrator'
    definition.states = ['x']
    definition.outputs = ['y']
    definition.params = ['drive', 'lower', 'upper']
    definition.equations_raw = [f'inc(x)={initial}', 'x.=drive', f'y={function}(x,lower,upper)']
    source = DgsCircuit()
    source.blkdefs.append(definition)
    return parse_dgs_block_definitions_from_circuit(source)[definition.ID]


@pytest.mark.parametrize('function', ['limstate', 'limstate_const'])
@pytest.mark.parametrize('initial,direction', [(0., 1.), (0., -1.), (.095, 1.), (-.095, -1.)])
def test_limited_integrator_hits_bound_and_releases_without_hidden_windup(function, initial, direction):
    import VeraGridEngine.api as gce
    from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
    from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod
    from VeraGridEngine.Devices.Events.rms_event import RmsEvent
    from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
    from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
    from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
    from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
    path = Path(__file__).resolve().parents[2]/'data/grids/DGS/native_source_laws_pf2024/source_law_current.dgs'
    grid = dgs_to_circuit(str(path), use_dynamic_information=True, dynamic_simulation_mode=DynamicSimulationMode.RMS)
    host = grid.static_generators[0]
    parsed = limited_definition(function, initial)
    assert not parsed.unsupported_lines
    block = build_block_from_parsed(parsed, {}, {'drive': direction, 'lower': -.095, 'upper': .095})
    host.rms_model.children.append(block)
    drive = next(v for v in block.event_dict if v.name.endswith('__drive'))
    group = RmsEventsGroup(name='integrator reversal')
    grid.add_rms_events_group(group)
    grid.add_rms_event(RmsEvent(device=host, parameter=drive, time=.3, value=-direction,
                               group=group, force_step_alignment=True))
    pf = gce.power_flow(grid, options=gce.PowerFlowOptions(tolerance=1e-9))
    assert pf.converged
    options = RmsOptions(time_step=.01, simulation_time=.35, tolerance=1e-9, max_iter=100,
                         initialization_method=RmsInitializationMethod.Explicit)
    problem = RmsProblemDae(grid=grid, options=options, pf_results=pf)
    problem.set_events_group(group)
    times, values, initialized, converged = BackEulerImplicitIntegration(
        problem, t0=0., t_end=.35, h=.01, max_iter=100, tolerance=1e-9).simulate()
    assert initialized and converged and times[-1] == pytest.approx(.35)
    state = values[:, problem.uid2idx_vars[block.state_vars[0].uid]]
    assert np.isfinite(values).all()
    # The 0.095 bound lies between nominal 0.01 s integration steps.
    assert np.max(state) <= .095 + 1e-8 and np.min(state) >= -.095 - 1e-8
    assert state[np.argmin(abs(times-.29))] == pytest.approx(direction*.095, abs=1e-8)
    # Five reversed steps must immediately unwind by 0.05, irrespective of
    # how long the integrator previously spent at its bound.
    assert state[-1] == pytest.approx(direction*.045, abs=1e-7)


@pytest.mark.parametrize('function', ['limstate', 'limstate_const'])
def test_limstate_rejects_an_algebraic_argument(function):
    parsed = limited_definition(function)
    parsed.blkdef.equations_raw[-1] = f'y={function}(2*x,lower,upper)'
    source = DgsCircuit()
    source.blkdefs.append(parsed.blkdef)
    result = parse_dgs_block_definitions_from_circuit(source)[parsed.blkdef.ID]
    assert result.unsupported_lines == [f'y={function}(2*x,lower,upper)']
