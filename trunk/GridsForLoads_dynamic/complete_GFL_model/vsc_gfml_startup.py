# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Case 2: start the RES/VSC and connect the grid-forming load.

The file builds only the PCC, the RES converter, S3 and the GFM load. It
writes ``results/vsc_gfml_startup/vsc_gfml_startup.veragrid``, containing only
``EG_02_vsc_gfml_startup``, and produces startup comparison plots.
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
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Templates.Emt.switch_emt_template import get_switch_emt_template
from VeraGridEngine.Utils.Symbolic.block import Block, build_name_to_var_lookup
from VeraGridEngine.Utils.Symbolic.bus_emt_template import get_bus_emt_template
from VeraGridEngine.Utils.Symbolic.diagnostic import NewtonDiagnosticsConfig
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from VeraGridEngine.enumerations import (
    BranchImpedanceMode,
    DynamicEventTransitionType,
    DynamicIntegrationMethod,
    EmtInitializationMethod,
    EmtSolverTypes,
    GeneratorControlMode,
    ShuntConnectionType,
    SolverType,
)
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.gfm_load import get_complete_gfm_load
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.res_converter import get_complete_res_converter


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
    # The reference CSV shows the energized PCC almost entirely on the GFM
    # q-axis at connection. With the inverse Park convention used by the SLX,
    # this requires the same -pi/2 initial phase as the black-start PLL.
    lagfm.init_eqs[lagfm.state_vars[0]] = initial_pll_angle

    state_variable: Var
    for state_variable in virtual_admittance.state_vars:
        virtual_admittance.init_eqs[state_variable] = zero_value
    for state_variable in current_controller.state_vars:
        current_controller.init_eqs[state_variable] = zero_value

    # Keep the isolated GFM converter voltage loop dormant until S3 connects it
    # to the energized island. Otherwise, its nominal voltage reference excites
    # the controller while the terminal has no electrical reference.
    gfm_model.set_parameter_in_model("v_q_ref_GFM_virtual_admittance", 0.0)
    gfm_model.set_parameter_in_model("v_d_ref_GFM_virtual_admittance", 0.0)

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
    """Build the reduced RES, S3 and GFM-load network for Case 2.

    :return: Grid, aligned static devices/models and initially open switches.
    """
    system_base_mva: float = 4.0
    frequency_hz: float = 50.0
    lv_impedance_base_ohm: float = 33.0 * 33.0 / system_base_mva
    grid: gce.MultiCircuit = gce.MultiCircuit(
        name="Case 2 - RES and GFM-load startup",
        Sbase=system_base_mva,
        fbase=frequency_hz,
    )

    # S3 is the only topology boundary required by this cumulative prefix.
    bus_pcc: gce.Bus = gce.Bus(name="Black-start island PCC 33 kV", Vnom=33.0)
    bus_gfm: gce.Bus = gce.Bus(name="GFM load terminal 33 kV", Vnom=33.0)
    buses: list[gce.Bus] = list([bus_pcc, bus_gfm])
    bus: gce.Bus
    for bus in buses:
        grid.add_bus(bus)
        get_bus_emt_template(grid=grid, bus=bus)

    res_generator: gce.Generator = gce.Generator(
        name="RES black-start converter",
        P=0.0,
        Q=0.0,
        vset=1.0,
        control_mode=GeneratorControlMode.Q,
        Snom=system_base_mva,
        freq=frequency_hz,
        Pmin=0.0,
        Pmax=system_base_mva,
    )
    gfm_breaker: gce.Switch = gce.Switch(
        name="S3 GFM-load connection breaker",
        bus_from=bus_pcc,
        bus_to=bus_gfm,
        r=0.001 / lv_impedance_base_ohm,
        x=0.0,
        active=False,
    )
    gfm_load: gce.Load = gce.Load(
        name="2 MW grid-forming load",
        P=2.0,
        Q=0.0,
        P1=2.0 / 3.0,
        P2=2.0 / 3.0,
        P3=2.0 / 3.0,
        Q1=0.0,
        Q2=0.0,
        Q3=0.0,
    )
    gfm_load.conn = ShuntConnectionType.GroundedStar
    grid.add_generator(bus=bus_pcc, api_obj=res_generator)
    grid.add_switch(gfm_breaker)
    grid.add_load(bus=bus_gfm, api_obj=gfm_load)

    res_model: Block = get_complete_res_converter(vf=grid.var_factory).block
    gfm_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory,
        signal_controlled=False,
        seed_from_pf_active=False,
        initial_closed=False,
        open_conductance=lv_impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=lv_impedance_base_ohm / 1.0e9,
        algebraic_branch=True,
        name="S3_GFM_load_breaker_EMT",
    ).block
    gfm_model: Block = get_complete_gfm_load(vf=grid.var_factory).block

    zero_value: Expr = grid.var_factory.add_const(0.0)
    configure_res_for_black_start(res_model, zero_value)
    gfm_model.set_parameter_in_model("r_virtual_emt_pu_GFM_virtual_admittance", 0.04)
    gfm_model.set_parameter_in_model("x_virtual_emt_pu_GFM_virtual_admittance", 0.40)
    gfm_model.set_parameter_in_model("i_max_emt_pu_GFM_current_limiter", 0.5 * 1.1 * np.sqrt(2.0))
    gfm_model.set_parameter_in_model("r_filter_emt_pu_GFM_current_controller", 0.02)
    gfm_model.set_parameter_in_model("x_filter_emt_pu_GFM_current_controller", 0.20)
    configure_gfm_load_for_black_start(gfm_model, zero_value)

    devices: list[EditableDevice] = list([res_generator, gfm_breaker, gfm_load])
    models: list[Block] = list([res_model, gfm_breaker_model, gfm_model])
    device_index: int
    for device_index in range(len(devices)):
        set_emt_model(
            device=devices[device_index],
            model=models[device_index],
            var_factory=grid.var_factory,
        )
    return grid, devices, models, list([gfm_breaker])


