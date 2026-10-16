# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Case 2: start the RES/VSC and connect the grid-forming load.

The case retains the complete physical benchmark topology so the open S0, S1,
S4 and S5 breaker snubbers contribute the same small currents as in Simulink.
Only the Case-2 event group is simulated. Results are written below
``results/vsc_gfml_startup`` and compared with the source startup trace.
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


def configure_res_for_black_start(res_model: Block, zero_value: Expr) -> None:
    """Set the RES controller to zero-voltage primitive-GFM operation.

    :param res_model: Complete RES converter EMT block.
    :param zero_value: Symbolic zero owned by the circuit variable factory.
    :return: None.
    """
    pll: Block = res_model.children[1]
    initial_pll_angle: Expr = zero_value - np.pi / 4.0

    # The active Simulink RES PLL trapezoidal angle integrator explicitly uses
    # -pi/4. Preserve the same value in its one-sample measurement delay.
    pll.init_eqs[pll.state_vars[0]] = initial_pll_angle
    pll_delayed_angle: Var = list(pll.mode_dict.keys())[0]
    pll.mode_dict[pll_delayed_angle] = initial_pll_angle

    res_model.set_parameter_in_model("P_initial_RES_electrical_plant", 0.0)
    res_model.set_parameter_in_model("Q_initial_RES_electrical_plant", 0.0)
    res_model.set_parameter_in_model("v_q_ref_RES_virtual_admittance", 0.0)
    res_model.set_parameter_in_model("v_d_ref_RES_virtual_admittance", 0.0)
    res_model.set_parameter_in_model("gfm_command_RES_mode_transition", 1.0)
    res_model.set_parameter_in_model("gfl_command_RES_mode_transition", 0.0)
    res_model.set_parameter_in_model("gfm_weight_RES_mode_transition", 1.0)
    res_model.set_parameter_in_model("gfl_weight_RES_mode_transition", 0.0)


def configure_gfm_load_for_black_start(gfm_model: Block, zero_value: Expr) -> None:
    """Reset the disconnected GFM-load controllers to their dead-bus seeds.

    :param gfm_model: Complete GFM-load EMT block.
    :param zero_value: Symbolic zero owned by the circuit variable factory.
    :return: None.
    """
    pll: Block = gfm_model.children[2]
    lagfm: Block = gfm_model.children[4]
    virtual_admittance: Block = gfm_model.children[6]
    current_controller: Block = gfm_model.children[8]

    pll.init_eqs[pll.state_vars[0]] = gfm_model.children[0].event_dict[
        get_model_variable(gfm_model.children[0], "omega_initial_GFM_load_electrical_plant")
    ]
    initial_pll_angle: Expr = zero_value - np.pi / 2.0
    pll.init_eqs[pll.state_vars[1]] = initial_pll_angle
    pll_delayed_angle: Var = list(pll.mode_dict.keys())[0]
    pll.mode_dict[pll_delayed_angle] = initial_pll_angle

    # The source current and its qd transform expose the exact LAGFM angle at
    # S3 closure.  Simulink's trapezoidal Discrete-Time Integrator and logged
    # major-step scheduling place that angle 1.5 controller samples ahead of
    # the continuous-time origin.  Reproducing the offset aligns the delayed
    # converter-voltage command before the first electrically connected step.
    simulink_sample_time_seconds: float = 1.0e-5
    nominal_angular_frequency: float = 2.0 * np.pi * 50.0
    source_phase_advance_samples: float = 1.5
    lagfm_initial_angle: Expr = initial_pll_angle + (
        source_phase_advance_samples
        * nominal_angular_frequency
        * simulink_sample_time_seconds
    )
    lagfm.init_eqs[lagfm.state_vars[0]] = lagfm_initial_angle

    state_variable: Var
    for state_variable in virtual_admittance.state_vars:
        virtual_admittance.init_eqs[state_variable] = zero_value
    for state_variable in current_controller.state_vars:
        current_controller.init_eqs[state_variable] = zero_value

    # Step4 keeps the virtual-admittance voltage reference at zero before
    # synchronization. The current controller has a separate constant Vac
    # feed-forward, while the source Step2 and Step3 blocks keep its PI errors
    # and voltage output disabled until the sample preceding S3 closure.
    gfm_model.set_parameter_in_model("v_q_ref_GFM_virtual_admittance", 0.0)
    gfm_model.set_parameter_in_model("v_d_ref_GFM_virtual_admittance", 0.0)
    gfm_model.set_parameter_in_model("v_q_feedforward_GFM_current_controller", np.sqrt(2.0))
    gfm_model.set_parameter_in_model("v_d_feedforward_GFM_current_controller", 0.0)
    gfm_model.set_parameter_in_model("pi_enable_GFM_current_controller", 0.0)
    gfm_model.set_parameter_in_model("output_enable_GFM_current_controller", 0.0)

    # Disable the DC demand while the converter is isolated. A non-zero minimum
    # power would discharge Cdc to zero at 0.2 s and make the 1 / Vdc equations
    # singular before the first topology event occurs.
    gfm_model.set_parameter_in_model("power_command_GFM_dc_load_control", 0.0)
    gfm_model.set_parameter_in_model("power_minimum_GFM_dc_load_control", 0.0)
    gfm_model.set_parameter_in_model("power_ramp_GFM_dc_load_control", 0.0)
    gfm_model.set_parameter_in_model("sync_start_command_GFM_synchronizer", 0.0)
    gfm_model.set_parameter_in_model("initially_synchronized_GFM_synchronizer", 0.0)
    gfm_model.set_parameter_in_model("sync_start_ramp_GFM_synchronizer", 0.0)
    gfm_model.set_parameter_in_model("qualified_delay_GFM_synchronizer", 0.0)
    gfm_model.set_parameter_in_model("close_latch_GFM_synchronizer", 0.0)
    gfm_model.set_parameter_in_model("limited_adjustment_GFM_synchronizer", 0.0)


