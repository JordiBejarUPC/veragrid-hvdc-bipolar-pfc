"""Attach the IEESGO model to a saved Kundur GENCLS machine."""
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Templates.Rms.governors.ieesgo import SteamGovernorParameters, build_ieesgo_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
import VeraGridEngine.api as gce

sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Save and reopen the coupled fixture and compile its RMS equations.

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
    settings: SteamGovernorParameters = SteamGovernorParameters(
        t1=0.01, t2=0.1, t3=0.2, t4=0.3, t5=1.0, t6=0.5,
        gain=20.0, reheat_fraction=0.6, low_pressure_fraction=0.5,
        power_min=0.0, power_max=18.0)
    governor: Block = build_ieesgo_template(grid.var_factory, parameters=settings).block
    speed: Var = next(variable for variable in machine.state_vars if variable.name == 'omega')
    reference: Var = grid.var_factory.add_var('IEESGO_pref_hold')
    # ANDES converts the 900 MVA governor's 2 pu upper limit to 18 pu on
    # the 100 MVA network base; its initialized reference is 7 pu.
    machine.event_dict[reference] = grid.var_factory.add_const(7.0)
    grid.var_factory.add_connection(torque, governor.out_vars[0])
    grid.var_factory.add_connection(governor.in_vars[0], speed)
    grid.var_factory.add_connection(governor.in_vars[1], reference)
    generator.rms_model.children.append(governor)
    case: Path = root / 'kundur_ieesgo.veragrid'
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
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.001, 1.0, 1e-8, 1000),
                                           pf_results=power_flow)
    problem.set_events_group(RmsEventsGroup(name='IEESGO initialization'))
    problem.reset_boundary_update_state(0.0)
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=0.1, h=0.01, max_iter=1000, tolerance=1e-8)
    times, values, initialized, converged = solver.simulate()
    print('initialized', initialized, 'converged', converged, 'samples', len(times))
    assert initialized and converged
    selected: np.ndarray = np.asarray(values, dtype=float)
    indices: list[int] = list(index for index, variable in enumerate(problem.state_vars)
                              if variable.name.endswith('_IEESGO'))
    names: list[str] = list(problem.state_vars[index].name for index in indices)
    assert len(indices) == 5
    assert np.allclose(selected[0, indices], [0.0, 0.0, 7.0, 4.2, 2.1], atol=1e-7)
    assert np.max(np.abs(selected[:, indices] - selected[0, indices])) < 1e-7
    frame: pd.DataFrame = pd.DataFrame(selected[:, indices], columns=names)
    frame.insert(0, 'time_s', np.asarray(times, dtype=float))
    frame.to_csv(root / 'connected_initial_trajectory.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    for name in names:
        axes.plot(frame['time_s'], frame[name], label=name.split('_')[0])
    axes.set(xlabel='Time (s)', ylabel='State (pu)', title='Kundur IEESGO initial equilibrium')
    axes.grid(True)
    axes.legend(fontsize='small')
    figure.tight_layout()
    figure.savefig(root / 'connected_initial_trajectory.png', dpi=160)
    plt.close(figure)
    for index, variable in enumerate(problem.state_vars):
        print(variable.name, values[0][index], values[-1][index])


if __name__ == '__main__':
    main()
else:
    pass
