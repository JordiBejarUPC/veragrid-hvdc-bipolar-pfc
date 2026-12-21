"""Check the ESD1 power and capacity mapping in a compiled IEEE14 network."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Templates.Rms.battery_energy_storage.esd1_rms_template import get_esd1_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model
from VeraGridEngine.enumerations import VarPowerFlowReferenceType
import VeraGridEngine.api as gce

sys.path.insert(0, '/home/santi/Git/eRoots/VeraGrid')
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, run_power_flow_twice


def main(power_mw: float, aligned_bus: bool) -> None:
    """Save, reopen and inspect an initialized compiled battery network.

    :param power_mw: Positive discharge or negative charge dispatch.
    :param aligned_bus: Place the battery on the ANDES battery bus with its voltage setpoint.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root.parent / 'IEEE14/ieee14.veragrid'))
    battery: gce.Battery = gce.Battery(name='ESD1 audit battery', P=power_mw, Snom=100.0, Enom=100.0,
                                       vset=1.01 if aligned_bus else 1.0,
                                       charge_efficiency=0.9, discharge_efficiency=0.9,
                                       min_soc=0.1, max_soc=0.9, soc=0.5)
    grid.add_battery(bus=grid.buses[3] if aligned_bus else grid.buses[1], api_obj=battery)
    model: Block = get_esd1_rms_template(grid.var_factory).block
    set_rms_model(device=battery, model=model, var_factory=grid.var_factory)
    suffix: str = '' if power_mw > 0.0 else '_charge'
    if aligned_bus:
        suffix = suffix + '_bus4'
    else:
        pass
    case: Path = root / f'ieee14_esd1{suffix}.veragrid'
    logger = FileSave(circuit=grid, file_name=str(case)).save()
    assert not logger.has_errors()
    grid = gce.open_file(str(case))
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
    problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.001, 1.0, 1e-6, 1000), pf_results=pf)
    problem.set_events_group(RmsEventsGroup(name='ESD1 initial mapping'))
    problem.reset_boundary_update_state(0.0)
    battery = grid.batteries[-1]
    block: Block = next(child for child in battery.rms_model.get_all_blocks() if any(var.name == 'Soc' for var in child.state_vars))
    soc: Var = next(var for var in block.state_vars if var.name == 'Soc')
    active_current: Var = next(var for var in block.state_vars if var.name == 'Ipout_y')
    reactive_current: Var = next(var for var in block.state_vars if var.name == 'Iqout_y')
    power: Var = battery.rms_model.external_mapping[VarPowerFlowReferenceType.P]
    voltage: Var = battery.rms_model.external_mapping[VarPowerFlowReferenceType.Vm]
    reactive_power: Var = battery.rms_model.external_mapping[VarPowerFlowReferenceType.Q]
    capacity: Var = next(var for var in block.parameters if var.name == 'ecap_h')
    state_index: int = next(index for index, var in enumerate(problem.state_vars) if var.uid == soc.uid)
    active_index: int = next(index for index, var in enumerate(problem.state_vars) if var.uid == active_current.uid)
    reactive_index: int = next(index for index, var in enumerate(problem.state_vars) if var.uid == reactive_current.uid)
    state: np.ndarray = problem.get_x0()
    derivatives: np.ndarray = problem.rhs_state(state, problem.get_dx0())
    power_pu: float = float(state[problem.uid2idx_vars[power.uid]])
    capacity_index: int = problem._uid2idx_params[capacity.uid]
    capacity_mwh: float = float(problem._constant_params[capacity_index])
    rate: float = float(derivatives[state_index])
    expected: float = (-power_pu / 0.9 if power_pu >= 0.0 else -power_pu * 0.9) / (capacity_mwh * 3600.0)
    assert np.isclose(power_pu, power_mw / grid.Sbase, atol=1e-8)
    assert np.isclose(capacity_mwh, 100.0, atol=1e-12)
    assert np.isclose(rate, expected, atol=1e-12)
    pd.DataFrame(dict(system_base_mva=[grid.Sbase], battery_power_mw=[battery.P], compiled_power_pu=[power_pu],
                      compiled_capacity_mwh=[capacity_mwh], compiled_soc_rate=[rate],
                      andes_form_soc_rate=[expected * grid.Sbase])).to_csv(
        root / f'network_initial_mapping{suffix}.csv', index=False)
    # Compare the coupled trajectory with the same physical power in the ANDES energy formula.
    solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=problem, t0=0.0, t_end=2.0, h=0.01, max_iter=1000, tolerance=1e-12)
    times, trajectory, well_initialized, converged = solver.simulate()
    assert well_initialized and converged
    time_values: np.ndarray = np.asarray(times, dtype=float)
    values: np.ndarray = np.asarray(trajectory, dtype=float)
    soc_values: np.ndarray = values[:, state_index]
    power_values: np.ndarray = values[:, problem.uid2idx_vars[power.uid]]
    expected_rates: np.ndarray = np.where(power_values[1:] >= 0.0, -power_values[1:] / 0.9,
                                          -power_values[1:] * 0.9) / (capacity_mwh * 3600.0)
    expected_increments: np.ndarray = expected_rates * np.diff(time_values)
    assert np.allclose(np.diff(soc_values), expected_increments, atol=1e-10, rtol=0.0)
    andes_soc: np.ndarray = np.empty_like(soc_values)
    andes_soc[0] = soc_values[0]
    andes_soc[1:] = andes_soc[0] + np.cumsum(expected_increments * grid.Sbase)
    # Repeat from a fresh problem to measure whether the small SOC increments meet tolerance.
    coarse_problem: RmsProblemDae = RmsProblemDae(grid=grid, options=build_rms_options(0.001, 1.0, 1e-6, 1000), pf_results=pf)
    assert next(index for index, var in enumerate(coarse_problem.state_vars) if var.uid == soc.uid) == state_index
    coarse_problem.set_events_group(RmsEventsGroup(name='ESD1 coarse tolerance'))
    coarse_problem.reset_boundary_update_state(0.0)
    coarse_solver: BackEulerImplicitIntegration = BackEulerImplicitIntegration(
        problem=coarse_problem, t0=0.0, t_end=2.0, h=0.01, max_iter=1000, tolerance=1e-8)
    coarse_times, coarse_values, coarse_initialized, coarse_converged = coarse_solver.simulate()
    assert coarse_initialized and coarse_converged
    assert np.allclose(np.asarray(coarse_times, dtype=float), time_values, atol=1e-12, rtol=0.0)
    coarse_soc: np.ndarray = np.asarray(coarse_values, dtype=float)[:, state_index]
    assert np.max(np.abs(coarse_soc - coarse_soc[0])) < 1e-12
    pd.DataFrame(dict(time_s=time_values, battery_power_pu=power_values,
                      battery_voltage_pu=values[:, problem.uid2idx_vars[voltage.uid]],
                      battery_reactive_power_pu=values[:, problem.uid2idx_vars[reactive_power.uid]], veragrid_soc=soc_values,
                      veragrid_ip=values[:, active_index], veragrid_iq=values[:, reactive_index],
                      veragrid_soc_tolerance_1e8=coarse_soc, andes_form_soc=andes_soc)).to_csv(
        root / f'network_soc_trajectory{suffix}.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(time_values, soc_values, label='VeraGrid coupled SOC')
    axes.plot(time_values, coarse_soc, label='VeraGrid with tolerance 1e-8', linestyle=':')
    axes.plot(time_values, andes_soc, label='ANDES-form energy balance, same power')
    axes.set(xlabel='Time (s)', ylabel='SOC (pu)', title='ESD1 network energy')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / f'network_soc_trajectory{suffix}.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main(10.0, False)
    main(-10.0, False)
    main(10.0, True)
    main(-10.0, True)
else:
    pass
