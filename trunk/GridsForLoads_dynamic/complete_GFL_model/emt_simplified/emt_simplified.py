# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Run the reduced islanded EMT demonstration of the GridForLoads system.

The circuit retains the complete RES and grid-forming-load EMT templates from
the validated benchmark. It starts from an energized no-load island instead
of replaying the RES black start. Only the external grid, transformer and
diode load are removed. A switched three-phase resistor provides a compact
disturbance after the RES has transferred from GFM to GFL operation.
"""

from pathlib import Path
from time import perf_counter

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.emt_event import EmtEvent
from VeraGridEngine.Devices.Events.emt_events_group import EmtEventsGroup
from VeraGridEngine.Devices.Parents.editable_device import EditableDevice
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.emt_solver_factory import build_emt_solver
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.EMT.solvers.structural_compiled_solver import StructuralCompiledSolver
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Templates.Emt.buses.bus_emt_template import get_bus_emt_template
from VeraGridEngine.Templates.Emt.common.switch_emt_template import get_switch_emt_template
from VeraGridEngine.Templates.Emt.load_characteristics.load_RLC_emt_template import get_shunt_r_emt_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.diagnostic import NewtonDiagnosticsConfig
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from VeraGridEngine.enumerations import (
    DynamicEventTransitionType,
    DynamicIntegrationMethod,
    EmtInitializationMethod,
    EmtSolverTypes,
    GeneratorControlMode,
    ShuntConnectionType,
)
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.gfm_load import get_complete_gfm_load
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.res_converter import get_complete_res_converter
from trunk.GridsForLoads_dynamic.complete_GFL_model.vsc_gfml_startup import (
    collect_signals,
    find_signal,
    get_result_series,
    save_results,
)


def build_network() -> tuple[gce.MultiCircuit, list[EditableDevice], list[Block]]:
    """Build the minimum physical EMT island used by the demonstration.

    Device and model lists are aligned as RES, S3, GFM load, S4 and resistor.
    The complete converter factories are used without changing their control
    equations or internal structure.

    :return: Circuit, aligned static devices and EMT models.
    """
    system_base_mva: float = 4.0
    frequency_hz: float = 50.0
    voltage_base_kv: float = 33.0
    impedance_base_ohm: float = voltage_base_kv * voltage_base_kv / system_base_mva
    grid: gce.MultiCircuit = gce.MultiCircuit(
        name="GridForLoads simplified islanded EMT demo",
        Sbase=system_base_mva,
        fbase=frequency_hz,
    )

    # Separate buses retain the two physical breaker boundaries while avoiding
    # every unused network component from the complete benchmark.
    # The PCC is marked as the initialization angle reference because the RES
    # is the initial GFM device. This does not add an external physical grid.
    bus_pcc: gce.Bus = gce.Bus(name="Island PCC 33 kV", Vnom=voltage_base_kv, is_slack=True)
    bus_gfm_load: gce.Bus = gce.Bus(name="GFM load terminal 33 kV", Vnom=voltage_base_kv)
    bus_resistive_load: gce.Bus = gce.Bus(name="Resistive load terminal 33 kV", Vnom=voltage_base_kv)
    buses: list[gce.Bus] = list([bus_pcc, bus_gfm_load, bus_resistive_load])
    bus: gce.Bus
    for bus in buses:
        grid.add_bus(bus)
        get_bus_emt_template(grid=grid, bus=bus)

    # Static data provide device ratings and EMT parameter mappings. The
    # dynamic model starts from an energized, zero-demand operating point.
    res_generator: gce.Generator = gce.Generator(
        name="RES island-forming converter",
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
        bus_to=bus_gfm_load,
        r=0.001 / impedance_base_ohm,
        x=0.0,
        active=True,
    )
    gfm_load: gce.Load = gce.Load(
        name="2 MW grid-forming load",
        P=0.0,
        Q=0.0,
        P1=0.0,
        P2=0.0,
        P3=0.0,
        Q1=0.0,
        Q2=0.0,
        Q3=0.0,
    )
    resistive_breaker: gce.Switch = gce.Switch(
        name="S4 resistive-load breaker",
        bus_from=bus_pcc,
        bus_to=bus_resistive_load,
        r=0.01 / impedance_base_ohm,
        x=0.0,
        active=False,
    )
    resistive_load: gce.Load = gce.Load(
        name="0.2 MW three-phase resistive disturbance",
        P=0.2,
        Q=0.0,
        P1=0.2 / 3.0,
        P2=0.2 / 3.0,
        P3=0.2 / 3.0,
        Q1=0.0,
        Q2=0.0,
        Q3=0.0,
    )
    gfm_load.conn = ShuntConnectionType.GroundedStar
    resistive_load.conn = ShuntConnectionType.GroundedStar
    grid.add_generator(bus=bus_pcc, api_obj=res_generator)
    grid.add_switch(gfm_breaker)
    grid.add_load(bus=bus_gfm_load, api_obj=gfm_load)
    grid.add_switch(resistive_breaker)
    grid.add_load(bus=bus_resistive_load, api_obj=resistive_load)

    # Instantiate the exact converter templates used by complete_GFL_model.
    # Only the two standard breaker templates and the resistor are additional.
    res_model: Block = get_complete_res_converter(vf=grid.var_factory).block
    gfm_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory,
        signal_controlled=False,
        seed_from_pf_active=False,
        initial_closed=True,
        manual_closed_conductance=impedance_base_ohm / 0.001,
        open_conductance=impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=impedance_base_ohm / 1.0e9,
        algebraic_branch=True,
        name="S3_GFM_load_breaker_EMT",
    ).block
    gfm_load_model: Block = get_complete_gfm_load(vf=grid.var_factory).block
    resistive_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory,
        signal_controlled=False,
        seed_from_pf_active=False,
        initial_closed=False,
        manual_closed_conductance=impedance_base_ohm / 0.01,
        open_conductance=impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=impedance_base_ohm / 1.0e9,
        algebraic_branch=True,
        zero_current_opening=True,
        zero_current_threshold=1.0e-9,
        name="S4_resistive_load_breaker_EMT",
    ).block
    resistive_load_model: Block = get_shunt_r_emt_template(
        vf=grid.var_factory,
        name="Resistive_load_EMT",
    ).block

    # These are the same 4 MVA-base adaptations used by the complete model.
    # No controller dynamics, limits or topology are simplified here.
    gfm_load_model.set_parameter_in_model("r_virtual_emt_pu_GFM_virtual_admittance", 0.04)
    gfm_load_model.set_parameter_in_model("x_virtual_emt_pu_GFM_virtual_admittance", 0.40)
    gfm_load_model.set_parameter_in_model(
        "i_max_emt_pu_GFM_current_limiter",
        0.5 * 1.1 * np.sqrt(2.0),
    )
    gfm_load_model.set_parameter_in_model("r_filter_emt_pu_GFM_current_controller", 0.02)
    gfm_load_model.set_parameter_in_model("x_filter_emt_pu_GFM_current_controller", 0.20)
    # Start from an energized, balanced and unloaded island. The complete RES
    # remains in primitive-GFM mode, while the complete GFM-load converter is
    # energized with Vdc=1 pu but initially draws no DC active power.
    res_model.set_parameter_in_model("P_initial_RES_electrical_plant", 0.0)
    res_model.set_parameter_in_model("Q_initial_RES_electrical_plant", 0.0)
    res_model.set_parameter_in_model("gfm_command_RES_mode_transition", 1.0)
    res_model.set_parameter_in_model("gfl_command_RES_mode_transition", 0.0)
    res_model.set_parameter_in_model("gfm_weight_RES_mode_transition", 1.0)
    res_model.set_parameter_in_model("gfl_weight_RES_mode_transition", 0.0)
    gfm_load_model.set_parameter_in_model("power_command_GFM_dc_load_control", 0.0)
    gfm_load_model.set_parameter_in_model("power_minimum_GFM_dc_load_control", 0.0)
    gfm_load_model.set_parameter_in_model("power_ramp_GFM_dc_load_control", 0.0)

    devices: list[EditableDevice] = list([
        res_generator,
        gfm_breaker,
        gfm_load,
        resistive_breaker,
        resistive_load,
    ])
    models: list[Block] = list([
        res_model,
        gfm_breaker_model,
        gfm_load_model,
        resistive_breaker_model,
        resistive_load_model,
    ])
    device_index: int
    for device_index in range(len(devices)):
        set_emt_model(
            device=devices[device_index],
            model=models[device_index],
            var_factory=grid.var_factory,
        )

    return grid, devices, models


def build_energized_initialization_results(grid: gce.MultiCircuit) -> PowerFlowResults:
    """Build the exact analytical no-load initialization snapshot.

    The initially energized topology has S3 closed, S4 open and no active or
    reactive demand. Its solution is therefore known without an iterative
    power flow: the PCC and GFM-load terminal are at ``1 angle 0`` pu, the
    isolated resistor terminal is de-energized, and every branch current and
    power injection is zero. Storing that solution explicitly also avoids the
    zero-injection switch reduction ambiguity of the static power-flow solver.

    :param grid: Simplified EMT circuit with all dynamic templates attached.
    :return: Dimensionally aligned energized no-load initialization.
    """
    bus_count: int = len(grid.buses)
    branch_count: int = grid.get_branch_number(
        add_vsc=False,
        add_hvdc=False,
        add_switch=True,
    )
    bus_types: np.ndarray = np.full(bus_count, 3, dtype=int)
    bus_types[0] = 1
    results: PowerFlowResults = PowerFlowResults(
        n=bus_count,
        m=branch_count,
        n_hvdc=0,
        n_vsc=0,
        n_gen=len(grid.generators),
        n_batt=len(grid.batteries),
        n_sh=len(grid.shunts),
        bus_names=grid.get_bus_names(),
        branch_names=grid.get_branch_names(
            add_vsc=False,
            add_hvdc=False,
            add_switch=True,
        ),
        hvdc_names=grid.get_hvdc_names(),
        vsc_names=grid.get_vsc_names(),
        gen_names=grid.get_generator_names(),
        batt_names=grid.get_battery_names(),
        sh_names=grid.get_shunt_names(),
        bus_types=bus_types,
    )
    results.voltage[0] = 1.0 + 0.0j
    results.voltage[1] = 1.0 + 0.0j
    results.voltage[2] = 0.0 + 0.0j
    return results


def add_event(grid: gce.MultiCircuit, event_group: EmtEventsGroup,
              device: EditableDevice, parameter: Var, event_name: str,
              start_time: float, end_time: float, value: float,
              transition: DynamicEventTransitionType) -> None:
    """Add one EMT event using the symbolic variable identity.

    :param grid: Circuit receiving the event.
    :param event_group: Simplified-demo event group.
    :param device: Static device owning the parameter.
    :param parameter: Exact symbolic event or mode variable.
    :param event_name: Human-readable event name.
    :param start_time: Event start time in seconds.
    :param end_time: Ramp end time or step time in seconds.
    :param value: Final parameter value.
    :param transition: Step or ramp transition.
    :return: None.
    """
    event: EmtEvent = EmtEvent(
        name=event_name,
        device=device,
        parameter=parameter,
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
    """Create the shortened energized-island and disturbance sequence.

    :param grid: Simplified EMT circuit.
    :param devices: Aligned static-device list from :func:`build_network`.
    :param models: Aligned EMT-model list from :func:`build_network`.
    :return: Event group containing the complete demonstration sequence.
    """
    event_group: EmtEventsGroup = EmtEventsGroup(name="EG_simplified_islanded_EMT_demo")
    grid.add_emt_events_group(event_group)
    discrete_step_offset: float = 1.0e-5
    res_transition: Block = models[0].children[6]
    gfm_dc_control: Block = models[2].children[1]
    res_gfm_command: Var = list(res_transition.event_dict.keys())[0]
    res_gfl_command: Var = list(res_transition.event_dict.keys())[1]
    gfm_power_command: Var = list(gfm_dc_control.event_dict.keys())[0]
    gfm_power_minimum: Var = list(gfm_dc_control.event_dict.keys())[3]
    resistive_breaker_closed: Var = list(models[3].mode_dict.keys())[0]

    # The island is already energized and S3 is closed at t=0. Only its
    # active-power demand is ramped; no voltage-startup event is required.
    add_event(
        grid, event_group, devices[2], gfm_power_command,
        "Start the GFM-load active-power ramp",
        0.1, 0.1, 1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[2], gfm_power_minimum,
        "Enable the GFM-load minimum demand after the ramp",
        1.6 + discrete_step_offset, 1.6 + discrete_step_offset, 0.1,
        DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[0], res_gfm_command,
        "Ramp the RES primitive-GFM weight down",
        1.8, 1.8, 0.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[0], res_gfl_command,
        "Ramp the RES GFL weight up",
        1.8, 1.8, 1.0, DynamicEventTransitionType.Step,
    )

    # A 0.3-second 0.2 MW resistor pulse demonstrates that the GFM load holds
    # island voltage and frequency after the RES has become grid following.
    add_event(
        grid, event_group, devices[3], resistive_breaker_closed,
        "Connect the 0.2 MW resistive disturbance",
        2.5, 2.5, 1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, event_group, devices[3], resistive_breaker_closed,
        "Disconnect the 0.2 MW resistive disturbance",
        2.8, 2.8, 0.0, DynamicEventTransitionType.Step,
    )
    return event_group


def calculate_three_phase_power(voltage_phases_pu: np.ndarray,
                                current_phases_pu: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Calculate instantaneous three-phase active and reactive power.

    :param voltage_phases_pu: Three-by-sample terminal-voltage array in per unit.
    :param current_phases_pu: Three-by-sample injected-current array in per unit.
    :return: Active and reactive power arrays in per unit.
    """
    active_power_pu: np.ndarray = np.sum(voltage_phases_pu * current_phases_pu, axis=0) / 3.0
    reactive_power_pu: np.ndarray = (
        (voltage_phases_pu[0, :] - voltage_phases_pu[1, :]) * current_phases_pu[2, :]
        + (voltage_phases_pu[1, :] - voltage_phases_pu[2, :]) * current_phases_pu[0, :]
        + (voltage_phases_pu[2, :] - voltage_phases_pu[0, :]) * current_phases_pu[1, :]
    ) / (3.0 * np.sqrt(3.0))
    return active_power_pu, reactive_power_pu


