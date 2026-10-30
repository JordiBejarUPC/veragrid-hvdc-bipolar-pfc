"""RMS-envelope model of the RES converter."""

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym

from trunk.GridsForLoads_dynamic.complete_GFL_model.models.res_converter import (
    get_res_current_limiter,
    get_res_mode_transition,
    get_res_virtual_admittance,
)
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.models.common import (
    build_rms_pll,
    connect_signal,
)


class ResRmsModel:
    """Contain one RES template and its GFM/GFL transition controls."""

    __slots__ = ("template", "gfm_command", "gfl_command", "gfm_weight",
                 "gfl_weight", "angle", "frequency", "current_q", "current_d")

    def __init__(self, template: RmsModelTemplate, gfm_command: Var,
                 gfl_command: Var, gfm_weight: Var, gfl_weight: Var,
                 angle: Var, frequency: Var, current_q: Var, current_d: Var) -> None:
        """Store the RES model and mode commands.

        :param template: Complete hierarchical RMS template.
        :param gfm_command: Primitive-GFM selection command.
        :param gfl_command: GFL selection command.
        :param gfm_weight: Slew-limited primitive-GFM weight.
        :param gfl_weight: Slew-limited GFL weight.
        :param angle: Selected RES reference-frame angle in radians.
        :param frequency: Selected RES angular frequency in rad/s.
        :param current_q: RES q-axis terminal-current state in peak pu.
        :param current_d: RES d-axis terminal-current state in peak pu.
        :return: None.
        """
        self.template: RmsModelTemplate = template
        self.gfm_command: Var = gfm_command
        self.gfl_command: Var = gfl_command
        self.gfm_weight: Var = gfm_weight
        self.gfl_weight: Var = gfl_weight
        self.angle: Var = angle
        self.frequency: Var = frequency
        self.current_q: Var = current_q
        self.current_d: Var = current_d


def _build_res_rms_plant(vfactory: VarFactory, name: str) -> Block:
    """Build the fundamental-frequency RES qd plant.

    The two EMT reactor sections have proportional impedances and therefore
    reduce to one series ``R + jX`` branch in the RMS envelope.  The 1 MOhm
    resistor across the converter-side reactor only creates a sub-microsecond
    EMT pole and is deliberately excluded from the fundamental-frequency
    model.  The physical midpoint voltage is reconstructed from the exact
    two-to-one impedance split for use by the retained controls.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :return: RES terminal plant with the combined series impedance.
    """
    vm: Var = vfactory.add_var(f"vm_{name}", reference=VarPowerFlowReferenceType.Vm)
    va: Var = vfactory.add_var(f"va_{name}", reference=VarPowerFlowReferenceType.Va)
    theta: Var = vfactory.add_var(f"theta_{name}")
    omega: Var = vfactory.add_var(f"omega_{name}")
    eq: Var = vfactory.add_var(f"eq_{name}")
    ed: Var = vfactory.add_var(f"ed_{name}")
    iq: Var = vfactory.add_var(f"iq_{name}")
    id_: Var = vfactory.add_var(f"id_{name}")
    midpoint_q: Var = vfactory.add_var(f"midpoint_q_{name}")
    midpoint_d: Var = vfactory.add_var(f"midpoint_d_{name}")
    midpoint_vm: Var = vfactory.add_var(f"midpoint_vm_{name}")
    midpoint_va: Var = vfactory.add_var(f"midpoint_va_{name}")
    p: Var = vfactory.add_var(f"p_{name}", reference=VarPowerFlowReferenceType.P)
    q: Var = vfactory.add_var(f"q_{name}", reference=VarPowerFlowReferenceType.Q)
    terminal_q: Expr = vfactory.add_const(math.sqrt(2.0)) * vm * sym.cos(va - theta)
    terminal_d: Expr = vfactory.add_const(math.sqrt(2.0)) * vm * sym.sin(theta - va)
    omega_base: Expr = vfactory.add_const(2.0 * math.pi * 50.0)
    total_resistance: Expr = vfactory.add_const(0.03)
    total_inductance: Expr = vfactory.add_const(0.30) / omega_base
    grid_section_fraction: Expr = vfactory.add_const(2.0 / 3.0)
    midpoint_q_expression: Expr = terminal_q + grid_section_fraction * (eq - terminal_q)
    midpoint_d_expression: Expr = terminal_d + grid_section_fraction * (ed - terminal_d)
    return Block(
        name=name,
        state_vars=list([iq, id_]),
        state_eqs=list([
            (eq - terminal_q - total_resistance * iq) / total_inductance - omega * id_,
            (ed - terminal_d - total_resistance * id_) / total_inductance + omega * iq,
        ]),
        algebraic_vars=list([midpoint_q, midpoint_d, midpoint_vm, midpoint_va, p, q]),
        algebraic_eqs=list([
            midpoint_q - midpoint_q_expression,
            midpoint_d - midpoint_d_expression,
            midpoint_vm - sym.sqrt((midpoint_q ** 2 + midpoint_d ** 2) / vfactory.add_const(2.0)),
            midpoint_va - (theta + sym.atan2(-midpoint_d, midpoint_q)),
            p - vfactory.add_const(0.5) * (terminal_q * iq + terminal_d * id_),
            q - vfactory.add_const(0.5) * (terminal_d * iq - terminal_q * id_),
        ]),
        in_vars=list([vm, va, theta, omega, eq, ed]),
        out_vars=list([p, q, iq, id_, midpoint_q, midpoint_d, midpoint_vm, midpoint_va]),
        init_eqs=dict({
            # Seed the internal voltage from the energized terminal before the
            # consistency Newton step.  Leaving both qd coordinates at their
            # generic zero guess makes the Jacobians of magnitude and atan2
            # undefined even though the power-flow terminal voltage is finite.
            midpoint_q: terminal_q,
            midpoint_d: terminal_d,
            midpoint_vm: vm,
            midpoint_va: va,
        }),
    )