def run_initialization_power_flow(grid: gce.MultiCircuit,
                                  open_switches: list[gce.Switch]) -> PowerFlowResults:
    """Run and validate the zero-voltage power flow used by the EMT DAE.

    :param grid: Reduced Case-2 circuit.
    :param open_switches: Switches that must remain open during initialization.
    :return: Zero-voltage balanced power-flow results.
    """
    switch: gce.Switch
    for switch in open_switches:
        if switch.active:
            raise RuntimeError("Black-start initialization requires an open switch: " + switch.name)
        else:
            pass
    power_flow_options: PowerFlowOptions = PowerFlowOptions(
        solver_type=SolverType.NR,
        retry_with_other_methods=False,
        verbose=0,
        initialize_with_existing_solution=True,
        tolerance=1.0e-8,
        max_iter=50,
        control_q=False,
        control_taps_modules=False,
        control_taps_phase=False,
        control_remote_voltage=False,
        orthogonalize_controls=False,
        apply_temperature_correction=False,
        branch_impedance_tolerance_mode=BranchImpedanceMode.Specified,
        distributed_slack=False,
        ignore_single_node_islands=False,
        trust_radius=1.0,
        backtracking_parameter=0.05,
        use_stored_guess=False,
        initialize_angles=False,
        generate_report=False,
    )
    power_flow: PowerFlowDriver = PowerFlowDriver(grid=grid, options=power_flow_options)
    power_flow.run()
    power_flow_results: PowerFlowResults = power_flow.results
    maximum_voltage: float = float(np.max(np.abs(power_flow_results.voltage)))
    print("Power flow converged: " + str(bool(power_flow_results.converged)))
    print(power_flow_results.get_bus_df())
    if maximum_voltage <= 1.0e-12:
        pass
    else:
        raise RuntimeError("Case 2 power flow energized the dead island.")
    return power_flow_results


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

    # A Simulink discrete Step retains its old output at the configured time
    # and exposes the new value at the following fixed-step sample. Apply that
    # one-sample offset to reproduce the exported 10 microsecond time series.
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
        1.75 + discrete_step_offset, 1.75 + discrete_step_offset,
        np.sqrt(2.0), DynamicEventTransitionType.Step,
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
        2.25 + discrete_step_offset, 2.25 + discrete_step_offset, 1.0,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[0], models[0], "gfm_command_RES_mode_transition",
        "Ramp the RES primitive-GFM weight down",
        4.5 + discrete_step_offset, 4.5 + discrete_step_offset, 0.0,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[0], models[0], "gfl_command_RES_mode_transition",
        "Ramp the RES GFL weight up",
        4.5 + discrete_step_offset, 4.5 + discrete_step_offset, 1.0,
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
    res_measurement: Block = res_model.children[3]
    res_transition: Block = res_model.children[6]
    gfm_plant: Block = gfm_model.children[0]
    gfm_dc_control: Block = gfm_model.children[1]
    gfm_lagfm: Block = gfm_model.children[4]
    gfm_measurement: Block = gfm_model.children[5]
    phase_voltage_base_v: float = 33000.0 / np.sqrt(3.0)
    current_base_a: float = 4.0e6 / (3.0 * phase_voltage_base_v)
    phase_names: list[str] = list(["a", "b", "c"])
    phase_index: int
    for phase_index in range(3):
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
            get_result_series(problem, state_values, gfm_plant.out_vars[phase_index]) * current_base_a,
        ))

    signals.append(("res_p", "pu", get_result_series(problem, state_values, res_plant.out_vars[3])))
    signals.append(("res_q", "pu", get_result_series(problem, state_values, res_plant.out_vars[4])))
    signals.append(("res_v_q", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[0])))
    signals.append(("res_v_d", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[1])))
    signals.append(("res_i_q", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[2])))
    signals.append(("res_i_d", "pu peak", get_result_series(problem, state_values, res_measurement.out_vars[3])))
    signals.append(("res_frequency", "Hz", get_result_series(problem, state_values, res_transition.out_vars[1]) / (2.0 * np.pi)))
    signals.append(("gfm_p", "pu", get_result_series(problem, state_values, gfm_plant.out_vars[3])))
    signals.append(("gfm_dc_voltage", "pu", get_result_series(problem, state_values, gfm_plant.out_vars[4])))
    signals.append(("gfm_dc_current", "pu", get_result_series(problem, state_values, gfm_plant.out_vars[5])))
    signals.append(("gfm_power_reference", "pu", get_result_series(problem, state_values, gfm_dc_control.out_vars[1])))
    signals.append(("gfm_v_q", "pu peak", get_result_series(problem, state_values, gfm_measurement.out_vars[0])))
    signals.append(("gfm_v_d", "pu peak", get_result_series(problem, state_values, gfm_measurement.out_vars[1])))
    signals.append(("gfm_i_q", "pu peak", get_result_series(problem, state_values, gfm_measurement.out_vars[2])))
    signals.append(("gfm_i_d", "pu peak", get_result_series(problem, state_values, gfm_measurement.out_vars[3])))
    signals.append(("gfm_frequency", "Hz", get_result_series(problem, state_values, gfm_lagfm.out_vars[1]) / (2.0 * np.pi)))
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
    print("Saved reduced Case-2 model: " + str(model_path))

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
    time_values, state_values, derivative_values, well_initialized, converged = solver.simulate(
        boundary_updater=problem,
    )
    print("Case 2 EMT well initialized: " + str(well_initialized))
    print("Case 2 EMT converged: " + str(converged))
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
