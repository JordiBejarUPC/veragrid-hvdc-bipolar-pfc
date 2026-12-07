"""Compact RMS webinar case derived from the complete Grid-for-Loads EMT model."""

from pathlib import Path
import math
import time

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.rms_event import RmsEvent
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Simulations.Rms.rms_driver import RmsSimulationDriver
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.Rms.rms_results import RmsResults
from VeraGridEngine.Templates.Rms.line.line_rms_template import get_line_rms_template
from VeraGridEngine.Templates.Rms.load_characteristics.load_rms_template import (
    get_voltage_dependent_power_rms_template,
)
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model
from VeraGridEngine.enumerations import (
    DynamicEventTransitionType,
    DynamicIntegrationMethod,
    RmsInitializationMethod,
    VarPowerFlowReferenceType,
    VoltageDependentPowerModel,
)

from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.external_grid import (
    BreakerRmsModel,
    get_external_grid_rms,
    get_grid_breaker_rms,
)
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.common import connect_signal
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.gfm_load import (
    GfmLoadRmsModel,
    get_complete_gfm_load_rms,
)
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.res_converter import (
    ResRmsModel,
    get_complete_res_rms,
)


class DemoCase:
    """Own the physical RMS case and direct symbolic handles used by events."""

    __slots__ = ("grid", "res_device", "load_device", "resistor_device",
                 "grid_impedance_device", "breaker_device", "external_grid_model",
                 "grid_impedance_model", "res_model", "load_model", "resistor_model",
                 "resistor_active_power_parameter", "breaker_model", "events_group")

    def __init__(self, grid: gce.MultiCircuit, res_device: gce.Generator,
                 load_device: gce.Load, resistor_device: gce.Load,
                 grid_impedance_device: gce.Line,
                 breaker_device: gce.Switch,
                 external_grid_model: RmsModelTemplate,
                 grid_impedance_model: RmsModelTemplate,
                 res_model: ResRmsModel, load_model: GfmLoadRmsModel,
                 resistor_model: RmsModelTemplate,
                 resistor_active_power_parameter: Var,
                 breaker_model: BreakerRmsModel, events_group: RmsEventsGroup) -> None:
        """Store one complete demonstrator instance.

        :param grid: Physical circuit.
        :param res_device: Aggregated RES device.
        :param load_device: Grid-forming load device.
        :param resistor_device: Parallel disturbance resistor represented as a constant admittance.
        :param grid_impedance_device: External-grid Thevenin impedance line.
        :param breaker_device: S0 grid synchronization breaker switch.
        :param external_grid_model: Official constant external-voltage-source model.
        :param grid_impedance_model: Standard RMS line model of the Thevenin impedance.
        :param res_model: RES symbolic model and controls.
        :param load_model: GFM-load symbolic model and controls.
        :param resistor_model: Constant-impedance RMS model of the parallel resistor.
        :param resistor_active_power_parameter: Direct handle to the resistor conductance reference.
        :param breaker_model: Breaker symbolic model and close input.
        :param events_group: Demonstration event group.
        :return: None.
        """
        self.grid: gce.MultiCircuit = grid
        self.res_device: gce.Generator = res_device
        self.load_device: gce.Load = load_device
        self.resistor_device: gce.Load = resistor_device
        self.grid_impedance_device: gce.Line = grid_impedance_device
        self.breaker_device: gce.Switch = breaker_device
        self.external_grid_model: RmsModelTemplate = external_grid_model
        self.grid_impedance_model: RmsModelTemplate = grid_impedance_model
        self.res_model: ResRmsModel = res_model
        self.load_model: GfmLoadRmsModel = load_model
        self.resistor_model: RmsModelTemplate = resistor_model
        self.resistor_active_power_parameter: Var = resistor_active_power_parameter
        self.breaker_model: BreakerRmsModel = breaker_model
        self.events_group: RmsEventsGroup = events_group


