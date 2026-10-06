# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Case 3: black-start the island and perform both load tests.

Only the RES, GFM load, resistive load, diode rectifier and their three
breakers are built. The saved model contains only ``EG_03_island_load_tests``.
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
from VeraGridEngine.Templates.Emt.load_RLC_emt_template import get_shunt_r_emt_template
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
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.diode_rectifier import get_complete_diode_rectifier
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.gfm_load import get_complete_gfm_load
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.res_converter import get_complete_res_converter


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


def configure_res_for_black_start(res_model: Block) -> None:
    """Set the RES to zero-voltage primitive-GFM operation.

    :param res_model: Complete RES converter block.
    :return: None.
    """
    res_model.set_parameter_in_model("P_initial_RES_electrical_plant", 0.0)
    res_model.set_parameter_in_model("Q_initial_RES_electrical_plant", 0.0)
    res_model.set_parameter_in_model("v_q_ref_RES_virtual_admittance", 0.0)
    res_model.set_parameter_in_model("v_d_ref_RES_virtual_admittance", 0.0)
    res_model.set_parameter_in_model("gfm_command_RES_mode_transition", 1.0)
    res_model.set_parameter_in_model("gfl_command_RES_mode_transition", 0.0)
    res_model.set_parameter_in_model("gfm_weight_RES_mode_transition", 1.0)
    res_model.set_parameter_in_model("gfl_weight_RES_mode_transition", 0.0)


def configure_gfm_for_black_start(gfm_model: Block, zero_value: Expr) -> None:
    """Reset the disconnected GFM-load control memories.

    :param gfm_model: Complete GFM-load block.
    :param zero_value: Symbolic zero from the circuit variable factory.
    :return: None.
    """
    pll: Block = gfm_model.children[2]
    lagfm: Block = gfm_model.children[4]
    virtual_admittance: Block = gfm_model.children[6]
    current_controller: Block = gfm_model.children[8]
    pll.init_eqs[pll.state_vars[0]] = gfm_model.children[0].event_dict[
        get_model_variable(gfm_model.children[0], "omega_initial_GFM_load_electrical_plant")
    ]
    initial_angle: Expr = zero_value - np.pi / 2.0
    pll.init_eqs[pll.state_vars[1]] = initial_angle
    delayed_angle: Var = list(pll.mode_dict.keys())[0]
    pll.mode_dict[delayed_angle] = initial_angle
    lagfm.init_eqs[lagfm.state_vars[0]] = zero_value
    state_variable: Var
    for state_variable in virtual_admittance.state_vars:
        virtual_admittance.init_eqs[state_variable] = zero_value
    for state_variable in current_controller.state_vars:
        current_controller.init_eqs[state_variable] = zero_value
    gfm_model.set_parameter_in_model("power_command_GFM_dc_load_control", 0.0)
    gfm_model.set_parameter_in_model("power_ramp_GFM_dc_load_control", 0.0)
    gfm_model.set_parameter_in_model("sync_start_command_GFM_synchronizer", 0.0)
    gfm_model.set_parameter_in_model("initially_synchronized_GFM_synchronizer", 0.0)
    gfm_model.set_parameter_in_model("sync_start_ramp_GFM_synchronizer", 0.0)
    gfm_model.set_parameter_in_model("qualified_delay_GFM_synchronizer", 0.0)
    gfm_model.set_parameter_in_model("close_latch_GFM_synchronizer", 0.0)
    gfm_model.set_parameter_in_model("limited_adjustment_GFM_synchronizer", 0.0)


def configure_rectifier_for_black_start(rectifier_model: Block) -> None:
    """Start the isolated diode bridge with an uncharged DC link.

    :param rectifier_model: Complete diode-rectifier block.
    :return: None.
    """
    rectifier_model.set_parameter_in_model("initial_dc_voltage_pu_Rectifier_DC_capacitor", 0.0)
    rectifier_model.set_parameter_in_model("initial_load_current_pu_Rectifier_DC_capacitor", 0.0)
    rectifier_model.set_parameter_in_model("initial_dc_voltage_pu_Rectifier_DC_resistor", 0.0)
    rectifier_model.set_parameter_in_model("initial_dc_voltage_pu_Rectifier_node_balance", 0.0)


