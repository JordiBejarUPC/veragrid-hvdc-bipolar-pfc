"""RMS-envelope model of the grid-forming load."""

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType
from VeraGridEngine.Utils.procedural_logic import gradlim_const
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym

from trunk.GridsForLoads_dynamic.complete_GFL_model.models.gfm_load import (
    get_gfm_dc_load_control,
    get_gfm_synchronizer,
)
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.common import (
    build_rms_pll,
    connect_signal,
)


class GfmLoadRmsModel:
    """Contain one GFM-load template and its directly addressable controls."""

    __slots__ = ("template", "power_command", "sync_start", "initially_synchronized",
                 "breaker_closed", "angle", "frequency", "dc_voltage", "dc_power",
                 "external_grid_angle_input", "synchronization_angle")

    def __init__(self, template: RmsModelTemplate, power_command: Var, sync_start: Var,
                 initially_synchronized: Var, breaker_closed: Var, angle: Var,
                 frequency: Var, dc_voltage: Var, dc_power: Var,
                 external_grid_angle_input: Var, synchronization_angle: Var) -> None:
        """Store the model and event variables without name-based lookup.

        :param template: Complete hierarchical RMS template.
        :param power_command: DC-process power command on the 2 MVA device base.
        :param sync_start: External-grid synchronization start command.
        :param initially_synchronized: Initial breaker-state selector.
        :param breaker_closed: Synchronism-qualified breaker output.
        :param angle: Internal LAGFM angle relative to the synchronous frame.
        :param frequency: LAGFM angular frequency in rad/s.
        :param dc_voltage: DC-link voltage in per unit.
        :param dc_power: Controlled DC-load power on the system base.
        :param external_grid_angle_input: Synchronizer input connected to the external-grid bus angle.
        :param synchronization_angle: Load-terminal PLL angle used by the synchronizer.
        :return: None.
        """
        self.template: RmsModelTemplate = template
        self.power_command: Var = power_command
        self.sync_start: Var = sync_start
        self.initially_synchronized: Var = initially_synchronized
        self.breaker_closed: Var = breaker_closed
        self.angle: Var = angle
        self.frequency: Var = frequency
        self.dc_voltage: Var = dc_voltage
        self.dc_power: Var = dc_power
        self.external_grid_angle_input: Var = external_grid_angle_input
        self.synchronization_angle: Var = synchronization_angle


