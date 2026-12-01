"""Probe the independent-source ElmVscmono equipment against native RMS CSV."""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.parser.dynamics.models.dgs_adapter_block_from_native_dgs import build_dgs_elmvscmono_independent_current_block

import VeraGridEngine.IO.dgs.devices as dgs_dev


import csv
from pathlib import Path
from typing import Any

import numpy as np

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
from VeraGridEngine.Utils.Symbolic.symbolic import Var


def main() -> None:
    """Run the native DGS with only the independent-source equipment model.

    :return: None.
    """
    folder: Path = Path(__file__).resolve().parent
    logger: Logger = Logger()
    grid: gce.MultiCircuit = dgs_to_circuit(str(folder / 'base_independent.dgs'),
        use_dynamic_information=True, dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    host: Any = grid.vsc_devices[0]
    assert host.active and host.rms_template.name == 'Grid Forming Converter'
    dgs: DgsCircuit = DgsCircuit()
    dgs.parse_dgs(str(folder / 'base_independent.dgs'))
    source: Any = dgs.elmvscmonos[0]
    assert source.iVIsource == 1 and source.Rdc is not None and source.Ldc is not None
    block: Block = build_dgs_elmvscmono_independent_current_block(
        grid.Sbase, float(host.rate), float(host.dc_voltage_base), float(host.bus_from.Vnom),
        float(source.Rdc), float(source.Ldc))
    commands: dict[str, Var] = dict((variable.name, variable) for variable in block.in_vars)
    name: str
    for name in ('id_ref', 'iq_ref', 'cosref', 'sinref', 'uDC_in'):
        block.event_dict[commands[name]] = block.init_eqs[commands[name]]
    template: RmsModelTemplate = RmsModelTemplate(name='Independent source equipment benchmark')
    template.block = block
    host.rms_template = template
    host.active = True
    battery: Any = next(device for device in grid.generators if device.name == 'Battery')
    line: Any = next(device for device in grid.dc_lines if device.name == 'Battery impedance')
    pf: Any = gce.power_flow(grid, options=gce.PowerFlowOptions(tolerance=1e-9, max_iter=100))
    print('PF', pf.converged, flush=True)
    if pf.converged:
        problem: RmsProblemDae = RmsProblemDae(grid=grid, options=RmsOptions(time_step=.001,
            simulation_time=.2, max_iter=100, tolerance=1e-8,
            initialization_method=RmsInitializationMethod.Explicit, use_block_string_cache=False),
            pf_results=pf, logger=logger)
        group: RmsEventsGroup = RmsEventsGroup(name='Battery voltage step')
        problem.set_events_group(RmsEventsGroup(name='Probe initialized commands'))
        grid.add_rms_events_group(group)
        command: Var = next(variable for variable in battery.rms_model.event_dict if variable.name == 'uset')
        grid.add_rms_event(RmsEvent(device=battery, parameter=command, time=.1,
                                    value=1.02, group=group, force_step_alignment=True))
        problem.set_events_group(group)
        solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
            problem, 0., .2, .001, max_iter=100, tolerance=1e-8)
        times: np.ndarray
        values: np.ndarray
        initialized: bool
        converged: bool
        times, values, initialized, converged = solver.simulate()
        print('RMS', initialized, converged, values.shape, flush=True)
        if initialized and converged:
            voltage: Var = line.rms_model.external_mapping[Ref.Vmt]
            current: Var = line.rms_model.external_mapping[Ref.If_dc]
            power: Var = battery.rms_model.external_mapping[Ref.P]
            output: Path = folder / 'base_independent_veragrid_equipment.csv'
            with output.open('w', newline='') as stream:
                writer: Any = csv.writer(stream, lineterminator='\n')
                writer.writerow(('time_s', 'dc_voltage_pu', 'battery_current_ka', 'battery_power_mw'))
                index: int
                time: float
                for index, time in enumerate(times):
                    writer.writerow((time, values[index, problem.uid2idx_vars[voltage.uid]],
                                     values[index, problem.uid2idx_vars[current.uid]]
                                     * grid.Sbase / battery.bus.Vnom,
                                     values[index, problem.uid2idx_vars[power.uid]] * grid.Sbase))
            # The DC source and battery are independent of the full AC plant
            # controller. Compare their settled endpoint after the native RMS
            # step; its high-frequency ripple is deliberately not fitted.
            with (folder / 'base_independent_powerfactory.csv').open(newline='') as stream:
                native_rows: list[dict[str, str]] = list(csv.DictReader(stream))
            native_end: dict[str, str] = native_rows[-1]
            voltage_end: float = float(values[-1, problem.uid2idx_vars[voltage.uid]])
            current_end: float = float(values[-1, problem.uid2idx_vars[current.uid]]) * grid.Sbase / battery.bus.Vnom
            voltage_error: float = abs(voltage_end - float(native_end['dc_voltage_pu']))
            current_error: float = abs(current_end - float(native_end['battery_current_ka']))
            print('NATIVE END ERRORS', voltage_error, current_error, flush=True)
            assert np.max(np.abs(values[times < .1, problem.uid2idx_vars[current.uid]])) < 1e-10
            assert voltage_error < 1e-5
            assert current_error < 5e-4
        else:
            print(logger.to_df().tail(8).to_string(), flush=True)
    else:
        print(logger.to_df().tail(8).to_string(), flush=True)


if __name__ == '__main__':
    main()
else:
    pass