def build_network() -> tuple[gce.MultiCircuit, list[EditableDevice], list[Block], list[gce.Switch]]:
    """Build the four-bus island used by the cumulative Case-3 sequence.

    :return: Grid, aligned static devices/models and initially open switches.
    """
    system_base_mva: float = 4.0
    frequency_hz: float = 50.0
    lv_impedance_base_ohm: float = 33.0 * 33.0 / system_base_mva
    grid: gce.MultiCircuit = gce.MultiCircuit(
        name="Case 3 - island load tests", Sbase=system_base_mva, fbase=frequency_hz,
    )
    bus_pcc: gce.Bus = gce.Bus(name="Black-start island PCC 33 kV", Vnom=33.0)
    bus_gfm: gce.Bus = gce.Bus(name="GFM load terminal 33 kV", Vnom=33.0)
    bus_resistive: gce.Bus = gce.Bus(name="Resistive load terminal 33 kV", Vnom=33.0)
    bus_rectifier: gce.Bus = gce.Bus(name="Diode rectifier terminal 33 kV", Vnom=33.0)
    buses: list[gce.Bus] = list([bus_pcc, bus_gfm, bus_resistive, bus_rectifier])
    bus: gce.Bus
    for bus in buses:
        grid.add_bus(bus)
        get_bus_emt_template(grid=grid, bus=bus)

    res_generator: gce.Generator = gce.Generator(
        name="RES black-start converter", P=0.0, Q=0.0, vset=1.0,
        control_mode=GeneratorControlMode.Q, Snom=system_base_mva,
        freq=frequency_hz, Pmin=0.0, Pmax=system_base_mva,
    )
    gfm_breaker: gce.Switch = gce.Switch(
        name="S3 GFM-load connection breaker", bus_from=bus_pcc, bus_to=bus_gfm,
        r=0.001 / lv_impedance_base_ohm, x=0.0, active=False,
    )
    resistive_breaker: gce.Switch = gce.Switch(
        name="S4 resistive-load breaker", bus_from=bus_pcc, bus_to=bus_resistive,
        r=0.01 / lv_impedance_base_ohm, x=0.0, active=False,
    )
    rectifier_breaker: gce.Switch = gce.Switch(
        name="S5 diode-rectifier breaker", bus_from=bus_pcc, bus_to=bus_rectifier,
        r=0.01 / lv_impedance_base_ohm, x=0.0, active=False,
    )
    gfm_load: gce.Load = gce.Load(
        name="2 MW grid-forming load", P=2.0, Q=0.0,
        P1=2.0 / 3.0, P2=2.0 / 3.0, P3=2.0 / 3.0,
        Q1=0.0, Q2=0.0, Q3=0.0,
    )
    resistive_load: gce.Load = gce.Load(
        name="0.5 MW three-phase resistive load", P=0.5, Q=0.0,
        P1=0.5 / 3.0, P2=0.5 / 3.0, P3=0.5 / 3.0,
        Q1=0.0, Q2=0.0, Q3=0.0,
    )
    rectifier_load: gce.Load = gce.Load(
        name="0.5 MW six-pulse diode load", P=0.5, Q=0.0,
        P1=0.5 / 3.0, P2=0.5 / 3.0, P3=0.5 / 3.0,
        Q1=0.0, Q2=0.0, Q3=0.0,
    )
    load: gce.Load
    for load in list([gfm_load, resistive_load, rectifier_load]):
        load.conn = ShuntConnectionType.GroundedStar
    grid.add_generator(bus=bus_pcc, api_obj=res_generator)
    grid.add_switch(gfm_breaker)
    grid.add_load(bus=bus_gfm, api_obj=gfm_load)
    grid.add_switch(resistive_breaker)
    grid.add_load(bus=bus_resistive, api_obj=resistive_load)
    grid.add_switch(rectifier_breaker)
    grid.add_load(bus=bus_rectifier, api_obj=rectifier_load)

    res_model: Block = get_complete_res_converter(vf=grid.var_factory).block
    gfm_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False, open_conductance=lv_impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=lv_impedance_base_ohm / 1.0e9,
        algebraic_branch=True, name="S3_GFM_load_breaker_EMT",
    ).block
    gfm_model: Block = get_complete_gfm_load(vf=grid.var_factory).block
    resistive_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False, open_conductance=lv_impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=lv_impedance_base_ohm / 1.0e9,
        algebraic_branch=True, name="S4_resistive_load_breaker_EMT",
    ).block
    resistive_model: Block = get_shunt_r_emt_template(
        vf=grid.var_factory, name="Resistive_load_EMT",
    ).block
    rectifier_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False, open_conductance=lv_impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=lv_impedance_base_ohm / 1.0e9,
        algebraic_branch=True, name="S5_rectifier_breaker_EMT",
    ).block
    rectifier_model: Block = get_complete_diode_rectifier(vf=grid.var_factory).block

    configure_res_for_black_start(res_model)
    gfm_model.set_parameter_in_model("r_virtual_emt_pu_GFM_virtual_admittance", 0.04)
    gfm_model.set_parameter_in_model("x_virtual_emt_pu_GFM_virtual_admittance", 0.40)
    gfm_model.set_parameter_in_model("i_max_emt_pu_GFM_current_limiter", 0.5 * 1.1 * np.sqrt(2.0))
    gfm_model.set_parameter_in_model("r_filter_emt_pu_GFM_current_controller", 0.02)
    gfm_model.set_parameter_in_model("x_filter_emt_pu_GFM_current_controller", 0.20)
    zero_value: Expr = grid.var_factory.add_const(0.0)
    configure_gfm_for_black_start(gfm_model, zero_value)
    configure_rectifier_for_black_start(rectifier_model)

    devices: list[EditableDevice] = list([
        res_generator, gfm_breaker, gfm_load, resistive_breaker,
        resistive_load, rectifier_breaker, rectifier_load,
    ])
    models: list[Block] = list([
        res_model, gfm_breaker_model, gfm_model, resistive_breaker_model,
        resistive_model, rectifier_breaker_model, rectifier_model,
    ])
    device_index: int
    for device_index in range(len(devices)):
        set_emt_model(
            device=devices[device_index], model=models[device_index],
            var_factory=grid.var_factory,
        )
    return grid, devices, models, list([gfm_breaker, resistive_breaker, rectifier_breaker])


