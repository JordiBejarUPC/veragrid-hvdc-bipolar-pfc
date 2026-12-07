"""RMS-envelope model of the RES converter."""

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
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


def _build_res_rms_plant(vfactory: VarFactory, name: str, symbol_prefix: str,
                         series_resistance: float, series_reactance: float,
                         midpoint_fraction: float) -> Block:
    """Build the fundamental-frequency RES plant in d-aligned dq coordinates.

    The two EMT reactor sections have proportional impedances and therefore
    reduce to one series ``R + jX`` branch in the RMS envelope.  The 1 MOhm
    resistor across the converter-side reactor only creates a sub-microsecond
    EMT pole and is deliberately excluded from the fundamental-frequency
    model.  The physical midpoint voltage is reconstructed from the exact
    two-to-one impedance split for use by the retained controls.

    The plant also publishes the initial operating point needed by the
    controls: the frame angle at which the primitive grid-forming control is
    at rest (``th0``) and the converter voltage that holds the reactor
    currents steady (``ed0``, ``eq0``). They are plain outputs that feed
    nothing back; the controls read them only in their initialization
    equations. Each block can therefore be initialized from its own ports,
    which is what allows the device to be assembled block by block.

    :param vfactory: Shared symbolic variable factory.
    :param name: Block name.
    :param symbol_prefix: Short, instance-unique prefix for symbolic variables.
    :param series_resistance: Total series resistance of both reactor sections in pu.
    :param series_reactance: Total series reactance of both reactor sections in pu at 50 Hz.
    :param midpoint_fraction: Share of the series impedance between terminal and midpoint.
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
    total_resistance: Expr = vfactory.add_const(series_resistance)
    total_inductance: Expr = vfactory.add_const(series_reactance) / omega_base
    grid_section_fraction: Expr = vfactory.add_const(midpoint_fraction)
    midpoint_d_expression: Expr = terminal_d + grid_section_fraction * (ed - terminal_d)
    midpoint_q_expression: Expr = terminal_q + grid_section_fraction * (eq - terminal_q)

    # ----- Explicit initialization from the power-flow operating point -----
    # Every expression below is the steady-state form of an equation of this
    # block, so the plant starts at rest when the power flow describes the
    # operating point of the controls. The terminal powers are inverted first:
    # they are the two algebraic power equations solved for the dq currents.
    terminal_voltage_squared: Expr = terminal_d * terminal_d + terminal_q * terminal_q
    current_d_initial: Expr = (
        vfactory.add_const(2.0) * (p * terminal_d - q * terminal_q) / terminal_voltage_squared
    )
    current_q_initial: Expr = (
        vfactory.add_const(2.0) * (p * terminal_q + q * terminal_d) / terminal_voltage_squared
    )
    # With zero current derivatives the series branch only leaves its resistive
    # and rotational voltage drops; the midpoint sees the grid-side share.
    series_drop_d: Expr = total_resistance * id_ + omega * total_inductance * iq
    series_drop_q: Expr = total_resistance * iq - omega * total_inductance * id_
    # The PLL measures the midpoint phasor in the network reference, and the
    # control frame angle depends on that PLL. Writing the midpoint phasor in
    # the frame aligned with the terminal voltage (d = sqrt(2) Vm, q = 0) keeps
    # its initial value independent of the control angle, which avoids a
    # dependency loop and starts the PLL exactly locked.
    terminal_peak: Expr = vfactory.add_const(math.sqrt(2.0)) * vm
    aligned_current_d: Expr = vfactory.add_const(math.sqrt(2.0)) * p / vm
    aligned_current_q: Expr = vfactory.add_const(math.sqrt(2.0)) * q / vm
    nominal_reactance: Expr = vfactory.add_const(series_reactance)
    aligned_midpoint_d: Expr = terminal_peak + grid_section_fraction * (
        total_resistance * aligned_current_d + nominal_reactance * aligned_current_q
    )
    aligned_midpoint_q: Expr = grid_section_fraction * (
        total_resistance * aligned_current_q - nominal_reactance * aligned_current_d
    )

    # ----- Initial operating point published to the controls -----
    initial_frame_angle: Var = vfactory.add_var(f"{symbol_prefix}_th0")
    steady_voltage_d: Var = vfactory.add_var(f"{symbol_prefix}_ed0")
    steady_voltage_q: Var = vfactory.add_var(f"{symbol_prefix}_eq0")
    # Copies of the virtual-admittance reference voltage and impedance. The
    # frame angle at rest depends on them, and the plant cannot read the
    # parameters of another block, so they are declared here as well. They
    # are used only by ``th0`` and must equal the virtual-admittance values;
    # a mismatch only makes the simulation start with a small transient.
    initial_reference_d: Var = vfactory.add_var(f"{symbol_prefix}_ini_vdr")
    initial_reference_q: Var = vfactory.add_var(f"{symbol_prefix}_ini_vqr")
    initial_virtual_resistance: Var = vfactory.add_var(f"{symbol_prefix}_ini_r")
    initial_virtual_reactance: Var = vfactory.add_var(f"{symbol_prefix}_ini_x")
    # Frame angle. In its own frame the virtual admittance holds the
    # reference voltage behind the virtual impedance plus the
    # terminal-to-midpoint share of the reactor. Building that internal
    # voltage in the frame aligned with the terminal voltage gives its phase
    # lead over the terminal, which is the frame angle at which the primitive
    # grid-forming control is in steady state. Only power-flow quantities
    # enter, so the angle does not depend on the control frame itself.
    internal_resistance: Expr = (
        grid_section_fraction * total_resistance + initial_virtual_resistance
    )
    internal_reactance: Expr = (
        grid_section_fraction * nominal_reactance + initial_virtual_reactance
    )
    internal_voltage_d: Expr = (
        terminal_peak
        + internal_resistance * aligned_current_d + internal_reactance * aligned_current_q
    )
    internal_voltage_q: Expr = (
        internal_resistance * aligned_current_q - internal_reactance * aligned_current_d
    )
    # The last term is the angle of the reference voltage inside the control
    # frame; it is zero for the default reference (d = sqrt(2), q = 0).
    initial_frame_angle_expression: Expr = (
        va + sym.atan2(-internal_voltage_q, internal_voltage_d)
        - sym.atan2(-initial_reference_q, initial_reference_d)
    )
    # Converter voltage that keeps the reactor currents steady: the midpoint
    # voltage plus the drop of the converter-side share of the reactor.
    converter_section_fraction: Expr = vfactory.add_const(1.0) - grid_section_fraction
    steady_voltage_d_expression: Expr = midpoint_d + converter_section_fraction * series_drop_d
    steady_voltage_q_expression: Expr = midpoint_q + converter_section_fraction * series_drop_q
    return Block(
        name=name,
        state_vars=list([id_, iq]),
        state_eqs=list([
            (ed - terminal_d - total_resistance * id_) / total_inductance - omega * iq,
            (eq - terminal_q - total_resistance * iq) / total_inductance + omega * id_,
        ]),
        algebraic_vars=list([
            midpoint_d, midpoint_q, midpoint_vm, midpoint_va, p, q,
            initial_frame_angle, steady_voltage_d, steady_voltage_q,
        ]),
        algebraic_eqs=list([
            midpoint_d - midpoint_d_expression,
            midpoint_q - midpoint_q_expression,
            midpoint_vm - sym.sqrt((midpoint_d ** 2 + midpoint_q ** 2) / vfactory.add_const(2.0)),
            midpoint_va - (theta + sym.atan2(-midpoint_q, midpoint_d)),
            # Injected complex power S = V conj(I) / 2 with the phasors of the
            # reactor equations above, V = d - j q and I = id - j iq. The same
            # phasor convention must be used here: with the opposite sign of
            # Q the network would see the series reactor as a capacitor.
            p - vfactory.add_const(0.5) * (terminal_d * id_ + terminal_q * iq),
            q - vfactory.add_const(0.5) * (terminal_d * iq - terminal_q * id_),
            # Operating-point outputs. They are explicit functions of the
            # variables above and are not used by any equation of the plant.
            initial_frame_angle - initial_frame_angle_expression,
            steady_voltage_d - steady_voltage_d_expression,
            steady_voltage_q - steady_voltage_q_expression,
        ]),
        in_vars=list([vm, va, theta, omega, ed, eq]),
        out_vars=list([
            p, q, id_, iq, midpoint_d, midpoint_q, midpoint_vm, midpoint_va,
            initial_frame_angle, steady_voltage_d, steady_voltage_q,
        ]),
        init_eqs=dict({
            # Both current states start at the power-flow injection.
            id_: current_d_initial,
            iq: current_q_initial,
            # Midpoint voltage behind the grid-side share of the series drop.
            midpoint_d: terminal_d + grid_section_fraction * series_drop_d,
            midpoint_q: terminal_q + grid_section_fraction * series_drop_q,
            # Midpoint phasor in the network reference, independent of the
            # control frame angle.
            midpoint_vm: sym.sqrt(
                (aligned_midpoint_d * aligned_midpoint_d + aligned_midpoint_q * aligned_midpoint_q)
                / vfactory.add_const(2.0)
            ),
            midpoint_va: va + sym.atan2(-aligned_midpoint_q, aligned_midpoint_d),
            # Operating point handed to the oscillator and to the current
            # controller.
            initial_frame_angle: initial_frame_angle_expression,
            steady_voltage_d: steady_voltage_d_expression,
            steady_voltage_q: steady_voltage_q_expression,
        }),
        event_dict=dict({
            initial_reference_d: vfactory.add_const(math.sqrt(2.0)),
            initial_reference_q: vfactory.add_const(0.0),
            initial_virtual_resistance: vfactory.add_const(0.01),
            initial_virtual_reactance: vfactory.add_const(0.10),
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
    # Converter voltage that holds the plant currents steady. The plant
    # publishes it; it is read only by the initialization equations below.
    ed_initial: Var = vfactory.add_var(f"{symbol_prefix}_ed0")
    eq_initial: Var = vfactory.add_var(f"{symbol_prefix}_eq0")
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
        # The last two inputs carry the initial operating point of the plant
        # and appear only in ``init_eqs``; no control equation reads them.
        in_vars=list([id_, iq, id_ref, iq_ref, omega, ed_initial, eq_initial]),
        out_vars=list([ed, eq]),
        # Each PI integrator starts at the value that reproduces the initial
        # voltage command: the output equation solved for the integrator. The
        # voltage command itself starts at the converter voltage required by
        # the plant at the power-flow operating point, which the plant
        # supplies through the two initialization inputs because it depends
        # on the plant impedance. The former constants ``xi_d = sqrt(2)`` and
        # ``xi_q = 0`` ignored the voltage drop of the loaded reactor, started
        # the RES away from its operating point and excited a 50 Hz dq
        # oscillation at t = 0.
        init_eqs=dict({
            ed: ed_initial,
            eq: eq_initial,
            xi_d: ed - kp * error_d - omega * inductance * iq,
            xi_q: eq - kp * error_q + omega * inductance * id_,
        }),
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
    # Steady-state solution of the two derivative equations above for the
    # current references: the static virtual admittance applied to the
    # voltage error at the rotation speed of the control frame.
    rotational_reactance: Expr = omega * inductance
    admittance_denominator: Expr = (
        resistance * resistance + rotational_reactance * rotational_reactance
    )
    current_d_initial: Expr = (
        resistance * error_d - rotational_reactance * error_q
    ) / admittance_denominator
    current_q_initial: Expr = (
        rotational_reactance * error_d + resistance * error_q
    ) / admittance_denominator
    return Block(
        name=name,
        state_vars=list([current_d_ref, current_q_ref]),
        state_eqs=list([current_d_derivative, current_q_derivative]),
        in_vars=list([voltage_d, voltage_q, omega]),
        out_vars=list([current_d_ref, current_q_ref]),
        # The references start at the steady state of the control law for the
        # initial midpoint voltage. The RES supplies the island load from
        # t = 0, so the former zero references were not its operating point
        # and made the simulation start with a false load pick-up transient.
        # The control law and its parameters are unchanged.
        init_eqs=dict({
            current_d_ref: current_d_initial,
            current_q_ref: current_q_initial,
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
    # Series impedance of the two proportional reactor sections and the share
    # of it between the terminal and the measured midpoint.
    plant_resistance: float = 0.03
    plant_reactance: float = 0.30
    midpoint_fraction: float = 2.0 / 3.0
    plant: Block = _build_res_rms_plant(
        vfactory, "RES RMS electrical plant", "res",
        plant_resistance, plant_reactance, midpoint_fraction,
    )
    pll: Block = build_rms_pll(vfactory, "RES RMS PLL", "res_pll")
    theta_gfm: Var = vfactory.add_var("res_osc_th")
    omega_gfm: Var = vfactory.add_var("res_osc_w")
    initial_theta_gfm: Var = vfactory.add_var("res_osc_th0")
    oscillator: Block = Block(
        name="RES RMS internal oscillator",
        state_vars=list([theta_gfm]), state_eqs=list([vfactory.add_const(0.0)]),
        algebraic_vars=list([omega_gfm]),
        algebraic_eqs=list([omega_gfm - vfactory.add_const(2.0 * math.pi * 50.0)]),
        # The only input is the frame angle at rest published by the plant.
        # It is read by the initialization of the oscillator angle and by
        # nothing else: the oscillator itself stays free-running.
        in_vars=list([initial_theta_gfm]),
        out_vars=list([theta_gfm, omega_gfm]),
        init_eqs=dict({
            theta_gfm: initial_theta_gfm,
            omega_gfm: vfactory.add_const(2.0 * math.pi * 50.0),
        }),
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

    # ----- Initialization signals -----
    # The plant publishes the operating point and the two blocks that need it
    # read it through ordinary inputs. Every initialization equation therefore
    # uses only variables of its own block, so the same blocks can be imported
    # one by one and connected by hand. No control equation reads these
    # signals.
    connect_signal(vfactory, oscillator.in_vars[0], plant.out_vars[8], "res_th0")
    connect_signal(vfactory, controller.in_vars[5], plant.out_vars[9], "res_ed0")
    connect_signal(vfactory, controller.in_vars[6], plant.out_vars[10], "res_eq0")

    # The plant keeps its own copy of the virtual-admittance reference and
    # impedance for the frame angle at rest. This assembly takes the values
    # from the virtual admittance itself, so both always agree here.
    plant_parameters: list[Var] = list(plant.event_dict.keys())
    virtual_admittance_parameters: list[Var] = list(virtual_admittance.event_dict.keys())
    parameter_index: int
    for parameter_index in range(4):
        control_value: Expr = virtual_admittance.event_dict[
            virtual_admittance_parameters[parameter_index]
        ]
        if isinstance(control_value, Const):
            plant.event_dict[plant_parameters[parameter_index]] = vfactory.add_const(
                control_value.value
            )
        else:
            # A non-constant reference keeps the default copy of the plant.
            pass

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
