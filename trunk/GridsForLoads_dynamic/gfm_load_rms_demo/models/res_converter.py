"""RMS-envelope model of the RES converter."""

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.Utils.procedural_logic import gradlim_const, sampled_value
import VeraGridEngine.Utils.Symbolic.symbolic as sym

from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.common import (
    build_rms_pll,
    connect_signal,
)


class ResRmsModel:
    """Contain one RES template and its GFM/GFL transition controls."""

    __slots__ = ("template", "gfm_command", "gfl_command", "gfm_weight",
                 "gfl_weight", "angle", "frequency", "current_d", "current_q")

    def __init__(self, template: RmsModelTemplate, gfm_command: Var,
                 gfl_command: Var, gfm_weight: Var, gfl_weight: Var,
                 angle: Var, frequency: Var, current_d: Var, current_q: Var) -> None:
        """Store the RES model and mode commands.

        :param template: Complete hierarchical RMS template.
        :param gfm_command: Primitive-GFM selection command.
        :param gfl_command: GFL selection command.
        :param gfm_weight: Slew-limited primitive-GFM weight.
        :param gfl_weight: Slew-limited GFL weight.
        :param angle: Selected RES reference-frame angle in radians.
        :param frequency: Selected RES angular frequency in rad/s.
        :param current_d: RES voltage-aligned d-axis terminal current in peak pu.
        :param current_q: RES quadrature q-axis terminal current in peak pu.
        :return: None.
        """
        self.template: RmsModelTemplate = template
        self.gfm_command: Var = gfm_command
        self.gfl_command: Var = gfl_command
        self.gfm_weight: Var = gfm_weight
        self.gfl_weight: Var = gfl_weight
        self.angle: Var = angle
        self.frequency: Var = frequency
        self.current_d: Var = current_d
        self.current_q: Var = current_q


def _build_res_rms_plant(vfactory: VarFactory, name: str, symbol_prefix: str) -> Block:
    """Build the fundamental-frequency RES plant in d-aligned dq coordinates.

    The two EMT reactor sections have proportional impedances and therefore
    reduce to one series ``R + jX`` branch in the RMS envelope.  The 1 MOhm
    resistor across the converter-side reactor only creates a sub-microsecond
    EMT pole and is deliberately excluded from the fundamental-frequency
    model.  The physical midpoint voltage is reconstructed from the exact
    two-to-one impedance split for use by the retained controls.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: RES terminal plant with the combined series impedance.
    """
    # Keep the equation symbols compact independently of the GUI block label.
    vm: Var = vfactory.add_var(f"{symbol_prefix}_vm", reference=VarPowerFlowReferenceType.Vm)
    va: Var = vfactory.add_var(f"{symbol_prefix}_va", reference=VarPowerFlowReferenceType.Va)
    theta: Var = vfactory.add_var(f"{symbol_prefix}_th")
    omega: Var = vfactory.add_var(f"{symbol_prefix}_w")
    ed: Var = vfactory.add_var(f"{symbol_prefix}_ed")
    eq: Var = vfactory.add_var(f"{symbol_prefix}_eq")
    id_: Var = vfactory.add_var(f"{symbol_prefix}_id")
    iq: Var = vfactory.add_var(f"{symbol_prefix}_iq")
    midpoint_d: Var = vfactory.add_var(f"{symbol_prefix}_md")
    midpoint_q: Var = vfactory.add_var(f"{symbol_prefix}_mq")
    midpoint_vm: Var = vfactory.add_var(f"{symbol_prefix}_mvm")
    midpoint_va: Var = vfactory.add_var(f"{symbol_prefix}_mva")
    p: Var = vfactory.add_var(f"{symbol_prefix}_p", reference=VarPowerFlowReferenceType.P)
    q: Var = vfactory.add_var(f"{symbol_prefix}_q", reference=VarPowerFlowReferenceType.Q)
    terminal_d: Expr = vfactory.add_const(math.sqrt(2.0)) * vm * sym.cos(va - theta)
    terminal_q: Expr = vfactory.add_const(math.sqrt(2.0)) * vm * sym.sin(theta - va)
    omega_base: Expr = vfactory.add_const(2.0 * math.pi * 50.0)
    total_resistance: Expr = vfactory.add_const(0.03)
    total_inductance: Expr = vfactory.add_const(0.30) / omega_base
    grid_section_fraction: Expr = vfactory.add_const(2.0 / 3.0)
    midpoint_d_expression: Expr = terminal_d + grid_section_fraction * (ed - terminal_d)
    midpoint_q_expression: Expr = terminal_q + grid_section_fraction * (eq - terminal_q)
    return Block(
        name=name,
        state_vars=list([id_, iq]),
        state_eqs=list([
            (ed - terminal_d - total_resistance * id_) / total_inductance - omega * iq,
            (eq - terminal_q - total_resistance * iq) / total_inductance + omega * id_,
        ]),
        algebraic_vars=list([midpoint_d, midpoint_q, midpoint_vm, midpoint_va, p, q]),
        algebraic_eqs=list([
            midpoint_d - midpoint_d_expression,
            midpoint_q - midpoint_q_expression,
            midpoint_vm - sym.sqrt((midpoint_d ** 2 + midpoint_q ** 2) / vfactory.add_const(2.0)),
            midpoint_va - (theta + sym.atan2(-midpoint_q, midpoint_d)),
            p - vfactory.add_const(0.5) * (terminal_d * id_ + terminal_q * iq),
            q - vfactory.add_const(0.5) * (terminal_q * id_ - terminal_d * iq),
        ]),
        in_vars=list([vm, va, theta, omega, ed, eq]),
        out_vars=list([p, q, id_, iq, midpoint_d, midpoint_q, midpoint_vm, midpoint_va]),
        init_eqs=dict({
            # Seed the internal voltage from the energized terminal before the
            # consistency Newton step. Leaving both dq coordinates at their
            # generic zero guess makes the Jacobians of magnitude and atan2
            # undefined even though the power-flow terminal voltage is finite.
            midpoint_d: terminal_d,
            midpoint_q: terminal_q,
            midpoint_vm: vm,
            midpoint_va: va,
        }),
    )


