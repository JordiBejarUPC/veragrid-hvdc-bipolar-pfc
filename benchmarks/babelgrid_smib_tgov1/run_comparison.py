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
from VeraGridEngine.IO.raw.psse_conversion_report import PsseConversionStatus
from VeraGridEngine.IO.raw.raw_parser_writer import read_raw
from VeraGridEngine.IO.raw.raw_to_veragrid import psse_to_veragrid
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Templates.Rms.line.line_rms_template import get_line_rms_template
from VeraGridEngine.Templates.Rms.load_characteristics.load_rms_template import get_voltage_dependent_power_rms_template
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model
from VeraGridEngine.enumerations import (DynamicIntegrationMethod, RmsInitializationMethod, RmsProblemTypes,
                                         VarPowerFlowReferenceType, VoltageDependentPowerModel)


def main() -> None:
    """Compare a source SMIB load step with its recorded trajectory.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Compare a TGOV1 SMIB response to an external reference")
    parser.add_argument("raw", nargs="?", type=Path, default=Path(__file__).parent / "data" / "smib_tgov1.raw")
    parser.add_argument("dyr", nargs="?", type=Path, default=Path(__file__).parent / "data" / "smib_tgov1.dyr")
    parser.add_argument("reference", nargs="?", type=Path, default=Path(__file__).parent / "data" / "reference.csv")
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "results")
    args: argparse.Namespace = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    source = read_raw(args.raw, logger=Logger())
    source.read_auxiliary_file(args.dyr)
    grid = psse_to_veragrid(source, logger=Logger())
    if (len(grid.buses) != 4 or len(grid.generators) != 2 or len(grid.loads) != 1
            or len(source.conversion_report.entries) != 3
            or any(entry.status is not PsseConversionStatus.CONVERTED for entry in source.conversion_report.entries)):
        raise RuntimeError('Source case did not produce the expected three dynamic records')
    else:
        pass
    vf = grid.var_factory
    for bus in grid.buses:
        if bus.rms_model.empty():
            initialize_bus_rms(bus, vf)
        else:
            pass
    for line in grid.lines:
        set_rms_model(line, get_line_rms_template(vf).block, vf)
    for load in grid.loads:
        template = get_voltage_dependent_power_rms_template(vf, VoltageDependentPowerModel.ConstantCurrent)
        block = template.block
        vm = block.in_vars[0]
        active, reactive = block.algebraic_vars
        initial_active, initial_reactive, initial_voltage = list(block.event_dict)
        dp = vf.add_var("dP")
        dq = vf.add_var("dQ")
        block.event_dict[dp] = vf.add_const(0.)
        block.event_dict[dq] = vf.add_const(0.)
        ratio = vm / initial_voltage
        block.algebraic_eqs = [active - initial_active * ratio - dp, reactive - initial_reactive * ratio * ratio - dq]
        set_rms_model(load, block, vf)
    group = gce.RmsEventsGroup(name='source load step')
    grid.add_rms_events_group(group)
    load = next(item for item in grid.loads if item.bus.code == '2')
    p = next(var for block in load.rms_model.get_all_blocks() for var in block.event_dict if var.name == 'dP')
    q = next(var for block in load.rms_model.get_all_blocks() for var in block.event_dict if var.name == 'dQ')
    grid.add_rms_event(gce.RmsEvent(device=load, parameter=p, time=.5, value=-1., group=group, force_step_alignment=True))
    grid.add_rms_event(gce.RmsEvent(device=load, parameter=q, time=.5, value=-.2, group=group, force_step_alignment=True))
    pf = gce.power_flow(grid, gce.PowerFlowOptions(), scn_idx=0)
    if not pf.converged:
        raise RuntimeError('Power flow did not converge')
    else:
        pass
    print('power flow', pf.converged, pf.error, flush=True)
    driver = RmsSimulationDriver(grid, gce.RmsOptions(time_step=.005, simulation_time=2.,
        integration_method=DynamicIntegrationMethod.DaeAdaptiveBdf15,
        initialization_method=RmsInitializationMethod.Explicit,
        problem_type=RmsProblemTypes.PowerBalanceVectorized, verbose=0), pf_results=pf)
    driver.run()
    print('RMS initialized:', driver.results.well_initialized, 'converged:', driver.results.converged, flush=True)
    generator = next(item for item in grid.generators if item.bus.code == '1')
    variables = [next(var for block in generator.rms_model.get_all_blocks() for var in block.state_vars if var.name == 'omega'),
                 load.bus.rms_model.external_mapping[VarPowerFlowReferenceType.Vm]]
    values = driver.results.get_vars_data(variables, 0)
    times = np.arange(len(values)) * .005
    ref = np.genfromtxt(args.reference, delimiter=',', names=True)
    if (len(ref) < 2 or not np.isfinite(ref['Time']).all() or not np.isfinite(ref['gENROESPEED']).all()
            or not np.isfinite(ref['LOADV']).all() or not np.all(np.diff(ref['Time']) >= 0.)
            or ref['Time'][0] > times[0] or ref['Time'][-1] < times[-1]):
        raise ValueError('Reference trajectory must be finite, ordered, and cover the simulation interval')
    else:
        pass
    ref_speed = np.interp(times, ref['Time'], ref['gENROESPEED'])
    ref_voltage = np.interp(times, ref['Time'], ref['LOADV'])
    if (driver.logger.error_count() or not bool(driver.results.well_initialized[0])
            or not bool(driver.results.converged[0]) or not np.isfinite(values).all()):
        raise RuntimeError("The RMS calculation did not converge: " + str(driver.logger))
    else:
        pass
    speed = values[:, 0] - 1.0
    voltage = values[:, 1]
    result = np.column_stack((times, speed, ref_speed, voltage, ref_voltage))
    np.savetxt(args.output / "trajectory_comparison.csv", result, delimiter=",",
               header="time_s,veragrid_speed_deviation_pu,reference_speed_deviation_pu,veragrid_load_voltage_pu,reference_load_voltage_pu", comments="")
    figure: Figure = Figure(figsize=(9, 7), layout='constrained')
    FigureCanvasAgg(figure)
    axes: Any = figure.subplots(2, 1, sharex=True)
    axes[0].plot(times, speed, label="VeraGrid")
    axes[0].plot(times, ref_speed, "--", label="Reference")
    axes[0].set_ylabel("Speed deviation (pu)")
    axes[0].legend()
    axes[1].plot(times, voltage, label="VeraGrid")
    axes[1].plot(times, ref_voltage, "--", label="Reference")
    axes[1].set_ylabel("Load bus voltage (pu)")
    axes[1].set_xlabel("Time (s)")
    for ax in axes:
        ax.axvline(.5, color="0.5", linestyle=":")
        ax.grid(True, alpha=.3)
    figure.suptitle("SMIB TGOV1: +100 MW / +20 MVAr at 0.5 s")
    figure.savefig(args.output / "trajectory_comparison.png", dpi=150)
    speed_error: float = float(np.max(np.abs(speed - ref_speed)))
    voltage_error: float = float(np.max(np.abs(voltage - ref_voltage)))
    stream: TextIO
    writer: Any
    with (args.output / 'summary.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(('metric', 'value'))
        writer.writerows((('raw_sha256', hashlib.sha256(args.raw.read_bytes()).hexdigest()),
                          ('dyr_sha256', hashlib.sha256(args.dyr.read_bytes()).hexdigest()),
                          ('reference_sha256', hashlib.sha256(args.reference.read_bytes()).hexdigest()),
                          ('power_flow_mismatch', pf.error), ('duration_seconds', 2.),
                          ('output_step_seconds', .005), ('load_step_time_seconds', .5),
                          ('load_increment_mw', 100.), ('load_increment_mvar', 20.),
                          ('max_speed_difference_pu', speed_error),
                          ('max_load_voltage_difference_pu', voltage_error)))
    print("maximum speed deviation difference (pu):", speed_error)
    print("maximum load voltage difference (pu):", voltage_error)


if __name__ == "__main__":
    main()
