"""Probe VeraGrid ElmBattery voltage steps against native PowerFactory traces."""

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
    """Run the four exported cases with voltage steps and save diagnostic traces.

    :return: None.
    """
    folder: Path = Path(__file__).resolve().parents[3] / 'trunk/dynamics/dgs/native_elmbattery_pf2024_20261120'
    source_path: Path = folder.parent / 'native_elmvscmono_pf2024_20261120/base_independent.dgs'
    source_dgs: DgsCircuit = DgsCircuit()
    source_dgs.parse_dgs(str(source_path))
    native_converter: Any = source_dgs.elmvscmonos[0]
    assert native_converter.iVIsource == 1
    assert native_converter.Rdc is not None and native_converter.Ldc is not None
    labels: tuple[str, ...] = ('battery_rl', 'battery_ideal', 'battery_pure_inductance', 'battery_resistive')
    label: str
    for label in labels:
        print('CASE', label, flush=True)
        logger: Logger = Logger()
        grid: gce.MultiCircuit = dgs_to_circuit(str(folder / (label + '.dgs')),
            use_dynamic_information=True, dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
        host: Any = grid.vsc_devices[0]
        block: Block = build_dgs_elmvscmono_independent_current_block(
            grid.Sbase, float(host.rate), float(host.dc_voltage_base),
            float(host.bus_from.Vnom), float(native_converter.Rdc), float(native_converter.Ldc))
        signals: dict[str, Var] = dict((variable.name, variable) for variable in block.in_vars)
        name: str
        for name in ('id_ref', 'iq_ref', 'cosref', 'sinref', 'uDC_in'):
            block.event_dict[signals[name]] = block.init_eqs[signals[name]]
        template: RmsModelTemplate = RmsModelTemplate(name='Native independent-source equipment benchmark')
        template.block = block
        host.rms_template = template
        # These earlier battery exports omit the converter's separate source
        # R/L parameters. Use the native option-matrix export of the same VSC,
        # and activate the matching equipment before both PF and RMS.
        host.active = True
        battery: Any = next(device for device in grid.generators if device.name == 'Battery')
        line: Any | None = next((device for device in grid.dc_lines if device.name == 'Battery impedance'), None)
        print('BASE', grid.Sbase, battery.bus.Vnom, line.bus_to.Vnom if line is not None else None, flush=True)
        pf: Any = gce.power_flow(grid, options=gce.PowerFlowOptions(tolerance=1e-9, max_iter=100))
        print('PF', pf.converged, 'V', [(grid.buses[i].name, float(abs(pf.voltage[i]))) for i in range(len(grid.buses)) if grid.buses[i].is_dc], flush=True)
        if pf.converged:
            problem: RmsProblemDae = RmsProblemDae(grid=grid, options=RmsOptions(time_step=.001,
                simulation_time=.4, max_iter=100, tolerance=1e-8,
                initialization_method=RmsInitializationMethod.Explicit, use_block_string_cache=False), pf_results=pf, logger=logger)
            group: RmsEventsGroup = RmsEventsGroup(name='Battery voltage step')
            problem.set_events_group(RmsEventsGroup(name='Probe initialized commands'))
            grid.add_rms_events_group(group)
            command: Var = next(variable for variable in battery.rms_model.event_dict if variable.name == 'uset')
            grid.add_rms_event(RmsEvent(device=battery, parameter=command, time=.1, value=1.02, group=group, force_step_alignment=True))
            grid.add_rms_event(RmsEvent(device=battery, parameter=command, time=.2, value=1.0, group=group, force_step_alignment=True))
            problem.set_events_group(group)
            solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(problem, 0., .4, .001, max_iter=100, tolerance=1e-8)
            times: np.ndarray
            values: np.ndarray
            initialized: bool
            converged: bool
            times, values, initialized, converged = solver.simulate()
            print('RMS', initialized, converged, values.shape, flush=True)
            if initialized and converged:
                voltage: Var = line.rms_model.external_mapping[Ref.Vmt] if line is not None else battery.rms_model.external_mapping[Ref.Vdc]
                current: Var | None = line.rms_model.external_mapping[Ref.If_dc] if line is not None else None
                power: Var = battery.rms_model.external_mapping[Ref.P]
                # With no event before 0.1 s, the battery must retain its
                # solved zero-current initial operating point.
                if current is not None:
                    current_before_step: np.ndarray = values[times < .1, problem.uid2idx_vars[current.uid]]
                else:
                    current_before_step = values[times < .1, problem.uid2idx_vars[power.uid]]
                assert np.max(np.abs(current_before_step)) < 1e-10
                with (folder / 'rms_reference' / (label + '_veragrid.csv')).open('w', newline='') as stream:
                    writer: Any = csv.writer(stream, lineterminator='\n')
                    writer.writerow(('time_s','dc_voltage_pu','battery_current_ka','battery_power_mw'))
                    index: int
                    time: float
                    for index, time in enumerate(times):
                        writer.writerow((time, values[index,problem.uid2idx_vars[voltage.uid]],
                            values[index,problem.uid2idx_vars[current.uid]] * grid.Sbase / battery.bus.Vnom if current is not None else values[index,problem.uid2idx_vars[power.uid]] * grid.Sbase / (values[index,problem.uid2idx_vars[voltage.uid]] * battery.bus.Vnom),
                            values[index,problem.uid2idx_vars[power.uid]] * grid.Sbase))
            else:
                print('LOG', logger.to_df().tail(8).to_string(), flush=True)
        else:
            print('LOG', logger.to_df().tail(8).to_string(), flush=True)


if __name__ == '__main__':
    main()
else:
    pass
