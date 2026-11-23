"""Check initialization with incompatible IEEEG1 shaft allocations."""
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
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Compare initialization when dispatch and shaft fractions disagree.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'kundur_ieeeg1_two_shaft_unequal.veragrid'))
    governor: Block = next(child for child in grid.generators[0].rms_model.children if any(
        variable.name == 'ValvePu_IEEEG1' for variable in child.state_vars))
    weights: tuple[float, ...] = (0.4, 0.4, 0.24, 0.24, 0.096, 0.096, 0.064, 0.064)
    for index, weight in enumerate(weights):
        parameter: Var = next(variable for variable in governor.event_dict if variable.name == f'K{index + 1}_IEEEG1')
        governor.event_dict[parameter] = grid.var_factory.add_const(weight)
    case: Path = root / 'kundur_ieeeg1_inconsistent_dispatch.veragrid'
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
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.01, 0.1, 1e-10, 1000),
                                           pf_results=power_flow)
    problem.set_events_group(RmsEventsGroup(name='Inconsistent shaft initialization'))
    problem.reset_boundary_update_state(0.0)
    governor = next(child for child in grid.generators[0].rms_model.children if any(
        variable.name == 'ValvePu_IEEEG1' for variable in child.state_vars))
    first: Var = next(variable for variable in governor.algebraic_vars if variable.name == 'Pm1Pu_IEEEG1')
    second: Var = next(variable for variable in governor.algebraic_vars if variable.name == 'Pm2Pu_IEEEG1')
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=0.1, h=0.01, max_iter=1000, tolerance=1e-10)
    times, values, initialized, converged = solver.simulate()
    assert initialized and converged
    trajectory: np.ndarray = np.asarray(values, dtype=float)
    first_power: float = float(trajectory[0, problem.uid2idx_vars[first.uid]])
    second_power: float = float(trajectory[0, problem.uid2idx_vars[second.uid]])
    first_machine: Block = next(child for child in grid.generators[0].rms_model.children if any(
        variable.name == 'omega' for variable in child.state_vars))
    second_machine: Block = next(child for child in grid.generators[1].rms_model.children if any(
        variable.name == 'omega' for variable in child.state_vars))
    speed1: Var = next(variable for variable in first_machine.state_vars if variable.name == 'omega')
    speed2: Var = next(variable for variable in second_machine.state_vars if variable.name == 'omega')
    speed1_values: np.ndarray = trajectory[:, problem.uid2idx_vars[speed1.uid]]
    speed2_values: np.ndarray = trajectory[:, problem.uid2idx_vars[speed2.uid]]
    assert np.max(np.abs(speed1_values - speed1_values[0])) > 1e-5
    assert np.max(np.abs(speed2_values - speed2_values[0])) > 1e-5
    pd.DataFrame(dict(time_s=np.asarray(times, dtype=float), generator_1_speed=speed1_values,
                      generator_2_speed=speed2_values,
                      shaft_1_output=trajectory[:, problem.uid2idx_vars[first.uid]],
                      shaft_2_output=trajectory[:, problem.uid2idx_vars[second.uid]])).to_csv(
        root / 'inconsistent_dispatch_trajectory.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(times, speed1_values, label='Generator 1 speed')
    axes.plot(times, speed2_values, label='Generator 2 speed')
    axes.set(xlabel='Time (s)', ylabel='Speed (pu)', title='IEEEG1 inconsistent shaft allocation')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'inconsistent_dispatch_trajectory.png', dpi=160)
    plt.close(figure)
    # Save the input before setup changes the ANDES parameter bases.
    system: Any = andes.load(str(root / 'andes_ieeeg1_two_shaft_unequal.json'),
                             default_config=True, setup=False, autogen_stale=False)
    model: Any = system.IEEEG1
    model.K1.v[0], model.K2.v[0], model.K3.v[0], model.K4.v[0] = weights[:4]
    model.K5.v[0], model.K6.v[0], model.K7.v[0], model.K8.v[0] = weights[4:]
    andes.io.json.write(system, str(root / 'andes_ieeeg1_inconsistent_dispatch.json'), overwrite=True)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    andes_initialized: bool = bool(system.TDS.test_ok)
    assert not andes_initialized
    assert np.isclose(model.tm0.v[0], 8.4) and np.isclose(model.tm02.v[0], 5.6)
    pd.DataFrame(dict(engine=['VeraGrid', 'ANDES'], initialized=[initialized, andes_initialized],
                      veragrid_converged=[converged, False], dispatch_first=[8.4, float(model.tm0.v[0])],
                      dispatch_second=[5.6, float(model.tm02.v[0])],
                      output_first=[first_power, float(model.PHP.v[0])],
                      output_second=[second_power, float(model.PLP.v[0])])).to_csv(
        root / 'inconsistent_dispatch_status.csv', index=False)
    print('VeraGrid initialized:', initialized, 'converged:', converged,
          'initial shaft outputs:', first_power, second_power, 'samples:', len(times))
    print('ANDES initialized:', andes_initialized, 'shaft outputs:', model.PHP.v[0], model.PLP.v[0])


if __name__ == '__main__':
    main()
else:
    pass
