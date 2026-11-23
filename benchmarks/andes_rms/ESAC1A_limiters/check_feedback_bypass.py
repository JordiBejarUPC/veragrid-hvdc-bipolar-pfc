"""Repeat the ESAC1A speed step with washout feedback bypassed in the fixture."""
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Templates.Rms import build_international_standard_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var
from VeraGridEngine.enumerations import InternationalStandardModel

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Save the connected fixture, reload it, and attempt initialization.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    system = andes.load(str(root.parent / 'ST2CUT_zero_T3/andes_st2cut_t3_0.json'),
                        default_config=True, setup=False, autogen_stale=False)
    system.EXST1.u.v[0] = 0
    system.ST2CUT.u.v[0] = 0
    system.add('ESAC1A', dict(idx='audit_esac1a', syn='GENROU_2', TR=0.02, TB=1.0, TC=1.0,
                             KA=200.0, TA=0.02, VAMAX=5.0, VAMIN=-5.0, TE=0.5, KF=0.05,
                             TF=1.0, KC=0.0, KD=0.0, KE=1.0, E1=2.3, SE1=0.1, E2=3.1, SE2=0.33))
    andes.io.json.write(system, str(root / 'andes_ieee14_esac1a_feedback_bypass.json'), overwrite=True)
    configure_andes_system(system, 'IEEE14', 0.01, 0.1, 1e-8, 100)
    disable_andes_case_events(system, 0.1)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model = system.ESAC1A
    assert set(model.states) == {'INT_y', 'WF_x', 'LA_y', 'LL_x', 'LG_y'}
    assert np.isclose(model.UEL.v[0], -999.0) and np.isclose(model.OEL.v[0], 999.0)
    state_names: list[str] = ['avr_integrator_y', 'avr_derivative_x', 'avr_limitedFirstOrder_I_y',
                              'avr_leadLag_x_scaled_1', 'avr_firstOrder_y']
    andes_states = [model.INT_y, model.WF_x, model.LA_y, model.LL_x, model.LG_y]
    andes_initial: np.ndarray = np.asarray([float(variable.v[0]) for variable in andes_states])
    grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'IEEE14/ieee14.veragrid'))
    generator: gce.Generator = grid.generators[1]
    machine: Block = next(block for block in generator.rms_model.children if block.name.endswith('GENROU'))
    machine_uid: int = int(system.GENROU.idx2uid('GENROU_2'))
    machine_names: list[str] = ['delta', 'omega', 'e1q', 'e1d', 'e2d', 'e2q']
    # Keep the compared machine's differential state at the ANDES operating point.
    for name in machine_names:
        machine_state: Var = next(item for item in machine.state_vars if item.name == name)
        machine.init_eqs[machine_state] = Const(float(system.GENROU.states[name].v[machine_uid]))
    # Apply the same speed perturbation to the initialized ANDES state and the saved VeraGrid case.
    system.dae.x[int(system.GENROU.omega.a[machine_uid])] += 0.001
    system.vars_to_models()
    speed: Var = next(item for item in machine.state_vars if item.name == 'omega')
    machine.init_eqs[speed] = Const(float(system.GENROU.omega.v[machine_uid]))
    original: Block = next(block for block in generator.rms_model.children if block.name.endswith('EXST1'))
    generator.rms_model.children.remove(original)
    exciter: Block = build_international_standard_template(InternationalStandardModel.ESAC1A, grid.var_factory).block
    # ANDES ESAC1A's voltage-error path does not subtract the washout output.
    feedback_index: int = next(index for index, variable in enumerate(exciter.algebraic_vars)
                               if variable.name == 'avr_feedback_y_ESAC1A')
    washout: Var = next(variable for variable in exciter.algebraic_vars
                        if variable.name == 'avr_derivative_y_ESAC1A')
    assert washout in exciter.algebraic_eqs[feedback_index].get_vars()
    exciter.algebraic_eqs[feedback_index] = exciter.algebraic_eqs[feedback_index].subs(dict([(washout, Const(0.0))]))
    inputs: dict[str, Var] = dict((variable.name.removesuffix('_ESAC1A'), variable) for variable in exciter.in_vars)
    parameters: dict[str, Var] = dict((variable.name.removesuffix('_ESAC1A'), variable) for variable in exciter.event_dict)
    # Calibrate the template's initial services to this actual operating point.
    for name, value in (('avr_Efd0Pu', model.vf0.v[0]), ('avr_Ir0Pu', model.XadIfd.v[0]),
                        ('avr_Us0Pu', model.v.v[0])):
        exciter.event_dict[parameters[name]] = grid.var_factory.add_const(float(value))
    for name, andes_state in zip(state_names, andes_states):
        variable: Var = next(item for item in exciter.state_vars if item.name == name + '_ESAC1A')
        exciter.init_eqs[variable] = Const(float(andes_state.v[0]))
    voltage: Var = next(variable for variable in machine.in_vars if variable.name == 'Vm')
    field: Var = next(variable for variable in machine.in_vars if variable.name == 'Vf')
    field_current: Var = next(variable for variable in machine.out_vars if variable.name == 'XadIfd')
    grid.var_factory.add_connection(inputs['avr_UsPu'], voltage)
    grid.var_factory.add_connection(inputs['avr_IrPu'], field_current)
    grid.var_factory.add_connection(field, exciter.out_vars[0])
    # Use the initialized symmetric ANDES gate inputs and zero stabilizer signal.
    for name, value in (('avr_UOelPu', 999.0), ('avr_UPssPu', 0.0), ('avr_UUelPu', -999.0)):
        exciter.algebraic_vars.append(inputs[name])
        exciter.algebraic_eqs.append(inputs[name] - Const(value))
    exciter.algebraic_vars.append(inputs['avr_UsRefPu'])
    exciter.algebraic_eqs.append(inputs['avr_UsRefPu'] - parameters['avr_UsRef0Pu'])
    generator.rms_model.children.append(exciter)
    case: Path = root / 'ieee14_esac1a_feedback_bypass.veragrid'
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
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.01, 0.1, 1e-8, 100),
                                           pf_results=power_flow)
    problem.set_events_group(RmsEventsGroup(name='ESAC1A initialization'))
    problem.reset_boundary_update_state(0.0)
    generator = grid.generators[1]
    machine = next(block for block in generator.rms_model.children if block.name.endswith('GENROU'))
    exciter = next(block for block in generator.rms_model.children if block.name == 'ESAC1A')
    voltage = next(variable for variable in machine.in_vars if variable.name == 'Vm')
    field = next(variable for variable in machine.in_vars if variable.uid == exciter.out_vars[0].uid)
    field_current = next(variable for variable in machine.out_vars if variable.name == 'XadIfd')
    assert any(variable.uid == voltage.uid for variable in exciter.in_vars)
    assert any(variable.uid == field_current.uid for variable in exciter.in_vars)
    assert problem.uid2idx_vars[exciter.out_vars[0].uid] == problem.uid2idx_vars[field.uid]
    for name, andes_state in zip(state_names, andes_states):
        variable = next(item for item in exciter.state_vars if item.name == name + '_ESAC1A')
        problem.init_guess[variable.uid] = float(andes_state.v[0])
    for name in machine_names:
        machine_state = next(item for item in machine.state_vars if item.name == name)
        problem.init_guess[machine_state.uid] = float(system.GENROU.states[name].v[machine_uid])
    print('Compiled states:', len(problem.state_vars), 'algebraics:', len(problem.algebraic_vars), flush=True)
    print('Compiled algebraic equations:', len(problem.algebraic_eqs), flush=True)
    assert len(problem.algebraic_vars) == len(problem.algebraic_eqs)
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=0.1, h=0.01, max_iter=100, tolerance=1e-8)
    times, values, initialized, converged = solver.simulate()
    print('Initialized:', initialized, 'Converged:', converged, 'Returned times:', times, flush=True)
    assert initialized and converged
    # Inspect the connected machine as well as the explicitly calibrated exciter.
    machine_andes: list[float] = list(float(system.GENROU.states[name].v[machine_uid]) for name in machine_names)
    machine_vera: list[float] = list(float(values[0, problem.uid2idx_vars[
        next(variable for variable in machine.state_vars if variable.name == name).uid]]) for name in machine_names)
    pd.DataFrame(dict(variable=machine_names, andes=machine_andes, veragrid=machine_vera,
                      difference=np.asarray(machine_vera) - np.asarray(machine_andes))).to_csv(
        root / 'feedback_bypass_machine_initial.csv', index=False)
    print('Maximum machine-state initial mismatch:',
          float(np.max(np.abs(np.asarray(machine_vera) - np.asarray(machine_andes)))), flush=True)
    names: list[str] = list(variable.name for variable in exciter.state_vars)
    variables: list[Var] = list(exciter.state_vars)
    variables.append(exciter.out_vars[0])
    names.append('field_voltage')
    indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in variables)
    output: np.ndarray = np.asarray(values, dtype=float)[:, indices]
    assert np.all(np.isfinite(output))
    assert np.max(np.abs(output[:, 2])) < 4.9
    frame: pd.DataFrame = pd.DataFrame(output, columns=names)
    frame.insert(0, 'time_s', np.asarray(times))
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    andes_time: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    andes_values: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    print('ANDES time range:', andes_time[0], andes_time[-1], 'points:', andes_time.size, flush=True)
    assert andes_time[0] > times[0] and andes_time[-1] >= times[-1] - 1e-9
    raw: pd.DataFrame = pd.DataFrame(dict(time_s=andes_time))
    for index, andes_state in enumerate(andes_states):
        raw[state_names[index]] = andes_values[:, int(andes_state.a[0])]
        frame['andes_' + state_names[index]] = np.interp(
            times, np.concatenate(([0.0], andes_time)),
            np.concatenate(([andes_initial[index]], raw[state_names[index]].to_numpy())))
    raw.to_csv(root / 'feedback_bypass_andes_raw.csv', index=False)
    frame.to_csv(root / 'feedback_bypass_initialization.csv', index=False)
    assert np.max(np.abs(frame['andes_avr_limitedFirstOrder_I_y'])) < 4.9
    state_errors: np.ndarray = np.max(np.abs(output[:, :-1] - frame.iloc[:, -5:].to_numpy()), axis=0)
    assert np.all(np.isfinite(state_errors))
    pd.DataFrame(dict(andes_state=['INT_y', 'WF_x', 'LA_y', 'LL_x', 'LG_y'],
                      veragrid_state=state_names, max_abs_error=state_errors)).to_csv(
        root / 'feedback_bypass_metrics.csv', index=False)
    print('Maximum state drift over 0.1 s:', float(np.max(np.abs(output[:, :-1] - output[0, :-1]))), flush=True)
    print('Maximum state error:', float(np.max(np.abs(output[:, :-1] - frame.iloc[:, -5:].to_numpy()))), flush=True)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(8, 5))
    for index, name in enumerate(names):
        axes.plot(times, output[:, index] - output[0, index], label=name.removesuffix('_ESAC1A'))
    axes.set(xlabel='Time (s)', ylabel='Change from initial value (pu)', title='IEEE14 ESAC1A speed-state step')
    axes.grid(True)
    axes.legend(fontsize='small')
    figure.tight_layout()
    figure.savefig(root / 'feedback_bypass_initialization.png', dpi=160)
    plt.close(figure)
    figure, axes = plt.subplots(5, 1, figsize=(8, 10), sharex=True)
    for index, name in enumerate(state_names):
        axes[index].plot(times, output[:, index], label='VeraGrid')
        axes[index].plot(times, frame['andes_' + name], linestyle='--', label='ANDES')
        axes[index].set_ylabel(name.removeprefix('avr_'))
        axes[index].grid(True)
    axes[0].legend()
    axes[-1].set_xlabel('Time (s)')
    figure.tight_layout()
    figure.savefig(root / 'feedback_bypass_comparison.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
