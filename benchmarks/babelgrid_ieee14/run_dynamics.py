# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Run an IEEE14 RMS baseline and a 2 MW bus-14 load increase."""
import argparse
import csv
import hashlib
from pathlib import Path
from typing import Any, TextIO

import numpy as np
import VeraGridEngine.api as gce
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.raw.psse_circuit import PsseCircuit
from VeraGridEngine.IO.raw.psse_conversion_report import PsseConversionStatus
from VeraGridEngine.IO.raw.raw_parser_writer import read_raw
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Templates.Rms.buses.shunt_template import get_shunt_template
from VeraGridEngine.Templates.Rms.line.line_rms_template import get_line_rms_template
from VeraGridEngine.Templates.Rms.load_characteristics.load_rms_template import get_load_rms_template
from VeraGridEngine.Templates.Rms.transformers.transformer_rms_template import get_transformer2w_rms
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model
from VeraGridEngine.enumerations import DynamicIntegrationMethod, RmsInitializationMethod, RmsProblemTypes, VarPowerFlowReferenceType


def main() -> int:
    """Simulate the supplied source case and export validated trajectories.

    :return: Zero on successful initialization, stability and response checks.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', nargs='?', type=Path, default=Path(__file__).parent / 'data' / 'ieee14.raw')
    parser.add_argument('dyr', nargs='?', type=Path, default=Path(__file__).parent / 'data' / 'ieee14.dyr')
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'results' / 'dynamics')
    parser.add_argument('--absolute-tolerance', type=float, default=1e-8)
    parser.add_argument('--relative-tolerance', type=float, default=1e-6)
    parser.add_argument('--method', choices=('bdf15', 'backward-euler'), default='bdf15')
    args: argparse.Namespace = parser.parse_args()
    logger: Logger = Logger()
    source: PsseCircuit = read_raw(args.raw, logger=logger)
    source.read_auxiliary_file(args.dyr)
    grid: MultiCircuit = psse_to_veragrid(source, logger=logger)
    if (len(grid.buses) != 14 or len(grid.generators) != 5
            or any(entry.status is not PsseConversionStatus.CONVERTED for entry in source.conversion_report.entries)
            or any(generator.rms_template is None for generator in grid.generators)):
        raise RuntimeError('The source case did not produce the expected complete IEEE14 dynamic assignments')
    else:
        pass
    vf: VarFactory = grid.var_factory
    for bus in grid.buses:
        if bus.rms_model.empty():
            initialize_bus_rms(bus, vf)
        else:
            pass
    for line in grid.lines:
        set_rms_model(line, get_line_rms_template(vf).block, vf)
    for transformer in grid.transformers2w:
        set_rms_model(transformer, get_transformer2w_rms(vf).block, vf)
    for load in grid.loads:
        set_rms_model(load, get_load_rms_template(vf).block, vf)
    for shunt in grid.shunts:
        set_rms_model(shunt, get_shunt_template(vf, phasor=False).block, vf)
    baseline: gce.RmsEventsGroup = gce.RmsEventsGroup(name='baseline')
    disturbed: gce.RmsEventsGroup = gce.RmsEventsGroup(name='bus 14 load increase')
    grid.add_rms_events_group(baseline)
    grid.add_rms_events_group(disturbed)
    target_load = next(load for load in grid.loads if load.bus.name == 'BUS14')
    if not np.isclose(target_load.P, 20.):
        raise ValueError('Expected the 20 MW BUS14 load in the reference case')
    else:
        pass
    load_power: Var = next(variable for block in target_load.rms_model.get_all_blocks()
                           for variable in block.event_dict if variable.name == 'Pl0')
    grid.add_rms_event(gce.RmsEvent(device=target_load, parameter=load_power, time=.2,
                                    value=-22. / grid.Sbase, group=disturbed, force_step_alignment=True))
    pf: gce.PowerFlowResults = gce.power_flow(grid, gce.PowerFlowOptions(), scn_idx=0)
    if not pf.converged:
        raise RuntimeError('Power flow did not converge')
    else:
        pass
    step: float = .005
    duration: float = 2.
    method: DynamicIntegrationMethod = (DynamicIntegrationMethod.DaeAdaptiveBdf15 if args.method == 'bdf15'
                                        else DynamicIntegrationMethod.DaeBackEuler)
    driver: RmsSimulationDriver = RmsSimulationDriver(
        grid, gce.RmsOptions(time_step=step, simulation_time=duration,
                             integration_method=method,
                             initialization_method=RmsInitializationMethod.Explicit,
                             problem_type=RmsProblemTypes.PowerBalanceVectorized,
                             bdf_absolute_tolerance=args.absolute_tolerance,
                             bdf_relative_tolerance=args.relative_tolerance, verbose=0), pf_results=pf)
    driver.run()
    result = driver.results
    if (driver.logger.error_count() or not np.all(result.well_initialized) or not np.all(result.converged)
            or not np.isfinite(result.values).all()):
        raise RuntimeError('RMS simulation did not initialize and converge: ' + str(driver.logger))
    else:
        pass
    bus1 = next(bus for bus in grid.buses if bus.name == 'BUS1')
    bus14 = next(bus for bus in grid.buses if bus.name == 'BUS14')
    voltage_vars: list[Var] = [bus1.rms_model.external_mapping[VarPowerFlowReferenceType.Vm],
                               bus14.rms_model.external_mapping[VarPowerFlowReferenceType.Vm]]
    speeds: list[Var] = [next(variable for block in generator.rms_model.get_all_blocks()
                              for variable in block.state_vars if variable.name == 'omega')
                         for generator in grid.generators]
    variables: list[Var] = voltage_vars + speeds + [target_load.rms_model.external_mapping[VarPowerFlowReferenceType.P]]
    reference: np.ndarray = result.get_vars_data(variables, 0)
    response: np.ndarray = result.get_vars_data(variables, 1)
    time: np.ndarray = np.arange(reference.shape[0], dtype=float) * step
    if (np.max(np.abs(reference - reference[0])) > 1e-5
            or np.max(np.abs(reference[time < .2] - response[time < .2])) > 1e-5
            or np.max(np.abs(reference[time > .2, :-1] - response[time > .2, :-1])) < 1e-6
            or not np.allclose(reference[:, -1], -20. / grid.Sbase, atol=1e-8)
            or not np.allclose(response[time > .2, -1], -22. / grid.Sbase, atol=1e-8)):
        raise RuntimeError('RMS trajectory failed baseline or disturbance-response checks')
    else:
        pass
    output: Path = args.output
    output.mkdir(parents=True, exist_ok=True)
    labels: list[str] = ['bus1_voltage_pu', 'bus14_voltage_pu'] + [
        'generator_' + generator.name + '_speed_pu' for generator in grid.generators] + ['bus14_load_injection_pu']
    stream: TextIO
    writer: Any
    with (output / 'trajectories.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['time_s'] + ['baseline_' + label for label in labels] + ['step_' + label for label in labels])
        for index, instant in enumerate(time):
            writer.writerow([instant] + reference[index].tolist() + response[index].tolist())
    with (output / 'summary.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(('metric', 'value'))
        writer.writerows((('raw_sha256', hashlib.sha256(args.raw.read_bytes()).hexdigest()),
                          ('dyr_sha256', hashlib.sha256(args.dyr.read_bytes()).hexdigest()),
                          ('power_flow_mismatch', pf.error), ('step_seconds', step), ('duration_seconds', duration),
                          ('integration_method', args.method),
                          ('bdf_absolute_tolerance', args.absolute_tolerance),
                          ('bdf_relative_tolerance', args.relative_tolerance),
                          ('load_step_time_seconds', .2), ('load_step_mw', 2.),
                          ('load_before_mw', -reference[0, -1] * grid.Sbase),
                          ('load_after_mw', -response[-1, -1] * grid.Sbase),
                          ('baseline_max_selected_drift', float(np.max(np.abs(reference - reference[0])))),
                          ('max_voltage_response_pu', float(np.max(np.abs(reference[:, :2] - response[:, :2])))),
                          ('min_rotor_speed_deviation_hz', float(np.min((response[:, 2:-1] - 1.) * grid.fBase))),
                          ('bus14_voltage_final_pu', float(response[-1, 1]))))
    figure: Figure = Figure(figsize=(10., 7.), constrained_layout=True)
    FigureCanvasAgg(figure)
    figure.suptitle('IEEE14: 2 MW bus-14 load increase at 0.2 s')
    voltage_axis = figure.add_subplot(211)
    speed_axis = figure.add_subplot(212)
    for index, label in enumerate(('Bus 1', 'Bus 14')):
        line = voltage_axis.plot(time, response[:, index], label=label + ' step')[0]
        voltage_axis.plot(time, reference[:, index], color=line.get_color(), linestyle='--', alpha=.7,
                          label=label + ' baseline')
    for index, generator in enumerate(grid.generators):
        speed_axis.plot(time, (response[:, index + 2] - 1.) * grid.fBase, label=generator.bus.name)
    speed_axis.plot(time, (reference[:, 2] - 1.) * grid.fBase, color='black', linestyle=':', label='baseline')
    for axis in (voltage_axis, speed_axis):
        axis.axvline(.2, color='black', linestyle='--', linewidth=.8)
        axis.grid(True, alpha=.3)
        axis.legend(ncol=3)
    voltage_axis.set_ylabel('Voltage magnitude (pu)')
    speed_axis.set_ylabel('Rotor speed deviation (Hz)')
    speed_axis.set_xlabel('Time (s)')
    figure.savefig(output / 'load_step.png', dpi=160)
    print('Power flow mismatch:', pf.error)
    print('Baseline max selected drift:', float(np.max(np.abs(reference - reference[0]))))
    print('Max voltage response:', float(np.max(np.abs(reference[:, :2] - response[:, :2]))))
    print('Minimum rotor speed deviation (Hz):', float(np.min((response[:, 2:-1] - 1.) * grid.fBase)))
    print('Outputs:', output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
