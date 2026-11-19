"""Compare zero-T3 ST2CUT in connected IEEE14 cases."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
import andes
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Templates.Rms.power_system_stabilizers.st2cut_stabilizer_rms_template import (
    St2cutInputMode, get_st2cut_stabilizer_rms_template,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice, set_veragrid_initial_vector


def main(andes_form: bool, speed_step: float, tolerance: float) -> None:
    """Attach ST2CUT to generator 2 and compare all six ANDES states.

    :param andes_form: Replace the zero-T3 washout output in this fixture only.
    :param speed_step: Generator speed-state step in per unit.
    :param tolerance: Nonlinear integration tolerance for both engines.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    suffix: str = 'andes_form_event' if andes_form else 'connected_event'
    if speed_step > 0.001:
        suffix += '_large'
    else:
        pass
    if tolerance != 1e-6:
        suffix += f'_tol{tolerance:g}'
    else:
        pass
    grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'IEEE14/ieee14.veragrid'))
    generator: gce.Generator = grid.generators[1]
    machine: Block = next(child for child in generator.rms_model.children if child.name.endswith('GENROU'))
    exciter: Block = next(child for child in generator.rms_model.children if child.name.endswith('EXST1'))
    pss: Block = get_st2cut_stabilizer_rms_template(
        grid.var_factory, St2cutInputMode.ROTOR_SPEED, True, False, False).block.children[0]
    settings: dict[str, float] = dict(K1=1.0, T1=0.1, T3=0.0, T4=1.0, T5=0.0, T6=0.1,
                                      T7=0.0, T8=0.0, T9=0.0, T10=0.0,
                                      LSMAX=10.0, LSMIN=-10.0, power_scale=1.0)
    for variable in pss.event_dict:
        if variable.name in settings:
            pss.event_dict[variable] = grid.var_factory.add_const(settings[variable.name])
        else:
            pass
    # The disabled second input and zero-time stages are coupled algebraic observations.
    zero: Var = grid.var_factory.add_var('ST2CUT_disabled_L2')
    pss.algebraic_vars.append(zero)
    pss.algebraic_eqs.append(zero - Const(0.0))
    pss.init_eqs[zero] = Const(0.0)
    leadlag: Var = next(variable for variable in pss.state_vars if variable.name == 'LL1_x')
    if andes_form:
        # T3=0 selects the washout state as the ANDES lag output.
        washout: Var = next(variable for variable in pss.state_vars if variable.name == 'WO_x')
        time_constant: Var = next(variable for variable in pss.event_dict if variable.name == 'T6')
        leadlag_index: int = next(index for index, variable in enumerate(pss.state_vars) if variable.uid == leadlag.uid)
        pss.state_eqs[leadlag_index] = (washout - leadlag) / time_constant
    else:
        pass
    for name in ('ST2CUT_observed_LL2', 'ST2CUT_observed_LL3'):
        observed: Var = grid.var_factory.add_var(name)
        pss.algebraic_vars.append(observed)
        pss.algebraic_eqs.append(observed - leadlag)
        pss.init_eqs[observed] = leadlag
    speed: Var = next(variable for variable in machine.state_vars if variable.name == 'omega')
    torque: Var = next(variable for variable in machine.algebraic_vars if variable.name == 'Te')
    pss_input: Var = next(variable for variable in exciter.in_vars if variable.name == 'vpss')
    # Remove the original standalone zero-input constraint before replacing it
    # with the stabilizer's owned output equation.
    fixed_index: int = next(index for index, variable in enumerate(exciter.algebraic_vars)
                            if variable.uid == pss_input.uid)
    assert {variable.uid for variable in exciter.algebraic_eqs[fixed_index].get_vars()} == {pss_input.uid}
    exciter.algebraic_vars.pop(fixed_index)
    exciter.algebraic_eqs.pop(fixed_index)
    grid.var_factory.add_connection(pss.in_vars[0], speed)
    grid.var_factory.add_connection(pss.in_vars[1], torque)
    grid.var_factory.add_connection(pss_input, pss.out_vars[0])
    generator.rms_model.children.append(pss)
    case_suffix: str = '_large' if speed_step > 0.001 else ''
    case: Path = root / (f'ieee14_st2cut_andes_form{case_suffix}.veragrid' if andes_form
                         else f'ieee14_st2cut_zero_t3{case_suffix}.veragrid')
    assert not FileSave(circuit=grid, file_name=str(case)).save().has_errors()
    grid = gce.open_file(str(case))
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-14, max_iter=25,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=False, orthogonalize_controls=False,
        apply_temperature_correction=False, branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=True, initialize_angles=False, generate_report=False)
    power_flow, _, _ = run_power_flow_twice(grid=grid, options=options)
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.01, 1.0, tolerance, 1000),
                                           pf_results=power_flow)
    problem.set_events_group(RmsEventsGroup(name='ST2CUT speed step'))
    problem.reset_boundary_update_state(0.0)
    generator = grid.generators[1]
    machine = next(child for child in generator.rms_model.children if child.name.endswith('GENROU'))
    speed = next(variable for variable in machine.state_vars if variable.name == 'omega')
    pss = next(child for child in generator.rms_model.children if any(variable.name == 'WO_x' for variable in child.state_vars))
    assert problem.uid2idx_vars[pss.in_vars[0].uid] == problem.uid2idx_vars[speed.uid]
    represented: list[Var] = [next(variable for variable in pss.state_vars if variable.name == 'L1_y'),
                              next(variable for variable in pss.algebraic_vars if variable.name == 'ST2CUT_disabled_L2'),
                              next(variable for variable in pss.state_vars if variable.name == 'WO_x'),
                              next(variable for variable in pss.state_vars if variable.name == 'LL1_x'),
                              next(variable for variable in pss.algebraic_vars if variable.name == 'ST2CUT_observed_LL2'),
                              next(variable for variable in pss.algebraic_vars if variable.name == 'ST2CUT_observed_LL3')]
    indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in represented)
    output: Var = next(variable for variable in pss.algebraic_vars if variable.name == 'vsout')
    output_index: int = problem.uid2idx_vars[output.uid]
    exciter = next(child for child in generator.rms_model.children if child.name.endswith('EXST1'))
    connected: Var = next(variable for variable in exciter.in_vars if variable.uid == output.uid)
    assert problem.uid2idx_vars[connected.uid] == output_index
    pre: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=0.2, h=0.01, max_iter=1000, tolerance=tolerance)
    pre_time, pre_values, pre_initialized, pre_converged = pre.simulate()
    assert pre_initialized and pre_converged
    set_veragrid_initial_vector(problem, np.asarray(pre_values[-1], dtype=float))
    problem.init_guess[speed.uid] += speed_step
    post: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.2, t_end=1.0, h=0.01, max_iter=1000, tolerance=tolerance)
    post_time, post_values, post_initialized, post_converged = post.simulate()
    if not post_initialized or not post_converged:
        # Preserve the returned partial trajectory rather than comparing it
        # against an ANDES run at times the VeraGrid solver did not reach.
        partial_time: np.ndarray = np.concatenate((np.asarray(pre_time[:-1]), np.asarray(post_time)))
        partial_values: np.ndarray = np.vstack((np.asarray(pre_values[:-1]), np.asarray(post_values)))
        partial: pd.DataFrame = pd.DataFrame(dict(time_s=partial_time,
                                                  veragrid_output=partial_values[:, output_index]))
        for index, variable in enumerate(represented):
            partial[variable.name] = partial_values[:, indices[index]]
        partial.to_csv(root / f'{suffix}_partial.csv', index=False)
        pd.DataFrame(dict(post_initialized=[post_initialized], post_converged=[post_converged],
                          last_returned_time_s=[partial_time[-1]], tolerance=[tolerance],
                          speed_step_pu=[speed_step], andes_run=[False])).to_csv(
            root / f'{suffix}_failure_status.csv', index=False)
        print(suffix, 'post-step failure; last returned time:', float(partial_time[-1]))
        return
    else:
        pass
    grid_time: np.ndarray = np.concatenate((np.asarray(pre_time[:-1]), np.asarray(post_time)))
    grid_values: np.ndarray = np.vstack((np.asarray(pre_values[:-1]), np.asarray(post_values)))
    system: Any = andes.load(str(root / 'andes_st2cut_t3_0.json'), default_config=True,
                             setup=False, autogen_stale=False)
    configure_andes_system(system, 'IEEE14', 0.01, 1.0, tolerance, 1000)
    disable_andes_case_events(system, 1.0)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ST2CUT
    assert model.avr.v[0] == 'EXST1_1' and model.syn.v[0] == 'GENROU_2'
    assert np.isclose(model.MODE2.v[0], 0.0) and np.isclose(model.T2.v[0], 0.0)
    assert np.isclose(model.T3.v[0], 0.0) and np.isclose(model.T5.v[0], 0.0)
    assert np.isclose(model.T7.v[0], 0.0) and np.isclose(model.T8.v[0], 0.0)
    assert np.isclose(model.T9.v[0], 0.0) and np.isclose(model.T10.v[0], 0.0)
    system.TDS.config.tf = 0.2
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    system.dae.x[int(model.omega.a[0])] += speed_step
    system.vars_to_models()
    system.TDS.config.tf = 1.0
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    times: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    algebraics: np.ndarray = np.asarray(system.dae.ts.y, dtype=float)
    names: list[str] = ['L1_y', 'L2_y', 'WO_x', 'LL1_x', 'LL2_x', 'LL3_x']
    assert set(model.states) == set(names)
    variables: list[Any] = [model.L1_y, model.L2_y, model.WO_x, model.LL1_x, model.LL2_x, model.LL3_x]
    andes_values: np.ndarray = np.column_stack([states[:, int(variable.a[0])] for variable in variables])
    matches: np.ndarray = np.minimum(np.searchsorted(grid_time, times), len(grid_time) - 1)
    previous: np.ndarray = np.maximum(matches - 1, 0)
    matches = np.where(np.abs(grid_time[previous] - times) < np.abs(grid_time[matches] - times), previous, matches)
    assert np.max(np.abs(grid_time[matches] - times)) < 1e-9
    vera_values: np.ndarray = grid_values[matches][:, indices]
    andes_output: np.ndarray = algebraics[:, int(model.vsout.a[0])]
    vera_output: np.ndarray = grid_values[matches, output_index]
    keep: np.ndarray = ~np.isclose(times, 0.2, atol=1e-9, rtol=0.0)
    errors: np.ndarray = np.max(np.abs(andes_values[keep] - vera_values[keep]), axis=0)
    output_error: float = float(np.max(np.abs(andes_output[keep] - vera_output[keep])))
    if andes_form:
        pass
    else:
        assert output_error > 1e-7
        assert np.max(np.abs(vera_output)) < 1e-10
    frame: pd.DataFrame = pd.DataFrame(dict(time_s=times, andes_output=andes_output, veragrid_output=vera_output))
    for index, name in enumerate(names):
        frame[f'andes_{name}'] = andes_values[:, index]
        frame[f'veragrid_{name}'] = vera_values[:, index]
    frame.to_csv(root / f'{suffix}_trajectory.csv', index=False)
    pd.DataFrame(dict(andes_state=names, veragrid_variable=[variable.name for variable in represented],
                      max_abs_error=errors)).to_csv(root / f'{suffix}_metrics.csv', index=False)
    pd.DataFrame(dict(max_output_error=[output_error], event_time_s=[0.2], speed_step_pu=[speed_step],
                      tolerance=[tolerance])).to_csv(
        root / f'{suffix}_summary.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(times, andes_output, label='ANDES ST2CUT output')
    axes.plot(times, vera_output, linestyle='--', label='VeraGrid ST2CUT output')
    axes.set(xlabel='Time (s)', ylabel='Stabilizer output (pu)', title='IEEE14 ST2CUT with T3=0')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / f'{suffix}_trajectory.png', dpi=160)
    plt.close(figure)
    print(suffix, 'maximum output difference:', output_error, 'state errors:', list(float(value) for value in errors))


if __name__ == '__main__':
    main(False, 0.0001, 1e-6)
    main(True, 0.0001, 1e-6)
    main(False, 0.01, 1e-6)
    main(True, 0.0001, 1e-10)
    main(True, 0.0001, 1e-8)
else:
    pass