def _build_res_current_controller_rms(vfactory: VarFactory, name: str,
                                      symbol_prefix: str) -> Block:
    """Build the d-aligned dq form of the validated RES current controller.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: RES PI controller without the eliminated abc transform/delay.
    """
    id_: Var = vfactory.add_var(f"{symbol_prefix}_id")
    iq: Var = vfactory.add_var(f"{symbol_prefix}_iq")
    id_ref: Var = vfactory.add_var(f"{symbol_prefix}_idr")
    iq_ref: Var = vfactory.add_var(f"{symbol_prefix}_iqr")
    omega: Var = vfactory.add_var(f"{symbol_prefix}_w")
    xi_d: Var = vfactory.add_var(f"{symbol_prefix}_xd")
    xi_q: Var = vfactory.add_var(f"{symbol_prefix}_xq")
    ed: Var = vfactory.add_var(f"{symbol_prefix}_ed")
    eq: Var = vfactory.add_var(f"{symbol_prefix}_eq")
    inductance: Expr = vfactory.add_const(0.20 / (2.0 * math.pi * 50.0))
    kp: Expr = inductance / vfactory.add_const(0.001)
    ki: Expr = vfactory.add_const(0.02 / 0.001)
    error_d: Expr = id_ref - id_
    error_q: Expr = iq_ref - iq
    ed_expression: Expr = kp * error_d + xi_d + omega * inductance * iq
    eq_expression: Expr = kp * error_q + xi_q - omega * inductance * id_
    return Block(
        name=name,
        state_vars=list([xi_d, xi_q]),
        state_eqs=list([ki * error_d, ki * error_q]),
        algebraic_vars=list([ed, eq]),
        algebraic_eqs=list([ed - ed_expression, eq - eq_expression]),
        in_vars=list([id_, iq, id_ref, iq_ref, omega]),
        out_vars=list([ed, eq]),
        init_eqs=dict({xi_d: vfactory.add_const(math.sqrt(2.0)), xi_q: vfactory.add_const(0.0),
                        ed: ed_expression, eq: eq_expression}),
    )