def _build_res_current_controller_rms(vfactory: VarFactory, name: str) -> Block:
    """Build the qd form of the validated RES current controller.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :return: RES PI controller without the eliminated abc transform/delay.
    """
    iq: Var = vfactory.add_var(f"iq_{name}")
    id_: Var = vfactory.add_var(f"id_{name}")
    iq_ref: Var = vfactory.add_var(f"iq_ref_{name}")
    id_ref: Var = vfactory.add_var(f"id_ref_{name}")
    omega: Var = vfactory.add_var(f"omega_{name}")
    xi_q: Var = vfactory.add_var(f"xi_q_{name}")
    xi_d: Var = vfactory.add_var(f"xi_d_{name}")
    eq: Var = vfactory.add_var(f"eq_{name}")
    ed: Var = vfactory.add_var(f"ed_{name}")
    inductance: Expr = vfactory.add_const(0.20 / (2.0 * math.pi * 50.0))
    kp: Expr = inductance / vfactory.add_const(0.001)
    ki: Expr = vfactory.add_const(0.02 / 0.001)
    error_q: Expr = iq_ref - iq
    error_d: Expr = id_ref - id_
    eq_expression: Expr = kp * error_q + xi_q + omega * inductance * id_
    ed_expression: Expr = kp * error_d + xi_d - omega * inductance * iq
    return Block(
        name=name,
        state_vars=list([xi_q, xi_d]),
        state_eqs=list([ki * error_q, ki * error_d]),
        algebraic_vars=list([eq, ed]),
        algebraic_eqs=list([eq - eq_expression, ed - ed_expression]),
        in_vars=list([iq, id_, iq_ref, id_ref, omega]),
        out_vars=list([eq, ed]),
        init_eqs=dict({xi_q: vfactory.add_const(math.sqrt(2.0)), xi_d: vfactory.add_const(0.0),
                        eq: eq_expression, ed: ed_expression}),
    )


