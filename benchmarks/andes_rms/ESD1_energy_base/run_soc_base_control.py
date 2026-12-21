"""Test a system-base SOC multiplier in separate ESD1 benchmark fixtures."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
import VeraGridEngine.api as gce

sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main(charging: bool, time_factor: float) -> None:
    """Compare a modified SOC equation with the saved ANDES trajectory.

    :param charging: Use the matched -10 MW charging case.
    :param time_factor: ANDES SOC integrator time coefficient.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    suffix: str = '_charge' if charging else ''
    factor_suffix: str = '' if time_factor == 1.0 else f'_tf{time_factor:g}'
    grid: gce.MultiCircuit = gce.open_file(str(root / f'ieee14_esd1{suffix}_bus4.veragrid'))
    battery: gce.Battery = grid.batteries[-1]
    block: Block = next(child for child in battery.rms_model.get_all_blocks() if any(
        variable.name == 'Soc' for variable in child.state_vars))
    soc_index: int = next(index for index, variable in enumerate(block.state_vars) if variable.name == 'Soc')
    # Change only this fixture's SOC derivative, leaving the production template intact.
    block.state_eqs[soc_index] = grid.Sbase / time_factor * block.state_eqs[soc_index]
    case: Path = root / f'ieee14_esd1{suffix}_soc_base_control{factor_suffix}.veragrid'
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
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.01, 2.0, 1e-12, 1000),
                                           pf_results=power_flow)
    problem.set_events_group(RmsEventsGroup(name='ESD1 SOC base control'))
    problem.reset_boundary_update_state(0.0)
    battery = grid.batteries[-1]
    block = next(child for child in battery.rms_model.get_all_blocks() if any(
        variable.name == 'Soc' for variable in child.state_vars))
    variables: list[Var] = list(next(variable for variable in block.state_vars if variable.name == name)
                                for name in ('Ipout_y', 'Iqout_y', 'Soc'))
    indices: list[int] = list(problem.uid2idx_vars[variable.uid] for variable in variables)
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=2.0, h=0.01, max_iter=1000, tolerance=1e-12)
    times, values, initialized, converged = solver.simulate()
    assert initialized and converged
    times = np.asarray(times, dtype=float)
    values = np.asarray(values, dtype=float)
    if time_factor == 1.0:
        reference: pd.DataFrame = pd.read_csv(root / f'paired_network_soc{suffix}_qmatched.csv')
        andes_time: np.ndarray = reference['time_s'].to_numpy(dtype=float)
        andes_values: np.ndarray = reference[['andes_ip', 'andes_iq', 'andes_soc']].to_numpy(dtype=float)
    else:
        system: Any = andes.load(str(root / f'andes_esd1_10mw{suffix}_qmatched.json'),
                                 default_config=True, setup=False, autogen_stale=False)
        system.ESD1.Tf.v[0] = time_factor
        andes.io.json.write(system, str(root / f'andes_esd1{suffix}_qmatched{factor_suffix}.json'), overwrite=True)
        configure_andes_system(system, 'IEEE14', 0.01, 2.0, 1e-10, 1000)
        disable_andes_case_events(system, 2.0)
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        assert bool(system.TDS.test_ok)
        model: Any = system.ESD1
        assert set(model.states) == {'Ipout_y', 'Iqout_y', 'pIG_y'}
        assert np.isclose(model.pIG_y.t_const.v[0], time_factor)
        assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
        andes_time = np.asarray(system.dae.ts.t, dtype=float)
        andes_states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
        andes_variables: list[Any] = [model.Ipout_y, model.Iqout_y, model.pIG_y]
        andes_values = np.column_stack([andes_states[:, int(variable.a[0])] for variable in andes_variables])
    indices_time: np.ndarray = np.minimum(np.searchsorted(times, andes_time), len(times) - 1)
    previous: np.ndarray = np.maximum(indices_time - 1, 0)
    indices_time = np.where(np.abs(times[previous] - andes_time) < np.abs(times[indices_time] - andes_time),
                            previous, indices_time)
    assert np.max(np.abs(times[indices_time] - andes_time)) < 1e-9
    vera_values: np.ndarray = values[indices_time][:, indices]
    errors: np.ndarray = np.max(np.abs(andes_values - vera_values), axis=0)
    assert np.max(errors) < 1e-8
    frame: pd.DataFrame = pd.DataFrame(dict(time_s=andes_time))
    for index, name in enumerate(('ip', 'iq', 'soc')):
        frame[f'andes_{name}'] = andes_values[:, index]
        frame[f'veragrid_{name}'] = vera_values[:, index]
    frame.to_csv(root / f'soc_base_control{suffix}{factor_suffix}_trajectory.csv', index=False)
    pd.DataFrame(dict(andes_state=['Ipout_y', 'Iqout_y', 'pIG_y'], veragrid_state=['Ipout_y', 'Iqout_y', 'Soc'],
                      max_abs_error=errors)).to_csv(root / f'soc_base_control{suffix}{factor_suffix}_metrics.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(andes_time, andes_values[:, 2], label='ANDES SOC')
    axes.plot(andes_time, vera_values[:, 2], linestyle='--', label='VeraGrid SOC with base/Tf multiplier')
    axes.set(xlabel='Time (s)', ylabel='SOC (pu)', title=f'ESD1 SOC control{suffix}, Tf={time_factor:g}')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / f'soc_base_control{suffix}{factor_suffix}_trajectory.png', dpi=160)
    plt.close(figure)
    print(suffix, 'Tf', time_factor, 'maximum state errors:', list(float(value) for value in errors))


if __name__ == '__main__':
    main(False, 1.0)
    main(True, 1.0)
    main(False, 2.0)
    main(True, 2.0)
else:
    pass
