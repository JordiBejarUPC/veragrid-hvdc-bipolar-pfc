"""Compare connected IEEL and ANDES ZIP under a generator speed step."""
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
from VeraGridEngine.Templates.Rms.excitation_limiters.ieel import build_ieel_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Compare voltage-dependent load power after an initial speed step.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    system = andes.load(str(root.parent / 'ST2CUT_zero_T3/andes_st2cut_t3_0.json'),
                        default_config=True, setup=False, autogen_stale=False)
    system.ST2CUT.u.v[0] = 0
    system.add('ZIP', dict(idx='audit_zip', pq=system.PQ.idx.v[0],
                           kpp=20.0, kpi=30.0, kpz=50.0, kqp=40.0, kqi=45.0, kqz=15.0))
    andes.io.json.write(system, str(root / 'andes_ieee14_ieel_zip_step.json'), overwrite=True)
    configure_andes_system(system, 'IEEE14', 0.01, 0.1, 1e-8, 100)
    disable_andes_case_events(system, 0.1)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model = system.ZIP
    assert len(model.states) == 0
    voltage0: float = float(model.v0.v[0])
    initial_voltage: float = float(model.v.v[0])
    grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'IEEE14/ieee14.veragrid'))
    load: gce.Load = grid.loads[0]
    assert int(model.bus.v[0]) == 2 and load.bus.name == 'BUS2'
    assert np.isclose(float(model.p0.v[0]), load.P / grid.Sbase)
    assert np.isclose(float(model.q0.v[0]), load.Q / grid.Sbase)
    machine: Block = next(child for child in grid.generators[1].rms_model.children if child.name.endswith('GENROU'))
    machine_uid: int = int(system.GENROU.idx2uid('GENROU_2'))
    machine_names: list[str] = ['delta', 'omega', 'e1q', 'e1d', 'e2d', 'e2q']
    for name in machine_names:
        variable: Var = next(item for item in machine.state_vars if item.name == name)
        machine.init_eqs[variable] = Const(float(system.GENROU.states[name].v[machine_uid]))
    system.dae.x[int(system.GENROU.omega.a[machine_uid])] += 0.001
    system.vars_to_models()
    speed: Var = next(item for item in machine.state_vars if item.name == 'omega')
    machine.init_eqs[speed] = Const(float(system.GENROU.omega.v[machine_uid]))
    template = build_ieel_template(grid.var_factory)
    block: Block = template.block
    coefficients: dict[str, float] = dict(a1=0.5 / voltage0 ** 2, a2=0.3 / voltage0, a3=0.2,
                                         a4=0.15 / voltage0 ** 2, a5=0.45 / voltage0, a6=0.4,
                                         N1=2.0, N2=1.0, N3=0.0, N4=2.0, N5=1.0, N6=0.0)
    for variable in block.event_dict:
        name: str = variable.name.removesuffix('_IEEL')
        value: float | None = coefficients.get(name, None)
        if value is not None:
            block.event_dict[variable] = grid.var_factory.add_const(value)
        else:
            pass
    inputs: dict[str, Var] = dict((variable.name.removesuffix('_IEEL'), variable) for variable in block.in_vars)
    inputs['VPu'].ref = gce.VarPowerFlowReferenceType.Vm
    block.out_vars[0].ref = gce.VarPowerFlowReferenceType.P
    block.out_vars[1].ref = gce.VarPowerFlowReferenceType.Q
    block.external_mapping = dict([(gce.VarPowerFlowReferenceType.Vm, inputs['VPu']),
                                   (gce.VarPowerFlowReferenceType.P, block.out_vars[0]),
                                   (gce.VarPowerFlowReferenceType.Q, block.out_vars[1])])
    # Fixed reference inputs and nominal frequency are explicit fixture equations.
    for name, value in (('FPu', 1.0), ('P0Pu', -load.P / grid.Sbase), ('Q0Pu', -load.Q / grid.Sbase)):
        block.algebraic_vars.append(inputs[name])
        block.algebraic_eqs.append(inputs[name] - Const(value))
        block.init_eqs[inputs[name]] = Const(value)
    set_rms_model(device=load, model=block, var_factory=grid.var_factory)
    case: Path = root / 'ieee14_ieel_zip_step.veragrid'
    assert not FileSave(circuit=grid, file_name=str(case)).save().has_errors()
    grid = gce.open_file(str(case))
    load = grid.loads[0]
    block = load.rms_model
    bus_voltage = load.bus.rms_model.external_mapping[gce.VarPowerFlowReferenceType.Vm]
    pd.DataFrame(dict(variable=list(variable.name for variable in block.in_vars),
                      uid=list(str(variable.uid) for variable in block.in_vars),
                      reference=list(str(variable.ref) for variable in block.in_vars),
                      shares_bus_voltage=list(variable.uid == bus_voltage.uid for variable in block.in_vars))).to_csv(
        root / 'zip_step_input_bindings.csv', index=False)
    print('Template device type:', template.tpe, 'attached device type:', load.device_type, flush=True)
    print('External mapping:', block.external_mapping, flush=True)
    print('Input shares bus voltage:', any(variable.uid == bus_voltage.uid for variable in block.in_vars), flush=True)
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
    print('Compiled states:', len(problem.state_vars), 'algebraics:', len(problem.algebraic_vars), flush=True)
    print('Output UIDs included:', list(variable.uid in problem.uid2idx_vars for variable in block.out_vars), flush=True)
    pd.DataFrame(dict(variable=list(variable.name for variable in block.in_vars),
                      uid=list(str(variable.uid) for variable in block.in_vars),
                      compiler_bound=list(variable.uid in problem._compiler_names_dict for variable in block.in_vars))).to_csv(
        root / 'zip_step_compiler_bindings.csv', index=False)
    problem.set_events_group(RmsEventsGroup(name='IEEL initialization'))
    problem.reset_boundary_update_state(0.0)
    machine = next(child for child in grid.generators[1].rms_model.children if child.name.endswith('GENROU'))
    for name in machine_names:
        variable = next(item for item in machine.state_vars if item.name == name)
        problem.init_guess[variable.uid] = float(system.GENROU.states[name].v[machine_uid])
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=0.1, h=0.01, max_iter=100, tolerance=1e-8)
    times, values, initialized, converged = solver.simulate()
    print('Initialized:', initialized, 'Converged:', converged, 'Returned times:', times, flush=True)
    assert initialized and converged
    output_indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in block.out_vars)
    output: np.ndarray = np.asarray(values, dtype=float)[:, output_indices]
    vera_voltage: np.ndarray = np.asarray(values, dtype=float)[:, problem.uid2idx_vars[bus_voltage.uid]]
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    andes_time: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    andes_y: np.ndarray = np.asarray(system.dae.ts.y, dtype=float)
    andes_voltage: np.ndarray = andes_y[:, int(model.v.a[0])]
    andes_power: np.ndarray = np.empty((len(andes_time), 2))
    for index, voltage in enumerate(andes_voltage):
        model.v.v[:] = voltage
        model.a.e[:] = 0.0
        model.v.e[:] = 0.0
        model.g_update()
        andes_power[index, 0] = float(model.a.e[0])
        andes_power[index, 1] = float(model.v.e[0])
    assert andes_time[0] > 0.0 and andes_time[-1] >= times[-1] - 1e-9
    extended_time: np.ndarray = np.concatenate(([0.0], andes_time))
    compare_voltage: np.ndarray = np.interp(times, extended_time, np.concatenate(([initial_voltage], andes_voltage)))
    compare_p: np.ndarray = np.interp(times, extended_time, np.concatenate(([float(model.p0.v[0])], andes_power[:, 0])))
    compare_q: np.ndarray = np.interp(times, extended_time, np.concatenate(([float(model.q0.v[0])], andes_power[:, 1])))
    assert np.ptp(vera_voltage) > 1e-5
    assert np.max(np.abs(vera_voltage - compare_voltage)) < 1e-6
    assert np.max(np.abs(output + np.column_stack((compare_p, compare_q)))) < 1e-6
    pd.DataFrame(dict(time_s=andes_time, voltage=andes_voltage, active_load=andes_power[:, 0],
                      reactive_load=andes_power[:, 1])).to_csv(root / 'zip_step_andes_raw.csv', index=False)
    pd.DataFrame(dict(time_s=times, veragrid_voltage=vera_voltage, andes_voltage=compare_voltage,
                      veragrid_injection_p=output[:, 0], andes_load_p=compare_p,
                      veragrid_injection_q=output[:, 1], andes_load_q=compare_q)).to_csv(
        root / 'zip_step_comparison.csv', index=False)
    print('Max voltage error:', float(np.max(np.abs(vera_voltage - compare_voltage))), flush=True)
    print('Max power errors:', np.max(np.abs(output + np.column_stack((compare_p, compare_q))), axis=0), flush=True)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    for index, label in enumerate(('Active load (pu)', 'Reactive load (pu)')):
        axes[index].plot(times, -output[:, index], label='VeraGrid IEEL')
        axes[index].plot(times, (compare_p, compare_q)[index], linestyle='--', label='ANDES ZIP')
        axes[index].set_ylabel(label)
        axes[index].grid(True)
        axes[index].legend()
    axes[-1].set_xlabel('Time (s)')
    figure.tight_layout()
    figure.savefig(root / 'zip_step_comparison.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