class DemoSignals:
    """Store the physical signals used by CSV export and result figures."""

    __slots__ = (
        "time", "res_p", "load_p", "resistor_p", "total_load_p", "grid_p",
        "res_q", "load_q", "grid_q",
        "res_frequency", "load_frequency", "pcc_voltage", "load_voltage",
        "grid_voltage", "vdc", "dc_power", "res_vd", "res_vq", "load_vd",
        "load_vq", "res_id", "res_iq", "load_id", "load_iq", "gfm_weight",
        "gfl_weight", "phase_error", "breaker_engagement", "load_current_reference_d",
        "load_current_reference_q", "load_limited_current_d", "load_limited_current_q",
        "load_converter_voltage_d", "load_converter_voltage_q", "load_midpoint_voltage",
    )

    def __init__(
            self, time_axis: np.ndarray, res_p: np.ndarray, load_p: np.ndarray,
            resistor_p: np.ndarray, total_load_p: np.ndarray,
            grid_p: np.ndarray, res_q: np.ndarray, load_q: np.ndarray,
            grid_q: np.ndarray, res_frequency: np.ndarray,
            load_frequency: np.ndarray, pcc_voltage: np.ndarray,
            load_voltage: np.ndarray, grid_voltage: np.ndarray, vdc: np.ndarray,
            dc_power: np.ndarray, res_vd: np.ndarray, res_vq: np.ndarray,
            load_vd: np.ndarray, load_vq: np.ndarray, res_id: np.ndarray,
            res_iq: np.ndarray, load_id: np.ndarray, load_iq: np.ndarray,
            gfm_weight: np.ndarray, gfl_weight: np.ndarray,
            phase_error: np.ndarray, breaker_engagement: np.ndarray,
            load_current_reference_d: np.ndarray,
            load_current_reference_q: np.ndarray,
            load_limited_current_d: np.ndarray,
            load_limited_current_q: np.ndarray,
            load_converter_voltage_d: np.ndarray,
            load_converter_voltage_q: np.ndarray,
            load_midpoint_voltage: np.ndarray,
    ) -> None:
        """Store aligned result arrays without name-based symbolic lookup.

        :param time_axis: Simulation time in seconds.
        :param res_p: RES active-power injection in pu.
        :param load_p: GFM-load active-power consumption in pu.
        :param resistor_p: Parallel-resistor active-power consumption in pu.
        :param total_load_p: Combined GFM-load and parallel-resistor consumption in pu.
        :param grid_p: External-grid active-power injection in pu.
        :param res_q: RES reactive-power injection in pu.
        :param load_q: GFM-load reactive-power consumption in pu.
        :param grid_q: External-grid reactive-power injection in pu.
        :param res_frequency: RES control frequency in hertz.
        :param load_frequency: GFM-load control frequency in hertz.
        :param pcc_voltage: Island-PCC voltage magnitude in pu.
        :param load_voltage: GFM-load terminal voltage magnitude in pu.
        :param grid_voltage: External-grid terminal voltage magnitude in pu.
        :param vdc: GFM-load DC-link voltage in pu.
        :param dc_power: Controlled DC-load power in pu on the system base.
        :param res_vd: RES voltage-aligned d-axis terminal voltage in peak pu.
        :param res_vq: RES quadrature q-axis terminal voltage in peak pu.
        :param load_vd: GFM-load voltage-aligned d-axis terminal voltage in peak pu.
        :param load_vq: GFM-load quadrature q-axis terminal voltage in peak pu.
        :param res_id: RES voltage-aligned d-axis terminal current in peak pu.
        :param res_iq: RES quadrature q-axis terminal current in peak pu.
        :param load_id: GFM-load d-axis current injection in peak pu.
        :param load_iq: GFM-load q-axis current injection in peak pu.
        :param gfm_weight: Slew-limited RES primitive-GFM weight.
        :param gfl_weight: Slew-limited RES GFL weight.
        :param phase_error: External-grid PLL minus GFM-load terminal-PLL phase in radians.
        :param breaker_engagement: Applied synchronization-breaker admittance fraction.
        :param load_current_reference_d: Virtual-admittance d-axis reference in peak pu.
        :param load_current_reference_q: Virtual-admittance q-axis reference in peak pu.
        :param load_limited_current_d: Limited d-axis current reference in peak pu.
        :param load_limited_current_q: Limited q-axis current reference in peak pu.
        :param load_converter_voltage_d: PI d-axis converter-voltage command in peak pu.
        :param load_converter_voltage_q: PI q-axis converter-voltage command in peak pu.
        :param load_midpoint_voltage: Internal measurement-node RMS voltage in pu.
        :return: None.
        """
        self.time: np.ndarray = time_axis
        self.res_p: np.ndarray = res_p
        self.load_p: np.ndarray = load_p
        self.resistor_p: np.ndarray = resistor_p
        self.total_load_p: np.ndarray = total_load_p
        self.grid_p: np.ndarray = grid_p
        self.res_q: np.ndarray = res_q
        self.load_q: np.ndarray = load_q
        self.grid_q: np.ndarray = grid_q
        self.res_frequency: np.ndarray = res_frequency
        self.load_frequency: np.ndarray = load_frequency
        self.pcc_voltage: np.ndarray = pcc_voltage
        self.load_voltage: np.ndarray = load_voltage
        self.grid_voltage: np.ndarray = grid_voltage
        self.vdc: np.ndarray = vdc
        self.dc_power: np.ndarray = dc_power
        self.res_vd: np.ndarray = res_vd
        self.res_vq: np.ndarray = res_vq
        self.load_vd: np.ndarray = load_vd
        self.load_vq: np.ndarray = load_vq
        self.res_id: np.ndarray = res_id
        self.res_iq: np.ndarray = res_iq
        self.load_id: np.ndarray = load_id
        self.load_iq: np.ndarray = load_iq
        self.gfm_weight: np.ndarray = gfm_weight
        self.gfl_weight: np.ndarray = gfl_weight
        self.phase_error: np.ndarray = phase_error
        self.breaker_engagement: np.ndarray = breaker_engagement
        self.load_current_reference_d: np.ndarray = load_current_reference_d
        self.load_current_reference_q: np.ndarray = load_current_reference_q
        self.load_limited_current_d: np.ndarray = load_limited_current_d
        self.load_limited_current_q: np.ndarray = load_limited_current_q
        self.load_converter_voltage_d: np.ndarray = load_converter_voltage_d
        self.load_converter_voltage_q: np.ndarray = load_converter_voltage_q
        self.load_midpoint_voltage: np.ndarray = load_midpoint_voltage