def build_network() -> tuple[gce.MultiCircuit, list[EditableDevice], list[Block], list[gce.Switch]]:
    """Build the complete benchmark topology configured for Case 2.

    The omitted branches in the former reduced network were not electrically
    inert: their finite open-breaker snubbers draw a small active current from
    the PCC. Keeping the common topology preserves that measured current while
    the open switches still isolate every device outside the Case-2 prefix.

    :return: Grid, Case-2 devices/models and all initially open switches.
    """
    grid: gce.MultiCircuit
    all_devices: list[EditableDevice]
    all_models: list[Block]
    _grid_source_angle: Var
    open_switches: list[gce.Switch]
    grid, all_devices, all_models, _grid_source_angle, open_switches = build_static_network()

    # The common builder documents RES, S3 and the GFM load at indices 6-8.
    # Reapply the Case-2 controller seeds because this experiment contains the
    # source-specific discrete angle and enable-state alignment.
    res_device_index: int = 6
    gfm_breaker_index: int = 7
    gfm_load_index: int = 8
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

    devices: list[EditableDevice] = list([
        all_devices[res_device_index],
        all_devices[gfm_breaker_index],
        all_devices[gfm_load_index],
    ])
    models: list[Block] = list([
        res_model,
        all_models[gfm_breaker_index],
        gfm_model,
    ])
    return grid, devices, models, open_switches


def add_event(grid: gce.MultiCircuit, event_group: EmtEventsGroup,
              device: EditableDevice, model: Block, parameter_name: str,
              event_name: str, start_time: float, end_time: float,
              value: float, transition: DynamicEventTransitionType) -> None:
    """Add one named Case-2 event to the sole event group.

    :param grid: Case-2 circuit.
    :param event_group: Event group receiving the event.
    :param device: Static device owning the EMT model.
    :param model: EMT model containing the changed parameter.
    :param parameter_name: Exact symbolic parameter name.
    :param event_name: Human-readable event name.
    :param start_time: Event start time in seconds.
    :param end_time: Ramp end time or the same time for a step.
    :param value: Final parameter value.
    :param transition: Event transition type.
    :return: None.
    """
    event: EmtEvent = EmtEvent(
        name=event_name,
        device=device,
        parameter=get_model_variable(model, parameter_name),
        time=start_time,
        end_time=end_time,
        value=value,
        group=event_group,
        force_step_alignment=True,
        transition_type=transition,
    )
    grid.add_emt_event(event)


