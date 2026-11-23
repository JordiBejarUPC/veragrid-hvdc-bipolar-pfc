"""Compare ESD1 current responses to a matched active-power command step."""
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
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.enumerations import VarPowerFlowReferenceType
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.RMS.generate_andes_rms_results import configure_andes_system, disable_andes_case_events
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main() -> None:
    """Apply a 0.05 pu active-command step at 0.2 s in both systems.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'ieee14_esd1_bus4.veragrid'))
    battery: gce.Battery = grid.batteries[-1]
    block: Block = next(child for child in battery.rms_model.get_all_blocks() if any(var.name == 'Soc' for var in child.state_vars))
    command: Var = next(var for var in block.event_dict if var.name == 'pext0')
    group: RmsEventsGroup = RmsEventsGroup(name='ESD1 active step')
    grid.add_rms_events_group(group)
    grid.add_rms_event(RmsEvent(device=battery, parameter=command, time=0.2, value=0.05, group=group))
    case: Path = root / 'ieee14_esd1_power_step.veragrid'
    logger = FileSave(circuit=grid, file_name=str(case)).save()
    assert not logger.has_errors()
    grid = gce.open_file(str(case))
    battery = grid.batteries[-1]
    block = next(child for child in battery.rms_model.get_all_blocks() if any(var.name == 'Soc' for var in child.state_vars))
    group = grid.rms_events_groups[-1]
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-14, max_iter=25,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=False, orthogonalize_controls=False,
        apply_temperature_correction=False, branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=True, initialize_angles=False, generate_report=False,
    )
    pf, _, _ = run_power_flow_twice(grid=grid, options=options)
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.01, 2.0, 1e-12, 1000), pf_results=pf)
    problem.set_events_group(group)
    problem.reset_boundary_update_state(0.0)
    active: Var = next(var for var in block.state_vars if var.name == 'Ipout_y')
    soc: Var = next(var for var in block.state_vars if var.name == 'Soc')
    power: Var = battery.rms_model.external_mapping[VarPowerFlowReferenceType.P]
    voltage: Var = battery.rms_model.external_mapping[VarPowerFlowReferenceType.Vm]
    active_index: int = problem.uid2idx_vars[active.uid]
    soc_index: int = problem.uid2idx_vars[soc.uid]
    power_index: int = problem.uid2idx_vars[power.uid]
    voltage_index: int = problem.uid2idx_vars[voltage.uid]
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=2.0, h=0.01, max_iter=1000, tolerance=1e-12)
    grid_time, grid_values, initialized, converged = solver.simulate()
    assert initialized and converged
    grid_time = np.asarray(grid_time, dtype=float)
    grid_values = np.asarray(grid_values, dtype=float)
    system: Any = andes.load(str(root / 'andes_esd1_10mw_qmatched.json'), default_config=True,
                             setup=False, autogen_stale=False)
    configure_andes_system(system, 'IEEE14', 0.01, 2.0, 1e-10, 1000)
    disable_andes_case_events(system, 2.0)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.ESD1
    system.TDS.config.tf = 0.2
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    model.Pext0.v[:] = 0.05
    system.TDS.config.tf = 2.0
    assert bool(system.TDS.run(no_summary=True)) and bool(system.TDS.converged)
    times: np.ndarray = np.asarray(system.dae.ts.t, dtype=float)
    andes_states: np.ndarray = np.asarray(system.dae.ts.x, dtype=float)
    andes_algebraics: np.ndarray = np.asarray(system.dae.ts.y, dtype=float)
    andes_ip: np.ndarray = andes_states[:, int(model.Ipout_y.a[0])]
    andes_soc: np.ndarray = andes_states[:, int(model.pIG_y.a[0])]
    andes_power: np.ndarray = andes_algebraics[:, int(model.v.a[0])] * andes_ip
    indices: np.ndarray = np.minimum(np.searchsorted(grid_time, times), len(grid_time) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    indices = np.where(np.abs(grid_time[previous] - times) < np.abs(grid_time[indices] - times), previous, indices)
    assert np.max(np.abs(grid_time[indices] - times)) < 1e-9
    keep: np.ndarray = ~np.isclose(times, 0.2, atol=1e-9, rtol=0.0)
    assert np.max(andes_power[times > 0.5]) > 0.14
    assert np.max(grid_values[grid_time > 0.5, power_index]) > 0.14
    difference: np.ndarray = grid_values[indices, active_index] - andes_ip
    pd.DataFrame(dict(time_s=times, andes_ip=andes_ip, veragrid_ip=grid_values[indices, active_index],
                      andes_voltage=andes_algebraics[:, int(model.v.a[0])],
                      veragrid_voltage=grid_values[indices, voltage_index],
                      andes_power=andes_power, veragrid_power=grid_values[indices, power_index],
                      andes_soc=andes_soc, veragrid_soc=grid_values[indices, soc_index])).to_csv(
        root / 'power_step_trajectory.csv', index=False)
    power_difference: np.ndarray = grid_values[indices, power_index] - andes_power
    voltage_difference: np.ndarray = grid_values[indices, voltage_index] - andes_algebraics[:, int(model.v.a[0])]
    pd.DataFrame(dict(compared_samples=[int(keep.sum())], max_active_current_error=[float(np.max(np.abs(difference[keep])))],
                      max_power_error=[float(np.max(np.abs(power_difference[keep])))],
                      max_voltage_error=[float(np.max(np.abs(voltage_difference[keep])))],
                      excluded_event_time_s=[0.2], active_command_step_pu=[0.05])).to_csv(
        root / 'power_step_summary.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(times, andes_ip, label='ANDES active current')
    axes[0].plot(times, grid_values[indices, active_index], linestyle='--', label='VeraGrid active current')
    axes[1].plot(times, difference, label='VeraGrid − ANDES')
    axes[0].set(ylabel='Active current (pu)', title='ESD1 active-command step')
    axes[1].set(xlabel='Time (s)', ylabel='Current difference (pu)')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(root / 'power_step_trajectory.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
