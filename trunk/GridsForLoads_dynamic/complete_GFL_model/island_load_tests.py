# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Case 3: black-start the island and perform both load tests.

The complete physical benchmark topology is retained so the first six seconds
are identical to Case 2. The saved model contains only
``EG_03_island_load_tests``.
"""

import csv
from pathlib import Path
from time import perf_counter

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
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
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
from trunk.GridsForLoads_dynamic.complete_GFL_model.vsc_gfml_startup import (
    configure_gfm_load_for_black_start,
    configure_res_for_black_start,
)


def get_model_variable(model: Block, variable_name: str) -> Var:
    """Return a symbolic model variable identified by its exact name.

    :param model: Root model block.
    :param variable_name: Exact symbolic variable name.
    :return: Matching symbolic variable.
    """
    variables: dict[str, Var] = build_name_to_var_lookup(model)
    variable: Var | None = variables.get(variable_name, None)
    if variable is not None:
        return variable
    else:
        raise KeyError("Variable '" + variable_name + "' is absent from model '" + model.name + "'.")


def build_network() -> tuple[gce.MultiCircuit, list[EditableDevice], list[Block], list[gce.Switch]]:
    """Build Case 3 from the complete topology used by the validated Case 2.

    :return: Grid, Case-3 devices/models and all initially open switches.
    """
    grid: gce.MultiCircuit
    all_devices: list[EditableDevice]
    all_models: list[Block]
    _grid_source_angle: Var
    open_switches: list[gce.Switch]
    grid, all_devices, all_models, _grid_source_angle, open_switches = build_static_network()

    # Keep the exact Case-2 controller seeds. The complete builder also serves
    # later cases and therefore needs these source-specific discrete states to
    # be reapplied for the isolated GFM-load startup experiment.
    res_device_index: int = 6
    gfm_breaker_index: int = 7
    gfm_load_index: int = 8
    resistive_breaker_index: int = 9
    resistive_load_index: int = 10
    rectifier_breaker_index: int = 11
    rectifier_load_index: int = 12
    res_model: Block = all_models[res_device_index]
    gfm_model: Block = all_models[gfm_load_index]
    zero_value: Expr = grid.var_factory.add_const(0.0)
    configure_res_for_black_start(res_model, zero_value)
    gfm_model.set_parameter_in_model("r_virtual_emt_pu_GFM_virtual_admittance", 0.04)
    gfm_model.set_parameter_in_model("x_virtual_emt_pu_GFM_virtual_admittance", 0.40)
    gfm_model.set_parameter_in_model("i_max_emt_pu_GFM_current_limiter", 0.5 * 1.1 * np.sqrt(2.0))
    gfm_model.set_parameter_in_model("r_filter_emt_pu_GFM_current_controller", 0.02)
    gfm_model.set_parameter_in_model("x_filter_emt_pu_GFM_current_controller", 0.20)
    configure_gfm_load_for_black_start(gfm_model, zero_value)

    # Return only the Case-3 sequence devices while preserving every physical
    # network element and open-breaker snubber in the common circuit.
    devices: list[EditableDevice] = list([
        all_devices[res_device_index],
        all_devices[gfm_breaker_index],
        all_devices[gfm_load_index],
        all_devices[resistive_breaker_index],
        all_devices[resistive_load_index],
        all_devices[rectifier_breaker_index],
        all_devices[rectifier_load_index],
    ])
    models: list[Block] = list([
        all_models[res_device_index],
        all_models[gfm_breaker_index],
        all_models[gfm_load_index],
        all_models[resistive_breaker_index],
        all_models[resistive_load_index],
        all_models[rectifier_breaker_index],
        all_models[rectifier_load_index],
    ])
    return grid, devices, models, open_switches


def add_event(grid: gce.MultiCircuit, group: EmtEventsGroup, device: EditableDevice,
              model: Block, parameter_name: str, event_name: str,
              start_time: float, end_time: float, value: float,
              transition: DynamicEventTransitionType) -> None:
    """Add one time-aligned event to the Case-3 group.

    :param grid: Case-3 circuit.
    :param group: Sole Case-3 event group.
    :param device: Static device owning the EMT model.
    :param model: EMT model containing the event parameter.
    :param parameter_name: Exact symbolic parameter name.
    :param event_name: Human-readable event name.
    :param start_time: Event start in seconds.
    :param end_time: Ramp end or step time in seconds.
    :param value: Final event value.
    :param transition: Ramp or step transition type.
    :return: None.
    """
    event: EmtEvent = EmtEvent(
        name=event_name, device=device, parameter=get_model_variable(model, parameter_name),
        time=start_time, end_time=end_time, value=value, group=group,
        force_step_alignment=True, transition_type=transition,
    )
    grid.add_emt_event(event)


def build_event_group(grid: gce.MultiCircuit, devices: list[EditableDevice],
                      models: list[Block]) -> EmtEventsGroup:
    """Create only ``EG_03_island_load_tests`` with its cumulative sequence.

    :param grid: Case-3 circuit.
    :param devices: Aligned static-device list.
    :param models: Aligned EMT-model list.
    :return: Sole Case-3 event group.
    """
    group: EmtEventsGroup = EmtEventsGroup(name="EG_03_island_load_tests")
    grid.add_emt_events_group(group)
    discrete_step_offset: float = 1.0e-5

    # Reproduce the validated Case-2 prefix without changing any sample. The
    # controller enables occur at the nominal sample because their Simulink
    # outputs cross a one-sample Delay before the physical S3 closure.
    add_event(
        grid, group, devices[0], models[0], "v_q_ref_RES_virtual_admittance",
        "Ramp RES voltage reference from zero to nominal", 1.0e-5,
        1.5 + discrete_step_offset, np.sqrt(2.0), DynamicEventTransitionType.Ramp,
    )
    add_event(
        grid, group, devices[1], models[1], "switch_closed_mode",
        "Close S3 and connect the GFM load",
        1.75 + discrete_step_offset, 1.75 + discrete_step_offset, 1.0,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[2], models[2], "v_q_ref_GFM_virtual_admittance",
        "Enable the connected GFM-load voltage reference",
        1.75, 1.75, np.sqrt(2.0), DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[2], models[2], "pi_enable_GFM_current_controller",
        "Enable the GFM-load current-controller PI errors",
        1.75, 1.75, 1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[2], models[2], "output_enable_GFM_current_controller",
        "Enable the GFM-load voltage command before its sample delay",
        1.75, 1.75, 1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[2], models[2], "power_minimum_GFM_dc_load_control",
        "Enable the GFM-load minimum demand after the off-delay",
        3.75 + discrete_step_offset, 3.75 + discrete_step_offset, 0.1,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[2], models[2], "power_command_GFM_dc_load_control",
        "Start the 1.5 s GFM-load power ramp",
        2.25, 2.25, 1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[0], models[0], "gfm_command_RES_mode_transition",
        "Ramp the RES primitive-GFM weight down",
        4.5, 4.5, 0.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[0], models[0], "gfl_command_RES_mode_transition",
        "Ramp the RES GFL weight up",
        4.5, 4.5, 1.0, DynamicEventTransitionType.Step,
    )

    # Direct breaker Step outputs appear one fixed step after their nominal
    # source time in the exported Simulink trace.
    add_event(
        grid, group, devices[3], models[3], "switch_closed_mode",
        "Close S4 resistive load",
        6.0 + discrete_step_offset, 6.0 + discrete_step_offset, 1.0,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[3], models[3], "switch_closed_mode",
        "Open S4 resistive load",
        8.0 + discrete_step_offset, 8.0 + discrete_step_offset, 0.0,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[5], models[5], "switch_closed_mode",
        "Close S5 diode rectifier",
        9.5 + discrete_step_offset, 9.5 + discrete_step_offset, 1.0,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[5], models[5], "switch_closed_mode",
        "Open S5 diode rectifier",
        11.5 + discrete_step_offset, 11.5 + discrete_step_offset, 0.0,
        DynamicEventTransitionType.Step,
    )
    return group


def get_series(problem: EmtProblemDae, values: np.ndarray, variable: Var) -> np.ndarray:
    """Extract one retained EMT result series.

    :param problem: Compiled EMT problem.
    :param values: State and algebraic result matrix.
    :param variable: Symbolic variable to extract.
    :return: One-dimensional series.
    """
    candidate: Var
    for candidate in problem.get_state_vars():
        if candidate.uid == variable.uid:
            return values[:, problem.get_var_idx(candidate)]
        else:
            pass
    for candidate in problem.get_algebraic_vars():
        if candidate.uid == variable.uid:
            return values[:, problem.get_var_idx(candidate)]
        else:
            pass
    raise KeyError("EMT result variable was not retained: " + variable.name)


def calculate_three_phase_power(
        voltage_phases_pu: list[np.ndarray],
        current_phases_pu: list[np.ndarray],
) -> tuple[np.ndarray, np.ndarray]:
    """Calculate instantaneous three-phase active and reactive power.

    The phase voltage and current bases are RMS quantities while the EMT
    waveforms are instantaneous peak-valued per-unit signals. Dividing the
    phase sum by three therefore returns power on the common three-phase base.

    :param voltage_phases_pu: Phase-A, B and C terminal voltages in per unit.
    :param current_phases_pu: Phase-A, B and C injected currents in per unit.
    :return: Active and reactive power arrays in per unit.
    """
    if len(voltage_phases_pu) == 3 and len(current_phases_pu) == 3:
        pass
    else:
        raise ValueError("Three voltage and current phases are required to calculate power")

    active_power_pu: np.ndarray = (
        voltage_phases_pu[0] * current_phases_pu[0]
        + voltage_phases_pu[1] * current_phases_pu[1]
        + voltage_phases_pu[2] * current_phases_pu[2]
    ) / 3.0
    reactive_power_pu: np.ndarray = (
        (voltage_phases_pu[0] - voltage_phases_pu[1]) * current_phases_pu[2]
        + (voltage_phases_pu[1] - voltage_phases_pu[2]) * current_phases_pu[0]
        + (voltage_phases_pu[2] - voltage_phases_pu[0]) * current_phases_pu[1]
    ) / (3.0 * np.sqrt(3.0))
    return active_power_pu, reactive_power_pu


def collect_signals(problem: EmtProblemDae, values: np.ndarray,
                    models: list[Block]) -> list[tuple[str, str, np.ndarray]]:
    """Collect the Case-3 startup and load-disturbance signals.

    :param problem: Compiled EMT problem.
    :param values: State and algebraic result matrix.
    :param models: Aligned Case-3 EMT models.
    :return: Signal-name, unit and numerical-series tuples.
    """
    signals: list[tuple[str, str, np.ndarray]] = list()
    res_plant: Block = models[0].children[0]
    res_measurement: Block = models[0].children[3]
    res_transition: Block = models[0].children[6]
    gfm_plant: Block = models[2].children[0]
    gfm_lagfm: Block = models[2].children[4]
    gfm_measurement: Block = models[2].children[5]
    resistive_model: Block = models[4]
    rectifier_model: Block = models[6]
    node_balance: Block = rectifier_model.children[-1]
    voltage_base: float = 33000.0 / np.sqrt(3.0)
    current_base: float = 4.0e6 / (3.0 * voltage_base)
    phase_names: list[str] = list(["a", "b", "c"])
    gfm_voltage_phases_pu: list[np.ndarray] = list()
    gfm_current_phases_pu: list[np.ndarray] = list()
    resistive_voltage_phases_pu: list[np.ndarray] = list()
    resistive_current_phases_pu: list[np.ndarray] = list()
    rectifier_voltage_phases_pu: list[np.ndarray] = list()
    rectifier_current_phases_pu: list[np.ndarray] = list()
    phase_index: int
    for phase_index in range(3):
        gfm_voltage_pu: np.ndarray = get_series(problem, values, gfm_plant.in_vars[phase_index])
        gfm_current_pu: np.ndarray = get_series(problem, values, gfm_plant.out_vars[phase_index])
        resistive_voltage_pu: np.ndarray = get_series(problem, values, resistive_model.in_vars[phase_index])
        resistive_current_pu: np.ndarray = get_series(problem, values, resistive_model.out_vars[phase_index])
        # Simulink's v_abc_diload sensor is between S5 and the Universal
        # Bridge, after the three AC reactors.  Export the matching bridge-side
        # node rather than the rectifier model's grid-side external terminal.
        rectifier_voltage_pu: np.ndarray = get_series(
            problem,
            values,
            node_balance.out_vars[phase_index],
        )
        rectifier_current_pu: np.ndarray = get_series(problem, values, rectifier_model.out_vars[phase_index])
        gfm_voltage_phases_pu.append(gfm_voltage_pu)
        gfm_current_phases_pu.append(gfm_current_pu)
        resistive_voltage_phases_pu.append(resistive_voltage_pu)
        resistive_current_phases_pu.append(resistive_current_pu)
        rectifier_voltage_phases_pu.append(rectifier_voltage_pu)
        rectifier_current_phases_pu.append(rectifier_current_pu)
        signals.append(("pcc_voltage_" + phase_names[phase_index], "V",
                        get_series(problem, values, res_plant.in_vars[phase_index]) * voltage_base))
        signals.append(("res_current_" + phase_names[phase_index], "A",
                        get_series(problem, values, res_plant.out_vars[phase_index]) * current_base))
        signals.append(("gfm_voltage_" + phase_names[phase_index], "V",
                        gfm_voltage_pu * voltage_base))
        signals.append(("gfm_current_" + phase_names[phase_index], "A",
                        gfm_current_pu * current_base))
        signals.append(("resistive_voltage_" + phase_names[phase_index], "V",
                        resistive_voltage_pu * voltage_base))
        signals.append(("resistive_current_" + phase_names[phase_index], "A",
                        resistive_current_pu * current_base))
        signals.append(("rectifier_voltage_" + phase_names[phase_index], "V",
                        rectifier_voltage_pu * voltage_base))
        signals.append(("rectifier_current_" + phase_names[phase_index], "A",
                        rectifier_current_pu * current_base))

    # Reconstruct the load reactive powers and both added-load powers from the
    # same terminal samples exported above. This matches the instantaneous
    # three-phase power meters used by the Simulink reference model.
    gfm_calculated_p: np.ndarray
    gfm_calculated_q: np.ndarray
    resistive_p: np.ndarray
    resistive_q: np.ndarray
    rectifier_p: np.ndarray
    rectifier_q: np.ndarray
    gfm_calculated_p, gfm_calculated_q = calculate_three_phase_power(
        gfm_voltage_phases_pu, gfm_current_phases_pu,
    )
    resistive_p, resistive_q = calculate_three_phase_power(
        resistive_voltage_phases_pu, resistive_current_phases_pu,
    )
    rectifier_p, rectifier_q = calculate_three_phase_power(
        rectifier_voltage_phases_pu, rectifier_current_phases_pu,
    )
    signals.append(("res_p", "pu", get_series(problem, values, res_plant.out_vars[3])))
    signals.append(("res_q", "pu", get_series(problem, values, res_plant.out_vars[4])))
    signals.append(("res_v_q", "pu peak", get_series(problem, values, res_measurement.out_vars[0])))
    signals.append(("res_v_d", "pu peak", get_series(problem, values, res_measurement.out_vars[1])))
    signals.append(("res_i_q", "pu peak", get_series(problem, values, res_measurement.out_vars[2])))
    signals.append(("res_i_d", "pu peak", get_series(problem, values, res_measurement.out_vars[3])))
    signals.append(("res_frequency", "Hz", get_series(problem, values, res_transition.out_vars[1]) / (2.0 * np.pi)))
    signals.append(("gfm_p", "pu", get_series(problem, values, gfm_plant.out_vars[3])))
    signals.append(("gfm_terminal_p", "pu", gfm_calculated_p))
    signals.append(("gfm_q", "pu", gfm_calculated_q))
    signals.append(("gfm_dc_voltage", "pu", get_series(problem, values, gfm_plant.out_vars[4])))
    signals.append(("gfm_v_q", "pu peak", get_series(problem, values, gfm_measurement.out_vars[0])))
    signals.append(("gfm_v_d", "pu peak", get_series(problem, values, gfm_measurement.out_vars[1])))
    signals.append(("gfm_i_q", "pu peak", get_series(problem, values, gfm_measurement.out_vars[2])))
    signals.append(("gfm_i_d", "pu peak", get_series(problem, values, gfm_measurement.out_vars[3])))
    signals.append(("gfm_frequency", "Hz", get_series(problem, values, gfm_lagfm.out_vars[1]) / (2.0 * np.pi)))
    signals.append(("resistive_p", "pu", resistive_p))
    signals.append(("resistive_q", "pu", resistive_q))
    signals.append(("rectifier_p", "pu", rectifier_p))
    signals.append(("rectifier_q", "pu", rectifier_q))
    dc_positive: np.ndarray = get_series(problem, values, node_balance.out_vars[3]) * voltage_base
    dc_negative: np.ndarray = get_series(problem, values, node_balance.out_vars[4]) * voltage_base
    signals.append(("rectifier_dc_voltage", "V", dc_positive - dc_negative))
    return signals


def find_signal(signals: list[tuple[str, str, np.ndarray]], name_to_find: str) -> np.ndarray:
    """Return a Case-3 signal by exported name.

    :param signals: Collected Case-3 signals.
    :param name_to_find: Exported signal name.
    :return: Matching series.
    """
    name: str
    unit: str
    series: np.ndarray
    for name, unit, series in signals:
        if name == name_to_find:
            return series
        else:
            pass
    raise KeyError("Result signal was not collected: " + name_to_find)


def save_results(output_folder: Path, time_values: np.ndarray, state_values: np.ndarray,
                 derivative_values: np.ndarray,
                 signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Save Case-3 raw arrays and comparison signals.

    :param output_folder: Deterministic Case-3 output directory.
    :param time_values: EMT sample times.
    :param state_values: Raw solver values.
    :param derivative_values: Raw derivative values.
    :param signals: Named comparison signals.
    :return: None.
    """
    output_folder.mkdir(parents=True, exist_ok=True)
    np.save(output_folder / "time.npy", time_values)
    np.save(output_folder / "state_values.npy", state_values)
    np.save(output_folder / "derivative_values.npy", derivative_values)
    csv_folder: Path = output_folder / "csv"
    csv_folder.mkdir(parents=True, exist_ok=True)
    headers: list[str] = list(["time_s"])
    columns: list[np.ndarray] = list([time_values])
    signal_name: str
    unit: str
    series: np.ndarray
    for signal_name, unit, series in signals:
        headers.append(signal_name + " [" + unit + "]")
        columns.append(series)
    with (csv_folder / "signals.csv").open("w", newline="", encoding="utf-8") as csv_file:
        writer: csv.writer = csv.writer(csv_file)
        writer.writerow(headers)
        writer.writerows(np.column_stack(columns))


