"""Compare the standalone TGOV1 valve limit in the coupled Kundur network."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
import andes
from VeraGridEngine.Devices.Events.rms_event import RmsEvent
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Templates.Rms.governors.tgov1 import build_tgov1_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Apply a reference step above a common valve limit in both engines.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'Kundur/kundur.veragrid'))
    generator: gce.Generator = grid.generators[0]
    machine: Block = next(child for child in generator.rms_model.children if any(
        variable.name == 'omega' for variable in child.state_vars))
    torque_index: int = next(index for index, variable in enumerate(machine.algebraic_vars) if variable.name == 'tm')
    torque: Var = machine.algebraic_vars.pop(torque_index)
    machine.algebraic_eqs.pop(torque_index)
    machine.in_vars.append(torque)
    reference: Var = grid.var_factory.add_var('TGOV1_pref_hold')
    machine.event_dict[reference] = grid.var_factory.add_const(7.0)
    governor: Block = build_tgov1_template(grid.var_factory).block
    for variable in governor.event_dict:
        if variable.name == 'R_TGOV1':
            governor.event_dict[variable] = grid.var_factory.add_const(0.05 / 9.0)
        elif variable.name == 'Vmax_TGOV1':
            governor.event_dict[variable] = grid.var_factory.add_const(7.02)
        elif variable.name == 'T3_TGOV1':
            governor.event_dict[variable] = grid.var_factory.add_const(1.0)
        else:
            pass
    # The standalone template's default seeds are 0.5; align them with this 7 pu operating point.
    for variable in governor.init_eqs:
        if variable.name in ('PRefPu_TGOV1', 'ValvePu_TGOV1', 'TurbineLagPu_TGOV1',
                             'ValveCommandPu_TGOV1', 'PmPu_TGOV1'):
            governor.init_eqs[variable] = grid.var_factory.add_const(7.0)
        else:
            pass
    speed: Var = next(variable for variable in machine.state_vars if variable.name == 'omega')
    grid.var_factory.add_connection(torque, governor.out_vars[0])
    grid.var_factory.add_connection(governor.in_vars[0], speed)
    grid.var_factory.add_connection(governor.in_vars[1], reference)
    generator.rms_model.children.append(governor)
    group: RmsEventsGroup = RmsEventsGroup(name='TGOV1 upper-limit reference step')
    grid.add_rms_events_group(group)
    grid.add_rms_event(RmsEvent(device=generator, parameter=reference, time=0.2, value=7.1, group=group))
    case: Path = root / 'kundur_tgov1_upper_step.veragrid'
    assert not FileSave(circuit=grid, file_name=str(case)).save().has_errors()
    grid = gce.open_file(str(case))
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-6, max_iter=25,
        control_q=False, control_taps_modules=True, control_taps_phase=True,
        control_remote_voltage=True, orthogonalize_controls=True,
        apply_temperature_correction=True, branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=False, initialize_angles=False, generate_report=False)
    power_flow, _, _ = run_power_flow_twice(grid=grid, options=options)
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.01, 1.0, 1e-10, 1000),
                                           pf_results=power_flow)
    problem.set_events_group(grid.rms_events_groups[-1])
    problem.reset_boundary_update_state(0.0)
    governor = next(child for child in grid.generators[0].rms_model.children if any(
        variable.name == 'ValvePu_TGOV1' for variable in child.state_vars))
    indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in governor.state_vars)
    command: Var = next(variable for variable in governor.algebraic_vars if variable.name == 'ValveCommandPu_TGOV1')
    command_index: int = problem.uid2idx_vars[command.uid]
    machine = next(child for child in grid.generators[0].rms_model.children if any(
        variable.name == 'omega' for variable in child.state_vars))
    speed = next(variable for variable in machine.state_vars if variable.name == 'omega')
    speed_index: int = problem.uid2idx_vars[speed.uid]
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=1.0, h=0.01, max_iter=1000, tolerance=1e-10)
    grid_time, grid_values, initialized, converged = solver.simulate()
    assert initialized and converged
    grid_time = np.asarray(grid_time, dtype=float)
    grid_values = np.asarray(grid_values, dtype=float)
    system: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('TGOV1', dict(idx='tg', syn=1, R=0.05, T1=0.1, T2=0.2, T3=1.0,
                             VMAX=7.02 / 9.0, VMIN=0.0, Dt=0.0))
    andes.io.json.write(system, str(root / 'andes_tgov1_upper_step.json'), overwrite=True)
    configure_andes_system(system, 'Kundur', 0.01, 1.0, 1e-10, 1000)
    disable_andes_case_events(system, 1.0)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.TGOV1
    assert set(model.states) == {'LAG_y', 'LL_x'}
    assert np.isclose(model.R.v[0], 0.05 / 9.0) and np.isclose(model.VMAX.v[0], 7.02)
    system.TDS.config.tf = 0.2
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    model.paux0.v[:] = 0.1 * model.R.v[0]
    system.TDS.config.tf = 1.0
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    andes_time: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    assert np.all(np.diff(andes_time) >= 0.0)
    states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    algebraics: np.ndarray = np.asarray(system.dae.ts.y, dtype=float)
    andes_values: np.ndarray = np.column_stack([states[:, int(model.LAG_y.a[0])], states[:, int(model.LL_x.a[0])]])
    andes_command: np.ndarray = algebraics[:, int(model.pd.a[0])]
    andes_speed: np.ndarray = states[:, int(model.omega.a[0])]
    pd.DataFrame(dict(time_s=andes_time, valve=andes_values[:, 0], lag=andes_values[:, 1],
                      command=andes_command, speed=andes_speed)).to_csv(
        root / 'connected_step_andes_raw.csv', index=False)
    # ANDES stores extra substeps near the limit; retain raw samples and
    # interpolate only within their time range for comparison on VeraGrid times.
    available: np.ndarray = (grid_time >= andes_time[0] - 1e-9) & (grid_time <= andes_time[-1] + 1e-9)
    times: np.ndarray = grid_time[available]
    vera_values: np.ndarray = grid_values[available][:, indices]
    andes_values = np.column_stack([np.interp(times, andes_time, andes_values[:, index]) for index in range(2)])
    andes_command = np.interp(times, andes_time, andes_command)
    andes_speed = np.interp(times, andes_time, andes_speed)
    keep: np.ndarray = np.abs(times - 0.2) > 0.01000001
    print('ANDES samples', len(andes_time), 'maximum time interval', float(np.max(np.diff(andes_time))),
          'VeraGrid comparison samples', int(np.sum(keep)), flush=True)
    errors: np.ndarray = np.max(np.abs(andes_values[keep] - vera_values[keep]), axis=0)
    assert np.max(andes_values[keep, 0]) >= 7.02 - 1e-8
    assert np.max(andes_command[keep]) > 7.02 + 0.01
    assert np.max(grid_values[available, command_index]) <= 7.02 + 1e-8
    assert errors[0] > 0.005
    pd.DataFrame(dict(time_s=times, andes_valve=andes_values[:, 0], veragrid_valve=vera_values[:, 0],
                      andes_turbine_lag=andes_values[:, 1], veragrid_turbine_lag=vera_values[:, 1],
                      andes_command=andes_command, veragrid_command=grid_values[available, command_index],
                      andes_speed=andes_speed, veragrid_speed=grid_values[available, speed_index])).to_csv(
        root / 'connected_step_trajectory.csv', index=False)
    pd.DataFrame(dict(andes_state=['LAG_y', 'LL_x'], veragrid_state=['ValvePu_TGOV1', 'TurbineLagPu_TGOV1'],
                      max_abs_error=errors)).to_csv(root / 'connected_step_metrics.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(times, andes_values[:, 0], label='ANDES valve state')
    axes[0].plot(times, vera_values[:, 0], linestyle='--', label='VeraGrid valve state')
    axes[0].axhline(7.02, linestyle=':', color='black', label='Upper valve limit')
    axes[1].plot(times, andes_command, label='ANDES valve input')
    axes[1].plot(times, grid_values[available, command_index], linestyle='--', label='VeraGrid valve input')
    axes[0].set(ylabel='Valve state (pu)', title='TGOV1 upper-limit response')
    axes[1].set(xlabel='Time (s)', ylabel='Valve input (pu)')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(root / 'connected_step_trajectory.png', dpi=160)
    plt.close(figure)
    print('Maximum state errors:', list(float(value) for value in errors))


if __name__ == '__main__':
    main()
else:
    pass