def build_event_group(grid: gce.MultiCircuit, devices: list[EditableDevice],
                      models: list[Block]) -> EmtEventsGroup:
    """Create only the cumulative Case-2 startup event group.

    :param grid: Case-2 circuit.
    :param devices: Aligned static-device list.
    :param models: Aligned EMT-model list.
    :return: ``EG_02_vsc_gfml_startup``.
    """
    event_group: EmtEventsGroup = EmtEventsGroup(name="EG_02_vsc_gfml_startup")
    grid.add_emt_events_group(event_group)
    discrete_step_offset: float = 1.0e-5

    # Direct Step outputs appear one sample after their configured time in the
    # exported Simulink series. The current-controller output additionally
    # crosses a one-sample Delay, so its two source Steps must be applied at the
    # nominal 1.75 s sample, before the physical S3 topology event at 1.75001 s.
    # Commands processed by a Rate Limiter keep their nominal event time.
    add_event(
        grid, event_group, devices[0], models[0], "v_q_ref_RES_virtual_admittance",
        "Ramp RES voltage reference from zero to nominal", 1.0e-5,
        1.5 + discrete_step_offset,
        np.sqrt(2.0), DynamicEventTransitionType.Ramp,
    )
    add_event(
        grid, event_group, devices[1], models[1], "switch_closed_mode",
        "Close S3 and connect the GFM load",
        1.75 + discrete_step_offset, 1.75 + discrete_step_offset, 1.0,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[2], models[2], "v_q_ref_GFM_virtual_admittance",
        "Enable the connected GFM-load voltage reference",
        1.75, 1.75,
        np.sqrt(2.0), DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[2], models[2], "pi_enable_GFM_current_controller",
        "Enable the GFM-load current-controller PI errors",
        1.75, 1.75, 1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[2], models[2], "output_enable_GFM_current_controller",
        "Enable the GFM-load voltage command before its sample delay",
        1.75, 1.75, 1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[2], models[2], "power_minimum_GFM_dc_load_control",
        "Enable the GFM-load minimum demand after the off-delay",
        3.75 + discrete_step_offset, 3.75 + discrete_step_offset, 0.1,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[2], models[2], "power_command_GFM_dc_load_control",
        "Start the 1.5 s GFM-load power ramp",
        2.25, 2.25, 1.0,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[0], models[0], "gfm_command_RES_mode_transition",
        "Ramp the RES primitive-GFM weight down",
        4.5, 4.5, 0.0,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[0], models[0], "gfl_command_RES_mode_transition",
        "Ramp the RES GFL weight up",
        4.5, 4.5, 1.0,
        DynamicEventTransitionType.Step,
    )
    return event_group