def run_initialization_power_flow(grid: gce.MultiCircuit,
                                  open_switches: list[gce.Switch]) -> PowerFlowResults:
    """Run and validate the all-open, zero-voltage Case-3 power flow.

    :param grid: Reduced Case-3 circuit.
    :param open_switches: S3, S4 and S5, which must be open.
    :return: Balanced zero-voltage power-flow results.
    """
    switch: gce.Switch
    for switch in open_switches:
        if switch.active:
            raise RuntimeError("Black-start initialization requires an open switch: " + switch.name)
        else:
            pass
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1.0e-8, max_iter=50,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=False, orthogonalize_controls=False,
        apply_temperature_correction=False,
        branch_impedance_tolerance_mode=BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=False,
        initialize_angles=False, generate_report=False,
    )
    driver: PowerFlowDriver = PowerFlowDriver(grid=grid, options=options)
    driver.run()
    results: PowerFlowResults = driver.results
    maximum_voltage: float = float(np.max(np.abs(results.voltage)))
    print("Power flow converged: " + str(bool(results.converged)))
    print(results.get_bus_df())
    if maximum_voltage <= 1.0e-12:
        pass
    else:
        raise RuntimeError("Case 3 power flow energized the dead island.")
    return results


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
    add_event(grid, group, devices[0], models[0], "v_q_ref_RES_virtual_admittance",
              "Ramp RES voltage reference", 1.0e-5, 1.5, np.sqrt(2.0), DynamicEventTransitionType.Ramp)
    add_event(grid, group, devices[1], models[1], "switch_closed_mode",
              "Close S3", 1.75, 1.75, 1.0, DynamicEventTransitionType.Step)
    add_event(grid, group, devices[2], models[2], "power_command_GFM_dc_load_control",
              "Start GFM-load power ramp", 2.25, 2.25, 1.0, DynamicEventTransitionType.Step)
    add_event(grid, group, devices[0], models[0], "gfm_command_RES_mode_transition",
              "Ramp RES GFM weight down", 4.5, 4.5, 0.0, DynamicEventTransitionType.Step)
    add_event(grid, group, devices[0], models[0], "gfl_command_RES_mode_transition",
              "Ramp RES GFL weight up", 4.5, 4.5, 1.0, DynamicEventTransitionType.Step)
    add_event(grid, group, devices[3], models[3], "switch_closed_mode",
              "Close S4 resistive load", 6.0, 6.0, 1.0, DynamicEventTransitionType.Step)
    add_event(grid, group, devices[3], models[3], "switch_closed_mode",
              "Open S4 resistive load", 8.0, 8.0, 0.0, DynamicEventTransitionType.Step)
    add_event(grid, group, devices[5], models[5], "switch_closed_mode",
              "Close S5 diode rectifier", 9.5, 9.5, 1.0, DynamicEventTransitionType.Step)
    add_event(grid, group, devices[5], models[5], "switch_closed_mode",
              "Open S5 diode rectifier", 11.5, 11.5, 0.0, DynamicEventTransitionType.Step)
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
    res_transition: Block = models[0].children[6]
    gfm_plant: Block = models[2].children[0]
    gfm_lagfm: Block = models[2].children[4]
    rectifier_model: Block = models[6]
    node_balance: Block = rectifier_model.children[-1]
    voltage_base: float = 33000.0 / np.sqrt(3.0)
    current_base: float = 4.0e6 / (3.0 * voltage_base)
    phase_names: list[str] = list(["a", "b", "c"])
    phase_index: int
    for phase_index in range(3):
        signals.append(("pcc_voltage_" + phase_names[phase_index], "V",
                        get_series(problem, values, res_plant.in_vars[phase_index]) * voltage_base))
        signals.append(("res_current_" + phase_names[phase_index], "A",
                        get_series(problem, values, res_plant.out_vars[phase_index]) * current_base))
        signals.append(("rectifier_current_" + phase_names[phase_index], "A",
                        get_series(problem, values, rectifier_model.out_vars[phase_index]) * current_base))
    signals.append(("res_p", "pu", get_series(problem, values, res_plant.out_vars[3])))
    signals.append(("res_q", "pu", get_series(problem, values, res_plant.out_vars[4])))
    signals.append(("res_frequency", "Hz", get_series(problem, values, res_transition.out_vars[1]) / (2.0 * np.pi)))
    signals.append(("gfm_p", "pu", get_series(problem, values, gfm_plant.out_vars[3])))
    signals.append(("gfm_dc_voltage", "pu", get_series(problem, values, gfm_plant.out_vars[4])))
    signals.append(("gfm_frequency", "Hz", get_series(problem, values, gfm_lagfm.out_vars[1]) / (2.0 * np.pi)))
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
    print("Saved reduced Case-3 model: " + str(model_path))

    initialization_newton_tolerance: float = 1.0e-11
    runtime_newton_tolerance: float = 1.0e-7
    integration_method: DynamicIntegrationMethod = DynamicIntegrationMethod.DaeTrapezoidal
    emt_options: EmtOptions = EmtOptions(
        time_step=time_step, simulation_time=stop_time, tolerance=runtime_newton_tolerance,
        solver_type=EmtSolverTypes.Automatic,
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
    time_values, state_values, derivative_values, well_initialized, converged = solver.simulate(
        boundary_updater=problem,
    )
    print("Case 3 EMT well initialized: " + str(well_initialized))
    print("Case 3 EMT converged: " + str(converged))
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
    signals: list[tuple[str, str, np.ndarray]] = collect_signals(problem, state_values, models)
    save_results(output_folder, time_values, state_values, derivative_values, signals)
    plot_results(output_folder, time_values, signals)


if __name__ == "__main__":
    main()
else:
    pass