def collect_demo_signals(problem: EmtProblemDae, state_values: np.ndarray,
                         models: list[Block]) -> list[tuple[str, str, np.ndarray]]:
    """Collect converter and resistive-disturbance result channels.

    :param problem: Compiled EMT problem.
    :param state_values: Retained state and algebraic solution matrix.
    :param models: Aligned EMT models from :func:`build_network`.
    :return: Named physical and controller result channels.
    """
    signals: list[tuple[str, str, np.ndarray]] = collect_signals(
        problem=problem,
        state_values=state_values,
        res_model=models[0],
        gfm_model=models[2],
    )
    resistive_model: Block = models[4]
    sample_count: int = state_values.shape[0]
    voltage_base_v: float = 33000.0 / np.sqrt(3.0)
    current_base_a: float = 4.0e6 / (3.0 * voltage_base_v)
    phase_names: list[str] = list(["a", "b", "c"])
    voltage_phases_pu: np.ndarray = np.empty((3, sample_count), dtype=float)
    current_phases_pu: np.ndarray = np.empty((3, sample_count), dtype=float)
    phase_index: int
    for phase_index in range(3):
        voltage_phases_pu[phase_index, :] = get_result_series(
            problem, state_values, resistive_model.in_vars[phase_index],
        )
        current_phases_pu[phase_index, :] = get_result_series(
            problem, state_values, resistive_model.out_vars[phase_index],
        )
        signals.append((
            "resistive_voltage_" + phase_names[phase_index],
            "V",
            voltage_phases_pu[phase_index, :] * voltage_base_v,
        ))
        signals.append((
            "resistive_current_" + phase_names[phase_index],
            "A",
            current_phases_pu[phase_index, :] * current_base_a,
        ))
    resistive_p: np.ndarray
    resistive_q: np.ndarray
    resistive_p, resistive_q = calculate_three_phase_power(
        voltage_phases_pu=voltage_phases_pu,
        current_phases_pu=current_phases_pu,
    )
    # The shunt template follows the network injection convention, whereas a
    # demonstration load plot is clearer with positive consumption.
    signals.append(("resistive_p", "pu consumption", -resistive_p))
    signals.append(("resistive_q", "pu consumption", -resistive_q))
    signals.append((
        "gfm_p_consumption",
        "pu consumption",
        -find_signal(signals, "gfm_p"),
    ))
    signals.append((
        "gfm_q_consumption",
        "pu consumption",
        -find_signal(signals, "gfm_q"),
    ))
    return signals


