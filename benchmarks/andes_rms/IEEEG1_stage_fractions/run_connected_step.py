"""Compare non-unit IEEEG1 stage fractions in a connected Kundur case."""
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
from VeraGridEngine.Templates.Rms.governors.ieeeg1 import MultiStageSteamGovernorParameters, build_ieeeg1_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main(equal_power_reference: bool, unit_fractions: bool, two_shafts: bool, unequal_shafts: bool) -> None:
    """Run connected models with one of two reference mappings.

    :param equal_power_reference: Apply equal external reference increments.
    :param unit_fractions: Use the normalized fraction set.
    :param two_shafts: Connect the governor outputs to two generators.
    :param unequal_shafts: Allocate 60% of initial power to the first shaft.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    suffix: str = 'equal_power_step' if equal_power_reference else 'connected_step'
    case_suffix: str = 'equal_power_step' if equal_power_reference else 'nonunit_step'
    fraction_sum: float = 1.0 if unit_fractions else 1.6
    if unit_fractions:
        suffix = 'unit_fraction_step'
        case_suffix = suffix
    else:
        pass
    if two_shafts:
        suffix = 'two_shaft_unequal' if unequal_shafts else 'two_shaft_connected'
        case_suffix = suffix
    else:
        pass
    initial_power: float = 14.0 if two_shafts else 7.0
    gain: float = 360.0 if two_shafts else 180.0
    first_share: float = 0.6 if unequal_shafts else 0.5
    first_power: float = initial_power * first_share if two_shafts else initial_power
    second_power: float = initial_power * (1.0 - first_share) if two_shafts else 0.0
    reference_increment: float = 0.005 if equal_power_reference else 0.008
    grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'Kundur/kundur.veragrid'))
    if unequal_shafts:
        grid.generators[0].P = 840.0
        grid.generators[1].P = 560.0
    else:
        pass
    generator: gce.Generator = grid.generators[0]
    machine: Block = next(child for child in generator.rms_model.children if any(
        variable.name == 'omega' for variable in child.state_vars))
    torque_index: int = next(index for index, variable in enumerate(machine.algebraic_vars) if variable.name == 'tm')
    torque: Var = machine.algebraic_vars.pop(torque_index)
    machine.algebraic_eqs.pop(torque_index)
    machine.in_vars.append(torque)
    load: Var = grid.var_factory.add_var('IEEEG1_pref_hold')
    speed_reference: Var = grid.var_factory.add_var('IEEEG1_speed_reference')
    machine.event_dict[load] = grid.var_factory.add_const(initial_power)
    machine.event_dict[speed_reference] = grid.var_factory.add_const(1.0)
    settings: MultiStageSteamGovernorParameters = MultiStageSteamGovernorParameters(
        gain=gain, speed_lag=1.0, speed_lead=1.0, servo_time=0.1,
        opening_rate=0.1, closing_rate=-0.1, maximum=36.0 if two_shafts else 18.0, minimum=0.0,
        turbine_times=(0.4, 8.0, 0.5, 0.05),
        fractions=(0.5 * first_share * fraction_sum, 0.5 * (1.0 - first_share) * fraction_sum,
                   0.3 * first_share * fraction_sum, 0.3 * (1.0 - first_share) * fraction_sum,
                   0.12 * first_share * fraction_sum, 0.12 * (1.0 - first_share) * fraction_sum,
                   0.08 * first_share * fraction_sum, 0.08 * (1.0 - first_share) * fraction_sum)
        if two_shafts else (0.5 * fraction_sum, 0.0, 0.25 * fraction_sum, 0.0,
                            0.125 * fraction_sum, 0.0, 0.125 * fraction_sum, 0.0))
    governor: Block = build_ieeeg1_template(grid.var_factory, parameters=settings).block
    speed: Var = next(variable for variable in machine.state_vars if variable.name == 'omega')
    grid.var_factory.add_connection(torque, governor.out_vars[0])
    grid.var_factory.add_connection(governor.in_vars[0], speed)
    grid.var_factory.add_connection(governor.in_vars[1], speed_reference)
    grid.var_factory.add_connection(governor.in_vars[2], load)
    if two_shafts:
        second_machine: Block = next(child for child in grid.generators[1].rms_model.children if any(
            variable.name == 'omega' for variable in child.state_vars))
        second_index: int = next(index for index, variable in enumerate(second_machine.algebraic_vars) if variable.name == 'tm')
        second_torque: Var = second_machine.algebraic_vars.pop(second_index)
        second_machine.algebraic_eqs.pop(second_index)
        second_machine.in_vars.append(second_torque)
        grid.var_factory.add_connection(second_torque, governor.out_vars[1])
    else:
        pass
    generator.rms_model.children.append(governor)
    group: RmsEventsGroup = RmsEventsGroup(name='IEEEG1 reference step')
    grid.add_rms_events_group(group)
    # VeraGrid divides PmRef by 1.6, so 0.008 produces a 0.005 valve-reference step.
    grid.add_rms_event(RmsEvent(device=generator, parameter=load, time=0.2, value=initial_power + reference_increment, group=group))
    case: Path = root / f'kundur_ieeeg1_{case_suffix}.veragrid'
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
        variable.name == 'ValvePu_IEEEG1' for variable in child.state_vars))
    state_indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in governor.state_vars)
    output: Var = next(variable for variable in governor.algebraic_vars if variable.name == 'Pm1Pu_IEEEG1')
    output_index: int = problem.uid2idx_vars[output.uid]
    machine = next(child for child in grid.generators[0].rms_model.children if any(
        variable.name == 'omega' for variable in child.state_vars))
    torque = next(variable for variable in machine.in_vars if variable.name == 'Pm1Pu_IEEEG1')
    assert problem.uid2idx_vars[torque.uid] == output_index
    if two_shafts:
        output2: Var = next(variable for variable in governor.algebraic_vars if variable.name == 'Pm2Pu_IEEEG1')
        output2_index: int = problem.uid2idx_vars[output2.uid]
        second_machine = next(child for child in grid.generators[1].rms_model.children if any(
            variable.name == 'omega' for variable in child.state_vars))
        second_torque = next(variable for variable in second_machine.in_vars if variable.name == 'Pm2Pu_IEEEG1')
        assert problem.uid2idx_vars[second_torque.uid] == output2_index
    else:
        output2_index = output_index
    assert len(state_indices) == 6
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=2.0, h=0.01, max_iter=1000, tolerance=1e-10)
    grid_time, grid_values, initialized, converged = solver.simulate()
    assert initialized and converged
    grid_time = np.asarray(grid_time, dtype=float)
    grid_values = np.asarray(grid_values, dtype=float)
    input_case: str = 'andes_two_shafts_1.json' if two_shafts else 'andes_fraction_1.json'
    system: Any = andes.load(str(root / input_case), default_config=True,
                             setup=False, autogen_stale=False)
    if unequal_shafts:
        system.PV.p0.v[0] = first_power
        system.PV.p0.v[1] = second_power
    else:
        pass
    # Save the actual parameters used in this dynamic case.
    model: Any = system.IEEEG1
    model.K.v[0] = 20.0
    model.T1.v[0] = 1.0
    model.T2.v[0] = 1.0
    model.T3.v[0] = 0.1
    model.K1.v[0] = (0.5 * first_share if two_shafts else 0.5) * fraction_sum
    model.K2.v[0] = (0.5 * (1.0 - first_share) if two_shafts else 0.0) * fraction_sum
    model.K3.v[0] = (0.3 * first_share if two_shafts else 0.25) * fraction_sum
    model.K4.v[0] = (0.3 * (1.0 - first_share) if two_shafts else 0.0) * fraction_sum
    model.K5.v[0] = (0.12 * first_share if two_shafts else 0.125) * fraction_sum
    model.K6.v[0] = (0.12 * (1.0 - first_share) if two_shafts else 0.0) * fraction_sum
    model.K7.v[0] = (0.08 * first_share if two_shafts else 0.125) * fraction_sum
    model.K8.v[0] = (0.08 * (1.0 - first_share) if two_shafts else 0.0) * fraction_sum
    andes.io.json.write(system, str(root / f'andes_ieeeg1_{case_suffix}.json'), overwrite=True)
    configure_andes_system(system, 'Kundur', 0.01, 2.0, 1e-10, 1000)
    disable_andes_case_events(system, 2.0)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    assert np.isclose(model.K.v[0], gain) and np.isclose(model.sumK18.v[0], fraction_sum)
    system.TDS.config.tf = 0.2
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    model.paux0.v[:] = 0.005
    system.TDS.config.tf = 2.0
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    times: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    algebraics: np.ndarray = np.asarray(system.dae.ts.y, dtype=float)
    names: list[str] = ['LL_x', 'IAW_y', 'L4_y', 'L5_y', 'L6_y', 'L7_y']
    assert set(model.states) == set(names)
    variables: list[Any] = [model.LL_x, model.IAW_y, model.L4_y, model.L5_y, model.L6_y, model.L7_y]
    andes_values: np.ndarray = np.column_stack([states[:, int(variable.a[0])] for variable in variables])
    indices: np.ndarray = np.minimum(np.searchsorted(grid_time, times), len(grid_time) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    indices = np.where(np.abs(grid_time[previous] - times) < np.abs(grid_time[indices] - times), previous, indices)
    assert np.max(np.abs(grid_time[indices] - times)) < 1e-9
    vera_values: np.ndarray = grid_values[indices][:, state_indices].copy()
    # Compare state deviations: the first coordinate has opposite sign, and
    # the remaining equilibrium levels differ by 7 - 7/fraction_sum.
    vera_values[:, 0] = -vera_values[:, 0]
    vera_values[:, 1:] += initial_power - initial_power / fraction_sum
    andes_output: np.ndarray = algebraics[:, int(model.PHP.a[0])]
    vera_output: np.ndarray = grid_values[indices, output_index]
    keep: np.ndarray = ~np.isclose(times, 0.2, atol=1e-9, rtol=0.0)
    errors: np.ndarray = np.max(np.abs(andes_values[keep] - vera_values[keep]), axis=0)
    output_error: float = float(np.max(np.abs(andes_output[keep] - vera_output[keep])))
    assert abs(float(andes_output[0]) - first_power) < 1e-7 and abs(float(vera_output[0]) - first_power) < 1e-7
    assert np.max(np.abs(andes_values[0] - vera_values[0])) < 1e-7
    if two_shafts:
        andes_output2: np.ndarray = algebraics[:, int(model.PLP.a[0])]
        vera_output2: np.ndarray = grid_values[indices, output2_index]
        output2_error: float = float(np.max(np.abs(andes_output2[keep] - vera_output2[keep])))
        assert abs(float(andes_output2[0]) - second_power) < 1e-7 and abs(float(vera_output2[0]) - second_power) < 1e-7
        assert output2_error > 1e-8
    elif unit_fractions:
        output2_error = 0.0
        assert output_error < 1e-7
    elif equal_power_reference:
        output2_error = 0.0
        assert output_error > 1e-8
    else:
        output2_error = 0.0
        assert output_error > 0.001
    frame: pd.DataFrame = pd.DataFrame(dict(time_s=times, andes_output=andes_output, veragrid_output=vera_output))
    if two_shafts:
        frame['andes_second_shaft'] = andes_output2
        frame['veragrid_second_shaft'] = vera_output2
    else:
        pass
    for index, name in enumerate(names):
        frame[f'andes_{name}'] = andes_values[:, index]
        frame[f'veragrid_mapped_{name}'] = vera_values[:, index]
    frame.to_csv(root / f'{suffix}_trajectory.csv', index=False)
    scaled_errors: np.ndarray = errors.copy()
    scaled_errors[1:] = np.max(np.abs((andes_values[keep, 1:] - initial_power) -
                                      fraction_sum * (vera_values[keep, 1:] - initial_power)), axis=0)
    pd.DataFrame(dict(andes_state=names, veragrid_state=[variable.name for variable in governor.state_vars],
                      offset_mapping_max_error=errors, scaled_increment_max_error=scaled_errors)).to_csv(
        root / f'{suffix}_metrics.csv', index=False)
    pd.DataFrame(dict(max_shaft_output_error=[output_error], max_second_shaft_output_error=[output2_error],
                      second_shaft_compared=[two_shafts], veragrid_reference_increment=[reference_increment],
                      andes_reference_increment=[0.005], excluded_event_time_s=[0.2])).to_csv(
        root / f'{suffix}_summary.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(times, andes_output, label='ANDES shaft output')
    axes[0].plot(times, vera_output, linestyle='--', label='VeraGrid shaft output')
    if two_shafts:
        axes[0].plot(times, andes_output2, linestyle=':', label='ANDES second shaft')
        axes[0].plot(times, vera_output2, linestyle='-.', label='VeraGrid second shaft')
    else:
        pass
    axes[1].plot(times, vera_output - andes_output, label='VeraGrid − ANDES')
    axes[0].set(ylabel='Power (pu)', title=f'IEEEG1 fraction sum {fraction_sum:g}: {suffix}')
    axes[1].set(xlabel='Time (s)', ylabel='Power difference (pu)')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(root / f'{suffix}_trajectory.png', dpi=160)
    plt.close(figure)
    print('Maximum shaft-output error:', output_error, 'state errors:', list(float(value) for value in errors))


if __name__ == '__main__':
    main(False, False, False, False)
    main(True, False, False, False)
    main(True, True, False, False)
    main(True, False, True, False)
    main(True, False, True, True)
else:
    pass
