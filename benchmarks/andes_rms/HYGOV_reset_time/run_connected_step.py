"""Compare HYGOV reference-step dynamics in a coupled Kundur case."""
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
from VeraGridEngine.Templates.Rms.governors.hygov import NonlinearHydroGovernorParameters, build_hygov_template
from VeraGridEngine.Templates.Rms.synchronous_machines.genrou_exc_gov_rms_template import _anti_windup_state_derivative
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


class Variant(Enum):
    """Select which HYGOV equations use the ANDES formulation."""

    ORIGINAL = 1
    FEEDBACK = 2
    RESET = 3
    BOTH = 4


def compare_variants() -> None:
    """Save a combined plot and table for the four controlled cases.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    labels: tuple[str, ...] = ('connected_step', 'feedback_only', 'reset_only', 'andes_form')
    frames: list[pd.DataFrame] = list(pd.read_csv(root / f'{label}_trajectory.csv') for label in labels)
    times: np.ndarray = frames[0]['time_s'].to_numpy(dtype=float)
    comparison: pd.DataFrame = pd.DataFrame(dict(time_s=times))
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    for label, frame in zip(labels, frames):
        assert np.allclose(frame['time_s'].to_numpy(dtype=float), times, atol=1e-12, rtol=0.0)
        difference: np.ndarray = frame['veragrid_power'].to_numpy(dtype=float) - frame['andes_power'].to_numpy(dtype=float)
        comparison[label] = difference
        axes.plot(times, difference, label=label)
    comparison.to_csv(root / 'attribution_comparison.csv', index=False)
    axes.set(xlabel='Time (s)', ylabel='VeraGrid − ANDES power (pu)', title='HYGOV controlled equation variants')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'attribution_comparison.png', dpi=160)
    plt.close(figure)


def main(variant: Variant) -> None:
    """Run both HYGOV implementations with a matched reference step.

    :param variant: Choose the modified controller equations.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    suffix: str
    if variant is Variant.ORIGINAL:
        suffix = 'connected_step'
    elif variant is Variant.FEEDBACK:
        suffix = 'feedback_only'
    elif variant is Variant.RESET:
        suffix = 'reset_only'
    else:
        suffix = 'andes_form'
    grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'Kundur/kundur.veragrid'))
    generator: gce.Generator = grid.generators[0]
    machine: Block = next(child for child in generator.rms_model.children if any(
        variable.name == 'omega' for variable in child.state_vars))
    torque_index: int = next(index for index, variable in enumerate(machine.algebraic_vars) if variable.name == 'tm')
    torque: Var = machine.algebraic_vars.pop(torque_index)
    machine.algebraic_eqs.pop(torque_index)
    machine.in_vars.append(torque)
    permanent_droop: float = 0.05 / 9.0
    temporary_droop: float = 0.3 / 9.0
    initial_reference: float = permanent_droop * 7.72
    reference: Var = grid.var_factory.add_var('HYGOV_pref_hold')
    machine.event_dict[reference] = grid.var_factory.add_const(initial_reference)
    settings: NonlinearHydroGovernorParameters = NonlinearHydroGovernorParameters(
        permanent_droop=permanent_droop, temporary_droop=temporary_droop, reset_time=5.0,
        filter_time=0.05, gate_time=0.5, velocity=9.0, maximum=9.0, minimum=0.0,
        water_time=1.0, gain=1.0, damping=0.0, no_load_flow=0.72)
    governor: Block = build_hygov_template(grid.var_factory, parameters=settings).block
    filtered: Var = next(variable for variable in governor.state_vars if variable.name == 'FilterOutputPu_HYGOV')
    desired: Var = next(variable for variable in governor.state_vars if variable.name == 'DesiredGatePu_HYGOV')
    if variant is not Variant.ORIGINAL:
        # Rebuild both derivatives so the PI rate uses the selected filter rate.
        symbols: dict[str, Var] = dict((variable.name.split('_')[0], variable)
                                      for variable in governor.event_dict)
        controlled_speed: Var = next(variable for variable in governor.algebraic_vars
                                     if variable.name == 'ControlledSpeedDeviationPu_HYGOV')
        actual_gate: Var = next(variable for variable in governor.state_vars if variable.name == 'GatePu_HYGOV')
        feedback: Var = desired if variant in (Variant.FEEDBACK, Variant.BOTH) else actual_gate
        error_rate: Expr = (governor.in_vars[1] - controlled_speed - symbols['Rperm'] * feedback - filtered) / symbols['Tf']
        if variant in (Variant.RESET, Variant.BOTH):
            raw_rate: Expr = filtered + error_rate / symbols['Rtemp']
        else:
            raw_rate = (error_rate + filtered / symbols['Tr']) / symbols['Rtemp']
        rate: Expr = sym.hard_sat(raw_rate, -symbols['Velm'], symbols['Velm'])
        governor.state_eqs[governor.state_vars.index(filtered)] = error_rate
        governor.state_eqs[governor.state_vars.index(desired)] = _anti_windup_state_derivative(
            desired, rate, symbols['Gmin'], symbols['Gmax'])
    else:
        pass
    observed: Var = grid.var_factory.add_var('HYGOV_observed_gtpos')
    expression: Expr = desired - filtered / temporary_droop
    governor.algebraic_vars.append(observed)
    governor.algebraic_eqs.append(observed - expression)
    governor.init_eqs[observed] = expression
    speed: Var = next(variable for variable in machine.state_vars if variable.name == 'omega')
    grid.var_factory.add_connection(torque, governor.out_vars[0])
    grid.var_factory.add_connection(governor.in_vars[0], speed)
    grid.var_factory.add_connection(governor.in_vars[1], reference)
    generator.rms_model.children.append(governor)
    group: RmsEventsGroup = RmsEventsGroup(name='HYGOV reference step')
    grid.add_rms_events_group(group)
    grid.add_rms_event(RmsEvent(device=generator, parameter=reference, time=0.2,
                                value=initial_reference + 0.0001, group=group))
    case_name: str = 'reference_step' if variant is Variant.ORIGINAL else suffix
    case: Path = root / f'kundur_hygov_{case_name}.veragrid'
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
    governor = next(child for child in grid.generators[0].rms_model.children if any(
        variable.name == 'TurbineFlowPu_HYGOV' for variable in child.state_vars))
    state_indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in governor.state_vars)
    observed = next(variable for variable in governor.algebraic_vars if variable.name == 'HYGOV_observed_gtpos')
    output: Var = next(variable for variable in governor.algebraic_vars if variable.name == 'PmPu_HYGOV')
    observed_index: int = problem.uid2idx_vars[observed.uid]
    output_index: int = problem.uid2idx_vars[output.uid]
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=2.0, h=0.01, max_iter=1000, tolerance=1e-10)
    grid_time, grid_values, initialized, converged = solver.simulate()
    assert initialized and converged
    grid_time = np.asarray(grid_time, dtype=float)
    grid_values = np.asarray(grid_values, dtype=float)
    system: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('HYGOV', dict(idx='hy', syn=1, R=0.05, r=0.3, Tr=5.0, Tf=0.05, Tg=0.5,
                             VELM=1.0, GMAX=1.0, GMIN=0.0, Tw=1.0, At=1.0, Dt=0.0, qNL=0.08))
    andes.io.json.write(system, str(root / 'andes_hygov_reference_step.json'), overwrite=True)
    configure_andes_system(system, 'Kundur', 0.01, 2.0, 1e-10, 1000)
    disable_andes_case_events(system, 2.0)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.HYGOV
    assert np.isclose(model.R.v[0], permanent_droop) and np.isclose(model.r.v[0], temporary_droop)
    assert np.isclose(model.q0.v[0], 7.72) and np.isclose(model.pref.v[0], initial_reference)
    system.TDS.config.tf = 0.2
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    model.paux0.v[:] = 0.0001
    system.TDS.config.tf = 2.0
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    times: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    algebraics: np.ndarray = np.asarray(system.dae.ts.y, dtype=float)
    names: list[str] = ['LG_y', 'gtpos', 'LAG_y', 'q_y']
    assert set(model.states) == set(names)
    variables: list[Any] = [model.LG_y, model.gtpos, model.LAG_y, model.q_y]
    andes_values: np.ndarray = np.column_stack([states[:, int(variable.a[0])] for variable in variables])
    indices: np.ndarray = np.minimum(np.searchsorted(grid_time, times), len(grid_time) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    indices = np.where(np.abs(grid_time[previous] - times) < np.abs(grid_time[indices] - times), previous, indices)
    assert np.max(np.abs(grid_time[indices] - times)) < 1e-9
    vera_values: np.ndarray = grid_values[indices][:, state_indices].copy()
    assert len(state_indices) == 4
    vera_desired: np.ndarray = vera_values[:, 1].copy()
    vera_values[:, 1] = grid_values[indices, observed_index]
    andes_desired: np.ndarray = andes_values[:, 1] + andes_values[:, 0] / temporary_droop
    assert np.min(vera_desired) > 0.0 and np.max(vera_desired) < 9.0
    assert np.min(andes_desired) > 0.0 and np.max(andes_desired) < 9.0
    assert np.max(np.abs(np.diff(vera_desired) / np.diff(times))) < 9.0
    assert np.max(np.abs(np.diff(andes_desired) / np.diff(times))) < 9.0
    keep: np.ndarray = ~np.isclose(times, 0.2, atol=1e-9, rtol=0.0)
    errors: np.ndarray = np.max(np.abs(andes_values[keep] - vera_values[keep]), axis=0)
    andes_power: np.ndarray = algebraics[:, int(model.pout.a[0])]
    vera_power: np.ndarray = grid_values[indices, output_index]
    output_error: float = float(np.max(np.abs(andes_power[keep] - vera_power[keep])))
    if variant is Variant.BOTH:
        assert output_error < 1e-7
    else:
        assert output_error > 1e-7
    frame: pd.DataFrame = pd.DataFrame(dict(time_s=times, andes_power=andes_power, veragrid_power=vera_power,
                                            andes_desired_gate=andes_desired, veragrid_desired_gate=vera_desired))
    for index, name in enumerate(names):
        frame[f'andes_{name}'] = andes_values[:, index]
        frame[f'veragrid_{name}'] = vera_values[:, index]
    frame.to_csv(root / f'{suffix}_trajectory.csv', index=False)
    pd.DataFrame(dict(andes_state=names, veragrid_representation=['FilterOutputPu', 'observed_gtpos', 'GatePu', 'TurbineFlowPu'],
                      max_abs_error=errors)).to_csv(root / f'{suffix}_metrics.csv', index=False)
    pd.DataFrame(dict(max_power_error=[output_error], andes_converged=[bool(system.TDS.converged)],
                      veragrid_converged=[converged], reference_step=[0.0001], event_time_s=[0.2])).to_csv(
        root / f'{suffix}_summary.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(times, andes_power, label='ANDES mechanical power')
    axes[0].plot(times, vera_power, linestyle='--', label='VeraGrid mechanical power')
    axes[1].plot(times, vera_power - andes_power, label='VeraGrid − ANDES')
    axes[0].set(ylabel='Power (pu)', title='Kundur HYGOV reference step')
    axes[1].set(xlabel='Time (s)', ylabel='Power difference (pu)')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(root / f'{suffix}_trajectory.png', dpi=160)
    plt.close(figure)
    print(suffix, 'maximum power error:', output_error, 'state errors:', list(float(value) for value in errors))


if __name__ == '__main__':
    main(Variant.ORIGINAL)
    main(Variant.FEEDBACK)
    main(Variant.RESET)
    main(Variant.BOTH)
    compare_variants()
else:
    pass