def calculate_centered_cycle_average(series: np.ndarray, sample_period: float,
                                     frequency_hz: float = 50.0) -> np.ndarray:
    """Calculate an edge-preserving centred one-cycle moving average.

    A cumulative-sum implementation keeps post-processing linear in the
    number of EMT samples. Edge padding prevents artificial endpoint drops.

    :param series: Raw EMT signal samples.
    :param sample_period: Retained sample period in seconds.
    :param frequency_hz: Fundamental frequency defining one electrical cycle.
    :return: Series filtered over one fundamental cycle.
    """
    window_samples: int = max(1, int(round(1.0 / (frequency_hz * sample_period))))
    left_padding: int = window_samples // 2
    right_padding: int = window_samples - left_padding - 1
    padded_series: np.ndarray = np.pad(
        series,
        (left_padding, right_padding),
        mode="edge",
    )
    cumulative_sum: np.ndarray = np.empty(padded_series.size + 1, dtype=float)
    cumulative_sum[0] = 0.0
    np.cumsum(padded_series, out=cumulative_sum[1:])
    averaged_series: np.ndarray = (
        cumulative_sum[window_samples:] - cumulative_sum[:-window_samples]
    ) / float(window_samples)
    return averaged_series


def add_event_markers(axis: Axes) -> None:
    """Draw and label the principal demonstration events on one plot axis.

    :param axis: Matplotlib axis receiving the event markers.
    :return: None.
    """
    event_times: list[float] = list([0.1, 1.6, 1.8, 2.5, 2.8])
    event_time: float
    for event_time in event_times:
        axis.axvline(event_time, color="black", linestyle="--", linewidth=0.65, alpha=0.65)
    axis.grid(True)


