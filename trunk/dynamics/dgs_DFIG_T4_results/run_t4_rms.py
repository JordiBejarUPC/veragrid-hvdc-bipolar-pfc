# SPDX-License-Identifier: MPL-2.0
"""Import, initialize and run T4 RMS CSC Simple from 0 to 5 s without faults.

Run from the IDE with the repository and src configured as Python source roots,
like run_dfig_rms.py. Call main(dgs_path=..., output_directory=...) to select
another complete DGS or output folder. Defaults are repository-relative.

Reproduces the historical T4 trial: Cdc=1.701323 F, flow-based controller
seeds, explicit initialization, fixed-state algebraic least squares, current-PI
reconciliation and damped Backward Euler with a DC common-mode reference.
ElmVac terminal regulation is now handled by the parser; the original VSC Q
order is retained from the PowerFactory reference. This is a no-fault trial,
not a reproduction of the single-phase fault in the PowerFactory reference.
The original DGS and engine are not modified. Missing ccap is added only to
an output copy. Startup adjustments affect initializers in memory.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod, VarPowerFlowReferenceType
from trunk.dynamics.dgs_DFIG_T4_results.t4_rms_initialization import (
    DiagnosticProjection, prepare_initializers, reconcile_current_pi, replay_startup_modes,
)
from trunk.dynamics.dgs_DFIG_T4_results.t4_trial_backward_euler import simulate


def prepare_dgs(source: Path, output: Path) -> Path:
    """Supply the historical capacitor value when the export omits ccap.

    :param source: Complete T4 DGS, preserved unchanged.
    :param output: Artifact directory for a corrected import copy if needed.
    :return: DGS path to import.
    """
    original: list[str] = source.read_text().splitlines()
    lines: list[str] = original.copy()
    section: bool = False
    missing: bool = False
    index: int
    line: str
    for index, line in enumerate(lines):
        if line.startswith('$$'):
            section = line.startswith('$$ElmScap;')
            if section:
                missing = 'ccap(' not in line
                if missing:
                    lines[index] = line + ';ccap(r)'
                else:
                    pass
            else:
                pass
        elif section and missing and line.strip() and not line.startswith(('*', '$')):
            fields: list[str] = line.split(';')
            lines[index] = line + (';1.701323' if fields[2] == 'Cdc' else ';0')
        else:
            pass
    if lines != original:
        destination: Path = output / 'T4_with_capacitance.dgs'
        destination.write_text('\n'.join(lines) + '\n')
        return destination
    else:
        return source


def main(dgs_path: Path | None = None, output_directory: Path | None = None,
         simulation_time: float = 5.0, time_step: float = 0.001) -> bool:
    """Import T4, solve power flow, initialize and integrate the no-fault trial.

    :param dgs_path: Complete DGS, or None for the repository reference.
    :param output_directory: Artifact folder, or None for T4_RMS_no_events.
    :param simulation_time: Positive end time in seconds, starting at zero.
    :param time_step: Positive nominal Backward Euler step in seconds.
    :return: Whether initialization and the complete trajectory converged.
    """
    assert simulation_time > 0.0 and time_step > 0.0
    repository: Path = Path(__file__).resolve().parents[3]
    reference: Path = repository / 'trunk/dynamics/T4_RMS_CSC_Simple_powerfactory_reference'
    source: Path = reference / 'T4_RMS_CSC_Simple_mdlWIP_complete.dgs' if dgs_path is None else dgs_path.resolve()
    output: Path = Path(__file__).resolve().parent / 'T4_RMS_no_events' if output_directory is None else output_directory.resolve()
    output.mkdir(parents=True, exist_ok=True)
    logger: Logger = Logger()
    converged: bool = False
    try:
        grid: gce.MultiCircuit = dgs_to_circuit(str(prepare_dgs(source, output)),
            use_dynamic_information=True, dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
        # The source regulation moved into the parser after the original trial.
        # Keep the original converter reactive order, without compensating ElmVac twice.
        native: dict = json.loads((reference / '02_power_flow.json').read_text())['0']['power_flow']
        reactor: dict = next(row['values'] for row in native['ElmSind'] if row['name'] == 'Series Reactor')
        converter: gce.VSC
        converter, = grid.get_vsc()
        capacitor: gce.Switch = next(device for device in grid.get_switches() if device.name == 'Cdc')
        assert len(capacitor.rms_model.state_vars) == 1, 'Cdc must have a physical RMS capacitor model'
        converter.control2_val = -reactor['m:Q:bus2']
        pf: gce.PowerFlowResults = gce.power_flow(grid)
        bus2: int = next(index for index, bus in enumerate(grid.buses) if bus.name == 'BUS2')
        print(f'POWER FLOW converged={pf.converged} BUS2={abs(pf.voltage[bus2]):.9g}', flush=True)
        assert pf.converged, 'T4 power flow failed'
        prepare_initializers(grid, pf)
        options: RmsOptions = RmsOptions(time_step=time_step, simulation_time=simulation_time,
            tolerance=1e-6, initialization_method=RmsInitializationMethod.Explicit,
            use_block_string_cache=False)
        problem: RmsProblemDae = RmsProblemDae(grid, options, pf, logger=logger)
        problem.set_events_group(RmsEventsGroup(name='T4 without faults'))
        # Project with fixed states, reconcile the current PI integrals, replay
        # procedural startup and project again, as in the successful T4 trial.
        explicit: np.ndarray = problem.get_x0()
        projected: np.ndarray = DiagnosticProjection(problem, explicit).solve()
        adjusted: np.ndarray = reconcile_current_pi(problem, converter.rms_model, projected)
        reconciled: np.ndarray = DiagnosticProjection(problem, adjusted).solve()
        replay_startup_modes(problem, reconciled)
        initial: np.ndarray = DiagnosticProjection(problem, reconciled).solve()
        zero: np.ndarray = np.zeros(problem.get_diff_var_number())
        residual: float = float(np.max(np.abs(problem.rhs_algebraic(initial, zero))))
        np.savez_compressed(output / 'initialization.npz', explicit=explicit, initial=initial)
        assert np.isfinite(initial).all() and residual <= options.tolerance, 'Inconsistent T4 startup'
        print(f'INITIALIZED |g|={residual:.12g}', flush=True)
        times: np.ndarray
        values: np.ndarray
        times, values, converged = simulate(problem, initial, output, simulation_time, time_step, options.tolerance)
        np.savez_compressed(output / 'trajectory.npz', time=times, values=values)
        # Export a UID-based coordinate map alongside the complete trajectory.
        with (output / 'variables.csv').open('w', newline='') as stream:
            writer: csv.writer = csv.writer(stream)
            writer.writerow(('column', 'uid', 'name'))
            variable: Var
            for variable in problem.state_and_algebraic_vars:
                writer.writerow((problem.uid2idx_vars[variable.uid], variable.uid, variable.name))
        poles: np.ndarray = np.array(tuple(problem.uid2idx_vars[
            bus.rms_model.external_mapping[VarPowerFlowReferenceType.Vdc].uid]
            for bus in grid.buses if bus.name in ('DC+', 'DC-')), dtype=int)
        # Select poles by their physical names so the voltage sign is stable.
        positive: int = next(problem.uid2idx_vars[bus.rms_model.external_mapping[VarPowerFlowReferenceType.Vdc].uid]
                             for bus in grid.buses if bus.name == 'DC+')
        negative: int = next(problem.uid2idx_vars[bus.rms_model.external_mapping[VarPowerFlowReferenceType.Vdc].uid]
                             for bus in grid.buses if bus.name == 'DC-')
        span: np.ndarray = values[:, positive] - values[:, negative]
        np.savetxt(output / 'Vdc.csv', np.column_stack((times, values[:, positive], values[:, negative], span)),
                   delimiter=',', header='time_s,Vdc_positive_pu,Vdc_negative_pu,Vdc_span_pu', comments='')
        figure: plt.Figure
        axis: plt.Axes
        figure, axis = plt.subplots(figsize=(9, 4))
        axis.plot(times, span)
        axis.set(xlabel='Tiempo [s]', ylabel='Vdc entre polos [pu]', title='T4 RMS sin faltas')
        axis.grid(True, alpha=0.3)
        figure.tight_layout()
        figure.savefig(output / 'Vdc.png', dpi=160)
        plt.close(figure)
        report: dict = dict(source=str(source), initialized=True, converged=bool(converged),
            last_time=float(times[-1]), samples=int(times.size), finite=bool(np.isfinite(values).all()),
            initial_algebraic_residual=residual, bus2_vm=float(abs(pf.voltage[bus2])),
            midpoint_max_drift=float(np.max(np.abs(np.sum(values[:, poles], axis=1) - np.sum(initial[poles])))),
            faults_enabled=False, dc_midpoint_constraint=True)
        (output / 'result.json').write_text(json.dumps(report, indent=2))
        print(f'RESULT {json.dumps(report)}', flush=True)
    except (RuntimeError, ValueError, AssertionError, StopIteration, OSError) as error:
        # A failed run must leave an explicit status beside its diagnostic log.
        (output / 'result.json').write_text(json.dumps(
            dict(source=str(source), converged=False, error=str(error)), indent=2))
        print(f'T4 FAILED: {error}', flush=True)
        converged = False
    else:
        pass
    finally:
        logger.to_csv(output / 'diagnostics.csv')
    return converged


if __name__ == '__main__':
    main()
else:
    pass