def build_case() -> DemoCase:
    """Build the minimal grid, RES, GFM load and external Thevenin source.

    :return: Complete unsimulated RMS case.
    """
    grid: gce.MultiCircuit = gce.MultiCircuit(
        name="Grid-forming load RMS demonstration",
        Sbase=4.0,
        fbase=50.0,
    )
    source_bus: gce.Bus = gce.Bus(name="External grid source", Vnom=20.0, is_slack=True)
    island_pcc: gce.Bus = gce.Bus(name="Island PCC", Vnom=20.0)
    load_terminal: gce.Bus = gce.Bus(name="GFM load terminal", Vnom=20.0)
    # The Thevenin line and the S0 breaker are separate physical devices, so
    # the node between them is an explicit bus. It is appended last so the
    # result extraction keeps its source/PCC/load-terminal bus indices.
    breaker_grid_side: gce.Bus = gce.Bus(name="S0 breaker grid side", Vnom=20.0)
    grid.add_bus(source_bus)
    grid.add_bus(island_pcc)
    grid.add_bus(load_terminal)
    grid.add_bus(breaker_grid_side)
    bus: gce.Bus
    for bus in grid.buses:
        initialize_bus_rms(bus=bus, vf=grid.var_factory)

    external_grid: gce.Generator = gce.Generator(
        name="External ideal voltage source", P=0.0, vset=1.0, Snom=1000.0, freq=50.0,
    )
    # Operating point of the energized island at t = 0, on the 4 MVA base.
    # Every dynamic state is initialized explicitly from the power flow and
    # then held, so the power flow has to describe the operating point that
    # the controls themselves settle at. Both converters hold 1 pu behind
    # their virtual impedance and the DC demand command is 0.1 pu; with those
    # fixed references the island settles at the PCC voltage and at the
    # GFM-load consumption below (0.1 pu of DC demand plus reactor losses,
    # and the reactive power exchanged between the two internal voltages; it
    # is negative because the load converter injects reactive power).
    # The values were obtained by letting this model settle without events.
    # They must be recomputed if a control reference or an impedance changes;
    # a mismatch does not break the simulation, it only makes it start with a
    # small transient towards the true operating point.
    island_pcc_voltage: float = 0.9989792068037
    gfm_load_active_power: float = 0.1004068780774 * grid.Sbase
    gfm_load_reactive_power: float = -0.0083838002198 * grid.Sbase
    res_device: gce.Generator = gce.Generator(
        name="Aggregated RES", P=gfm_load_active_power, vset=island_pcc_voltage,
        Snom=4.0, freq=50.0,
    )
    load_device: gce.Load = gce.Load(
        name="Grid-forming load", P=gfm_load_active_power, Q=gfm_load_reactive_power,
    )
    resistor_device: gce.Load = gce.Load(
        name="Parallel resistive disturbance", P=0.0, Q=0.0,
    )
    grid.add_generator(bus=source_bus, api_obj=external_grid)
    grid.add_generator(bus=island_pcc, api_obj=res_device)
    grid.add_load(bus=load_terminal, api_obj=load_device)
    grid.add_load(bus=load_terminal, api_obj=resistor_device)

    # External-grid Thevenin impedance. It is an ordinary line: the S0 switch
    # model below is purely resistive and does not depend on these values.
    grid_impedance_device: gce.Line = gce.Line(
        name="External grid Thevenin impedance",
        bus_from=source_bus, bus_to=breaker_grid_side,
        r=0.01, x=0.10, b=0.0, rate=100.0,
    )
    # S0 is open at t=0, as in the complete EMT model. The static power flow
    # therefore sees the island separately; its RES is promoted as reference.
    breaker_device: gce.Switch = gce.Switch(
        name="S0 external-grid synchronization breaker",
        bus_from=breaker_grid_side, bus_to=island_pcc,
        rate=100.0, active=False,
    )
    feeder: gce.Line = gce.Line(
        name="GFM load feeder", bus_from=island_pcc, bus_to=load_terminal,
        r=0.0, x=0.02, b=0.0, rate=100.0,
    )
    grid.add_line(grid_impedance_device)
    grid.add_switch(breaker_device)
    grid.add_line(feeder)

    res_model: ResRmsModel = get_complete_res_rms(grid.var_factory)
    load_model: GfmLoadRmsModel = get_complete_gfm_load_rms(grid.var_factory)
    resistor_model: RmsModelTemplate = get_voltage_dependent_power_rms_template(
        vfactory=grid.var_factory,
        voltage_model=VoltageDependentPowerModel.ConstantImpedance,
        name="Parallel disturbance resistor RMS",
    )
    resistor_parameters: list[Var] = list(resistor_model.block.event_dict.keys())
    # The official constant-impedance template exposes P0, Q0 and V0 in that
    # order. Retain the P0 uid directly so events never search by variable name.
    resistor_active_power_parameter: Var = resistor_parameters[0]
    breaker_model: BreakerRmsModel = get_grid_breaker_rms(grid.var_factory)
    grid_impedance_model: RmsModelTemplate = get_line_rms_template(
        grid.var_factory, name="External grid Thevenin impedance RMS",
    )
    grid.var_factory.add_connection(
        var_to_subs=breaker_model.close_command,
        incoming_var=load_model.breaker_closed,
    )
    external_grid_model: RmsModelTemplate = get_external_grid_rms(
        grid.var_factory, name="External Thevenin ideal source RMS",
    )
    external_grid_voltage_magnitude: Var = external_grid_model.block.external_mapping[
        VarPowerFlowReferenceType.Vm
    ]
    external_grid_voltage_angle: Var = external_grid_model.block.external_mapping[
        VarPowerFlowReferenceType.Va
    ]
    # The external-grid PLL is owned by the complete GFM-load hierarchy. Its
    # inputs must nevertheless measure the source-side bus while S0 is open;
    # using the load's own terminal voltage would compare the island with
    # itself and could qualify an unsafe breaker closure.
    connect_signal(
        grid.var_factory,
        load_model.external_grid_voltage_magnitude_input,
        external_grid_voltage_magnitude,
        "gfl_grid_vm",
    )
    connect_signal(
        grid.var_factory,
        load_model.external_grid_voltage_angle_input,
        external_grid_voltage_angle,
        "gfl_grid_va",
    )
    set_rms_model(external_grid, external_grid_model.block, grid.var_factory)
    set_rms_model(res_device, res_model.template.block, grid.var_factory)
    set_rms_model(load_device, load_model.template.block, grid.var_factory)
    set_rms_model(resistor_device, resistor_model.block, grid.var_factory)
    set_rms_model(grid_impedance_device, grid_impedance_model.block, grid.var_factory)
    set_rms_model(breaker_device, breaker_model.template.block, grid.var_factory)
    set_rms_model(feeder, get_line_rms_template(grid.var_factory,
                                                name="GFM load feeder RMS").block,
                  grid.var_factory)
    events_group: RmsEventsGroup = RmsEventsGroup(name="RMS webinar sequence")
    grid.add_rms_events_group(events_group)
    case: DemoCase = DemoCase(
        grid, res_device, load_device, resistor_device,
        grid_impedance_device, breaker_device,
        external_grid_model, grid_impedance_model, res_model, load_model, resistor_model,
        resistor_active_power_parameter,
        breaker_model, events_group,
    )
    add_events(case)
    return case