def _build_res_virtual_admittance_rms(vfactory: VarFactory, name: str,
                                      symbol_prefix: str) -> Block:
    """Build the RES virtual admittance in voltage-aligned dq coordinates.

    This is the same physical law as the validated EMT controller, expressed
    with the conventional axis names ``d`` for the voltage-aligned component
    and ``q`` for the quadrature component.

    :param vfactory: Shared symbolic variable factory.
    :param name: Editor-visible block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: Dynamic virtual-admittance block in d-aligned coordinates.
    """
    voltage_d: Var = vfactory.add_var(f"{symbol_prefix}_vd")
    voltage_q: Var = vfactory.add_var(f"{symbol_prefix}_vq")
    omega: Var = vfactory.add_var(f"{symbol_prefix}_w")
    current_d_ref: Var = vfactory.add_var(f"{symbol_prefix}_idr")
    current_q_ref: Var = vfactory.add_var(f"{symbol_prefix}_iqr")
    voltage_d_ref: Var = vfactory.add_var(f"{symbol_prefix}_vdr")
    voltage_q_ref: Var = vfactory.add_var(f"{symbol_prefix}_vqr")
    resistance: Var = vfactory.add_var(f"{symbol_prefix}_r")
    reactance: Var = vfactory.add_var(f"{symbol_prefix}_x")
    omega_base: Var = vfactory.add_var(f"{symbol_prefix}_wb")
    inductance: Expr = reactance / omega_base
    error_d: Expr = voltage_d_ref - voltage_d
    error_q: Expr = voltage_q_ref - voltage_q
    current_d_derivative: Expr = (
        error_d - resistance * current_d_ref - omega * inductance * current_q_ref
    ) / inductance
    current_q_derivative: Expr = (
        error_q - resistance * current_q_ref + omega * inductance * current_d_ref
    ) / inductance
    return Block(
        name=name,
        state_vars=list([current_d_ref, current_q_ref]),
        state_eqs=list([current_d_derivative, current_q_derivative]),
        in_vars=list([voltage_d, voltage_q, omega]),
        out_vars=list([current_d_ref, current_q_ref]),
        init_eqs=dict({
            current_d_ref: vfactory.add_const(0.0),
            current_q_ref: vfactory.add_const(0.0),
        }),
        event_dict=dict({
            voltage_d_ref: vfactory.add_const(math.sqrt(2.0)),
            voltage_q_ref: vfactory.add_const(0.0),
            resistance: vfactory.add_const(0.01),
            reactance: vfactory.add_const(0.10),
            omega_base: vfactory.add_const(2.0 * math.pi * 50.0),
        }),
    )