def _build_lagfm_rms(vfactory: VarFactory, name: str, symbol_prefix: str) -> Block:
    """Build the exact slow LAGFM law in a synchronous RMS reference.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: LAGFM controller with the same gains and power-base conversions as EMT.
    """
    # Compact symbols keep the controller equations readable in the GUI while
    # the block itself retains the descriptive ``name`` shown in the tree.
    vdc: Var = vfactory.add_var(f"{symbol_prefix}_vdc")
    pac: Var = vfactory.add_var(f"{symbol_prefix}_pac")
    idc: Var = vfactory.add_var(f"{symbol_prefix}_idc")
    sync_adjustment: Var = vfactory.add_var(f"{symbol_prefix}_sync")
    omega_grid: Var = vfactory.add_var(f"{symbol_prefix}_wg")
    theta: Var = vfactory.add_var(f"{symbol_prefix}_th")
    omega: Var = vfactory.add_var(f"{symbol_prefix}_w")
    energy_error: Var = vfactory.add_var(f"{symbol_prefix}_ee")
    power_error: Var = vfactory.add_var(f"{symbol_prefix}_pe")
    normalized_frequency: Var = vfactory.add_var(f"{symbol_prefix}_wn")
    internal_frequency_selected: Var = vfactory.add_var(f"{symbol_prefix}_sel")
    omega_base: Var = vfactory.add_var(f"{symbol_prefix}_wb")
    k_h: Var = vfactory.add_var(f"{symbol_prefix}_kh")
    k_p: Var = vfactory.add_var(f"{symbol_prefix}_kp")
    k_h_value: float = (1.0 / 50.0) / (1.0 - 665.0 * 665.0 / (850.0 * 850.0))
    k_p_value: float = (
        0.8 * 2.0 * math.sqrt(k_h_value * 2.0 * (2.0 * math.pi * 50.0) * 2.0 / 0.04)
        / (k_h_value * 2.0 * (2.0 * math.pi * 50.0))
    )
    energy_expression: Expr = vdc * vdc - vfactory.add_const(1.0)
    power_expression: Expr = vfactory.add_const(2.0) * (pac + vdc * idc)
    normalized_expression: Expr = vfactory.add_const(1.0) + k_h * (
        sync_adjustment + energy_error - vfactory.add_const(0.5) * k_p * power_error
    )
    internal_omega: Expr = omega_base * normalized_frequency
    omega_expression: Expr = (
        internal_frequency_selected * internal_omega
        + (vfactory.add_const(1.0) - internal_frequency_selected) * omega_grid
    )
    return Block(
        name=name,
        state_vars=list([theta]),
        state_eqs=list([omega - omega_base]),
        algebraic_vars=list([energy_error, power_error, normalized_frequency, omega]),
        algebraic_eqs=list([
            energy_error - energy_expression,
            power_error - power_expression,
            normalized_frequency - normalized_expression,
            omega - omega_expression,
        ]),
        in_vars=list([vdc, pac, idc, sync_adjustment, omega_grid]),
        out_vars=list([theta, omega]),
        init_eqs=dict({theta: vfactory.add_const(0.0), energy_error: energy_expression,
                        power_error: power_expression, normalized_frequency: normalized_expression,
                        omega: omega_base}),
        event_dict=dict({
            internal_frequency_selected: vfactory.add_const(1.0),
            omega_base: vfactory.add_const(2.0 * math.pi * 50.0),
            k_h: vfactory.add_const(k_h_value),
            k_p: vfactory.add_const(k_p_value),
        }),
    )


def _build_gfm_rms_plant(vfactory: VarFactory, name: str, symbol_prefix: str) -> Block:
    """Build the fundamental-frequency GFM-load voltage-source plant.

    The EMT virtual admittance, current limiter, current PI and two RL current
    states form a fast inner voltage-regulation loop. In this RMS model that
    loop is represented by its controlled fundamental voltage behind the exact
    combined series impedance. The DC-link capacitor and LAGFM angle remain
    explicit because they determine the system-level power/frequency dynamics.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: RMS voltage-source plant retaining the DC-link state.
    """
    # Separate concise symbolic identifiers from the descriptive GUI label.
    vm: Var = vfactory.add_var(f"{symbol_prefix}_vm", reference=VarPowerFlowReferenceType.Vm)
    va: Var = vfactory.add_var(f"{symbol_prefix}_va", reference=VarPowerFlowReferenceType.Va)
    theta: Var = vfactory.add_var(f"{symbol_prefix}_th")
    idc_load: Var = vfactory.add_var(f"{symbol_prefix}_idl")
    vdc: Var = vfactory.add_var(f"{symbol_prefix}_vdc")
    p_terminal: Var = vfactory.add_var(f"{symbol_prefix}_p", reference=VarPowerFlowReferenceType.P)
    q_terminal: Var = vfactory.add_var(f"{symbol_prefix}_q", reference=VarPowerFlowReferenceType.Q)
    p_converter: Var = vfactory.add_var(f"{symbol_prefix}_pc")
    idc_converter: Var = vfactory.add_var(f"{symbol_prefix}_idc")
    current_squared: Var = vfactory.add_var(f"{symbol_prefix}_i2")
    internal_voltage: Var = vfactory.add_var(f"{symbol_prefix}_e")
    total_resistance: Var = vfactory.add_var(f"{symbol_prefix}_r")
    total_reactance: Var = vfactory.add_var(f"{symbol_prefix}_x")
    dc_capacitance: Var = vfactory.add_var(f"{symbol_prefix}_c")
    angle_difference: Expr = theta - va
    impedance_squared: Expr = (
        total_resistance * total_resistance + total_reactance * total_reactance
    )
    current_squared_expression: Expr = (
        internal_voltage * internal_voltage + vm * vm
        - vfactory.add_const(2.0) * internal_voltage * vm * sym.cos(angle_difference)
    ) / impedance_squared
    p_terminal_expression: Expr = vm * (
        internal_voltage * (
            total_resistance * sym.cos(angle_difference)
            + total_reactance * sym.sin(angle_difference)
        ) - vm * total_resistance
    ) / impedance_squared
    # Preserve the physical reactive-power sign of the validated EMT plant.
    # In the demo's d-aligned convention q = 0.5 * (v_q*i_d - v_d*i_q).
    q_terminal_expression: Expr = vm * (
        vm * total_reactance
        - internal_voltage * (
            total_reactance * sym.cos(angle_difference)
            - total_resistance * sym.sin(angle_difference)
        )
    ) / impedance_squared
    p_converter_expression: Expr = p_terminal + total_resistance * current_squared
    return Block(
        name=name,
        state_vars=list([vdc]),
        state_eqs=list([(idc_converter - idc_load) / dc_capacitance]),
        algebraic_vars=list([p_terminal, q_terminal, p_converter,
                             idc_converter, current_squared]),
        algebraic_eqs=list([
            p_terminal - p_terminal_expression,
            q_terminal - q_terminal_expression,
            p_converter - p_converter_expression,
            idc_converter + p_converter / sym.max(vdc, vfactory.add_const(1e-8)),
            current_squared - current_squared_expression,
        ]),
        in_vars=list([vm, va, theta, idc_load]),
        out_vars=list([p_terminal, q_terminal, vdc, p_converter]),
        init_eqs=dict({vdc: vfactory.add_const(1.0)}),
        event_dict=dict({
            internal_voltage: vfactory.add_const(1.0),
            total_resistance: vfactory.add_const(0.04),
            total_reactance: vfactory.add_const(0.40),
            dc_capacitance: vfactory.add_const(0.02),
        }),
    )