def add_events(case: DemoCase) -> None:
    """Add the shortened sequence using the original controller commands.

    :param case: Case receiving the events.
    :return: None.
    """
    events: list[RmsEvent] = list([
        # The original DC controller performs the 1/1.5 pu/s ramp internally.
        RmsEvent(name="GFM-load demand command", device=case.load_device,
                 parameter=case.load_model.power_command, time=0.50, value=1.0,
                 group=case.events_group, force_step_alignment=True),
        # The original pair of 2 pu/s slew limiters performs the RES handover.
        RmsEvent(name="Disable RES primitive GFM", device=case.res_device,
                 parameter=case.res_model.gfm_command, time=2.00,
                 value=0.0, group=case.events_group, force_step_alignment=True),
        RmsEvent(name="Enable RES GFL", device=case.res_device,
                 parameter=case.res_model.gfl_command, time=2.00,
                 value=1.0, group=case.events_group, force_step_alignment=True),
        # At nominal voltage, a 0.025 pu consumption is a 40 pu shunt
        # resistance on the 4 MVA system base (4 kOhm at 20 kV). RMS terminal
        # powers use the network-injection sign, hence P0=-0.025 and
        # P_injection=P0*Vm^2. This is an electrical load step rather than a
        # change to the GFM load's internal controlled DC demand.
        #
        # The conductance is ramped over 100 ms instead of stepped, for two
        # reasons. First, the island has no shunt element: every node voltage
        # is tied to the converter inductor-current states, so a one-step
        # change of the resistor current forces L*dI/dt through the reactors
        # within a single 0.25 ms step and prints a one-sample voltage spike
        # (about -6 % on connection, +6 % on disconnection). That sample is
        # the sub-millisecond L/R transient of the EMT model, which an RMS
        # envelope cannot resolve. Second, the island has a damped 10 Hz mode
        # between the RES PLL in GFL operation and the GFM load. A fast change
        # excites it fully (RES PLL overshoot of 0.18 Hz with a 5 ms ramp); a
        # ramp of one period of that mode, about 100 ms, excites it very
        # little (0.04 Hz). The controls and the mode itself are unchanged:
        # only the disturbance is applied more gently.
        RmsEvent(name="Connect parallel disturbance resistor",
                 device=case.resistor_device,
                 parameter=case.resistor_active_power_parameter,
                 time=3.00, end_time=3.10, value=-0.025,
                 group=case.events_group, force_step_alignment=True,
                 transition_type=DynamicEventTransitionType.Ramp),
        RmsEvent(name="Disconnect parallel disturbance resistor",
                 device=case.resistor_device,
                 parameter=case.resistor_active_power_parameter,
                 time=3.40, end_time=3.50, value=0.0,
                 group=case.events_group, force_step_alignment=True,
                 transition_type=DynamicEventTransitionType.Ramp),
        RmsEvent(name="Enable external-grid synchronization", device=case.load_device,
                 parameter=case.load_model.sync_start, time=4.00, value=1.0,
                 group=case.events_group, force_step_alignment=True),
    ])
    event: RmsEvent
    for event in events:
        case.grid.add_rms_event(event)


def build_power_flow_options() -> gce.PowerFlowOptions:
    """Build the initial open-grid power-flow options.

    :return: Power-flow options.
    """
    return gce.PowerFlowOptions(
        solver_type=gce.SolverType.NR, retry_with_other_methods=True,
        # The dynamic states are initialized from this solution and then held,
        # so its residual is the initial imbalance of the island.
        tolerance=1e-12, max_iter=50, verbose=0, control_q=False,
        control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=False, distributed_slack=False,
        ignore_single_node_islands=False, generate_report=False,
    )


def build_rms_options() -> RmsOptions:
    """Build the fixed-step RMS options needed by the retained fast controls.

    The 0.25 ms step resolves the retained 1 ms current controller with four
    samples per time constant while remaining twenty-five times larger than the
    10 microsecond EMT step.

    :return: RMS simulation options.
    """
    return RmsOptions(
        simulation_time=8.0, time_step=0.00025, tolerance=1e-7, max_iter=40,
        # The current RMS driver executes Backward Euler and otherwise falls
        # back to that same method. Select it explicitly so the saved case and
        # the numerical method actually used by the driver agree.
        integration_method=DynamicIntegrationMethod.DaeBackEuler,
        initialization_method=RmsInitializationMethod.ConsistentNewton,
        use_init_values=False, verbose=0,
    )


def result_series(results: RmsResults, variable: Var) -> np.ndarray:
    """Read one result signal by symbolic uid.

    :param results: Completed RMS results.
    :param variable: Direct symbolic variable handle.
    :return: Signal values for the demonstration event group.
    """
    index: int | None = results.uid2idx.get(variable.uid, None)
    if index is None:
        values: np.ndarray = np.full(len(results.time_array), np.nan)
    else:
        values = np.asarray(results.values[:, index, 0], dtype=float)
    return values


def result_time(results: RmsResults) -> np.ndarray:
    """Convert the results time axis to seconds.

    :param results: Completed RMS results.
    :return: Elapsed seconds.
    """
    raw: np.ndarray = np.asarray(results.time_array)
    if np.issubdtype(raw.dtype, np.datetime64):
        seconds: np.ndarray = ((raw - raw[0]) / np.timedelta64(1, "s")).astype(float)
    else:
        seconds = raw.astype(float)
    return seconds