def _build_res_mode_transition_rms(vfactory: VarFactory, name: str,
                                   symbol_prefix: str) -> Block:
    """Build the RES GFM/GFL transition in voltage-aligned dq coordinates.

    The retained-current and phase-sampling behavior is unchanged from the EMT
    controller. Only the coordinate labels are transformed so the d component
    is aligned with voltage throughout the RMS demo.

    :param vfactory: Shared symbolic variable factory.
    :param name: Editor-visible block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: GFM/GFL transition block using d-aligned current components.
    """
    theta_pll: Var = vfactory.add_var(f"{symbol_prefix}_thp")
    omega_pll: Var = vfactory.add_var(f"{symbol_prefix}_wp")
    theta_gfm: Var = vfactory.add_var(f"{symbol_prefix}_thg")
    omega_gfm: Var = vfactory.add_var(f"{symbol_prefix}_wg")
    current_d_gfm: Var = vfactory.add_var(f"{symbol_prefix}_idg")
    current_q_gfm: Var = vfactory.add_var(f"{symbol_prefix}_iqg")
    gfm_command: Var = vfactory.add_var(f"{symbol_prefix}_cg")
    gfl_command: Var = vfactory.add_var(f"{symbol_prefix}_cl")
    gfm_weight: Var = vfactory.add_var(f"{symbol_prefix}_kg")
    gfl_weight: Var = vfactory.add_var(f"{symbol_prefix}_kl")
    slew_rate: Var = vfactory.add_var(f"{symbol_prefix}_sr")
    current_d_held: Var = vfactory.add_var(f"{symbol_prefix}_idh")
    current_q_held: Var = vfactory.add_var(f"{symbol_prefix}_iqh")
    theta: Var = vfactory.add_var(f"{symbol_prefix}_th")
    omega: Var = vfactory.add_var(f"{symbol_prefix}_w")
    current_d_ref: Var = vfactory.add_var(f"{symbol_prefix}_idr")
    current_q_ref: Var = vfactory.add_var(f"{symbol_prefix}_iqr")
    delta_theta_held: Var = vfactory.add_var(f"{symbol_prefix}_dth")
    delta_theta_current: Expr = theta_gfm - theta_pll
    delta_theta_sample: Expr = (
        gfm_command * delta_theta_current
        + (vfactory.add_const(1.0) - gfm_command) * delta_theta_held
    )
    current_d_selected: Expr = (
        gfm_command * current_d_gfm
        + (vfactory.add_const(1.0) - gfm_command) * current_d_held
    )
    current_q_selected: Expr = (
        gfm_command * current_q_gfm
        + (vfactory.add_const(1.0) - gfm_command) * current_q_held
    )
    current_d_shifted: Expr = (
        current_q_selected * sym.sin(delta_theta_held)
        + current_d_selected * sym.cos(delta_theta_held)
    )
    current_q_shifted: Expr = (
        current_q_selected * sym.cos(delta_theta_held)
        - current_d_selected * sym.sin(delta_theta_held)
    )
    return Block(
        name=name,
        algebraic_vars=list([theta, omega, current_d_ref, current_q_ref]),
        algebraic_eqs=list([
            theta - (gfm_weight * theta_gfm + gfl_weight * theta_pll),
            omega - (gfm_weight * omega_gfm + gfl_weight * omega_pll),
            current_d_ref - (
                gfm_weight * current_d_selected + gfl_weight * current_d_shifted
            ),
            current_q_ref - (
                gfm_weight * current_q_selected + gfl_weight * current_q_shifted
            ),
        ]),
        in_vars=list([
            theta_pll, omega_pll, theta_gfm, omega_gfm,
            current_d_gfm, current_q_gfm,
        ]),
        out_vars=list([theta, omega, current_d_ref, current_q_ref]),
        init_eqs=dict({
            theta: gfm_weight * theta_gfm + gfl_weight * theta_pll,
            omega: gfm_weight * omega_gfm + gfl_weight * omega_pll,
            current_d_ref: (
                gfm_weight * current_d_selected + gfl_weight * current_d_shifted
            ),
            current_q_ref: (
                gfm_weight * current_q_selected + gfl_weight * current_q_shifted
            ),
        }),
        event_dict=dict({
            gfm_command: vfactory.add_const(0.0),
            gfl_command: vfactory.add_const(1.0),
            slew_rate: vfactory.add_const(2.0),
        }),
        mode_dict=dict({
            gfm_weight: vfactory.add_const(0.0),
            gfl_weight: vfactory.add_const(1.0),
            delta_theta_held: vfactory.add_const(0.0),
            current_d_held: vfactory.add_const(0.0),
            current_q_held: vfactory.add_const(0.0),
        }),
        procedural_logic=list([
            gradlim_const(
                input_expr=gfm_command,
                gradmin=-slew_rate,
                gradmax=slew_rate,
                output=gfm_weight,
                name=f"gfm_slew_limit_{symbol_prefix}",
            ),
            gradlim_const(
                input_expr=gfl_command,
                gradmin=-slew_rate,
                gradmax=slew_rate,
                output=gfl_weight,
                name=f"gfl_slew_limit_{symbol_prefix}",
            ),
            sampled_value(
                output=delta_theta_held,
                source=delta_theta_sample,
                name=f"frozen_delta_theta_{symbol_prefix}",
            ),
            sampled_value(
                output=current_d_held,
                source=current_d_selected,
                name=f"frozen_i_d_gfm_{symbol_prefix}",
            ),
            sampled_value(
                output=current_q_held,
                source=current_q_selected,
                name=f"frozen_i_q_gfm_{symbol_prefix}",
            ),
        ]),
    )