def get_complete_gfm_load_rms(vfactory: VarFactory, name: str = "GFM_complete_load_RMS") -> GfmLoadRmsModel:
    """Assemble the RMS-envelope GFM load from the validated EMT controllers.

    :param vfactory: Shared symbolic variable factory.
    :param name: Composite template name.
    :return: Complete GFM-load model and direct control handles.
    """
    template: RmsModelTemplate = RmsModelTemplate(name=name)
    template.tpe = DeviceType.LoadDevice
    plant: Block = _build_gfm_rms_plant(vfactory, "GFM RMS electrical plant", "gfl")
    dc_control: Block = get_gfm_dc_load_control(vfactory, "dc").block
    dc_control.name = "GFM RMS DC-load control"
    pll: Block = build_rms_pll(vfactory, "GFM RMS grid PLL", "gfl_pll")
    synchronizer: Block = get_gfm_synchronizer(vfactory, "sy").block
    synchronizer.name = "GFM RMS synchronizer"
    lagfm: Block = _build_lagfm_rms(vfactory, "GFM RMS LAGFM controller", "gfl_lag")
    external_grid_frequency: Var = vfactory.add_var("gfl_w_grid")
    external_grid_reference: Block = Block(
        name="GFM RMS external-grid frequency reference",
        algebraic_vars=list([external_grid_frequency]),
        algebraic_eqs=list([
            external_grid_frequency - vfactory.add_const(2.0 * math.pi * 50.0),
        ]),
        out_vars=list([external_grid_frequency]),
        init_eqs=dict({external_grid_frequency: vfactory.add_const(2.0 * math.pi * 50.0)}),
    )

    # The webinar starts from a low energized operating point rather than the
    # EMT operational endpoint. Only initial command values change; controller
    # equations, limits and ramp rate remain exactly those of the EMT model.
    dc_parameters: list[Var] = list(dc_control.event_dict.keys())
    dc_modes: list[Var] = list(dc_control.mode_dict.keys())

    dc_control.event_dict[dc_parameters[0]] = vfactory.add_const(0.20)
    dc_control.mode_dict[dc_modes[0]] = vfactory.add_const(0.20)
    dc_control.mode_dict[dc_modes[1]] = vfactory.add_const(0.10)

    # The validated EMT model uses a one-way ramp because its DC-load command
    # only increases during black start. The compact RMS demonstration also
    # removes a temporary demand perturbation before synchronization. Rebuild
    # only this RMS instance of the limiter with a symmetric falling rate so
    # that the command can return to nominal; otherwise the limiter remains at
    # 1.05 pu, the DC-link energy error remains non-zero and the synchronizer
    # must hold a permanent phase error to obtain exactly 50 Hz.
    dc_control.procedural_logic[0] = gradlim_const(
        input_expr=dc_parameters[0],
        gradmin=-dc_parameters[6],
        gradmax=dc_parameters[6],
        output=dc_modes[0],
        name="gfl_dc_power_ramp",
    )
    synchronizer_parameters: list[Var] = list(synchronizer.event_dict.keys())
    synchronizer_modes: list[Var] = list(synchronizer.mode_dict.keys())

    synchronizer.event_dict[synchronizer_parameters[0]] = vfactory.add_const(0.0)
    synchronizer.event_dict[synchronizer_parameters[1]] = vfactory.add_const(0.0)
    synchronizer.mode_dict[synchronizer_modes[0]] = vfactory.add_const(0.0)

    connect_signal(vfactory, dc_control.in_vars[0], plant.out_vars[2], "gfl_vdc")
    connect_signal(vfactory, plant.in_vars[3], dc_control.out_vars[0], "gfl_idl")
    connect_signal(vfactory, pll.in_vars[0], plant.in_vars[0], "gfl_vm")
    connect_signal(vfactory, pll.in_vars[1], plant.in_vars[1], "gfl_va")
    # The source Simulink subsystem receives ``lag_angle`` and ``lag_w`` from
    # the Load PLL. These are the voltage phase and frequency on the island
    # side, rather than the LAGFM's internal oscillator states. Qualifying the
    # internal angle would ignore the phase drop across the converter and
    # feeder impedances and could command an out-of-phase breaker closure.
    connect_signal(
        vfactory, synchronizer.in_vars[1], pll.out_vars[0],
        "gfl_th_term",
    )
    connect_signal(
        vfactory, synchronizer.in_vars[2], external_grid_reference.out_vars[0],
        "gfl_w_grid",
    )
    connect_signal(
        vfactory, synchronizer.in_vars[3], pll.out_vars[1],
        "gfl_w_term",
    )
    connect_signal(vfactory, lagfm.in_vars[0], plant.out_vars[2], "gfl_vdc")
    connect_signal(vfactory, lagfm.in_vars[1], plant.out_vars[3], "gfl_pc")
    connect_signal(vfactory, lagfm.in_vars[2], dc_control.out_vars[0], "gfl_idl")
    connect_signal(vfactory, lagfm.in_vars[3], synchronizer.out_vars[1], "gfl_sync")
    connect_signal(vfactory, lagfm.in_vars[4], pll.out_vars[1], "gfl_w_term")
    connect_signal(vfactory, plant.in_vars[2], lagfm.out_vars[0], "gfl_th")

    # Start the internal RMS source aligned with its terminal. The LAGFM state
    # then moves only in response to the retained DC-energy balance.
    lagfm.init_eqs[lagfm.state_vars[0]] = plant.in_vars[1]

    template.block.children = list([
        plant, dc_control, pll, synchronizer, lagfm, external_grid_reference,
    ])
    template.block.in_vars = list(plant.in_vars[0:2])
    template.block.out_vars = list([plant.out_vars[0], plant.out_vars[1], synchronizer.out_vars[0]])
    template.block.external_mapping = dict({
        VarPowerFlowReferenceType.Vm: plant.in_vars[0],
        VarPowerFlowReferenceType.Va: plant.in_vars[1],
        VarPowerFlowReferenceType.P: plant.out_vars[0],
        VarPowerFlowReferenceType.Q: plant.out_vars[1],
    })
    return GfmLoadRmsModel(template, dc_parameters[0], synchronizer_parameters[0],
                           synchronizer_parameters[1], synchronizer.out_vars[0],
                           lagfm.out_vars[0], lagfm.out_vars[1], plant.out_vars[2],
                           dc_control.out_vars[1], synchronizer.in_vars[0], pll.out_vars[0])
