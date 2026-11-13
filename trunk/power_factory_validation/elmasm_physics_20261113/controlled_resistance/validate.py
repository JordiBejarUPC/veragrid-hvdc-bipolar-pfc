"""Validate a native two-way controller graph using production DGS bindings."""
import csv
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.rms_event import RmsEvent
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod
from VeraGridEngine.enumerations import VarPowerFlowReferenceType as Ref
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.basic_structures import Logger


def validate_case(native: Path, output: Path, label: str) -> dict:
    """Compare an actual native resistance controller and speed feedback graph.

    :param native: Native exported files.
    :param output: Retained local traces.
    :param label: Exact native case prefix.
    :return: Calculation evidence and physical trajectory errors.
    """
    logger: Logger = Logger()
    grid: gce.MultiCircuit = dgs_to_circuit(str(native / (label + '.dgs')),
        use_dynamic_information=True, dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    machine: gce.Generator = grid.generators[0]
    commands: dict[int, Var] = dict()
    for block in machine.rms_model.get_all_blocks():
        for variable in block.event_dict:
            if variable.name.rsplit('__', 1)[-1] == 'dp':
                commands[variable.uid] = variable
            else:
                pass
    if len(commands) != 1:
        raise ValueError('Expected one controller parameter dp: ' + str(list(commands.values())))
    else:
        pass
    group: RmsEventsGroup = RmsEventsGroup(name='Native mechanical command')
    grid.add_rms_events_group(group)
    grid.add_rms_event(RmsEvent(device=machine, parameter=next(iter(commands.values())),
        time=.1, value=.005, group=group, force_step_alignment=True))
    pf: Any = gce.power_flow(grid, options=gce.PowerFlowOptions(tolerance=1e-10, max_iter=100))
    options: RmsOptions = RmsOptions(time_step=.00003125, simulation_time=.4, tolerance=1e-8,
        max_iter=100, initialization_method=RmsInitializationMethod.Explicit, verbose=0)
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=options, pf_results=pf, logger=logger)
    problem.set_events_group(group)
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(problem=problem,
        t0=0., t_end=.4, h=.00003125, max_iter=100, tolerance=1e-8)
    times: np.ndarray
    values: np.ndarray
    initialized: bool
    converged: bool
    times, values, initialized, converged = solver.simulate()
    report: dict = dict(initialized=bool(initialized), converged=bool(converged), final_time=float(times[-1]),
        finite=bool(np.isfinite(values).all()), diagnostics=list(dict(message=e.msg, value=str(e.value)) for e in logger.entries))
    columns: dict[str, np.ndarray] = dict(time_s=times)
    for name, reference, scale in (('p_mw', Ref.P, grid.Sbase), ('q_mvar', Ref.Q, grid.Sbase), ('voltage_pu', Ref.Vm, 1.)):
        variable: Var = machine.rms_model.external_mapping[reference]
        columns[name] = values[:, problem.uid2idx_vars[variable.uid]] * scale
    for name in ('speed', 'rradd'):
        candidates: dict[int, Var] = dict()
        for block in machine.rms_model.get_all_blocks():
            for collection in (block.state_vars, block.algebraic_vars, block.out_vars, block.in_vars):
                for variable in collection:
                    if variable.name.rsplit('__', 1)[-1] == name and variable.uid in problem.uid2idx_vars:
                        candidates[variable.uid] = variable
                    else:
                        pass
        report[name + '_uids'] = list(candidates)
        if len(candidates) == 1:
            variable = next(iter(candidates.values()))
            columns[name] = values[:, problem.uid2idx_vars[variable.uid]]
        else:
            pass
    with (output / (label + '_veragrid.csv')).open('w', newline='') as stream:
        writer: Any = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(zip(*columns.values()))
    native_trace: np.ndarray = np.genfromtxt(native / (label + '_step_powerfactory.csv'), delimiter=',', names=True)
    keep: np.ndarray = np.r_[np.flatnonzero(np.diff(native_trace['time_s']) > 1e-10), len(native_trace) - 1]
    native_trace = native_trace[keep]
    mask: np.ndarray = np.abs(times - .1) > .002
    report['errors'] = dict()
    for name, actual in columns.items():
        if name != 'time_s':
            sign: float = -1.0 if '_m1_' in label and name in ('p_mw', 'q_mvar') else 1.0
            expected: np.ndarray = sign * np.interp(times, native_trace['time_s'], native_trace[name])
            report['errors'][name] = dict(max_abs=float(np.max(np.abs(actual[mask] - expected[mask]))),
                initial=float(actual[0] - expected[0]), final=float(actual[-1] - expected[-1]))
        else:
            pass
    (output / (label + '_validation.json')).write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report['errors'], indent=2))

    report['label'] = label
    return report


def main() -> None:
    """Run every exported resistance contract and retain all diagnostics.

    :return: None.
    """
    native: Path = Path(sys.argv[1])
    output: Path = Path(sys.argv[2])
    output.mkdir(exist_ok=True, parents=True)
    reports: list[dict] = list()
    for path in sorted(native.glob('rradd_*.dgs')):
        report: dict = validate_case(native, output, path.stem)
        reports.append(report)
        (output / 'validation.json').write_text(json.dumps(reports, indent=2) + '\n')
        print(path.stem, report['initialized'], report['converged'], flush=True)


if __name__ == '__main__':
    main()
else:
    pass