def plot_window(plot_folder: Path, time_values: np.ndarray,
                signals: list[tuple[str, str, np.ndarray]], diode_test: bool) -> None:
    """Plot one Case-3 load-disturbance window.

    :param plot_folder: Folder receiving the PNG file.
    :param time_values: EMT sample times.
    :param signals: Named Case-3 signals.
    :param diode_test: Select the diode window when true, resistive otherwise.
    :return: None.
    """
    if diode_test:
        start_time: float = 9.4
        end_time: float = 11.6
        title: str = "Case 3 - diode-rectifier disturbance"
        filename: str = "case_03_diode_load_test.png"
    else:
        start_time = 5.9
        end_time = 8.1
        title = "Case 3 - resistive-load disturbance"
        filename = "case_03_resistive_load_test.png"
    mask: np.ndarray = np.logical_and(time_values >= start_time, time_values <= end_time)
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(3, 1, figsize=(12.0, 9.0), sharex=True)
    axes[0].plot(time_values[mask], find_signal(signals, "res_p")[mask], label="RES P")
    axes[0].plot(time_values[mask], find_signal(signals, "gfm_p")[mask], label="GFM-L P")
    phase_name: str
    for phase_name in list(["a", "b", "c"]):
        axes[1].plot(time_values[mask], find_signal(signals, "pcc_voltage_" + phase_name)[mask], label=phase_name.upper())
        if diode_test:
            axes[2].plot(time_values[mask], find_signal(signals, "rectifier_current_" + phase_name)[mask], label=phase_name.upper())
        else:
            axes[2].plot(time_values[mask], find_signal(signals, "res_current_" + phase_name)[mask], label=phase_name.upper())
    axis: Axes
    for axis in list([axes[0], axes[1], axes[2]]):
        axis.grid(True)
        axis.legend()
        axis.set_xlabel("Time [s]")
    axes[0].set_ylabel("Power [pu]")
    axes[1].set_ylabel("PCC voltage [V]")
    axes[2].set_ylabel("Current [A]")
    figure.suptitle(title)
    figure.tight_layout()
    figure.savefig(plot_folder / filename, dpi=160)
    plt.close(figure)


