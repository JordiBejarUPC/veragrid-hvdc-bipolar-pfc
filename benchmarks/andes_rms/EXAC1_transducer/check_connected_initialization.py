"""Attach the unmodified generated EXAC1 equations to IEEE14 generator 2."""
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
from VeraGridEngine.Templates.Rms.excitation_systems.exac1 import build_exac1_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Save the connected fixture, reload it, and attempt initialization.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'IEEE14/ieee14.veragrid'))
    generator: gce.Generator = grid.generators[1]
    machine: Block = next(block for block in generator.rms_model.children if block.name.endswith('GENROU'))
    original: Block = next(block for block in generator.rms_model.children if block.name.endswith('EXST1'))
    generator.rms_model.children.remove(original)
    exciter: Block = build_exac1_template(grid.var_factory).block
    inputs: dict[str, Var] = dict((variable.name.removesuffix('_ExAc1'), variable) for variable in exciter.in_vars)
    parameters: dict[str, Var] = dict((variable.name.removesuffix('_ExAc1'), variable) for variable in exciter.event_dict)
    voltage: Var = next(variable for variable in machine.in_vars if variable.name == 'Vm')
    field: Var = next(variable for variable in machine.in_vars if variable.name == 'Vf')
    field_current: Var = next(variable for variable in machine.out_vars if variable.name == 'XadIfd')
    grid.var_factory.add_connection(inputs['avr.UsPu'], voltage)
    grid.var_factory.add_connection(inputs['avr.IrPu'], field_current)
    grid.var_factory.add_connection(field, exciter.out_vars[0])
    # Supply the unused protection and stabilizer inputs and the reference.
    for name in ('avr.UOelPu', 'avr.UPssPu', 'avr.UUelPu'):
        exciter.algebraic_eqs.append(inputs[name] - Const(0.0))
    exciter.algebraic_eqs.append(inputs['avr.UsRefPu'] - parameters['avr.UsRef0Pu'])
    generator.rms_model.children.append(exciter)
    case: Path = root / 'ieee14_exac1_unmodified.veragrid'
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
    problem.set_events_group(RmsEventsGroup(name='EXAC1 initialization'))
    problem.reset_boundary_update_state(0.0)
    generator = grid.generators[1]
    machine = next(block for block in generator.rms_model.children if block.name.endswith('GENROU'))
    exciter = next(block for block in generator.rms_model.children if block.name == 'ExAc1')
    voltage = next(variable for variable in machine.in_vars if variable.name == 'Vm')
    field = next(variable for variable in machine.in_vars if variable.uid == exciter.out_vars[0].uid)
    field_current = next(variable for variable in machine.out_vars if variable.name == 'XadIfd')
    assert any(variable.uid == voltage.uid for variable in exciter.in_vars)
    assert any(variable.uid == field_current.uid for variable in exciter.in_vars)
    assert problem.uid2idx_vars[exciter.out_vars[0].uid] == problem.uid2idx_vars[field.uid]
    print('Compiled states:', len(problem.state_vars), 'algebraics:', len(problem.algebraic_vars), flush=True)
    print('Compiled algebraic equations:', len(problem.algebraic_eqs), flush=True)
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=0.1, h=0.01, max_iter=100, tolerance=1e-8)
    times, values, initialized, converged = solver.simulate()
    print('Initialized:', initialized, 'Converged:', converged, 'Returned times:', times, flush=True)
    assert initialized and converged
    names: list[str] = list(variable.name for variable in exciter.state_vars)
    variables: list[Var] = list(exciter.state_vars)
    variables.append(exciter.out_vars[0])
    names.append('field_voltage')
    indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in variables)
    output: np.ndarray = np.asarray(values, dtype=float)[:, indices]
    assert np.all(np.isfinite(output))
    frame: pd.DataFrame = pd.DataFrame(output, columns=names)
    frame.insert(0, 'time_s', np.asarray(times))
    frame.to_csv(root / 'connected_initialization.csv', index=False)
    print('Maximum state drift over 0.1 s:', float(np.max(np.abs(output[:, :-1] - output[0, :-1]))), flush=True)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(8, 5))
    for index, name in enumerate(names):
        axes.plot(times, output[:, index] - output[0, index], label=name.removesuffix('_ExAc1'))
    axes.set(xlabel='Time (s)', ylabel='Change from initial value (pu)', title='IEEE14 EXAC1 unforced initialization')
    axes.grid(True)
    axes.legend(fontsize='small')
    figure.tight_layout()
    figure.savefig(root / 'connected_initialization.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
