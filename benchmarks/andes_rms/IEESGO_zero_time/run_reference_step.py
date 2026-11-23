"""Compare all IEESGO states in a connected Kundur reference-step case."""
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
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


class Scenario(Enum):
    """Select the governor limit and reference-step sequence."""

    REFERENCE = 1
    UPPER = 2
    UPPER_RELEASE = 3
    LOWER_RELEASE = 4


def main(scenario: Scenario) -> None:
    """Run a reference step and compare all five governor states.

    :param scenario: Limit settings and step sequence to test.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'kundur_ieesgo.veragrid'))
    generator: gce.Generator = grid.generators[0]
    machine: Block = next(child for child in generator.rms_model.children if any(
        variable.name == 'omega' for variable in child.state_vars))
    reference: Var = next(variable for variable in machine.event_dict if variable.name == 'IEESGO_pref_hold')
    governor: Block = next(child for child in generator.rms_model.children if any(
        variable.name.startswith('GovernorCorrectionPu_') for variable in child.state_vars))
    suffix: str
    upper: float
    lower: float
    step: float
    release: bool
    if scenario is Scenario.REFERENCE:
        suffix, upper, lower, step, release = 'reference_step', 18.0, 0.0, 0.05, False
    elif scenario is Scenario.UPPER:
        suffix, upper, lower, step, release = 'upper_limit', 7.02, 0.0, 0.05, False
    elif scenario is Scenario.UPPER_RELEASE:
        suffix, upper, lower, step, release = 'upper_release', 7.02, 0.0, 0.05, True
    else:
        suffix, upper, lower, step, release = 'lower_release', 18.0, 6.98, -0.05, True
    upper_var: Var = next(variable for variable in governor.event_dict if variable.name == 'PMAX_IEESGO')
    governor.event_dict[upper_var] = grid.var_factory.add_const(upper)
    lower_var: Var = next(variable for variable in governor.event_dict if variable.name == 'PMIN_IEESGO')
    governor.event_dict[lower_var] = grid.var_factory.add_const(lower)
    speed_state: Var = next(variable for variable in governor.state_vars if variable.name.startswith('SpeedCompensatedPuState_'))
    correction: Var = next(variable for variable in governor.state_vars if variable.name.startswith('GovernorCorrectionPu_'))
    # Expose the ANDES lead-lag memory as an actual coupled algebraic variable.
    observed: Var = grid.var_factory.add_var('IEESGO_observed_F2_x')
    observed_expr: Expr = 2.0 * correction - speed_state
    governor.algebraic_vars.append(observed)
    governor.algebraic_eqs.append(observed - observed_expr)
    governor.init_eqs[observed] = observed_expr
    group: RmsEventsGroup = RmsEventsGroup(name='IEESGO reference step')
    grid.add_rms_events_group(group)
    grid.add_rms_event(RmsEvent(device=generator, parameter=reference, time=0.2, value=7.0 + step, group=group))
    if release:
        grid.add_rms_event(RmsEvent(device=generator, parameter=reference, time=0.8, value=7.0, group=group))
    else:
        pass
    case: Path = root / f'kundur_ieesgo_{suffix}.veragrid'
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
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.01, 2.0, 1e-10, 1000),
                                           pf_results=power_flow)
    problem.set_events_group(grid.rms_events_groups[-1])
    problem.reset_boundary_update_state(0.0)
    generator = grid.generators[0]
    governor = next(child for child in generator.rms_model.children if any(
        variable.name.startswith('GovernorCorrectionPu_') for variable in child.state_vars))
    state_indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in governor.state_vars)
    observed = next(variable for variable in governor.algebraic_vars if variable.name == 'IEESGO_observed_F2_x')
    observed_index: int = problem.uid2idx_vars[observed.uid]
    valve: Var = next(variable for variable in governor.algebraic_vars if variable.name == 'ValvePu_IEESGO')
    valve_index: int = problem.uid2idx_vars[valve.uid]
    assert len(state_indices) == 5
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=2.0, h=0.01, max_iter=1000, tolerance=1e-10)
    grid_time, grid_values, initialized, converged = solver.simulate()
    assert initialized and converged
    grid_time = np.asarray(grid_time, dtype=float)
    grid_values = np.asarray(grid_values, dtype=float)
    # In ANDES paux0 adds to the fixed 7 pu reference, giving the same step.
    system: Any = andes.load(str(root / 'andes_case_2.json'), default_config=True,
                             setup=False, autogen_stale=False)
    # The source governor is on a 900 MVA base, while upper is on 100 MVA.
    system.IEESGO.PMAX.v[0] = upper / 9.0
    system.IEESGO.PMIN.v[0] = lower / 9.0
    andes.io.json.write(system, str(root / f'andes_{suffix}.json'), overwrite=True)
    configure_andes_system(system, 'Kundur', 0.01, 2.0, 1e-10, 1000)
    disable_andes_case_events(system, 2.0)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.IEESGO
    assert np.isclose(model.pref0.v[0], 7.0) and np.isclose(model.PMAX.v[0], upper) and np.isclose(model.PMIN.v[0], lower)
    system.TDS.config.tf = 0.2
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    model.paux0.v[:] = step
    if release:
        system.TDS.config.tf = 0.8
        assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
        model.paux0.v[:] = 0.0
    else:
        pass
    system.TDS.config.tf = 2.0
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    times: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    andes_states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    names: list[str] = ['F1_y', 'F2_x', 'F3_y', 'F4_y', 'F5_y']
    variables: list[Any] = [model.F1_y, model.F2_x, model.F3_y, model.F4_y, model.F5_y]
    andes_values: np.ndarray = np.column_stack([andes_states[:, int(variable.a[0])] for variable in variables])
    indices: np.ndarray = np.minimum(np.searchsorted(grid_time, times), len(grid_time) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    indices = np.where(np.abs(grid_time[previous] - times) < np.abs(grid_time[indices] - times), previous, indices)
    assert np.max(np.abs(grid_time[indices] - times)) < 1e-9
    vera_values: np.ndarray = grid_values[indices][:, state_indices].copy()
    # Check the saved observer against the same transformation of the states.
    assert np.allclose(grid_values[indices, observed_index], 2.0 * vera_values[:, 1] - vera_values[:, 0], atol=1e-9)
    vera_values[:, 1] = grid_values[indices, observed_index]
    keep: np.ndarray = ~np.isclose(times, 0.2, atol=1e-9, rtol=0.0)
    if release:
        keep &= ~np.isclose(times, 0.8, atol=1e-9, rtol=0.0)
    else:
        pass
    assert np.max(np.abs(andes_values[times > 0.2, 2] - andes_values[0, 2])) > 1e-4
    assert np.max(np.abs(vera_values[times > 0.2, 2] - vera_values[0, 2])) > 1e-4
    frame: pd.DataFrame = pd.DataFrame(dict(time_s=times))
    for index, name in enumerate(names):
        frame[f'andes_{name}'] = andes_values[:, index]
        frame[f'veragrid_{name}'] = vera_values[:, index]
    # ANDES HL_y is an observable, so reconstruct its documented clamp.
    active_step: np.ndarray = times > 0.2 + 1e-9
    if release:
        active_step &= times <= 0.8 + 1e-9
    else:
        pass
    command: np.ndarray = 7.0 + np.where(active_step, step, 0.0) - 0.5 * (andes_values[:, 0] + andes_values[:, 1])
    frame['andes_valve_reconstructed'] = np.clip(command, lower, upper)
    frame['veragrid_valve'] = grid_values[indices, valve_index]
    if scenario in (Scenario.UPPER, Scenario.UPPER_RELEASE):
        assert np.max(frame['veragrid_valve'][keep]) >= upper - 1e-8
        assert np.max(frame['andes_valve_reconstructed'][keep]) >= upper - 1e-8
    elif scenario is Scenario.LOWER_RELEASE:
        assert np.min(frame['veragrid_valve'][keep]) <= lower + 1e-8
        assert np.min(frame['andes_valve_reconstructed'][keep]) <= lower + 1e-8
    else:
        pass
    if release:
        assert lower + 1e-5 < float(frame['veragrid_valve'].iloc[-1]) < upper - 1e-5
    else:
        pass
    frame.to_csv(root / f'{suffix}_trajectory.csv', index=False)
    errors: np.ndarray = np.max(np.abs(andes_values[keep] - vera_values[keep]), axis=0)
    assert np.max(errors) < 1e-7
    assert np.max(np.abs(frame['andes_valve_reconstructed'][keep] - frame['veragrid_valve'][keep])) < 1e-7
    pd.DataFrame(dict(andes_state=names, max_abs_error=errors,
                      mapping=['coupled state', 'coupled algebraic observer', 'coupled state',
                               'coupled state', 'coupled state'])).to_csv(
        root / f'{suffix}_metrics.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    if scenario is not Scenario.REFERENCE:
        axes[0].plot(times, frame['andes_valve_reconstructed'], label='ANDES reconstructed valve')
        axes[0].plot(times, frame['veragrid_valve'], linestyle='--', label='VeraGrid valve')
        axes[1].plot(times, frame['veragrid_valve'] - frame['andes_valve_reconstructed'], label='VeraGrid − ANDES')
        axes[0].set(ylabel='Valve demand (pu)', title=f'Kundur IEESGO {suffix}')
    else:
        axes[0].plot(times, andes_values[:, 2], label='ANDES steam chest')
        axes[0].plot(times, vera_values[:, 2], linestyle='--', label='VeraGrid steam chest')
        axes[1].plot(times, vera_values[:, 2] - andes_values[:, 2], label='VeraGrid − ANDES')
        axes[0].set(ylabel='Steam-chest power (pu)', title='Kundur IEESGO reference step')
    axes[1].set(xlabel='Time (s)', ylabel='Difference (pu)')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(root / f'{suffix}_trajectory.png', dpi=160)
    plt.close(figure)
    print('Maximum state errors:', list(float(value) for value in errors))


if __name__ == '__main__':
    main(Scenario.REFERENCE)
    main(Scenario.UPPER)
    main(Scenario.UPPER_RELEASE)
    main(Scenario.LOWER_RELEASE)
else:
    pass