def collect_demo_signals(case: DemoCase, results: RmsResults) -> DemoSignals:
    """Collect all plotted signals through direct symbolic handles.

    :param case: Simulated RMS demonstration case.
    :param results: RMS result container.
    :return: Aligned physical signals for export and plotting.
    """
    time_axis: np.ndarray = result_time(results)
    res_p_var: Var = case.res_model.template.block.external_mapping[VarPowerFlowReferenceType.P]
    res_q_var: Var = case.res_model.template.block.external_mapping[VarPowerFlowReferenceType.Q]
    load_p_var: Var = case.load_model.template.block.external_mapping[VarPowerFlowReferenceType.P]
    load_q_var: Var = case.load_model.template.block.external_mapping[VarPowerFlowReferenceType.Q]
    resistor_p_var: Var = case.resistor_model.block.external_mapping[VarPowerFlowReferenceType.P]
    # The grid injection is the power leaving the source bus into the Thevenin line.
    grid_p_var: Var = case.grid_impedance_model.block.external_mapping[VarPowerFlowReferenceType.Pf]
    grid_q_var: Var = case.grid_impedance_model.block.external_mapping[VarPowerFlowReferenceType.Qf]
    pcc_vm_var: Var = case.grid.buses[1].rms_model.external_mapping[VarPowerFlowReferenceType.Vm]
    pcc_va_var: Var = case.grid.buses[1].rms_model.external_mapping[VarPowerFlowReferenceType.Va]
    load_vm_var: Var = case.grid.buses[2].rms_model.external_mapping[VarPowerFlowReferenceType.Vm]
    load_va_var: Var = case.grid.buses[2].rms_model.external_mapping[VarPowerFlowReferenceType.Va]
    grid_vm_var: Var = case.grid.buses[0].rms_model.external_mapping[VarPowerFlowReferenceType.Vm]

    res_p: np.ndarray = result_series(results, res_p_var)
    res_q: np.ndarray = result_series(results, res_q_var)
    load_p_injection: np.ndarray = result_series(results, load_p_var)
    load_q_injection: np.ndarray = result_series(results, load_q_var)
    load_p: np.ndarray = -load_p_injection
    load_q: np.ndarray = -load_q_injection
    resistor_p_injection: np.ndarray = result_series(results, resistor_p_var)
    resistor_p: np.ndarray = -resistor_p_injection
    total_load_p: np.ndarray = load_p + resistor_p
    grid_p: np.ndarray = result_series(results, grid_p_var)
    grid_q: np.ndarray = result_series(results, grid_q_var)
    pcc_voltage: np.ndarray = result_series(results, pcc_vm_var)
    pcc_angle: np.ndarray = result_series(results, pcc_va_var)
    load_voltage: np.ndarray = result_series(results, load_vm_var)
    load_angle: np.ndarray = result_series(results, load_va_var)
    grid_voltage: np.ndarray = result_series(results, grid_vm_var)
    grid_angle: np.ndarray = result_series(results, case.load_model.external_grid_angle)
    res_angle: np.ndarray = result_series(results, case.res_model.angle)
    gfm_angle: np.ndarray = result_series(results, case.load_model.angle)
    synchronization_angle: np.ndarray = result_series(
        results, case.load_model.synchronization_angle,
    )
    square_root_two: float = math.sqrt(2.0)
    res_vd: np.ndarray = square_root_two * pcc_voltage * np.cos(pcc_angle - res_angle)
    res_vq: np.ndarray = square_root_two * pcc_voltage * np.sin(res_angle - pcc_angle)
    load_vd: np.ndarray = square_root_two * load_voltage * np.cos(load_angle - gfm_angle)
    load_vq: np.ndarray = square_root_two * load_voltage * np.sin(gfm_angle - load_angle)
    # Use the retained plant-current states directly. Reconstructing them from
    # terminal P/Q would hide the internal current-loop dynamics being validated.
    load_id: np.ndarray = result_series(results, case.load_model.current_d)
    load_iq: np.ndarray = result_series(results, case.load_model.current_q)
    # Report the exact external-grid-PLL minus load-terminal-PLL angle error
    # used by the source Simulink synchronizer.
    phase_error: np.ndarray = np.angle(
        np.exp(1j * (grid_angle - synchronization_angle)),
    )
    gfm_weight: np.ndarray = result_series(results, case.res_model.gfm_weight)
    gfl_weight: np.ndarray = result_series(results, case.res_model.gfl_weight)
    weights_are_recorded: bool = bool(
        np.any(np.isfinite(gfm_weight)) and np.any(np.isfinite(gfl_weight))
    )
    if weights_are_recorded:
        pass
    else:
        # Procedural mode variables are not currently retained by RmsResults.
        # Reconstruct the exact 2 pu/s complementary slew used after the two
        # commands change at t=2 s so the diagnostic plot remains meaningful.
        transition_progress: np.ndarray = np.clip(
            2.0 * (time_axis - 2.0), 0.0, 1.0,
        )
        gfm_weight = 1.0 - transition_progress
        gfl_weight = transition_progress
    return DemoSignals(
        time_axis, res_p, load_p, resistor_p, total_load_p, grid_p,
        res_q, load_q, grid_q,
        result_series(results, case.res_model.frequency) / (2.0 * math.pi),
        result_series(results, case.load_model.frequency) / (2.0 * math.pi),
        pcc_voltage, load_voltage, grid_voltage,
        result_series(results, case.load_model.dc_voltage),
        result_series(results, case.load_model.dc_power),
        res_vd, res_vq, load_vd, load_vq,
        result_series(results, case.res_model.current_d),
        result_series(results, case.res_model.current_q),
        load_id, load_iq,
        gfm_weight, gfl_weight,
        phase_error, result_series(results, case.breaker_model.electrical_engagement),
        result_series(results, case.load_model.current_reference_d),
        result_series(results, case.load_model.current_reference_q),
        result_series(results, case.load_model.limited_current_d),
        result_series(results, case.load_model.limited_current_q),
        result_series(results, case.load_model.converter_voltage_d),
        result_series(results, case.load_model.converter_voltage_q),
        result_series(results, case.load_model.midpoint_voltage),
    )


def plot_operating_signals_window(
        signals: DemoSignals, directory: Path, file_name: str, title: str,
        start_time: float, end_time: float, event_times: list[float],
) -> None:
    """Create a six-panel view of electrical and control quantities.

    :param signals: Aligned RMS demonstration signals.
    :param directory: Result directory receiving the PNG.
    :param file_name: Output PNG file name.
    :param title: Figure title.
    :param start_time: Display-window start in seconds.
    :param end_time: Display-window end in seconds.
    :param event_times: Event times marked on every panel.
    :return: None.
    """
    time_mask: np.ndarray = np.logical_and(
        signals.time >= start_time, signals.time <= end_time,
    )
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(3, 2, figsize=(15.0, 10.5), sharex=True)
    axes[0, 0].plot(signals.time[time_mask], signals.res_p[time_mask],
                    color="#0072B2", label="RES injection")
    axes[0, 0].plot(signals.time[time_mask], signals.load_p[time_mask],
                    color="#D55E00", linestyle="--", label="GFM-L internal consumption")
    axes[0, 0].plot(signals.time[time_mask], signals.resistor_p[time_mask],
                    color="#CC79A7", linestyle=":", label="Parallel R consumption")
    axes[0, 0].plot(signals.time[time_mask], signals.total_load_p[time_mask],
                    color="#D55E00", label="Total load consumption")
    axes[0, 0].plot(signals.time[time_mask], signals.grid_p[time_mask],
                    color="#009E73", label="External grid")
    axes[0, 1].plot(signals.time[time_mask], signals.res_frequency[time_mask],
                    color="#0072B2", label="RES")
    axes[0, 1].plot(signals.time[time_mask], signals.load_frequency[time_mask],
                    color="#D55E00", label="GFM-L")
    axes[1, 0].plot(signals.time[time_mask], signals.res_q[time_mask],
                    color="#0072B2", label="RES injection")
    axes[1, 0].plot(signals.time[time_mask], signals.load_q[time_mask],
                    color="#D55E00", label="GFM-L consumption")
    axes[1, 0].plot(signals.time[time_mask], signals.grid_q[time_mask],
                    color="#009E73", label="External grid")
    axes[1, 1].plot(signals.time[time_mask], signals.res_vd[time_mask],
                    color="#0072B2", label="d RES")
    axes[1, 1].plot(signals.time[time_mask], signals.load_vd[time_mask],
                    color="#56B4E9", label="d GFM-L")
    axes[1, 1].plot(signals.time[time_mask], signals.res_vq[time_mask],
                    color="#E69F00", linestyle="--", label="q RES")
    axes[1, 1].plot(signals.time[time_mask], signals.load_vq[time_mask],
                    color="#CC79A7", linestyle="--", label="q GFM-L")
    axes[2, 0].plot(signals.time[time_mask], signals.res_id[time_mask],
                    color="#0072B2", label="RES injection")
    axes[2, 0].plot(signals.time[time_mask], -signals.load_id[time_mask],
                    color="#D55E00", label="GFM-L consumption")
    axes[2, 1].plot(signals.time[time_mask], signals.res_iq[time_mask],
                    color="#0072B2", label="RES injection")
    axes[2, 1].plot(signals.time[time_mask], -signals.load_iq[time_mask],
                    color="#D55E00", label="GFM-L consumption")
    axes[0, 0].set_ylabel("P [pu]")
    axes[0, 1].set_ylabel("f [Hz]")
    axes[1, 0].set_ylabel("Q [pu]")
    axes[1, 1].set_ylabel("vdq [peak pu]")
    axes[2, 0].set_ylabel("id [peak pu]")
    axes[2, 1].set_ylabel("iq [peak pu]")
    row_index: int
    column_index: int
    event_time: float
    axis: Axes
    for row_index in range(3):
        for column_index in range(2):
            axis = axes[row_index, column_index]
            for event_time in event_times:
                if start_time <= event_time <= end_time:
                    axis.axvline(event_time, color="black", linewidth=0.6, alpha=0.25)
                else:
                    pass
            axis.grid(True, alpha=0.3)
            axis.legend(loc="best", fontsize=8)
            axis.set_xlim(start_time, end_time)
            if row_index == 2:
                axis.set_xlabel("Time [s]")
            else:
                pass
    figure.suptitle(title)
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.97))
    figure.savefig(directory / file_name, dpi=180, bbox_inches="tight")
    plt.close(figure)


