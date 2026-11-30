"""Exercise the native PWM current-controller electrical contract in an AC/DC network."""

from VeraGridEngine.IO.dgs.parser.dynamics.models.dgs_adapter_block_from_native_dgs import build_dgs_elmvscmono_block
from VeraGridEngine.IO.dgs.parser.dynamics.models.dgs_vsc_current_controller import add_native_vsc_current_controller


from pathlib import Path
from typing import Any

import numpy as np
import pytest

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Events.rms_event import RmsEvent
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod
from VeraGridEngine.enumerations import VarPowerFlowReferenceType as Ref
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit


from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var, cos, sin


@pytest.mark.parametrize('integration_time', (0., .01))
def test_coupled_current_controller_step_and_power_balance(integration_time: float) -> None:
    """Apply a current step while retaining physical terminal power balance.

    This isolates the electrical realization from the custom plant controller;
    it is not a claim that the complete native BESS plant initializes yet.

    :param integration_time: Native ideal-current or PI branch integration time.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[3]
    logger: Logger = Logger()
    grid: gce.MultiCircuit = dgs_to_circuit(str(root / 'trunk/power_factory_validation/bess_vsc_support_20261113/native_complete/bess_coupled_complete.dgs'),
        use_dynamic_information=True, dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    host: Any = grid.vsc_devices[0]
    block: Block = build_dgs_elmvscmono_block(grid.Sbase, host.rate, host.bus_to.Vnom,
        host.bus_from.Vnom, host.dc_voltage_base, host.r_series, host.x_series)
    block = add_native_vsc_current_controller(block, .1, integration_time, .1, integration_time)
    signals: dict[str, Var] = dict((variable.name, variable) for variable in block.in_vars)
    # A standalone equipment benchmark holds initialized current orders and
    # the load-flow angle; no plant-control equations or fitted values enter.
    block.event_dict[signals['cosref']] = cos(signals['Va'])
    block.event_dict[signals['sinref']] = sin(signals['Va'])
    name: str
    for name in ('id_ref', 'iq_ref'):
        block.event_dict[signals[name]] = block.init_eqs[signals[name]]
    template: RmsModelTemplate = RmsModelTemplate(name='Native PWM current controller electrical benchmark')
    template.block = block
    host.rms_template = template
    # The native VSC mode in this fixture is unsupported and imported inactive.
    # Enable this replacement model for both the load flow and RMS benchmark.
    host.active = True
    # The complete native export includes ElmBattery. Its actual R/L source
    # supplies the converter; no synthetic energy source is added to the case.
    assert any(device.name == 'Battery' for device in grid.generators)
    pf: Any = gce.power_flow(grid, options=gce.PowerFlowOptions(tolerance=1e-9, max_iter=100))
    assert pf.converged
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=RmsOptions(time_step=.001,
        simulation_time=.3, max_iter=100, tolerance=1e-8,
        initialization_method=RmsInitializationMethod.Explicit, use_block_string_cache=False), pf_results=pf, logger=logger)
    group: RmsEventsGroup = RmsEventsGroup(name='Current-reference step')
    problem.set_events_group(RmsEventsGroup(name='Probe initialized commands'))
    grid.add_rms_events_group(group)
    command: Var = next(variable for variable in host.rms_model.event_dict if variable.name == 'id_ref')
    initial_command: float = float(problem.get_eventparams0()[problem.uid2idx_event_params[command.uid]])
    grid.add_rms_event(RmsEvent(device=host, parameter=command, time=.1,
        value=initial_command + .01, group=group, force_step_alignment=True))
    problem.set_events_group(group)
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(problem, 0., .3, .001, max_iter=100, tolerance=1e-8)
    times: np.ndarray
    values: np.ndarray
    initialized: bool
    converged: bool
    times, values, initialized, converged = solver.simulate()
    assert initialized and converged and np.isfinite(values).all()
    assert times[-1] == pytest.approx(.3)
    # The replacement VSC participated in both PF and RMS initialization;
    # the native battery therefore starts at its solved zero-current point.
    battery_line: Any = next(device for device in grid.dc_lines if device.name == 'Battery impedance')
    battery_current: Var = battery_line.rms_model.external_mapping[Ref.If_dc]
    assert values[0, problem.uid2idx_vars[battery_current.uid]] == pytest.approx(0., abs=1e-10)
    outputs: dict[str, Var] = dict((variable.name, variable) for variable in host.rms_model.out_vars)
    current_d: np.ndarray = values[:, problem.uid2idx_vars[outputs['id'].uid]]
    current_q: np.ndarray = values[:, problem.uid2idx_vars[outputs['iq'].uid]]
    assert np.max(np.abs(current_d[times <= .1] - current_d[0])) < 1e-8
    assert current_d[-1] - current_d[0] == pytest.approx(.01, abs=2e-4)
    # Native reference currents inject into the AC bus; terminal powers use
    # the network's load orientation. DC injection supplies AC power plus loss.
    pdc: np.ndarray = values[:, problem.uid2idx_vars[host.rms_model.external_mapping[Ref.Pf].uid]]
    pac: np.ndarray = values[:, problem.uid2idx_vars[host.rms_model.external_mapping[Ref.Pt].uid]]
    loss: np.ndarray = host.r_series * (current_d * current_d + current_q * current_q) * host.rate / grid.Sbase
    assert np.max(np.abs(pdc + pac - loss)) < 1e-8


@pytest.mark.parametrize('name', ('battery_rl', 'battery_resistive'))
def test_inactive_native_converter_leaves_battery_at_zero_current(name: str) -> None:
    """An unsupported converter must not alter the battery's RMS initial state.

    :param name: Native battery R/L export with a valid resistive PF path.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[3]
    path: Path = root / 'trunk/dynamics/dgs/native_elmbattery_pf2024_20261120' / (name + '.dgs')
    logger: Logger = Logger()
    grid: gce.MultiCircuit = dgs_to_circuit(str(path), use_dynamic_information=True,
        dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    host: Any = grid.vsc_devices[0]
    assert not host.active
    pf: Any = gce.power_flow(grid, options=gce.PowerFlowOptions(tolerance=1e-9, max_iter=100))
    assert pf.converged
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=RmsOptions(time_step=.001,
        simulation_time=.01, max_iter=100, tolerance=1e-8,
        initialization_method=RmsInitializationMethod.Explicit, use_block_string_cache=False),
        pf_results=pf, logger=logger)
    problem.set_events_group(RmsEventsGroup(name='No events'))
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(problem, 0., .01, .001,
        max_iter=100, tolerance=1e-8)
    times: np.ndarray
    values: np.ndarray
    initialized: bool
    converged: bool
    times, values, initialized, converged = solver.simulate()
    assert initialized and converged and times[-1] == pytest.approx(.01)
    battery_line: Any = next(device for device in grid.dc_lines if device.name == 'Battery impedance')
    if name == 'battery_rl':
        current: Var = battery_line.rms_model.external_mapping[Ref.If_dc]
    else:
        battery: Any = next(device for device in grid.generators if device.name == 'Battery')
        current = battery.rms_model.external_mapping[Ref.P]
    assert np.max(np.abs(values[:, problem.uid2idx_vars[current.uid]])) < 1e-10
