"""Connect IEEL to an IEEE14 load with explicit fixture-owned bindings."""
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
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Attach the unmodified IEEL wrapper and attempt problem compilation.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'IEEE14/ieee14.veragrid'))
    load: gce.Load = grid.loads[0]
    template = build_ieel_template(grid.var_factory)
    block: Block = template.block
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
    case: Path = root / 'ieee14_ieel_controlled.veragrid'
    assert not FileSave(circuit=grid, file_name=str(case)).save().has_errors()
    grid = gce.open_file(str(case))
    load = grid.loads[0]
    block = load.rms_model
    bus_voltage = load.bus.rms_model.external_mapping[gce.VarPowerFlowReferenceType.Vm]
    pd.DataFrame(dict(variable=list(variable.name for variable in block.in_vars),
                      uid=list(str(variable.uid) for variable in block.in_vars),
                      reference=list(str(variable.ref) for variable in block.in_vars),
                      shares_bus_voltage=list(variable.uid == bus_voltage.uid for variable in block.in_vars))).to_csv(
        root / 'controlled_input_bindings.csv', index=False)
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
        root / 'controlled_compiler_bindings.csv', index=False)
    problem.set_events_group(RmsEventsGroup(name='IEEL initialization'))
    problem.reset_boundary_update_state(0.0)
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=0.1, h=0.01, max_iter=100, tolerance=1e-8)
    times, values, initialized, converged = solver.simulate()
    print('Initialized:', initialized, 'Converged:', converged, 'Returned times:', times, flush=True)
    assert initialized and converged
    output_indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in block.out_vars)
    output: np.ndarray = np.asarray(values, dtype=float)[:, output_indices]
    assert np.allclose(output[:, 0], -load.P / grid.Sbase, atol=1e-8)
    assert np.allclose(output[:, 1], -load.Q / grid.Sbase, atol=1e-8)
    pd.DataFrame(dict(time_s=times, active_power=output[:, 0], reactive_power=output[:, 1])).to_csv(
        root / 'controlled_power.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(times, output[:, 0], label='Active power')
    axes.plot(times, output[:, 1], label='Reactive power')
    axes.set(xlabel='Time (s)', ylabel='Load injection (pu)', title='IEEL controlled constant-power case')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'controlled_power.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
