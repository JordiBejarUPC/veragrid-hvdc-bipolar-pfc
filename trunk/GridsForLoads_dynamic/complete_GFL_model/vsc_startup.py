# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Case 1: energise a dead 33 kV island with the RES/VSC.

The case uses the complete physical benchmark topology so every transformer
shunt and open-breaker snubber remains owned by its real device. Devices that
are not switched in during Case 1 are initialized in a dormant state.
It writes ``results/vsc_startup/vsc_startup.veragrid``, simulates only
``EG_01_vsc_startup`` and writes representative numerical results and plots.
"""

import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.emt_event import EmtEvent
from VeraGridEngine.Devices.Events.emt_events_group import EmtEventsGroup
from VeraGridEngine.Devices.Parents.editable_device import EditableDevice
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.EMT.solvers.solver_AD import JitAdSolver
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Utils.Symbolic.block import Block, build_name_to_var_lookup
from VeraGridEngine.Utils.Symbolic.diagnostic import NewtonDiagnosticsConfig
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.enumerations import (
    DynamicEventTransitionType,
    DynamicIntegrationMethod,
    EmtInitializationMethod,
    EmtSolverTypes,
)
from trunk.GridsForLoads_dynamic.complete_GFL_model.complete_GFL_model_script import (
    build_static_network,
    run_initialization_power_flow,
)


def get_model_variable(model: Block, variable_name: str) -> Var:
    """Return a symbolic model variable identified by its exact name.

    :param model: Root block in which the variable is searched.
    :param variable_name: Exact symbolic variable name.
    :return: Matching symbolic variable.
    """
    variables_by_name: dict[str, Var] = build_name_to_var_lookup(model)
    variable: Var | None = variables_by_name.get(variable_name, None)
    if variable is not None:
        return variable
    else:
        raise KeyError("Variable '" + variable_name + "' is not present in model '" + model.name + "'.")


def configure_case1_inactive_devices(models: list[Block]) -> None:
    """Make disconnected devices electrically dormant during Case 1.

    Case 1 never closes the transformer or load breakers. Their physical
    snubbers and stored transformer flux must remain in the network, while
    disconnected controlled converters must not create autonomous commands.

    :param models: EMT models returned by the complete benchmark builder.
    :return: None.
    """
    gfm_load_model: Block = models[8]

    # S3 remains open in this experiment. Its snubber current is physical, but
    # the disconnected GFM load must not generate a voltage reference or draw
    # its minimum DC-side power before its own benchmark event.
    gfm_load_model.set_parameter_in_model("v_q_ref_GFM_virtual_admittance", 0.0)
    gfm_load_model.set_parameter_in_model("v_d_ref_GFM_virtual_admittance", 0.0)
    gfm_load_model.set_parameter_in_model("power_command_GFM_dc_load_control", 0.0)
    gfm_load_model.set_parameter_in_model("power_minimum_GFM_dc_load_control", 0.0)
    gfm_load_model.set_parameter_in_model("power_ramp_GFM_dc_load_control", 0.0)


def build_event_group(grid: gce.MultiCircuit, res_device: EditableDevice,
                      res_model: Block) -> EmtEventsGroup:
    """Create the sole Case-1 voltage-reference ramp event group.

    :param grid: Complete benchmark circuit configured for Case 1.
    :param res_device: Static RES generator associated with the EMT model.
    :param res_model: Complete RES converter EMT block.
    :return: ``EG_01_vsc_startup`` containing one ramp event.
    """
    event_group: EmtEventsGroup = EmtEventsGroup(name="EG_01_vsc_startup")
    grid.add_emt_events_group(event_group)
    ramp_start_time: float = 1.0e-5
    ramp_duration: float = 1.5
    voltage_ramp: EmtEvent = EmtEvent(
        name="Ramp RES voltage reference from zero to nominal",
        device=res_device,
        parameter=get_model_variable(res_model, "v_q_ref_RES_virtual_admittance"),
        time=ramp_start_time,
        end_time=ramp_start_time + ramp_duration,
        value=np.sqrt(2.0),
        group=event_group,
        force_step_alignment=True,
        transition_type=DynamicEventTransitionType.Ramp,
    )
    grid.add_emt_event(voltage_ramp)
    return event_group


def get_result_series(problem: EmtProblemDae, values: np.ndarray, variable: Var) -> np.ndarray:
    """Extract one retained EMT result by symbolic variable identity.

    :param problem: Compiled EMT problem.
    :param values: Solver state and algebraic result matrix.
    :param variable: Symbolic variable to extract.
    :return: One-dimensional result series.
    """
    candidate_variable: Var
    for candidate_variable in problem.get_state_vars():
        if candidate_variable.uid == variable.uid:
            return values[:, problem.get_var_idx(candidate_variable)]
        else:
            pass
    for candidate_variable in problem.get_algebraic_vars():
        if candidate_variable.uid == variable.uid:
            return values[:, problem.get_var_idx(candidate_variable)]
        else:
            pass
    raise KeyError("EMT result variable was not retained: " + variable.name)


def collect_signals(problem: EmtProblemDae, state_values: np.ndarray,
                    res_model: Block) -> list[tuple[str, str, np.ndarray]]:
    """Collect the physical and controller signals used by Case-1 plots.

    :param problem: Compiled EMT problem.
    :param state_values: Solver state and algebraic result matrix.
    :param res_model: Complete RES converter EMT block.
    :return: Signal-name, unit and numerical-series tuples.
    """
    signals: list[tuple[str, str, np.ndarray]] = list()
    res_plant: Block = res_model.children[0]
    res_measurement: Block = res_model.children[3]
    res_transition: Block = res_model.children[6]
    phase_voltage_base_v: float = 33000.0 / np.sqrt(3.0)
    current_base_a: float = 4.0e6 / (3.0 * phase_voltage_base_v)
    phase_names: list[str] = list(["a", "b", "c"])
    phase_index: int
    for phase_index in range(3):
        signals.append((
            "pcc_voltage_" + phase_names[phase_index],
            "V",
            get_result_series(problem, state_values, res_plant.in_vars[phase_index])
            * phase_voltage_base_v,
        ))
        signals.append((
            "res_current_" + phase_names[phase_index],
            "A",
            get_result_series(problem, state_values, res_plant.out_vars[phase_index])
            * current_base_a,
        ))

    signals.append(("res_p", "pu", get_result_series(problem, state_values, res_plant.out_vars[3])))
    signals.append(("res_q", "pu", get_result_series(problem, state_values, res_plant.out_vars[4])))
    signals.append(("res_v_q", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[0])))
    signals.append(("res_v_d", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[1])))
    signals.append(("res_i_q", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[2])))
    signals.append(("res_i_d", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[3])))
    signals.append(("res_angle", "rad", get_result_series(problem, state_values, res_transition.out_vars[0])))
    signals.append((
        "res_frequency",
        "Hz",
        get_result_series(problem, state_values, res_transition.out_vars[1]) / (2.0 * np.pi),
    ))
    return signals


def find_signal(signals: list[tuple[str, str, np.ndarray]], signal_name: str) -> np.ndarray:
    """Return a collected result series by its exported name.

    :param signals: Collected Case-1 signals.
    :param signal_name: Exported signal name.
    :return: Matching result series.
    """
    name: str
    unit: str
    series: np.ndarray
    for name, unit, series in signals:
        if name == signal_name:
            return series
        else:
            pass
    raise KeyError("Result signal was not collected: " + signal_name)


def save_results(output_folder: Path, time_values: np.ndarray,
                 state_values: np.ndarray, derivative_values: np.ndarray,
                 signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Save raw solver arrays and a comparison-ready signal CSV file.

    :param output_folder: Deterministic Case-1 output directory.
    :param time_values: EMT sample times in seconds.
    :param state_values: Raw solver state and algebraic values.
    :param derivative_values: Raw solver derivative values.
    :param signals: Named physical and controller signals.
    :return: None.
    """
    output_folder.mkdir(parents=True, exist_ok=True)
    np.save(output_folder / "time.npy", time_values)
    np.save(output_folder / "state_values.npy", state_values)
    np.save(output_folder / "derivative_values.npy", derivative_values)

    csv_folder: Path = output_folder / "csv"
    csv_folder.mkdir(parents=True, exist_ok=True)
    csv_path: Path = csv_folder / "signals.csv"
    headers: list[str] = list(["time_s"])
    columns: list[np.ndarray] = list([time_values])
    signal_name: str
    unit: str
    series: np.ndarray
    for signal_name, unit, series in signals:
        headers.append(signal_name + " [" + unit + "]")
        columns.append(series)
    values: np.ndarray = np.column_stack(columns)
    with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer: csv.writer = csv.writer(csv_file)
        writer.writerow(headers)
        writer.writerows(values)