def get_result_series(problem: EmtProblemDae, values: np.ndarray, variable: Var) -> np.ndarray:
    """Extract one retained EMT result by symbolic identity.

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
                    res_model: Block, gfm_model: Block) -> list[tuple[str, str, np.ndarray]]:
    """Collect Case-2 RES and GFM-load comparison channels.

    :param problem: Compiled EMT problem.
    :param state_values: Solver state and algebraic result matrix.
    :param res_model: Complete RES converter EMT block.
    :param gfm_model: Complete GFM-load EMT block.
    :return: Signal-name, unit and numerical-series tuples.
    """
    signals: list[tuple[str, str, np.ndarray]] = list()
    res_plant: Block = res_model.children[0]
    res_pll: Block = res_model.children[1]
    res_oscillator: Block = res_model.children[2]
    res_measurement: Block = res_model.children[3]
    res_transition: Block = res_model.children[6]
    gfm_plant: Block = gfm_model.children[0]
    gfm_dc_control: Block = gfm_model.children[1]
    gfm_lagfm: Block = gfm_model.children[4]
    gfm_measurement: Block = gfm_model.children[5]
    phase_voltage_base_v: float = 33000.0 / np.sqrt(3.0)
    current_base_a: float = 4.0e6 / (3.0 * phase_voltage_base_v)
    phase_names: list[str] = list(["a", "b", "c"])
    sample_count: int = state_values.shape[0]
    gfm_current_pu: np.ndarray = np.empty((3, sample_count), dtype=float)
    gfm_voltage_pu: np.ndarray = np.empty((3, sample_count), dtype=float)
    phase_index: int
    for phase_index in range(3):
        # Retain terminal quantities once so abc plots and P/Q reconstruction
        # use exactly the same accepted EMT samples.
        gfm_current_pu[phase_index, :] = get_result_series(
            problem, state_values, gfm_plant.out_vars[phase_index],
        )
        gfm_voltage_pu[phase_index, :] = get_result_series(
            problem, state_values, gfm_plant.in_vars[phase_index],
        )
        signals.append((
            "pcc_voltage_" + phase_names[phase_index], "V",
            get_result_series(problem, state_values, res_plant.in_vars[phase_index]) * phase_voltage_base_v,
        ))
        signals.append((
            "res_current_" + phase_names[phase_index], "A",
            get_result_series(problem, state_values, res_plant.out_vars[phase_index]) * current_base_a,
        ))
        signals.append((
            "gfm_current_" + phase_names[phase_index], "A",
            gfm_current_pu[phase_index, :] * current_base_a,
        ))
        signals.append((
            "gfm_voltage_" + phase_names[phase_index], "V",
            gfm_voltage_pu[phase_index, :] * phase_voltage_base_v,
        ))

    # Match the Simulink instantaneous three-phase power meter without adding
    # a diagnostic algebraic unknown to the physical EMT model.
    gfm_voltage_alpha: np.ndarray = (
        2.0 * gfm_voltage_pu[0, :] - gfm_voltage_pu[1, :] - gfm_voltage_pu[2, :]
    ) / 3.0
    gfm_voltage_beta: np.ndarray = (
        gfm_voltage_pu[1, :] - gfm_voltage_pu[2, :]
    ) / np.sqrt(3.0)
    gfm_current_alpha: np.ndarray = (
        2.0 * gfm_current_pu[0, :] - gfm_current_pu[1, :] - gfm_current_pu[2, :]
    ) / 3.0
    gfm_current_beta: np.ndarray = (
        gfm_current_pu[1, :] - gfm_current_pu[2, :]
    ) / np.sqrt(3.0)
    gfm_reactive_power: np.ndarray = 0.5 * (
        gfm_voltage_beta * gfm_current_alpha
        - gfm_voltage_alpha * gfm_current_beta
    )

    signals.append(("res_p", "pu", get_result_series(problem, state_values, res_plant.out_vars[3])))
    signals.append(("res_q", "pu", get_result_series(problem, state_values, res_plant.out_vars[4])))
    signals.append(("res_v_q", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[0])))
    signals.append(("res_v_d", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[1])))
    signals.append(("res_i_q", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[2])))
    signals.append(("res_i_d", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[3])))
    signals.append(("res_frequency", "Hz", get_result_series(problem, state_values, res_transition.out_vars[1]) / (2.0 * np.pi)))
    signals.append(("res_pll_frequency", "Hz", get_result_series(problem, state_values, res_pll.out_vars[1]) / (2.0 * np.pi)))
    signals.append(("res_gfm_frequency", "Hz", get_result_series(problem, state_values, res_oscillator.out_vars[1]) / (2.0 * np.pi)))
    signals.append(("res_control_angle", "rad", get_result_series(problem, state_values, res_transition.out_vars[0])))
    signals.append(("res_pll_angle", "rad", get_result_series(problem, state_values, res_pll.out_vars[0])))
    signals.append(("res_gfm_angle", "rad", get_result_series(problem, state_values, res_oscillator.out_vars[0])))
    signals.append(("gfm_p", "pu", get_result_series(problem, state_values, gfm_plant.out_vars[3])))
    signals.append(("gfm_q", "pu", gfm_reactive_power))
    signals.append(("gfm_dc_voltage", "pu", get_result_series(problem, state_values, gfm_plant.out_vars[4])))
    signals.append(("gfm_dc_current", "pu", get_result_series(problem, state_values, gfm_plant.out_vars[5])))
    signals.append(("gfm_power_reference", "pu", get_result_series(problem, state_values, gfm_dc_control.out_vars[1])))
    signals.append(("gfm_v_q", "pu peak", get_result_series(problem, state_values, gfm_measurement.out_vars[0])))
    signals.append(("gfm_v_d", "pu peak", get_result_series(problem, state_values, gfm_measurement.out_vars[1])))
    signals.append(("gfm_i_q", "pu peak", get_result_series(problem, state_values, gfm_measurement.out_vars[2])))
    signals.append(("gfm_i_d", "pu peak", get_result_series(problem, state_values, gfm_measurement.out_vars[3])))
    signals.append(("gfm_frequency", "Hz", get_result_series(problem, state_values, gfm_lagfm.out_vars[1]) / (2.0 * np.pi)))
    signals.append(("gfm_angle", "rad", get_result_series(problem, state_values, gfm_lagfm.out_vars[0])))
    return signals


def find_signal(signals: list[tuple[str, str, np.ndarray]], signal_name: str) -> np.ndarray:
    """Return a collected result by exported name.

    :param signals: Collected Case-2 signals.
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
    """Save raw Case-2 arrays and a comparison-ready CSV file.

    :param output_folder: Deterministic Case-2 output directory.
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
    headers: list[str] = list(["time_s"])
    columns: list[np.ndarray] = list([time_values])
    signal_name: str
    unit: str
    series: np.ndarray
    for signal_name, unit, series in signals:
        headers.append(signal_name + " [" + unit + "]")
        columns.append(series)
    values: np.ndarray = np.column_stack(columns)
    with (csv_folder / "signals.csv").open("w", newline="", encoding="utf-8") as csv_file:
        writer: csv.writer = csv.writer(csv_file)
        writer.writerow(headers)
        writer.writerows(values)


def plot_results(output_folder: Path, time_values: np.ndarray,
                 signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Create the Case-2 startup overview and dq/DC comparison plots.

    :param output_folder: Deterministic Case-2 output directory.
    :param time_values: EMT sample times in seconds.
    :param signals: Named physical and controller signals.
    :return: None.
    """
    plot_folder: Path = output_folder / "plots"
    plot_folder.mkdir(parents=True, exist_ok=True)
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(3, 1, figsize=(12.0, 10.0), sharex=True)
    power_axis: Axes = axes[0]
    frequency_axis: Axes = axes[1]
    dc_axis: Axes = axes[2]
    power_axis.plot(time_values, find_signal(signals, "res_p"), label="RES P")
    power_axis.plot(time_values, find_signal(signals, "gfm_p"), label="GFM-L P")
    power_axis.plot(time_values, find_signal(signals, "gfm_power_reference"), label="GFM-L P reference")
    frequency_axis.plot(time_values, find_signal(signals, "res_frequency"), label="RES")
    frequency_axis.plot(time_values, find_signal(signals, "gfm_frequency"), label="GFM-L")
    dc_axis.plot(time_values, find_signal(signals, "gfm_dc_voltage"), label="DC voltage")
    dc_axis.plot(time_values, find_signal(signals, "gfm_dc_current"), label="DC current")

    event_time: float
    axis: Axes
    for axis in list([power_axis, frequency_axis, dc_axis]):
        for event_time in list([1.5, 1.75, 2.25, 3.75, 4.5]):
            axis.axvline(event_time, color="black", linestyle="--", linewidth=0.7)
        axis.grid(True)
        axis.legend()
        axis.set_xlabel("Time [s]")
    power_axis.set_ylabel("Power [pu]")
    frequency_axis.set_ylabel("Frequency [Hz]")
    dc_axis.set_ylabel("GFM-L DC variables [pu]")
    figure.suptitle("Case 2 - RES/VSC and GFM-load startup")
    figure.tight_layout()
    figure.savefig(plot_folder / "case_02_startup_overview.png", dpi=160)
    plt.close(figure)

    dq_figure: Figure
    dq_axes: np.ndarray
    dq_figure, dq_axes = plt.subplots(2, 1, figsize=(12.0, 7.0), sharex=True)
    dq_axes[0].plot(time_values, find_signal(signals, "res_i_q"), label="RES i_q")
    dq_axes[0].plot(time_values, find_signal(signals, "res_i_d"), label="RES i_d")
    dq_axes[0].plot(time_values, find_signal(signals, "gfm_i_q"), label="GFM-L i_q")
    dq_axes[0].plot(time_values, find_signal(signals, "gfm_i_d"), label="GFM-L i_d")
    dq_axes[1].plot(time_values, find_signal(signals, "res_v_q"), label="RES v_q")
    dq_axes[1].plot(time_values, find_signal(signals, "res_v_d"), label="RES v_d")
    dq_axes[1].plot(time_values, find_signal(signals, "gfm_v_q"), label="GFM-L v_q")
    dq_axes[1].plot(time_values, find_signal(signals, "gfm_v_d"), label="GFM-L v_d")
    for axis in list([dq_axes[0], dq_axes[1]]):
        axis.grid(True)
        axis.legend()
        axis.set_xlabel("Time [s]")
        axis.set_ylabel("dq [pu peak]")
    dq_figure.suptitle("Case 2 - dq controller signals")
    dq_figure.tight_layout()
    dq_figure.savefig(plot_folder / "case_02_dq_signals.png", dpi=160)
    plt.close(dq_figure)

    # Isolate the GFM-to-GFL handover so an energy-controller frequency error
    # can be distinguished from the RES PLL and from the blended output angle.
    transition_figure: Figure
    transition_axes: np.ndarray
    transition_figure, transition_axes = plt.subplots(3, 1, figsize=(12.0, 9.0), sharex=True)
    transition_axes[0].plot(time_values, find_signal(signals, "res_frequency"), label="RES blended")
    transition_axes[0].plot(time_values, find_signal(signals, "res_pll_frequency"), label="RES PLL")
    transition_axes[0].plot(time_values, find_signal(signals, "res_gfm_frequency"), label="RES GFM oscillator")
    transition_axes[0].plot(time_values, find_signal(signals, "gfm_frequency"), label="GFM-load LAGFM")
    res_gfm_angle: np.ndarray = find_signal(signals, "res_gfm_angle")
    transition_axes[1].plot(
        time_values,
        find_signal(signals, "res_pll_angle") - res_gfm_angle,
        label="RES PLL - RES GFM",
    )
    transition_axes[1].plot(
        time_values,
        find_signal(signals, "res_control_angle") - res_gfm_angle,
        label="RES control - RES GFM",
    )
    transition_axes[1].plot(
        time_values,
        find_signal(signals, "gfm_angle") - res_gfm_angle,
        label="GFM-load - RES GFM",
    )
    transition_axes[2].plot(
        time_values,
        find_signal(signals, "gfm_dc_voltage"),
        label="GFM-load DC voltage",
    )
    transition_axes[2].axhline(1.0, color="black", linestyle=":", linewidth=0.8, label="DC reference")
    for axis in list([transition_axes[0], transition_axes[1], transition_axes[2]]):
        axis.axvline(4.5, color="black", linestyle="--", linewidth=0.7)
        axis.axvline(5.0, color="black", linestyle="--", linewidth=0.7)
        axis.set_xlim(4.45, 5.25)
        axis.grid(True)
        axis.legend()
        axis.set_xlabel("Time [s]")
    transition_axes[0].set_ylabel("Frequency [Hz]")
    transition_axes[1].set_ylabel("Relative angle [rad]")
    transition_axes[2].set_ylabel("DC voltage [pu]")
    transition_figure.suptitle("Case 2 - mode-transition frequency and phase diagnostics")
    transition_figure.tight_layout()
    transition_figure.savefig(plot_folder / "case_02_mode_transition_diagnostics.png", dpi=180)
    plt.close(transition_figure)