def _build_res_current_limiter_rms(vfactory: VarFactory, name: str,
                                   symbol_prefix: str) -> Block:
    """Build the validated RES limiter in voltage-aligned dq coordinates.

    The original controller preserves its quadrature current first. After the
    axis-label correction this is explicitly a q-priority limiter, with the
    remaining circular current capacity assigned to the d component.

    :param vfactory: Shared symbolic variable factory.
    :param name: Editor-visible block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :return: Circular q-priority current limiter.
    """
    current_d_ref: Var = vfactory.add_var(f"{symbol_prefix}_idr")
    current_q_ref: Var = vfactory.add_var(f"{symbol_prefix}_iqr")
    current_d_limited: Var = vfactory.add_var(f"{symbol_prefix}_idl")
    current_q_limited: Var = vfactory.add_var(f"{symbol_prefix}_iql")
    maximum_current: Var = vfactory.add_var(f"{symbol_prefix}_imax")
    current_q_expression: Expr = sym.max(
        -maximum_current, sym.min(current_q_ref, maximum_current)
    )
    current_d_capacity: Expr = sym.sqrt(sym.max(
        maximum_current * maximum_current
        - current_q_expression * current_q_expression,
        vfactory.add_const(0.0),
    ))
    current_d_expression: Expr = sym.max(
        -current_d_capacity, sym.min(current_d_ref, current_d_capacity)
    )
    return Block(
        name=name,
        algebraic_vars=list([current_d_limited, current_q_limited]),
        algebraic_eqs=list([
            current_d_limited - current_d_expression,
            current_q_limited - current_q_expression,
        ]),
        in_vars=list([current_d_ref, current_q_ref]),
        out_vars=list([current_d_limited, current_q_limited]),
        init_eqs=dict({
            current_d_limited: current_d_expression,
            current_q_limited: current_q_expression,
        }),
        event_dict=dict({
            maximum_current: vfactory.add_const(1.1 * math.sqrt(2.0)),
        }),
    )