def plot_emt_and_cycle_average(axis: Axes, time_values: np.ndarray,
                               series: np.ndarray, label: str,
                               sample_period: float) -> None:
    """Plot a faint EMT trace and its readable one-cycle average.

    :param axis: Matplotlib axis receiving both traces.
    :param time_values: EMT sample times in seconds.
    :param series: Raw EMT signal.
    :param label: Legend label for the one-cycle average.
    :param sample_period: Retained EMT sample period in seconds.
    :return: None.
    """
    averaged_series: np.ndarray = calculate_centered_cycle_average(
        series=series,
        sample_period=sample_period,
    )
    raw_line: Line2D = axis.plot(
        time_values,
        series,
        linewidth=0.4,
        alpha=0.16,
        label="_nolegend_",
    )[0]
    axis.plot(
        time_values,
        averaged_series,
        color=raw_line.get_color(),
        linewidth=1.6,
        label=label + " (1-cycle avg)",
    )


def plot_results(output_folder: Path, time_values: np.ndarray,
                 signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Create overview, controller and disturbance plots for the demo.

    :param output_folder: Result directory containing the ``plots`` folder.
    :param time_values: Retained EMT sample times in seconds.
    :param signals: Named result channels from :func:`collect_demo_signals`.
    :return: None.
    """
    plot_folder: Path = output_folder / "plots"
    plot_folder.mkdir(parents=True, exist_ok=True)
    if time_values.size > 1:
        sample_period: float = float(time_values[1] - time_values[0])
    else:
        sample_period = 1.0e-5
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(4, 1, figsize=(13.0, 12.0), sharex=True)
    plot_emt_and_cycle_average(
        axes[0], time_values, find_signal(signals, "res_p"),
        "RES generation P", sample_period,
    )
    plot_emt_and_cycle_average(
        axes[0], time_values, find_signal(signals, "gfm_p_consumption"),
        "GFM-load consumption P", sample_period,
    )
    plot_emt_and_cycle_average(
        axes[0], time_values, find_signal(signals, "resistive_p"),
        "Resistor consumption P", sample_period,
    )
    axes[0].set_ylabel("Generation / consumption P [pu]")
    plot_emt_and_cycle_average(
        axes[1], time_values, find_signal(signals, "res_q"),
        "RES Q injection", sample_period,
    )
    plot_emt_and_cycle_average(
        axes[1], time_values, find_signal(signals, "gfm_q_consumption"),
        "GFM-load Q consumption", sample_period,
    )
    plot_emt_and_cycle_average(
        axes[1], time_values, find_signal(signals, "resistive_q"),
        "Resistor Q consumption", sample_period,
    )
    axes[1].set_ylabel("Q injection / consumption [pu]")
    plot_emt_and_cycle_average(
        axes[2], time_values, find_signal(signals, "res_frequency"),
        "RES PLL/control estimate", sample_period,
    )
    plot_emt_and_cycle_average(
        axes[2], time_values, find_signal(signals, "gfm_frequency"),
        "GFM-load formed frequency", sample_period,
    )
    axes[2].set_ylabel("Frequency [Hz]")
    axes[3].plot(time_values, find_signal(signals, "gfm_dc_voltage"), label="GFM-load Vdc")
    axes[3].plot(time_values, find_signal(signals, "gfm_power_reference"), label="GFM-load P reference")
    axes[3].set_ylabel("DC/control [pu]")
    axes[3].set_xlabel("Time [s]")
    axis: Axes
    for axis in axes:
        add_event_markers(axis)
        axis.legend(loc="best")
    figure.suptitle("Simplified islanded EMT sequence")
    figure.tight_layout()
    figure.savefig(plot_folder / "island_power_frequency_and_dc_response.png", dpi=180)
    plt.close(figure)

    # A focused disturbance plot makes the post-transition GFM support visible.
    disturbance_figure: Figure
    disturbance_axes: np.ndarray
    disturbance_figure, disturbance_axes = plt.subplots(3, 1, figsize=(13.0, 9.0), sharex=True)
    plot_emt_and_cycle_average(
        disturbance_axes[0], time_values, find_signal(signals, "res_p"),
        "RES generation P", sample_period,
    )
    plot_emt_and_cycle_average(
        disturbance_axes[0], time_values, find_signal(signals, "gfm_p_consumption"),
        "GFM-load consumption P", sample_period,
    )
    plot_emt_and_cycle_average(
        disturbance_axes[0], time_values, find_signal(signals, "resistive_p"),
        "Resistor consumption P", sample_period,
    )
    plot_emt_and_cycle_average(
        disturbance_axes[1], time_values, find_signal(signals, "res_frequency"),
        "RES PLL/control estimate", sample_period,
    )
    plot_emt_and_cycle_average(
        disturbance_axes[1], time_values, find_signal(signals, "gfm_frequency"),
        "GFM-load formed frequency", sample_period,
    )
    plot_emt_and_cycle_average(
        disturbance_axes[2], time_values, find_signal(signals, "gfm_v_q"),
        "GFM-load v_q", sample_period,
    )
    disturbance_axes[2].plot(time_values, find_signal(signals, "gfm_dc_voltage"), label="GFM-load Vdc")
    for axis in disturbance_axes:
        axis.set_xlim(2.4, 3.08)
        add_event_markers(axis)
        axis.legend(loc="best")
    disturbance_axes[0].set_ylabel("P [pu]")
    disturbance_axes[1].set_ylabel("Frequency [Hz]")
    disturbance_axes[2].set_ylabel("Voltage [pu]")
    disturbance_axes[2].set_xlabel("Time [s]")
    disturbance_figure.suptitle("GFM-load response to the resistive disturbance")
    disturbance_figure.tight_layout()
    disturbance_figure.savefig(plot_folder / "resistive_disturbance_response.png", dpi=180)
    plt.close(disturbance_figure)

    # Retain phase waveforms around connection and disconnection to verify that
    # the fast EMT waveform remains balanced without storing extra model states.
    abc_figure: Figure
    abc_axes: np.ndarray
    abc_figure, abc_axes = plt.subplots(2, 1, figsize=(13.0, 7.0), sharex=True)
    phase_name: str
    for phase_name in list(["a", "b", "c"]):
        abc_axes[0].plot(
            time_values,
            find_signal(signals, "pcc_voltage_" + phase_name),
            label="PCC v" + phase_name,
        )
        abc_axes[1].plot(
            time_values,
            find_signal(signals, "resistive_current_" + phase_name),
            label="R i" + phase_name,
        )
    for axis in abc_axes:
        axis.set_xlim(2.47, 2.57)
        add_event_markers(axis)
        axis.legend(loc="best")
    abc_axes[0].set_ylabel("Voltage [V]")
    abc_axes[1].set_ylabel("Current [A]")
    abc_axes[1].set_xlabel("Time [s]")
    abc_figure.suptitle("EMT waveforms at resistive-load connection")
    abc_figure.tight_layout()
    abc_figure.savefig(plot_folder / "resistive_connection_abc_waveforms.png", dpi=180)
    plt.close(abc_figure)


def main() -> int:
    """Build, save and simulate the simplified islanded EMT demonstration.

    :return: Zero after convergence or two when the EMT solver does not converge.
    """
    time_step: float = 1.0e-5
    stop_time: float = 3.1
    case_folder: Path = Path(__file__).resolve().parent
    output_folder: Path = case_folder / "results"
    output_folder.mkdir(parents=True, exist_ok=True)
    grid: gce.MultiCircuit
    devices: list[EditableDevice]
    models: list[Block]
    grid, devices, models = build_network()
    power_flow_results: PowerFlowResults = build_energized_initialization_results(grid=grid)
    event_group: EmtEventsGroup = build_event_group(grid=grid, devices=devices, models=models)
    model_path: Path = case_folder / "emt_simplified.veragrid"
    gce.save_file(grid=grid, filename=str(model_path))
    print("Saved simplified physical EMT model: " + str(model_path))

    # Use the exact fixed-step trapezoidal settings employed by the complete
    # benchmark so any response change comes from removed devices, not solver settings.
    initialization_newton_tolerance: float = 1.0e-11
    runtime_newton_tolerance: float = 1.0e-7
    integration_method: DynamicIntegrationMethod = DynamicIntegrationMethod.DaeTrapezoidal
    emt_options: EmtOptions = EmtOptions(
        time_step=time_step,
        simulation_time=stop_time,
        tolerance=runtime_newton_tolerance,
        solver_type=EmtSolverTypes.StructuralCompiled,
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
    # Build through the EMT factory so the selected StructuralCompiled solver
    # is actually used. Instantiating JitAdSolver directly would silently
    # ignore ``emt_options.solver_type`` and dominate the webinar run time.
    solver: StructuralCompiledSolver = build_emt_solver(
        options=emt_options,
        problem=problem,
        t0=0.0,
        t_end=stop_time,
        h=time_step,
        method=emt_options.integration_method,
        newton_diag_config=diagnostics,
    )
    time_values: np.ndarray
    state_values: np.ndarray
    derivative_values: np.ndarray
    well_initialized: bool
    converged: bool
    simulation_start_time_s: float = perf_counter()
    time_values, state_values, derivative_values, well_initialized, converged = solver.simulate(
        boundary_updater=problem,
    )
    simulation_elapsed_time_s: float = perf_counter() - simulation_start_time_s
    print("Simplified EMT well initialized: " + str(well_initialized))
    print("Simplified EMT converged: " + str(converged))
    print("Simplified EMT simulation elapsed time: " + f"{simulation_elapsed_time_s:.3f}" + " s")

    status_lines: list[str] = list([
        "time_step_seconds=" + str(time_step),
        "stop_time_seconds=" + str(stop_time),
        "solver_type=" + str(emt_options.solver_type),
        "integration_method=" + str(integration_method),
        "well_initialized=" + str(well_initialized),
        "converged=" + str(converged),
        "simulation_elapsed_seconds=" + str(simulation_elapsed_time_s),
    ])
    (output_folder / "solver_status.txt").write_text(
        "\n".join(status_lines) + "\n",
        encoding="utf-8",
    )
    if state_values.shape[0] > 0:
        signals: list[tuple[str, str, np.ndarray]] = collect_demo_signals(
            problem=problem,
            state_values=state_values,
            models=models,
        )
        save_results(
            output_folder=output_folder,
            time_values=time_values,
            state_values=state_values,
            derivative_values=derivative_values,
            signals=signals,
        )
        plot_results(output_folder=output_folder, time_values=time_values, signals=signals)
    else:
        pass

    if converged:
        return 0
    else:
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
else:
    pass