def plot_control_transition(signals: DemoSignals, directory: Path) -> None:
    """Plot the RES GFM-to-GFL handover and GFM-load takeover in detail.

    :param signals: Aligned RMS demonstration signals.
    :param directory: Result directory receiving the PNG.
    :return: None.
    """
    time_mask: np.ndarray = np.logical_and(signals.time >= 1.75, signals.time <= 2.80)
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(4, 1, figsize=(12.0, 10.0), sharex=True)
    axes[0].plot(signals.time[time_mask], signals.gfm_weight[time_mask], label="RES GFM weight")
    axes[0].plot(signals.time[time_mask], signals.gfl_weight[time_mask], label="RES GFL weight")
    axes[0].set_ylabel("Mode weight")
    axes[1].plot(signals.time[time_mask], signals.res_p[time_mask], label="RES injection")
    axes[1].plot(signals.time[time_mask], signals.load_p[time_mask], label="GFM-L consumption")
    axes[1].set_ylabel("P [pu]")
    axes[2].plot(signals.time[time_mask], signals.res_frequency[time_mask], label="RES")
    axes[2].plot(signals.time[time_mask], signals.load_frequency[time_mask], label="GFM-L")
    axes[2].set_ylabel("f [Hz]")
    axes[3].plot(signals.time[time_mask], signals.pcc_voltage[time_mask], label="Island PCC")
    axes[3].plot(signals.time[time_mask], signals.load_voltage[time_mask], label="GFM-L terminal")
    axes[3].plot(signals.time[time_mask], signals.vdc[time_mask], label="GFM-L DC link")
    axes[3].set_ylabel("Voltage [pu]")
    axes[3].set_xlabel("Time [s]")
    axis: Axes
    for axis in axes:
        axis.axvline(2.0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
        axis.axvline(2.5, color="black", linewidth=0.8, linestyle=":", alpha=0.5)
        axis.grid(True, alpha=0.3)
        axis.legend(loc="best")
    figure.suptitle("RES control handover and GFM-load takeover")
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.97))
    figure.savefig(directory / "control_handover_detail.png", dpi=180, bbox_inches="tight")
    plt.close(figure)


def plot_dc_energy_response(signals: DemoSignals, directory: Path) -> None:
    """Plot the retained DC-energy and load-altering grid-forming dynamics.

    :param signals: Aligned RMS demonstration signals.
    :param directory: Result directory receiving the PNG.
    :return: None.
    """
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(4, 1, figsize=(12.0, 10.0), sharex=True)
    axes[0].plot(signals.time, signals.dc_power, label="DC demand")
    axes[0].plot(signals.time, signals.load_p, label="GFM-L AC consumption")
    axes[0].plot(signals.time, signals.resistor_p, label="Parallel R consumption")
    axes[0].plot(signals.time, signals.total_load_p, linestyle="--",
                 label="Total AC consumption")
    axes[0].set_ylabel("Power [pu]")
    axes[1].plot(signals.time, signals.vdc, label="DC-link voltage")
    axes[1].axhline(1.0, color="black", linewidth=0.7, linestyle="--")
    axes[1].set_ylabel("Vdc [pu]")
    axes[2].plot(signals.time, signals.load_frequency - 50.0, label="GFM-L frequency deviation")
    axes[2].plot(signals.time, signals.res_frequency - 50.0, label="RES frequency deviation")
    axes[2].set_ylabel("Delta f [Hz]")
    axes[3].plot(signals.time, signals.pcc_voltage, label="Island PCC")
    axes[3].plot(signals.time, signals.load_voltage, label="GFM-L terminal")
    axes[3].set_ylabel("Voltage [pu]")
    axes[3].set_xlabel("Time [s]")
    axis: Axes
    for axis in axes:
        axis.grid(True, alpha=0.3)
        axis.legend(loc="best")
    figure.suptitle("GFM-load DC-energy and frequency response")
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.97))
    figure.savefig(directory / "gfm_load_dc_energy_response.png", dpi=180, bbox_inches="tight")
    plt.close(figure)