def plot_results(output_folder: Path, time_values: np.ndarray,
                 signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Write the representative Case-1 voltage, dq, frequency and power plots.

    :param output_folder: Deterministic Case-1 output directory.
    :param time_values: EMT sample times in seconds.
    :param signals: Named physical and controller signals.
    :return: None.
    """
    plot_folder: Path = output_folder / "plots"
    plot_folder.mkdir(parents=True, exist_ok=True)

    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(2, 2, figsize=(13.0, 8.0), sharex=True)
    voltage_axis: Axes = axes[0, 0]
    dq_voltage_axis: Axes = axes[0, 1]
    current_axis: Axes = axes[1, 0]
    power_axis: Axes = axes[1, 1]

    phase_name: str
    for phase_name in list(["a", "b", "c"]):
        voltage_axis.plot(time_values, find_signal(signals, "pcc_voltage_" + phase_name), label=phase_name.upper())
    dq_voltage_axis.plot(time_values, find_signal(signals, "res_v_q"), label="v_q")
    dq_voltage_axis.plot(time_values, find_signal(signals, "res_v_d"), label="v_d")
    current_axis.plot(time_values, find_signal(signals, "res_i_q"), label="i_q")
    current_axis.plot(time_values, find_signal(signals, "res_i_d"), label="i_d")
    power_axis.plot(time_values, find_signal(signals, "res_p"), label="P")
    power_axis.plot(time_values, find_signal(signals, "res_q"), label="Q")

    axis: Axes
    for axis in list([voltage_axis, dq_voltage_axis, current_axis, power_axis]):
        axis.axvline(1.0e-5, color="black", linestyle="--", linewidth=0.8)
        axis.axvline(1.50001, color="black", linestyle=":", linewidth=0.8)
        axis.grid(True)
        axis.legend()
        axis.set_xlabel("Time [s]")
    voltage_axis.set_ylabel("PCC phase voltage [V]")
    dq_voltage_axis.set_ylabel("RES dq voltage [pu peak]")
    current_axis.set_ylabel("RES dq current [pu peak]")
    power_axis.set_ylabel("RES power [pu]")
    figure.suptitle("Case 1 - RES/VSC dead-island startup")
    figure.tight_layout()
    figure.savefig(plot_folder / "case_01_vsc_startup_overview.png", dpi=160)
    plt.close(figure)

    frequency_figure: Figure
    frequency_axis: Axes
    frequency_figure, frequency_axis = plt.subplots(figsize=(10.0, 4.0))
    frequency_axis.plot(time_values, find_signal(signals, "res_frequency"), label="RES frequency")
    frequency_axis.set_xlabel("Time [s]")
    frequency_axis.set_ylabel("Frequency [Hz]")
    frequency_axis.set_title("Case 1 - RES frequency")
    frequency_axis.grid(True)
    frequency_axis.legend()
    frequency_figure.tight_layout()
    frequency_figure.savefig(plot_folder / "case_01_res_frequency.png", dpi=160)
    plt.close(frequency_figure)


def main() -> None:
    """Build, save, simulate and plot the standalone Case-1 benchmark.

    :return: None.
    """
    time_step: float = 1.0e-5
    stop_time: float = 2.0
    output_folder: Path = Path(__file__).resolve().parent / "results" / "vsc_startup"
    output_folder.mkdir(parents=True, exist_ok=True)

    # Preserve the complete physical topology because the three open load
    # breakers contribute the real snubber currents measured by Simulink.
    grid: gce.MultiCircuit
    devices: list[EditableDevice]
    models: list[Block]
    _grid_source_angle: Var
    black_start_switches: list[gce.Switch]
    grid, devices, models, _grid_source_angle, black_start_switches = build_static_network()

    # Case 1 does not energize the transformer or downstream loads. Remove
    # autonomous initial energy from those isolated models while preserving
    # their real devices and all open-breaker conductances.
    configure_case1_inactive_devices(models)
    power_flow_results: PowerFlowResults = run_initialization_power_flow(
        grid=grid,
        black_start_switches=black_start_switches,
    )
    # The common builder documents index 6 as the RES device/model pair.
    res_device_index: int = 6
    event_group: EmtEventsGroup = build_event_group(
        grid=grid,
        res_device=devices[res_device_index],
        res_model=models[res_device_index],
    )

    model_path: Path = output_folder / "vsc_startup.veragrid"
    gce.save_file(grid=grid, filename=str(model_path))
    print("Saved physical Case-1 model: " + str(model_path))

    emt_options: EmtOptions = EmtOptions(
        time_step=time_step,
        simulation_time=stop_time,
        tolerance=1.0e-7,
        solver_type=EmtSolverTypes.Automatic,
        initialization_method=EmtInitializationMethod.Auto,
        integration_method=DynamicIntegrationMethod.DaeTrapezoidal,
        newton_enable_fallback=True,
        verbose=1,
    )
    problem: EmtProblemDae = EmtProblemDae(
        grid=grid,
        options=emt_options,
        pf_results=power_flow_results,
        pf_results_3ph=None,
    )
    problem.set_events_group(event_group)
    diagnostics: NewtonDiagnosticsConfig = NewtonDiagnosticsConfig(
        compute_dense_cond=False,
        enable_fallback=emt_options.newton_enable_fallback,
        enable_index1_check=False,
        enable_backtracking=False,
    )
    solver: JitAdSolver = JitAdSolver(
        problem=problem,
        t0=0.0,
        t_end=stop_time,
        h=time_step,
        method=emt_options.integration_method,
        pred_method=DynamicIntegrationMethod.OdeEuler,
        dense_threshold=100,
        verbose=True,
        newton_max_iter=emt_options.init_newton_max_iter,
        newton_diag_config=diagnostics,
        newton_tolerance=emt_options.tolerance,
    )

    time_values: np.ndarray
    state_values: np.ndarray
    derivative_values: np.ndarray
    well_initialized: bool
    converged: bool
    time_values, state_values, derivative_values, well_initialized, converged = solver.simulate(
        boundary_updater=problem,
    )
    print("Case 1 EMT well initialized: " + str(well_initialized))
    print("Case 1 EMT converged: " + str(converged))

    signals: list[tuple[str, str, np.ndarray]] = collect_signals(
        problem,
        state_values,
        models[res_device_index],
    )
    save_results(output_folder, time_values, state_values, derivative_values, signals)
    plot_results(output_folder, time_values, signals)


if __name__ == "__main__":
    main()
else:
    pass