def plot_results(output_folder: Path, time_values: np.ndarray,
                 signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Create startup and both Case-3 load-disturbance plots.

    :param output_folder: Deterministic Case-3 output directory.
    :param time_values: EMT sample times.
    :param signals: Named Case-3 signals.
    :return: None.
    """
    plot_folder: Path = output_folder / "plots"
    plot_folder.mkdir(parents=True, exist_ok=True)
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(3, 1, figsize=(12.0, 9.0), sharex=True)
    axes[0].plot(time_values, find_signal(signals, "res_p"), label="RES P")
    axes[0].plot(time_values, find_signal(signals, "gfm_p"), label="GFM-L P")
    axes[1].plot(time_values, find_signal(signals, "res_frequency"), label="RES")
    axes[1].plot(time_values, find_signal(signals, "gfm_frequency"), label="GFM-L")
    axes[2].plot(time_values, find_signal(signals, "gfm_dc_voltage"), label="GFM-L DC voltage")
    axes[2].plot(time_values, find_signal(signals, "rectifier_dc_voltage"), label="Rectifier DC voltage [V]")
    axis: Axes
    for axis in list([axes[0], axes[1], axes[2]]):
        axis.grid(True)
        axis.legend()
        axis.set_xlabel("Time [s]")
    axes[0].set_ylabel("Power [pu]")
    axes[1].set_ylabel("Frequency [Hz]")
    axes[2].set_ylabel("DC quantities")
    figure.suptitle("Case 3 - cumulative island sequence")
    figure.tight_layout()
    figure.savefig(plot_folder / "case_03_overview.png", dpi=160)
    plt.close(figure)
    plot_window(plot_folder, time_values, signals, False)
    plot_window(plot_folder, time_values, signals, True)


def main() -> None:
    """Build, save, simulate and plot the standalone Case-3 benchmark.

    :return: None.
    """
    time_step: float = 1.0e-5
    stop_time: float = 12.5
    output_folder: Path = Path(__file__).resolve().parent / "results" / "island_load_tests"
    output_folder.mkdir(parents=True, exist_ok=True)
    grid: gce.MultiCircuit
    devices: list[EditableDevice]
    models: list[Block]
    switches: list[gce.Switch]
    grid, devices, models, switches = build_network()
    power_flow_results: PowerFlowResults = run_initialization_power_flow(grid, switches)
    event_group: EmtEventsGroup = build_event_group(grid, devices, models)
    model_path: Path = output_folder / "island_load_tests.veragrid"
    gce.save_file(grid=grid, filename=str(model_path))
    print("Saved physical Case-3 model: " + str(model_path))

    initialization_newton_tolerance: float = 1.0e-11
    runtime_newton_tolerance: float = 1.0e-7
    integration_method: DynamicIntegrationMethod = DynamicIntegrationMethod.DaeTrapezoidal
    emt_options: EmtOptions = EmtOptions(
        time_step=time_step, simulation_time=stop_time, tolerance=runtime_newton_tolerance,
        solver_type=EmtSolverTypes.StructuralCompiled,
        initialization_method=EmtInitializationMethod.Auto,
        init_newton_tol=initialization_newton_tolerance,
        integration_method=integration_method,
        newton_enable_fallback=True, verbose=1,
    )
    problem: EmtProblemDae = EmtProblemDae(
        grid=grid, options=emt_options, pf_results=power_flow_results, pf_results_3ph=None,
    )
    problem.set_events_group(event_group)
    diagnostics: NewtonDiagnosticsConfig = NewtonDiagnosticsConfig(
        compute_dense_cond=False, enable_fallback=emt_options.newton_enable_fallback,
        enable_index1_check=False, enable_backtracking=False,
    )
    solver: JitAdSolver = JitAdSolver(
        problem=problem, t0=0.0, t_end=stop_time, h=time_step,
        method=emt_options.integration_method, pred_method=DynamicIntegrationMethod.OdeEuler,
        dense_threshold=100, verbose=True, newton_max_iter=emt_options.init_newton_max_iter,
        newton_diag_config=diagnostics, newton_tolerance=emt_options.tolerance,
    )
    time_values: np.ndarray
    state_values: np.ndarray
    derivative_values: np.ndarray
    well_initialized: bool
    converged: bool
    # Time only the numerical simulation. Model construction, power flow,
    # result export and plot generation are intentionally excluded.
    simulation_start_time_s: float = perf_counter()
    time_values, state_values, derivative_values, well_initialized, converged = solver.simulate(
        boundary_updater=problem,
    )
    simulation_elapsed_time_s: float = perf_counter() - simulation_start_time_s
    print("Case 3 EMT well initialized: " + str(well_initialized))
    print("Case 3 EMT converged: " + str(converged))
    print("Case 3 EMT simulation elapsed time: " + f"{simulation_elapsed_time_s:.3f}" + " s")
    solver_status_lines: list[str] = list([
        "initialization_newton_tolerance=" + str(initialization_newton_tolerance),
        "runtime_newton_tolerance=" + str(runtime_newton_tolerance),
        "integration_method=" + str(integration_method),
        "native_initialization_status=" + str(problem.initialization_report.status),
        "native_initialization_method=" + str(problem.initialization_report.method_used),
        "native_initial_residual_inf=" + str(problem.initialization_report.initial_residual_inf),
        "native_final_residual_inf=" + str(problem.initialization_report.final_residual_inf),
        "native_newton_iterations=" + str(problem.initialization_report.newton_iterations),
        "well_initialized=" + str(well_initialized),
        "converged=" + str(converged),
        "simulation_elapsed_seconds=" + str(simulation_elapsed_time_s),
        "results_saved=True",
    ])
    solver_status_path: Path = output_folder / "solver_status.txt"
    solver_status_path.write_text("\n".join(solver_status_lines) + "\n", encoding="utf-8")
    signals: list[tuple[str, str, np.ndarray]] = collect_signals(problem, state_values, models)
    save_results(output_folder, time_values, state_values, derivative_values, signals)
    plot_results(output_folder, time_values, signals)


if __name__ == "__main__":
    main()
else:
    pass
