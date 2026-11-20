"""Compare GAST states in a coupled Kundur reference-step experiment."""
from pathlib import Path
from enum import Enum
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
from VeraGridEngine.Templates.Rms.governors.gast import GasGovernorParameters, build_gast_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


class Scenario(Enum):
    """Select a GAST limit configuration."""

    REFERENCE = 1
    VALVE = 2
    THERMAL = 3
    LOWER_VALVE = 4


def main(scenario: Scenario, step_size: float) -> None:
    """Run a matched reference step and account for all three GAST states.

    :param scenario: Reference, valve-limit or temperature-limit case.
    :param step_size: Fixed integration step in seconds.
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
    reference: Var = grid.var_factory.add_var('GAST_pref_hold')
    machine.event_dict[reference] = grid.var_factory.add_const(7.0)
    suffix: str
    ambient: float
    valve_max: float
    valve_min: float = 0.0
    reference_step: float = 0.05
    if scenario is Scenario.VALVE:
        suffix, ambient, valve_max = 'valve_limit', 9.0, 7.02
    elif scenario is Scenario.THERMAL:
        suffix, ambient, valve_max = 'thermal_limit', 7.001, 10.8
    elif scenario is Scenario.LOWER_VALVE:
        suffix, ambient, valve_max = 'lower_valve_limit', 9.0, 10.8
        valve_min = 6.98
        reference_step = -0.05
    else:
        suffix, ambient, valve_max = 'reference_step', 9.0, 10.8
    if step_size == 0.001:
        suffix += '_fine'
    else:
        pass
    # Convert ANDES machine-base R, AT and valve bounds to the system base.
    parameters: GasGovernorParameters = GasGovernorParameters(
        r=0.05 / 9.0, t1=0.1, t2=0.4, t3=3.0, ambient_limit=ambient,
        temperature_gain=2.0, valve_max=valve_max, valve_min=valve_min, damping=0.0)
    governor: Block = build_gast_template(grid.var_factory, parameters=parameters).block
    speed: Var = next(variable for variable in machine.state_vars if variable.name == 'omega')
    grid.var_factory.add_connection(torque, governor.out_vars[0])
    grid.var_factory.add_connection(governor.in_vars[0], speed)
    grid.var_factory.add_connection(governor.in_vars[1], reference)
    generator.rms_model.children.append(governor)
    group: RmsEventsGroup = RmsEventsGroup(name='GAST reference step')
    grid.add_rms_events_group(group)
    grid.add_rms_event(RmsEvent(device=generator, parameter=reference, time=0.2, value=7.0 + reference_step, group=group))
    case: Path = root / f'kundur_gast_{suffix}.veragrid'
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
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(step_size, 2.0, 1e-10, 1000),
                                           pf_results=power_flow)
    problem.set_events_group(grid.rms_events_groups[-1])
    problem.reset_boundary_update_state(0.0)
    governor = next(child for child in grid.generators[0].rms_model.children if any(
        variable.name.startswith('FuelFlowPu_') for variable in child.state_vars))
    state_indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in governor.state_vars)
    demand: Var = next(variable for variable in governor.algebraic_vars if variable.name == 'FuelDemandPu_GAST')
    demand_index: int = problem.uid2idx_vars[demand.uid]
    assert len(state_indices) == 3
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=2.0, h=step_size, max_iter=1000, tolerance=1e-10)
    grid_time, grid_values, initialized, converged = solver.simulate()
    assert initialized
    grid_time = np.asarray(grid_time, dtype=float)
    grid_values = np.asarray(grid_values, dtype=float)
    # ANDES adds paux before 1/R, so its step must be scaled by R.
    system: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('GAST', dict(idx='gt', syn=1, R=0.05, T1=0.1, T2=0.4, T3=3.0,
                            AT=ambient / 9.0, KT=2.0, VMAX=valve_max / 9.0, VMIN=valve_min / 9.0, Dt=0.0))
    andes.io.json.write(system, str(root / f'andes_{suffix}.json'), overwrite=True)
    configure_andes_system(system, 'Kundur', step_size, 2.0, 1e-10, 1000)
    disable_andes_case_events(system, 2.0)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.GAST
    assert np.isclose(model.R.v[0], 0.05 / 9.0) and np.isclose(model.AT.v[0], ambient)
    assert np.isclose(model.VMAX.v[0], valve_max) and np.isclose(model.VMIN.v[0], valve_min) and np.isclose(model.pref0.v[0], 7.0)
    system.TDS.config.tf = 0.2
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    model.paux0.v[:] = reference_step * model.R.v[0]
    system.TDS.config.tf = 2.0
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    times: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    andes_states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    andes_algebraics: np.ndarray = np.asarray(system.dae.ts.y, dtype=float)
    names: list[str] = ['LAG_y', 'LG2_y', 'LG3_y']
    assert set(model.states) == set(names)
    variables: list[Any] = [model.LAG_y, model.LG2_y, model.LG3_y]
    andes_values: np.ndarray = np.column_stack([andes_states[:, int(variable.a[0])] for variable in variables])
    if not converged:
        # Retain the complete ANDES run and compare only the returned VeraGrid interval.
        complete: pd.DataFrame = pd.DataFrame(andes_values, columns=names)
        complete.insert(0, 'time_s', times)
        complete.to_csv(root / f'{suffix}_andes_complete.csv', index=False)
        available: np.ndarray = times <= grid_time[-1] + 1e-9
        times = times[available]
        andes_values = andes_values[available]
        andes_algebraics = andes_algebraics[available]
    else:
        pass
    indices: np.ndarray = np.minimum(np.searchsorted(grid_time, times), len(grid_time) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    indices = np.where(np.abs(grid_time[previous] - times) < np.abs(grid_time[indices] - times), previous, indices)
    assert np.max(np.abs(grid_time[indices] - times)) < 1e-9
    vera_values: np.ndarray = grid_values[indices][:, state_indices]
    keep: np.ndarray = ~np.isclose(times, 0.2, atol=1e-9, rtol=0.0)
    assert np.max(np.abs(andes_values[times > 0.2, 0] - andes_values[0, 0])) > 1e-4
    errors: np.ndarray = np.max(np.abs(andes_values[keep] - vera_values[keep]), axis=0)
    if converged:
        assert np.max(errors) < 1e-7
    else:
        pass
    andes_pd: np.ndarray = andes_algebraics[:, int(model.pd.a[0])]
    andes_thermal: np.ndarray = andes_algebraics[:, int(model.v9.a[0])]
    andes_selected: np.ndarray = np.minimum(andes_pd, andes_thermal)
    vera_selected: np.ndarray = grid_values[indices, demand_index]
    if converged:
        assert np.max(np.abs(andes_selected[keep] - vera_selected[keep])) < 1e-7
    else:
        pass
    if scenario is Scenario.VALVE and converged:
        assert np.max(vera_values[keep, 0]) >= valve_max - 1e-7
    elif scenario is Scenario.LOWER_VALVE and converged:
        assert np.min(vera_values[keep, 0]) <= valve_min + 1e-7
    elif scenario is Scenario.THERMAL:
        assert np.any(andes_thermal[keep] < andes_pd[keep] - 1e-4)
    else:
        pass
    frame: pd.DataFrame = pd.DataFrame(dict(time_s=times))
    for index, name in enumerate(names):
        frame[f'andes_{name}'] = andes_values[:, index]
        frame[f'veragrid_{name}'] = vera_values[:, index]
    frame['andes_speed_demand'] = andes_pd
    frame['andes_thermal_demand'] = andes_thermal
    frame['andes_selected_demand'] = andes_selected
    frame['veragrid_selected_demand'] = vera_selected
    frame.to_csv(root / f'{suffix}_trajectory.csv', index=False)
    pd.DataFrame(dict(andes_state=names, veragrid_state=[variable.name for variable in governor.state_vars],
                      max_abs_error=errors)).to_csv(root / f'{suffix}_metrics.csv', index=False)
    pd.DataFrame(dict(veragrid_initialized=[initialized], veragrid_converged=[converged],
                      last_veragrid_time_s=[grid_time[-1]], andes_converged=[bool(system.TDS.converged)],
                      step_s=[step_size])).to_csv(root / f'{suffix}_status.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(times, andes_values[:, 0], label='ANDES valve')
    axes[0].plot(times, vera_values[:, 0], linestyle='--', label='VeraGrid valve')
    axes[1].plot(times, vera_values[:, 0] - andes_values[:, 0], label='VeraGrid − ANDES')
    axes[0].set(ylabel='Valve (pu)', title=f'Kundur GAST {suffix}')
    axes[1].set(xlabel='Time (s)', ylabel='Difference (pu)')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(root / f'{suffix}_trajectory.png', dpi=160)
    plt.close(figure)
    print(suffix, 'maximum state errors:', list(float(value) for value in errors))


if __name__ == '__main__':
    main(Scenario.REFERENCE, 0.01)
    main(Scenario.VALVE, 0.01)
    main(Scenario.VALVE, 0.001)
    main(Scenario.THERMAL, 0.01)
    main(Scenario.LOWER_VALVE, 0.01)
else:
    pass