def get_complete_res_rms(vfactory: VarFactory, name: str = "RES_complete_converter_RMS") -> ResRmsModel:
    """Assemble the RES RMS envelope with the validated transition logic.

    :param vfactory: Shared symbolic variable factory.
    :param name: Composite template name.
    :return: Complete RES model and mode-command handles.
    """
    template: RmsModelTemplate = RmsModelTemplate(name=name)
    template.tpe = DeviceType.GeneratorDevice
    plant: Block = _build_res_rms_plant(vfactory, "RES_RMS_electrical_plant")
    pll: Block = build_rms_pll(vfactory, "RES_RMS_PLL")
    theta_gfm: Var = vfactory.add_var("theta_RES_RMS_internal_oscillator")
    omega_gfm: Var = vfactory.add_var("omega_RES_RMS_internal_oscillator")
    oscillator: Block = Block(
        name="RES RMS internal oscillator",
        state_vars=list([theta_gfm]), state_eqs=list([vfactory.add_const(0.0)]),
        algebraic_vars=list([omega_gfm]),
        algebraic_eqs=list([omega_gfm - vfactory.add_const(2.0 * math.pi * 50.0)]),
        out_vars=list([theta_gfm, omega_gfm]),
        init_eqs=dict({theta_gfm: vfactory.add_const(0.0),
                        omega_gfm: vfactory.add_const(2.0 * math.pi * 50.0)}),
    )
    virtual_admittance: Block = get_res_virtual_admittance(vfactory, "RES_RMS_virtual_admittance").block
    transition: Block = get_res_mode_transition(vfactory, "RES_RMS_mode_transition").block
    limiter: Block = get_res_current_limiter(vfactory, "RES_RMS_current_limiter").block
    controller: Block = _build_res_current_controller_rms(vfactory, "RES_RMS_current_controller")

    # Start from primitive GFM exactly as the first part of the EMT sequence.
    transition_parameters: list[Var] = list(transition.event_dict.keys())
    transition_modes: list[Var] = list(transition.mode_dict.keys())
    transition.event_dict[transition_parameters[0]] = vfactory.add_const(1.0)
    transition.event_dict[transition_parameters[1]] = vfactory.add_const(0.0)
    transition.mode_dict[transition_modes[0]] = vfactory.add_const(1.0)
    transition.mode_dict[transition_modes[1]] = vfactory.add_const(0.0)

    connect_signal(vfactory, pll.in_vars[0], plant.out_vars[6], f"{name}_midpoint_vm")
    connect_signal(vfactory, pll.in_vars[1], plant.out_vars[7], f"{name}_midpoint_va")
    connect_signal(vfactory, transition.in_vars[0], pll.out_vars[0], f"{name}_theta_pll")
    connect_signal(vfactory, transition.in_vars[1], pll.out_vars[1], f"{name}_omega_pll")
    connect_signal(vfactory, transition.in_vars[2], oscillator.out_vars[0], f"{name}_theta_gfm")
    connect_signal(vfactory, transition.in_vars[3], oscillator.out_vars[1], f"{name}_omega_gfm")
    connect_signal(vfactory, virtual_admittance.in_vars[0], plant.out_vars[4], f"{name}_midpoint_q")
    connect_signal(vfactory, virtual_admittance.in_vars[1], plant.out_vars[5], f"{name}_midpoint_d")
    connect_signal(vfactory, virtual_admittance.in_vars[2], oscillator.out_vars[1], f"{name}_omega_gfm")
    connect_signal(vfactory, transition.in_vars[4], virtual_admittance.out_vars[0], f"{name}_iq_gfm")
    connect_signal(vfactory, transition.in_vars[5], virtual_admittance.out_vars[1], f"{name}_id_gfm")
    connect_signal(vfactory, limiter.in_vars[0], transition.out_vars[2], f"{name}_iq_reference")
    connect_signal(vfactory, limiter.in_vars[1], transition.out_vars[3], f"{name}_id_reference")
    connect_signal(vfactory, controller.in_vars[0], plant.out_vars[2], f"{name}_iq")
    connect_signal(vfactory, controller.in_vars[1], plant.out_vars[3], f"{name}_id")
    connect_signal(vfactory, controller.in_vars[2], limiter.out_vars[0], f"{name}_iq_limited")
    connect_signal(vfactory, controller.in_vars[3], limiter.out_vars[1], f"{name}_id_limited")
    connect_signal(vfactory, controller.in_vars[4], transition.out_vars[1], f"{name}_omega_control")
    connect_signal(vfactory, plant.in_vars[2], transition.out_vars[0], f"{name}_theta_control")
    connect_signal(vfactory, plant.in_vars[3], transition.out_vars[1], f"{name}_omega_control")
    connect_signal(vfactory, plant.in_vars[4], controller.out_vars[0], f"{name}_converter_q")
    connect_signal(vfactory, plant.in_vars[5], controller.out_vars[1], f"{name}_converter_d")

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