def main() -> None:
    """Build, save, simulate and plot the standalone Case-2 benchmark.

    :return: None.
    """
    time_step: float = 1.0e-5
    stop_time: float = 6.0
    output_folder: Path = Path(__file__).resolve().parent / "results" / "vsc_gfml_startup"
    output_folder.mkdir(parents=True, exist_ok=True)
    grid: gce.MultiCircuit
    devices: list[EditableDevice]
    models: list[Block]
    open_switches: list[gce.Switch]
    grid, devices, models, open_switches = build_network()
    power_flow_results: PowerFlowResults = run_initialization_power_flow(grid, open_switches)
    event_group: EmtEventsGroup = build_event_group(grid, devices, models)
    model_path: Path = output_folder / "vsc_gfml_startup.veragrid"
    gce.save_file(grid=grid, filename=str(model_path))
    print("Saved physical Case-2 model: " + str(model_path))

    initialization_newton_tolerance: float = 1.0e-11
    runtime_newton_tolerance: float = 1.0e-7
    integration_method: DynamicIntegrationMethod = DynamicIntegrationMethod.DaeTrapezoidal
    emt_options: EmtOptions = EmtOptions(
        time_step=time_step,
        simulation_time=stop_time,
        tolerance=runtime_newton_tolerance,
        solver_type=EmtSolverTypes.Automatic,
        initialization_method=EmtInitializationMethod.Auto,
        init_newton_tol=initialization_newton_tolerance,
        integration_method=integration_method,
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
    # Time only the numerical simulation. Model construction, power flow,
    # result export and plot generation are intentionally excluded.
    simulation_start_time_s: float = perf_counter()
    time_values, state_values, derivative_values, well_initialized, converged = solver.simulate(
        boundary_updater=problem,
    )
    simulation_elapsed_time_s: float = perf_counter() - simulation_start_time_s
    print("Case 2 EMT well initialized: " + str(well_initialized))
    print("Case 2 EMT converged: " + str(converged))
    print("Case 2 EMT simulation elapsed time: " + f"{simulation_elapsed_time_s:.3f}" + " s")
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
    signals: list[tuple[str, str, np.ndarray]] = collect_signals(
        problem, state_values, models[0], models[2],
    )
    save_results(output_folder, time_values, state_values, derivative_values, signals)
    plot_results(output_folder, time_values, signals)


if __name__ == "__main__":
    main()
else:
    pass
