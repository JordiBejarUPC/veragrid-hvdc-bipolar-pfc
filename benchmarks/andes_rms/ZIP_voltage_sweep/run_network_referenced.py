"""Run IEEE14 ZIP with its voltage input reference explicitly assigned."""
from pathlib import Path
import shutil
import time

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from VeraGridEngine.IO.file_save import FileSave
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Templates.Rms.load_characteristics.load_zip_template import ZIPLoadBuild
import VeraGridEngine.api as gce
from benchmarks.dynamics_andes.fixtures import load_benchmark_grid
from benchmarks.dynamics_andes.RMS.rms_simulation import build_rms_options, engine_results_directory, run_power_flow_twice, run_veragrid_rms_benchmark
from benchmarks.dynamics_andes.small_signal.IEEE14.ieee14_dynamic_model import get_ieee14_andes_style_state_labels


def main() -> None:
    """Save, reopen, and run a ZIP network with a referenced voltage input.

    :return: None.
    """
    start: float = time.perf_counter()
    destination: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = load_benchmark_grid('IEEE14')
    load = grid.loads[0]
    load.rms_model = ZIPLoadBuild(grid.var_factory, Pl0=-load.P / grid.Sbase,
                                  Ql0=-load.Q / grid.Sbase).block
    # The initializer seeds bus inputs by their reference, which this template omits.
    load.rms_model.in_vars[0].ref = gce.VarPowerFlowReferenceType.Vm
    case_path: Path = destination / 'ieee14_zip_referenced.veragrid'
    logger = FileSave(circuit=grid, file_name=str(case_path)).save()
    assert not logger.has_errors()
    grid = gce.open_file(str(case_path))
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1e-14, max_iter=25,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=False, orthogonalize_controls=False,
        apply_temperature_correction=False,
        branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False,
        trust_radius=1.0, backtracking_parameter=0.05, use_stored_guess=True,
        initialize_angles=False, generate_report=False,
    )
    pf, _, _ = run_power_flow_twice(grid=grid, options=options)
    problem: RmsProblemDae = RmsProblemDae(
        grid=grid, options=build_rms_options(0.001, 1.0, 1e-6, 1000), pf_results=pf,
    )
    reopened_load = grid.loads[0]
    initial_voltage = next(variable for variable in reopened_load.rms_model.event_dict if variable.name == 'V0')
    captured_voltage: float = float(problem.event_params_init_dict[initial_voltage.uid])
    bus_index: int = grid.buses.index(reopened_load.bus)
    bus_voltage = reopened_load.bus.rms_model.external_mapping[gce.VarPowerFlowReferenceType.Vm]
    input_voltage = reopened_load.rms_model.in_vars[0]
    power_var = reopened_load.rms_model.external_mapping[gce.VarPowerFlowReferenceType.P]
    bus_uid_index: int = problem.uid2idx_vars[bus_voltage.uid]
    power_uid_index: int = problem.uid2idx_vars[power_var.uid]
    pd.DataFrame(dict(bus_index=[bus_index], solved_voltage=[abs(pf.voltage[bus_index])],
                      captured_voltage=[captured_voltage], initial_bus_voltage=[problem.get_x0()[bus_uid_index]],
                      initial_load_power=[problem.get_x0()[power_uid_index]],
                      input_compiler_binding=[problem._compiler_names_dict[input_voltage.uid]],
                      bus_compiler_binding=[problem._compiler_names_dict[bus_voltage.uid]])).to_csv(
        destination / 'capture.csv', index=False)
    pd.DataFrame(dict(parameter=list(variable.name for variable in reopened_load.rms_model.event_dict),
                      value=list(problem.event_params_init_dict[variable.uid]
                                 for variable in reopened_load.rms_model.event_dict))).to_csv(
        destination / 'initialized_parameters.csv', index=False,
    )
    timings: np.ndarray = run_veragrid_rms_benchmark(
        grid=grid, power_flow_options=options, system_name='IEEE14',
        scenario_name='event_zip_referenced', case_build_seconds=time.perf_counter() - start,
        workflow_start=start, canonical_state_labels=get_ieee14_andes_style_state_labels(),
        simulation_time=1.0, speed_perturbation_pu=0.0, event_time=0.2, event_state_step_pu=0.01,
    )
    source: Path = engine_results_directory('IEEE14', 'VeraGrid', 'event_zip_referenced')
    shutil.copytree(source, destination / 'VeraGrid_referenced', dirs_exist_ok=True)
    trajectory: pd.DataFrame = pd.read_csv(destination / 'VeraGrid_referenced' / 'algebraic_trajectory.csv')
    states: pd.DataFrame = pd.read_csv(destination / 'VeraGrid_referenced' / 'state_trajectory.csv')
    assert problem._compiler_names_dict[input_voltage.uid] == 'vrs[2]'
    assert states.columns[3] == 'e1q GENROU 1'
    # Evaluate the ZIP equations with the state actually selected by the compiler binding.
    compiled_input: np.ndarray = states.iloc[:, 3].to_numpy(dtype=float)
    voltage_ratio: np.ndarray = compiled_input / captured_voltage
    factor: np.ndarray = 0.1 * voltage_ratio ** 2 + 0.1 * voltage_ratio + 0.8
    predicted_p: np.ndarray = -0.217 * factor
    predicted_q: np.ndarray = -0.127 * factor
    assert np.allclose(trajectory['P_zip1'], predicted_p, rtol=0.0, atol=1e-10)
    assert np.allclose(trajectory['Q_zip1'], predicted_q, rtol=0.0, atol=1e-10)
    pd.DataFrame(dict(time_s=trajectory['time_s'], compiled_input=compiled_input,
                      predicted_p=predicted_p, observed_p=trajectory['P_zip1'],
                      predicted_q=predicted_q, observed_q=trajectory['Q_zip1'])).to_csv(
        destination / 'binding_reconstruction.csv', index=False,
    )
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(trajectory['time_s'], trajectory['P_zip1'], label='ZIP P')
    axes.plot(trajectory['time_s'], trajectory['Q_zip1'], label='ZIP Q')
    axes.axvline(0.2, color='black', linewidth=0.7, label='Generator speed step')
    axes.set(xlabel='Time (s)', ylabel='Load injection (pu)', title='Referenced ZIP network experiment')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'referenced_power.png', dpi=160)
    plt.close(figure)
    print('VeraGrid timings:', timings)


if __name__ == '__main__':
    main()
else:
    pass