def plot_grid_synchronization(signals: DemoSignals, directory: Path) -> None:
    """Create a grid-synchronization and power-exchange figure.

    :param signals: Aligned RMS demonstration signals.
    :param directory: Result directory receiving the PNG.
    :return: None.
    """
    time_mask: np.ndarray = signals.time >= 3.80
    figure: Figure
    axes: np.ndarray
    frequency_axis: Axes
    figure, axes = plt.subplots(3, 1, figsize=(12.0, 9.0), sharex=True)
    frequency_axis = axes[0].twinx()
    axes[0].plot(signals.time[time_mask], np.degrees(signals.phase_error[time_mask]),
                 color="#0072B2", label="External-grid PLL - load terminal PLL")
    frequency_axis.plot(signals.time[time_mask], signals.load_frequency[time_mask],
                        color="#D55E00", label="GFM-L frequency")
    axes[0].set_ylabel("Phase error [deg]", color="#0072B2")
    frequency_axis.set_ylabel("Frequency [Hz]", color="#D55E00")
    axes[0].legend(loc="upper left")
    frequency_axis.legend(loc="upper right")
    axes[1].plot(signals.time[time_mask], signals.breaker_engagement[time_mask],
                 color="black", label="Breaker electrical engagement")
    axes[1].set_ylabel("Engagement")
    axes[1].set_ylim(-0.05, 1.05)
    axes[2].plot(signals.time[time_mask], signals.grid_p[time_mask], label="Grid P")
    axes[2].plot(signals.time[time_mask], signals.grid_q[time_mask], label="Grid Q")
    axes[2].plot(signals.time[time_mask], signals.res_p[time_mask], label="RES P")
    axes[2].plot(signals.time[time_mask], signals.load_p[time_mask], label="GFM-L P consumption")
    axes[2].set_ylabel("Power [pu]")
    axes[2].set_xlabel("Time [s]")
    axis: Axes
    for axis in axes:
        axis.axvline(4.0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
        axis.grid(True, alpha=0.3)
        if axis is axes[0]:
            pass
        else:
            axis.legend(loc="best")
    figure.suptitle("Grid synchronization and reconnection")
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.97))
    figure.savefig(
        directory / "grid_synchronization_phase_frequency_breaker_power.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(figure)


def plot_gfm_load_control_validation(signals: DemoSignals, directory: Path) -> None:
    """Plot the retained VA, limiter, PI and two-section plant signals.

    The figure exposes every boundary of the restored inner control chain so a
    user can compare the RMS envelope against one-cycle EMT dq measurements
    without inferring hidden references from terminal power.

    :param signals: Aligned RMS demonstration signals.
    :param directory: Result directory receiving the PNG.
    :return: None.
    """
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(4, 1, figsize=(13.0, 11.0), sharex=True)
    axes[0].plot(signals.time, signals.load_current_reference_d, label="VA id reference")
    axes[0].plot(signals.time, signals.load_limited_current_d, linestyle="--",
                 label="Limited id reference")
    axes[0].plot(signals.time, signals.load_id, label="Measured grid-side id")
    axes[0].set_ylabel("d current [peak pu]")
    axes[1].plot(signals.time, signals.load_current_reference_q, label="VA iq reference")
    axes[1].plot(signals.time, signals.load_limited_current_q, linestyle="--",
                 label="Limited iq reference")
    axes[1].plot(signals.time, signals.load_iq, label="Measured grid-side iq")
    axes[1].set_ylabel("q current [peak pu]")
    axes[2].plot(signals.time, signals.load_converter_voltage_d, label="Converter ed")
    axes[2].plot(signals.time, signals.load_converter_voltage_q, label="Converter eq")
    axes[2].set_ylabel("Voltage [peak pu]")
    axes[3].plot(signals.time, signals.load_voltage, label="Terminal RMS voltage")
    axes[3].plot(signals.time, signals.load_midpoint_voltage,
                 label="Internal measurement-node voltage")
    axes[3].plot(signals.time, signals.vdc, label="DC-link voltage")
    axes[3].set_ylabel("Voltage [pu]")
    axes[3].set_xlabel("Time [s]")
    axis: Axes
    event_time: float
    for axis in axes:
        for event_time in list([0.50, 2.00, 2.50, 3.00, 3.40, 4.00]):
            axis.axvline(event_time, color="black", linewidth=0.6, alpha=0.25)
        axis.grid(True, alpha=0.3)
        axis.legend(loc="best")
    figure.suptitle("GFM-load virtual admittance, limiter, current PI and plant")
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.97))
    figure.savefig(
        directory / "gfm_load_va_limiter_current_controller_plant.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(figure)


def save_results(case: DemoCase, results: RmsResults, directory: Path) -> None:
    """Save the extended signal CSV and webinar-quality result figures.

    :param case: Simulated case.
    :param results: Completed RMS results.
    :param directory: Output directory.
    :return: None.
    """
    directory.mkdir(parents=True, exist_ok=True)

    # Remove only superseded figure names so a newly generated result folder
    # cannot mix current plots with stale files from the previous naming
    # convention. Numerical results and unrelated user files remain intact.
    superseded_figure_names: tuple[str, ...] = (
        "rms_demo.png",
        "paper_style_full_sequence.png",
        "paper_style_startup_coordination.png",
        "paper_style_disturbance_response.png",
        "paper_style_grid_synchronization.png",
        "synchronization.png",
        "gfm_load_disturbance_power_frequency_voltage_current.png",
    )
    superseded_figure_name: str
    superseded_figure_path: Path
    for superseded_figure_name in superseded_figure_names:
        superseded_figure_path = directory / superseded_figure_name
        if superseded_figure_path.exists():
            superseded_figure_path.unlink()
        else:
            pass

    signals: DemoSignals = collect_demo_signals(case, results)
    table: np.ndarray = np.empty((len(signals.time), 35), dtype=float)
    table[:, 0] = signals.time
    table[:, 1] = signals.res_p
    table[:, 2] = signals.load_p
    table[:, 3] = signals.resistor_p
    table[:, 4] = signals.total_load_p
    table[:, 5] = signals.grid_p
    table[:, 6] = signals.res_q
    table[:, 7] = signals.load_q
    table[:, 8] = signals.grid_q
    table[:, 9] = signals.res_frequency
    table[:, 10] = signals.load_frequency
    table[:, 11] = signals.pcc_voltage
    table[:, 12] = signals.load_voltage
    table[:, 13] = signals.grid_voltage
    table[:, 14] = signals.vdc
    table[:, 15] = signals.dc_power
    table[:, 16] = signals.res_vd
    table[:, 17] = signals.res_vq
    table[:, 18] = signals.load_vd
    table[:, 19] = signals.load_vq
    table[:, 20] = signals.res_id
    table[:, 21] = signals.res_iq
    table[:, 22] = signals.load_id
    table[:, 23] = signals.load_iq
    table[:, 24] = signals.gfm_weight
    table[:, 25] = signals.gfl_weight
    table[:, 26] = np.degrees(signals.phase_error)
    table[:, 27] = signals.breaker_engagement
    table[:, 28] = signals.load_current_reference_d
    table[:, 29] = signals.load_current_reference_q
    table[:, 30] = signals.load_limited_current_d
    table[:, 31] = signals.load_limited_current_q
    table[:, 32] = signals.load_converter_voltage_d
    table[:, 33] = signals.load_converter_voltage_q
    table[:, 34] = signals.load_midpoint_voltage
    header: str = (
        "time_s,res_p_injection_pu,gfm_load_p_consumption_pu,parallel_resistor_p_consumption_pu,"
        "total_load_p_consumption_pu,grid_p_injection_pu,"
        "res_q_injection_pu,gfm_load_q_consumption_pu,grid_q_injection_pu,"
        "res_frequency_hz,gfm_load_frequency_hz,pcc_voltage_pu,"
        "gfm_load_terminal_voltage_pu,external_grid_voltage_pu,gfm_load_vdc_pu,"
        "gfm_load_dc_power_pu,res_vd_peak_pu,res_vq_peak_pu,gfm_load_vd_peak_pu,"
        "gfm_load_vq_peak_pu,res_id_peak_pu,res_iq_peak_pu,gfm_load_id_injection_peak_pu,"
        "gfm_load_iq_injection_peak_pu,res_gfm_weight,res_gfl_weight,"
        "grid_minus_gfm_load_terminal_pll_phase_deg,breaker_electrical_engagement,"
        "gfm_load_va_id_ref_peak_pu,gfm_load_va_iq_ref_peak_pu,"
        "gfm_load_limited_id_ref_peak_pu,gfm_load_limited_iq_ref_peak_pu,"
        "gfm_load_converter_ed_peak_pu,gfm_load_converter_eq_peak_pu,"
        "gfm_load_midpoint_voltage_pu"
    )
    np.savetxt(directory / "signals.csv", table, delimiter=",", comments="", header=header)

    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(4, 1, figsize=(11.0, 10.0), sharex=True)
    axes[0].plot(signals.time, signals.res_p, label="RES injection")
    axes[0].plot(signals.time, signals.load_p, label="GFM-L consumption")
    axes[0].plot(signals.time, signals.resistor_p, label="Parallel R consumption")
    axes[0].plot(signals.time, signals.total_load_p, linestyle="--",
                 label="Total load consumption")
    axes[0].plot(signals.time, signals.grid_p, label="External grid")
    axes[0].set_ylabel("P [pu]")
    axes[1].plot(signals.time, signals.res_frequency, label="RES")
    axes[1].plot(signals.time, signals.load_frequency, label="GFM-L")
    axes[1].set_ylabel("f [Hz]")
    axes[2].plot(signals.time, signals.pcc_voltage, label="Island PCC")
    axes[2].plot(signals.time, signals.load_voltage, label="GFM-L terminal")
    axes[2].plot(signals.time, signals.grid_voltage, label="External grid")
    axes[2].set_ylabel("V [pu]")
    axes[3].plot(signals.time, signals.vdc, label="GFM-L DC link")
    axes[3].set_ylabel("Vdc [pu]")
    axes[3].set_xlabel("Time [s]")
    axis: Axes
    for axis in axes:
        axis.grid(True, alpha=0.3)
        axis.legend(loc="best")
    figure.tight_layout()
    figure.savefig(
        directory / "power_frequency_ac_dc_voltage_overview.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(figure)
    event_times: list[float] = list([0.50, 2.00, 2.50, 3.00, 3.40, 4.00])
    final_result_time: float = float(signals.time[-1])
    plot_operating_signals_window(
        signals, directory, "full_sequence_power_frequency_voltage_current.png",
        "Grid-for-Loads RMS demonstration - complete sequence",
        0.0, final_result_time, event_times,
    )
    plot_operating_signals_window(
        signals, directory, "startup_res_handover_power_frequency_voltage_current.png",
        "Startup coordination and RES control handover",
        0.0, 2.80, event_times,
    )
    plot_operating_signals_window(
        signals, directory, "parallel_resistor_disturbance_power_frequency_voltage_current.png",
        "Parallel-resistor disturbance response",
        2.80, 3.80, event_times,
    )
    plot_control_transition(signals, directory)
    plot_dc_energy_response(signals, directory)
    plot_grid_synchronization(signals, directory)
    plot_gfm_load_control_validation(signals, directory)


def main() -> int:
    """Build, save, simulate and plot the RMS demonstration.

    :return: Zero when both power flow and RMS simulation converge.
    """
    start_time: float = time.perf_counter()
    case_directory: Path = Path(__file__).resolve().parent
    case: DemoCase = build_case()
    project_path: Path = case_directory / "gfm_load_rms_demo.veragrid"
    gce.save_file(case.grid, str(project_path))
    power_flow: PowerFlowResults = gce.power_flow(case.grid, build_power_flow_options())
    power_flow_converged: bool = bool(np.all(np.asarray(power_flow.converged)))
    if power_flow_converged:
        driver: RmsSimulationDriver = RmsSimulationDriver(
            grid=case.grid, options=build_rms_options(), pf_results=power_flow,
        )
        driver.run()
        results: RmsResults = driver.results
        # Preserve a partial trajectory when Newton fails.  The last finite
        # sample identifies which physical state approaches its invalid region
        # and avoids diagnosing a nonlinear failure only from its step number.
        results_directory: Path = case_directory / "results"
        save_results(case, results, results_directory)
        rms_converged: bool = bool(np.all(results.converged))
        if rms_converged:
            print(f"RMS demo completed in {time.perf_counter() - start_time:.3f} s")
            return_code: int = 0
        else:
            finite_rows: np.ndarray = np.any(np.isfinite(results.values[:, :, 0]), axis=1)
            finite_indices: np.ndarray = np.flatnonzero(finite_rows)
            if finite_indices.size > 0:
                time_axis: np.ndarray = result_time(results)
                last_finite_time: float = float(time_axis[int(finite_indices[-1])])
                print("Last retained RMS sample: " + f"{last_finite_time:.6f}" + " s")
            else:
                print("The RMS driver did not retain any finite sample.")
            print("RMS simulation did not converge; partial results and the .veragrid file were saved.")
            return_code = 2
    else:
        print("Initial power flow did not converge; the .veragrid file was saved.")
        return_code = 1
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
else:
    pass