def get_complete_res_rms(vfactory: VarFactory, name: str = "RES_complete_converter_RMS") -> ResRmsModel:
    """Assemble the RES RMS envelope with the validated transition logic.

    :param vfactory: Shared symbolic variable factory.
    :param name: Composite template name.
    :return: Complete RES model and mode-command handles.
    """
    template: RmsModelTemplate = RmsModelTemplate(name=name)
    template.tpe = DeviceType.GeneratorDevice
    plant: Block = _build_res_rms_plant(vfactory, "RES RMS electrical plant", "res")
    pll: Block = build_rms_pll(vfactory, "RES RMS PLL", "res_pll")
    theta_gfm: Var = vfactory.add_var("res_osc_th")
    omega_gfm: Var = vfactory.add_var("res_osc_w")
    oscillator: Block = Block(
        name="RES RMS internal oscillator",
        state_vars=list([theta_gfm]), state_eqs=list([vfactory.add_const(0.0)]),
        algebraic_vars=list([omega_gfm]),
        algebraic_eqs=list([omega_gfm - vfactory.add_const(2.0 * math.pi * 50.0)]),
        out_vars=list([theta_gfm, omega_gfm]),
        init_eqs=dict({theta_gfm: vfactory.add_const(0.0),
                        omega_gfm: vfactory.add_const(2.0 * math.pi * 50.0)}),
    )
    virtual_admittance: Block = _build_res_virtual_admittance_rms(
        vfactory, "RES RMS virtual admittance", "res_va"
    )
    transition: Block = _build_res_mode_transition_rms(
        vfactory, "RES RMS mode transition", "res_tr"
    )
    limiter: Block = _build_res_current_limiter_rms(
        vfactory, "RES RMS current limiter", "res_lim"
    )
    controller: Block = _build_res_current_controller_rms(
        vfactory, "RES RMS current controller", "res_cc"
    )

    # Start from primitive GFM exactly as the first part of the EMT sequence.
    transition_parameters: list[Var] = list(transition.event_dict.keys())
    transition_modes: list[Var] = list(transition.mode_dict.keys())

    transition.event_dict[transition_parameters[0]] = vfactory.add_const(1.0)
    transition.event_dict[transition_parameters[1]] = vfactory.add_const(0.0)
    transition.mode_dict[transition_modes[0]] = vfactory.add_const(1.0)
    transition.mode_dict[transition_modes[1]] = vfactory.add_const(0.0)

    connect_signal(vfactory, pll.in_vars[0], plant.out_vars[6], "res_mvm")
    connect_signal(vfactory, pll.in_vars[1], plant.out_vars[7], "res_mva")
    connect_signal(vfactory, transition.in_vars[0], pll.out_vars[0], "res_pll_th")
    connect_signal(vfactory, transition.in_vars[1], pll.out_vars[1], "res_pll_w")
    connect_signal(vfactory, transition.in_vars[2], oscillator.out_vars[0], "res_osc_th")
    connect_signal(vfactory, transition.in_vars[3], oscillator.out_vars[1], "res_osc_w")
    connect_signal(vfactory, virtual_admittance.in_vars[0], plant.out_vars[4], "res_md")
    connect_signal(vfactory, virtual_admittance.in_vars[1], plant.out_vars[5], "res_mq")
    connect_signal(vfactory, virtual_admittance.in_vars[2], oscillator.out_vars[1], "res_osc_w")
    connect_signal(vfactory, transition.in_vars[4], virtual_admittance.out_vars[0], "res_id_gfm")
    connect_signal(vfactory, transition.in_vars[5], virtual_admittance.out_vars[1], "res_iq_gfm")
    connect_signal(vfactory, limiter.in_vars[0], transition.out_vars[2], "res_idr")
    connect_signal(vfactory, limiter.in_vars[1], transition.out_vars[3], "res_iqr")
    connect_signal(vfactory, controller.in_vars[0], plant.out_vars[2], "res_id")
    connect_signal(vfactory, controller.in_vars[1], plant.out_vars[3], "res_iq")
    connect_signal(vfactory, controller.in_vars[2], limiter.out_vars[0], "res_idl")
    connect_signal(vfactory, controller.in_vars[3], limiter.out_vars[1], "res_iql")
    connect_signal(vfactory, controller.in_vars[4], transition.out_vars[1], "res_w")
    connect_signal(vfactory, plant.in_vars[2], transition.out_vars[0], "res_th")
    connect_signal(vfactory, plant.in_vars[3], transition.out_vars[1], "res_w")
    connect_signal(vfactory, plant.in_vars[4], controller.out_vars[0], "res_ed")
    connect_signal(vfactory, plant.in_vars[5], controller.out_vars[1], "res_eq")

    template.block.children = list([plant, pll, oscillator, virtual_admittance,
                                    transition, limiter, controller])
    template.block.in_vars = list(plant.in_vars[0:2])
    template.block.out_vars = list([plant.out_vars[0], plant.out_vars[1], transition.out_vars[1]])
    template.block.external_mapping = dict({
        VarPowerFlowReferenceType.Vm: plant.in_vars[0], VarPowerFlowReferenceType.Va: plant.in_vars[1],
        VarPowerFlowReferenceType.P: plant.out_vars[0], VarPowerFlowReferenceType.Q: plant.out_vars[1],
    })
    return ResRmsModel(
        template, transition_parameters[0], transition_parameters[1],
        transition_modes[0], transition_modes[1], transition.out_vars[0],
        transition.out_vars[1], plant.out_vars[2], plant.out_vars[3],
    )
