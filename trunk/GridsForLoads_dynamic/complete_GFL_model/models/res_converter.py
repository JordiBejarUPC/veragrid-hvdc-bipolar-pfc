# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""EMT templates for the RES converter of the GRACE Simulink model.

The converter is kept hierarchical: the two-section electrical RL plant, reference
generation, PLL, GFM/GFL transition, limiter and current loop are independent
children of the complete converter template.
"""

import numpy as np

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var, cos, sin
from VeraGridEngine.Utils.procedural_logic import gradlim_const, sampled_value
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


def _connect_signal(vf: VarFactory, target_var: Var, source_var: Var, shared_name: str) -> None:
    """Connect two template ports and register their editor-visible reference.

    :param vf: Variable factory shared by all blocks in the composite model.
    :param target_var: Input port that receives the signal.
    :param source_var: Output port that produces the signal.
    :param shared_name: Stable semantic name shown by the dynamic editor.
    :return: None.
    """
    # Shared references make the otherwise symbolic substitution visible in
    # the block editor, which is necessary to inspect the composite model.
    if source_var.shared_ref is None or source_var.shared_ref.name != shared_name:
        vf.add_shared_ref_to_var(source_var, shared_name)
    else:
        pass

    if target_var.shared_ref is None or target_var.shared_ref.name != shared_name:
        vf.add_shared_ref_to_var(target_var, shared_name)
    else:
        pass

    vf.add_connection(var_to_subs=target_var, incoming_var=source_var)


def get_res_electrical_plant(vf: VarFactory, name: str = "RES_electrical_plant") -> EmtModelTemplate:
    """Build the average-value RES source and its active Simulink branches.

    The three RC branches drawn in ``black_start_september_15.slx`` are
    commented out and therefore do not belong to the active electrical model.
    Each phase retains the converter-side RL current, the grid-side RL current
    and the 1 MOhm resistor connected in parallel with the converter-side RL
    branch. The intermediate-node voltage is the voltage measured by the
    Simulink PLL and qd control blocks. All coefficients use VeraGrid's
    conventional three-phase pu base at 4 MVA and 33 kV.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: RES electrical-plant template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.GeneratorDevice
    template.name = name
    template.block.name = name

    omega_base: float = 2.0 * np.pi * 50.0
    r_converter_pu: float = 0.01
    x_converter_pu: float = 0.10
    r_grid_pu: float = 0.02
    x_grid_pu: float = 0.20
    rated_power_va: float = 4.0e6
    rated_voltage_ll_v: float = 33.0e3
    shunt_resistance_ohm: float = 1.0e6
    base_impedance_ohm: float = rated_voltage_ll_v * rated_voltage_ll_v / rated_power_va
    shunt_conductance_pu: float = base_impedance_ohm / shunt_resistance_ohm
    r_converter: Var = vf.add_var(name=f"R_converter_{name}")
    l_converter_inv: Var = vf.add_var(name=f"L_converter_inv_{name}")
    r_grid: Var = vf.add_var(name=f"R_grid_{name}")
    l_grid_inv: Var = vf.add_var(name=f"L_grid_inv_{name}")
    shunt_conductance: Var = vf.add_var(name=f"G_converter_shunt_{name}")
    omega_initial: Var = vf.add_var(name=f"omega_initial_{name}")
    p_initial: Var = vf.add_var(name=f"P_initial_{name}")
    q_initial: Var = vf.add_var(name=f"Q_initial_{name}")

    v_a: Var = vf.add_var(name=f"v_A_{name}", reference=VarPowerFlowReferenceType.v_A)
    v_b: Var = vf.add_var(name=f"v_B_{name}", reference=VarPowerFlowReferenceType.v_B)
    v_c: Var = vf.add_var(name=f"v_C_{name}", reference=VarPowerFlowReferenceType.v_C)
    e_a: Var = vf.add_var(name=f"e_A_{name}")
    e_b: Var = vf.add_var(name=f"e_B_{name}")
    e_c: Var = vf.add_var(name=f"e_C_{name}")

    i_a: Var = vf.add_var(name=f"i_A_{name}", reference=VarPowerFlowReferenceType.i_A)
    i_b: Var = vf.add_var(name=f"i_B_{name}", reference=VarPowerFlowReferenceType.i_B)
    i_c: Var = vf.add_var(name=f"i_C_{name}", reference=VarPowerFlowReferenceType.i_C)
    d_i_a: Var = vf.add_diff_var(name=f"d_i_A_{name}", base_var=i_a)
    d_i_b: Var = vf.add_diff_var(name=f"d_i_B_{name}", base_var=i_b)
    d_i_c: Var = vf.add_diff_var(name=f"d_i_C_{name}", base_var=i_c)

    # These three additional states are the currents through Simulink's
    # converter-side R_f_GFM/L_f_GFM branches. They cannot be collapsed into
    # the terminal currents because the active 1 MOhm branches carry the
    # difference between the converter-side and grid-side currents.
    i_converter_a: Var = vf.add_var(name=f"i_converter_A_{name}")
    i_converter_b: Var = vf.add_var(name=f"i_converter_B_{name}")
    i_converter_c: Var = vf.add_var(name=f"i_converter_C_{name}")
    d_i_converter_a: Var = vf.add_diff_var(
        name=f"d_i_converter_A_{name}",
        base_var=i_converter_a,
    )
    d_i_converter_b: Var = vf.add_diff_var(
        name=f"d_i_converter_B_{name}",
        base_var=i_converter_b,
    )
    d_i_converter_c: Var = vf.add_diff_var(
        name=f"d_i_converter_C_{name}",
        base_var=i_converter_c,
    )

    v_measurement_a: Var = vf.add_var(name=f"v_measurement_A_{name}")
    v_measurement_b: Var = vf.add_var(name=f"v_measurement_B_{name}")
    v_measurement_c: Var = vf.add_var(name=f"v_measurement_C_{name}")
    p_ac: Var = vf.add_var(name=f"P_ac_{name}")
    q_ac: Var = vf.add_var(name=f"Q_ac_{name}")

    # The RES shares its static PF bus with several loads, so the generic bus
    # seed is the net bus injection rather than the converter injection. Build
    # the converter's own balanced current from its P/Q order instead.
    alpha_voltage: sym.Expr = (2.0 * v_a - v_b - v_c) / 3.0
    beta_voltage: sym.Expr = (-np.sqrt(3.0) * v_b + np.sqrt(3.0) * v_c) / 3.0
    voltage_squared: sym.Expr = sym.max(
        alpha_voltage * alpha_voltage + beta_voltage * beta_voltage,
        vf.add_const(1.0e-8),
    )
    alpha_current_initial: sym.Expr = 2.0 * (
        p_initial * alpha_voltage - q_initial * beta_voltage
    ) / voltage_squared
    beta_current_initial: sym.Expr = 2.0 * (
        p_initial * beta_voltage + q_initial * alpha_voltage
    ) / voltage_squared
    i_a_initial: sym.Expr = alpha_current_initial
    i_b_initial: sym.Expr = 0.5 * (-alpha_current_initial - np.sqrt(3.0) * beta_current_initial)
    i_c_initial: sym.Expr = 0.5 * (-alpha_current_initial + np.sqrt(3.0) * beta_current_initial)

    # Preserve both physical RL sections. The midpoint algebraic voltage makes
    # each differential equation identical to the corresponding Specialized
    # Power Systems branch instead of reconstructing that voltage from a
    # derivative after the solve.
    d_i_converter_a_expr: sym.Expr = l_converter_inv * (
        e_a - v_measurement_a - r_converter * i_converter_a
    )
    d_i_converter_b_expr: sym.Expr = l_converter_inv * (
        e_b - v_measurement_b - r_converter * i_converter_b
    )
    d_i_converter_c_expr: sym.Expr = l_converter_inv * (
        e_c - v_measurement_c - r_converter * i_converter_c
    )
    d_i_a_expr: sym.Expr = l_grid_inv * (
        v_measurement_a - v_a - r_grid * i_a
    )
    d_i_b_expr: sym.Expr = l_grid_inv * (
        v_measurement_b - v_b - r_grid * i_b
    )
    d_i_c_expr: sym.Expr = l_grid_inv * (
        v_measurement_c - v_c - r_grid * i_c
    )

    # The explicit initializer cannot use the dynamic midpoint expression
    # because that would close a dependency loop through the current PI and
    # converter voltage. At the requested balanced operating point, the exact
    # phase derivatives follow directly from the other two phase currents.
    d_i_a_initial: sym.Expr = omega_initial * (i_c - i_b) / np.sqrt(3.0)
    d_i_b_initial: sym.Expr = omega_initial * (i_a - i_c) / np.sqrt(3.0)
    d_i_c_initial: sym.Expr = omega_initial * (i_b - i_a) / np.sqrt(3.0)
    v_measurement_a_initial: sym.Expr = v_a + r_grid * i_a + d_i_a_initial / l_grid_inv
    v_measurement_b_initial: sym.Expr = v_b + r_grid * i_b + d_i_b_initial / l_grid_inv
    v_measurement_c_initial: sym.Expr = v_c + r_grid * i_c + d_i_c_initial / l_grid_inv
    i_converter_a_initial: sym.Expr = i_a - shunt_conductance * (e_a - v_measurement_a)
    i_converter_b_initial: sym.Expr = i_b - shunt_conductance * (e_b - v_measurement_b)
    i_converter_c_initial: sym.Expr = i_c - shunt_conductance * (e_c - v_measurement_c)

    template.block = Block(
        name=name,
        state_vars=list([
            i_a, i_b, i_c,
            i_converter_a, i_converter_b, i_converter_c,
        ]),
        diff_vars=list([
            d_i_a, d_i_b, d_i_c,
            d_i_converter_a, d_i_converter_b, d_i_converter_c,
        ]),
        state_eqs=list([
            d_i_a_expr, d_i_b_expr, d_i_c_expr,
            d_i_converter_a_expr, d_i_converter_b_expr, d_i_converter_c_expr,
        ]),
        algebraic_vars=list([v_measurement_a, v_measurement_b, v_measurement_c, p_ac, q_ac]),
        algebraic_eqs=list([
            i_converter_a + shunt_conductance * (e_a - v_measurement_a) - i_a,
            i_converter_b + shunt_conductance * (e_b - v_measurement_b) - i_b,
            i_converter_c + shunt_conductance * (e_c - v_measurement_c) - i_c,
            p_ac - (v_a * i_a + v_b * i_b + v_c * i_c) / 3.0,
            q_ac - (1.0 / (3.0 * np.sqrt(3.0))) * (
                (v_a - v_b) * i_c + (v_b - v_c) * i_a + (v_c - v_a) * i_b
            ),
        ]),
        in_vars=list([v_a, v_b, v_c, e_a, e_b, e_c]),
        out_vars=list([
            i_a, i_b, i_c, p_ac, q_ac,
            v_measurement_a, v_measurement_b, v_measurement_c,
        ]),
        init_eqs=dict({
            i_a: i_a_initial,
            i_b: i_b_initial,
            i_c: i_c_initial,
            i_converter_a: i_converter_a_initial,
            i_converter_b: i_converter_b_initial,
            i_converter_c: i_converter_c_initial,
            v_measurement_a: v_measurement_a_initial,
            v_measurement_b: v_measurement_b_initial,
            v_measurement_c: v_measurement_c_initial,
            p_ac: (v_a * i_a + v_b * i_b + v_c * i_c) / 3.0,
            q_ac: (1.0 / (3.0 * np.sqrt(3.0))) * (
                (v_a - v_b) * i_c + (v_b - v_c) * i_a + (v_c - v_a) * i_b
            ),
        }),
        diff_init_eqs=dict({
            d_i_a: d_i_a_expr,
            d_i_b: d_i_b_expr,
            d_i_c: d_i_c_expr,
            d_i_converter_a: d_i_converter_a_expr,
            d_i_converter_b: d_i_converter_b_expr,
            d_i_converter_c: d_i_converter_c_expr,
        }),
        event_dict=dict({
            r_converter: vf.add_const(r_converter_pu),
            l_converter_inv: vf.add_const(omega_base / x_converter_pu),
            r_grid: vf.add_const(r_grid_pu),
            l_grid_inv: vf.add_const(omega_base / x_grid_pu),
            shunt_conductance: vf.add_const(shunt_conductance_pu),
            omega_initial: vf.add_const(omega_base),
            p_initial: vf.add_const(0.5),
            q_initial: vf.add_const(0.0),
        }),
    )

    template.block.external_mapping = dict({
        VarPowerFlowReferenceType.v_A: v_a,
        VarPowerFlowReferenceType.v_B: v_b,
        VarPowerFlowReferenceType.v_C: v_c,
        VarPowerFlowReferenceType.i_A: i_a,
        VarPowerFlowReferenceType.i_B: i_b,
        VarPowerFlowReferenceType.i_C: i_c,
        VarPowerFlowReferenceType.P: p_ac,
        VarPowerFlowReferenceType.Q: q_ac,
    })
    return template


def get_res_measurement_transform(vf: VarFactory, name: str = "RES_qd_measurement") -> EmtModelTemplate:
    """Build the amplitude-invariant Simulink Clarke/Park measurement block.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: Voltage/current qd measurement template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    v_a: Var = vf.add_var(name=f"v_A_{name}")
    v_b: Var = vf.add_var(name=f"v_B_{name}")
    v_c: Var = vf.add_var(name=f"v_C_{name}")
    i_a: Var = vf.add_var(name=f"i_A_{name}")
    i_b: Var = vf.add_var(name=f"i_B_{name}")
    i_c: Var = vf.add_var(name=f"i_C_{name}")
    theta: Var = vf.add_var(name=f"theta_{name}")
    v_q: Var = vf.add_var(name=f"v_q_{name}")
    v_d: Var = vf.add_var(name=f"v_d_{name}")
    i_q: Var = vf.add_var(name=f"i_q_{name}")
    i_d: Var = vf.add_var(name=f"i_d_{name}")
    alpha_v: sym.Expr = (2.0 * v_a - v_b - v_c) / 3.0
    beta_v: sym.Expr = (-np.sqrt(3.0) * v_b + np.sqrt(3.0) * v_c) / 3.0
    alpha_i: sym.Expr = (2.0 * i_a - i_b - i_c) / 3.0
    beta_i: sym.Expr = (-np.sqrt(3.0) * i_b + np.sqrt(3.0) * i_c) / 3.0

    template.block = Block(
        name=name,
        algebraic_vars=list([v_q, v_d, i_q, i_d]),
        algebraic_eqs=list([
            v_q - (alpha_v * cos(theta) - beta_v * sin(theta)),
            v_d - (alpha_v * sin(theta) + beta_v * cos(theta)),
            i_q - (alpha_i * cos(theta) - beta_i * sin(theta)),
            i_d - (alpha_i * sin(theta) + beta_i * cos(theta)),
        ]),
        in_vars=list([v_a, v_b, v_c, i_a, i_b, i_c, theta]),
        out_vars=list([v_q, v_d, i_q, i_d]),
        init_eqs=dict({
            v_q: alpha_v * cos(theta) - beta_v * sin(theta),
            v_d: alpha_v * sin(theta) + beta_v * cos(theta),
            i_q: alpha_i * cos(theta) - beta_i * sin(theta),
            i_d: alpha_i * sin(theta) + beta_i * cos(theta),
        }),
    )
    return template


def get_res_pll(vf: VarFactory, name: str = "RES_PLL") -> EmtModelTemplate:
    """Build the q-axis-aligned SRF PLL used by the RES controller.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: PLL template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    omega_nominal_value: float = 2.0 * np.pi * 50.0
    tau_pll: float = 0.01
    damping: float = 0.707
    voltage_peak_pu: float = np.sqrt(2.0)
    kp_pu_value: float = 4.0 * damping * damping / (tau_pll * voltage_peak_pu)
    ki_pu_value: float = kp_pu_value / tau_pll

    v_a: Var = vf.add_var(name=f"v_A_{name}")
    v_b: Var = vf.add_var(name=f"v_B_{name}")
    v_c: Var = vf.add_var(name=f"v_C_{name}")
    theta: Var = vf.add_var(name=f"theta_{name}")
    d_theta: Var = vf.add_diff_var(name=f"d_theta_{name}", base_var=theta)
    xi: Var = vf.add_var(name=f"xi_{name}")
    d_xi: Var = vf.add_diff_var(name=f"d_xi_{name}", base_var=xi)
    omega: Var = vf.add_var(name=f"omega_{name}")
    v_d: Var = vf.add_var(name=f"v_d_{name}")
    theta_delayed: Var = vf.add_var(name=f"theta_delayed_{name}")
    omega_nominal: Var = vf.add_var(name=f"omega_nominal_{name}")
    kp_pll: Var = vf.add_var(name=f"kp_pll_{name}")
    ki_pll: Var = vf.add_var(name=f"ki_pll_{name}")
    alpha_v: sym.Expr = (2.0 * v_a - v_b - v_c) / 3.0
    beta_v: sym.Expr = (-np.sqrt(3.0) * v_b + np.sqrt(3.0) * v_c) / 3.0
    theta_initial: sym.Expr = sym.atan2(-beta_v, alpha_v)
    v_d_expr: sym.Expr = alpha_v * sin(theta_delayed) + beta_v * cos(theta_delayed)
    pll_error: sym.Expr = -v_d
    omega_expr: sym.Expr = omega_nominal + kp_pll * pll_error + xi

    template.block = Block(
        name=name,
        state_vars=list([theta, xi]),
        diff_vars=list([d_theta, d_xi]),
        state_eqs=list([omega, ki_pll * pll_error]),
        algebraic_vars=list([v_d, omega]),
        algebraic_eqs=list([v_d - v_d_expr, omega - omega_expr]),
        in_vars=list([v_a, v_b, v_c]),
        out_vars=list([theta, omega]),
        init_eqs=dict({
            # This script starts from the final energized operating point, so
            # initialize the PLL on the measured voltage instead of reusing
            # the black-start angle imposed before the network is energized.
            theta: theta_initial,
            xi: vf.add_const(0.0),
            v_d: v_d_expr,
            omega: omega_expr,
        }),
        diff_init_eqs=dict({d_theta: omega, d_xi: ki_pll * pll_error}),
        event_dict=dict({
            omega_nominal: vf.add_const(omega_nominal_value),
            kp_pll: vf.add_const(kp_pu_value),
            ki_pll: vf.add_const(ki_pu_value),
        }),
        mode_dict=dict({theta_delayed: theta_initial}),
        procedural_logic=list([
            sampled_value(
                output=theta_delayed,
                source=theta,
                name=f"one_sample_angle_delay_{name}",
            ),
        ]),
    )
    return template


def get_res_internal_oscillator(
        vf: VarFactory,
        name: str = "RES_internal_oscillator",
) -> EmtModelTemplate:
    """Build the fixed-frequency angle generator used in RES GFM mode.

    Simulink integrates the constant ``2*pi*50`` signal with its discrete
    trapezoidal integrator and then adds ``-pi/2`` before the angle enters the
    qd transforms and current controller. Its first retained output includes
    half of the first integration interval. The initial angle therefore carries
    the matching ``omega * sample_time / 2`` offset.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: Fixed-frequency oscillator template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    theta: Var = vf.add_var(name=f"theta_{name}")
    d_theta: Var = vf.add_diff_var(name=f"d_theta_{name}", base_var=theta)
    omega: Var = vf.add_var(name=f"omega_{name}")
    omega_reference: Var = vf.add_var(name=f"omega_reference_{name}")
    sample_time: Var = vf.add_var(name=f"sample_time_{name}")
    theta_initial: sym.Expr = (
        -0.5 * np.pi + 0.5 * omega_reference * sample_time
    )

    template.block = Block(
        name=name,
        state_vars=list([theta]),
        diff_vars=list([d_theta]),
        state_eqs=list([omega]),
        algebraic_vars=list([omega]),
        algebraic_eqs=list([omega - omega_reference]),
        out_vars=list([theta, omega]),
        init_eqs=dict({theta: theta_initial, omega: omega_reference}),
        diff_init_eqs=dict({d_theta: omega}),
        event_dict=dict({
            omega_reference: vf.add_const(2.0 * np.pi * 50.0),
            sample_time: vf.add_const(1.0e-5),
        }),
    )
    return template


def get_res_power_reference(vf: VarFactory, name: str = "RES_GFL_power_reference") -> EmtModelTemplate:
    """Convert the RES active/reactive power orders into qd current orders.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: GFL power-reference template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    v_q: Var = vf.add_var(name=f"v_q_{name}")
    v_d: Var = vf.add_var(name=f"v_d_{name}")
    i_q_ref: Var = vf.add_var(name=f"i_q_ref_{name}")
    i_d_ref: Var = vf.add_var(name=f"i_d_ref_{name}")
    p_ref: Var = vf.add_var(name=f"P_ref_{name}")
    q_ref: Var = vf.add_var(name=f"Q_ref_{name}")
    denominator: sym.Expr = 0.5 * sym.max(v_q * v_q + v_d * v_d, vf.add_const(1.0e-8))
    i_q_expr: sym.Expr = (p_ref * v_q + q_ref * v_d) / denominator
    i_d_expr: sym.Expr = (p_ref * v_d - q_ref * v_q) / denominator

    template.block = Block(
        name=name,
        algebraic_vars=list([i_q_ref, i_d_ref]),
        algebraic_eqs=list([i_q_ref - i_q_expr, i_d_ref - i_d_expr]),
        in_vars=list([v_q, v_d]),
        out_vars=list([i_q_ref, i_d_ref]),
        init_eqs=dict({i_q_ref: i_q_expr, i_d_ref: i_d_expr}),
        event_dict=dict({p_ref: vf.add_const(0.5), q_ref: vf.add_const(0.0)}),
    )
    return template


def get_res_virtual_admittance(vf: VarFactory, name: str = "RES_virtual_admittance") -> EmtModelTemplate:
    """Build the coupled first-order RES virtual admittance from Simulink.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: Dynamic virtual-admittance template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    v_q: Var = vf.add_var(name=f"v_q_{name}")
    v_d: Var = vf.add_var(name=f"v_d_{name}")
    omega: Var = vf.add_var(name=f"omega_{name}")
    i_q_ref: Var = vf.add_var(name=f"i_q_ref_{name}")
    d_i_q_ref: Var = vf.add_diff_var(name=f"d_i_q_ref_{name}", base_var=i_q_ref)
    i_d_ref: Var = vf.add_var(name=f"i_d_ref_{name}")
    d_i_d_ref: Var = vf.add_diff_var(name=f"d_i_d_ref_{name}", base_var=i_d_ref)
    v_q_ref: Var = vf.add_var(name=f"v_q_ref_{name}")
    v_d_ref: Var = vf.add_var(name=f"v_d_ref_{name}")
    r_virtual: Var = vf.add_var(name=f"r_virtual_emt_pu_{name}")
    x_virtual: Var = vf.add_var(name=f"x_virtual_emt_pu_{name}")
    omega_base: Var = vf.add_var(name=f"omega_base_{name}")
    l_virtual: sym.Expr = x_virtual / omega_base
    error_q: sym.Expr = v_q_ref - v_q
    error_d: sym.Expr = v_d_ref - v_d
    d_i_q_expr: sym.Expr = (
        error_q - r_virtual * i_q_ref - omega * l_virtual * i_d_ref
    ) / l_virtual
    d_i_d_expr: sym.Expr = (
        error_d - r_virtual * i_d_ref + omega * l_virtual * i_q_ref
    ) / l_virtual

    template.block = Block(
        name=name,
        state_vars=list([i_q_ref, i_d_ref]),
        diff_vars=list([d_i_q_ref, d_i_d_ref]),
        state_eqs=list([d_i_q_expr, d_i_d_expr]),
        in_vars=list([v_q, v_d, omega]),
        out_vars=list([i_q_ref, i_d_ref]),
        init_eqs=dict({i_q_ref: vf.add_const(0.0), i_d_ref: vf.add_const(0.0)}),
        diff_init_eqs=dict({d_i_q_ref: d_i_q_expr, d_i_d_ref: d_i_d_expr}),
        event_dict=dict({
            v_q_ref: vf.add_const(np.sqrt(2.0)),
            v_d_ref: vf.add_const(0.0),
            r_virtual: vf.add_const(0.01),
            x_virtual: vf.add_const(0.10),
            omega_base: vf.add_const(2.0 * np.pi * 50.0),
        }),
    )
    return template


def get_res_mode_transition(vf: VarFactory, name: str = "RES_mode_transition") -> EmtModelTemplate:
    """Blend RES GFM/GFL frames through the Simulink slew limits.

    The Simulink current selector does not use the separately calculated P/Q
    current order during this transition.  It blends the direct virtual-
    admittance current with that same current rotated into the PLL frame. The
    enabled Unit Delay blocks inside the Simulink virtual-admittance subsystem
    retain its two outputs when ``control`` falls. The selector must therefore
    blend the retained current, rather than allowing the admittance states to
    feed back through the changing PLL frame.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: GFM-to-GFL transition template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    theta_pll: Var = vf.add_var(name=f"theta_pll_{name}")
    omega_pll: Var = vf.add_var(name=f"omega_pll_{name}")
    theta_gfm: Var = vf.add_var(name=f"theta_gfm_{name}")
    omega_gfm: Var = vf.add_var(name=f"omega_gfm_{name}")
    i_q_gfm: Var = vf.add_var(name=f"i_q_gfm_{name}")
    i_d_gfm: Var = vf.add_var(name=f"i_d_gfm_{name}")
    gfm_command: Var = vf.add_var(name=f"gfm_command_{name}")
    gfl_command: Var = vf.add_var(name=f"gfl_command_{name}")
    gfm_weight: Var = vf.add_var(name=f"gfm_weight_{name}")
    gfl_weight: Var = vf.add_var(name=f"gfl_weight_{name}")
    transition_slew_rate: Var = vf.add_var(name=f"transition_slew_rate_{name}")
    i_q_gfm_held: Var = vf.add_var(name=f"i_q_gfm_held_{name}")
    i_d_gfm_held: Var = vf.add_var(name=f"i_d_gfm_held_{name}")
    theta: Var = vf.add_var(name=f"theta_{name}")
    omega: Var = vf.add_var(name=f"omega_{name}")
    i_q_ref: Var = vf.add_var(name=f"i_q_ref_{name}")
    i_d_ref: Var = vf.add_var(name=f"i_d_ref_{name}")
    delta_theta_held: Var = vf.add_var(name=f"delta_theta_held_{name}")
    delta_theta_current: sym.Expr = theta_gfm - theta_pll
    delta_theta_sample: sym.Expr = (
        gfm_command * delta_theta_current
        + (vf.add_const(1.0) - gfm_command) * delta_theta_held
    )
    # The virtual-admittance output switches select the live values while the
    # primitive-GFM command is high and their enabled Unit Delay values after
    # it falls. Keep that retained signal explicit before applying the shift.
    i_q_gfm_selected: sym.Expr = (
        gfm_command * i_q_gfm
        + (vf.add_const(1.0) - gfm_command) * i_q_gfm_held
    )
    i_d_gfm_selected: sym.Expr = (
        gfm_command * i_d_gfm
        + (vf.add_const(1.0) - gfm_command) * i_d_gfm_held
    )
    i_d_gfm_shifted: sym.Expr = (
        i_d_gfm_selected * cos(delta_theta_held)
        - i_q_gfm_selected * sin(delta_theta_held)
    )
    i_q_gfm_shifted: sym.Expr = (
        i_d_gfm_selected * sin(delta_theta_held)
        + i_q_gfm_selected * cos(delta_theta_held)
    )

    template.block = Block(
        name=name,
        algebraic_vars=list([theta, omega, i_q_ref, i_d_ref]),
        algebraic_eqs=list([
            theta - (gfm_weight * theta_gfm + gfl_weight * theta_pll),
            omega - (gfm_weight * omega_gfm + gfl_weight * omega_pll),
            i_q_ref - (gfm_weight * i_q_gfm_selected + gfl_weight * i_q_gfm_shifted),
            i_d_ref - (gfm_weight * i_d_gfm_selected + gfl_weight * i_d_gfm_shifted),
        ]),
        in_vars=list([
            theta_pll, omega_pll, theta_gfm, omega_gfm,
            i_q_gfm, i_d_gfm,
        ]),
        out_vars=list([theta, omega, i_q_ref, i_d_ref]),
        init_eqs=dict({
            theta: gfm_weight * theta_gfm + gfl_weight * theta_pll,
            omega: gfm_weight * omega_gfm + gfl_weight * omega_pll,
            i_q_ref: gfm_weight * i_q_gfm_selected + gfl_weight * i_q_gfm_shifted,
            i_d_ref: gfm_weight * i_d_gfm_selected + gfl_weight * i_d_gfm_shifted,
        }),
        event_dict=dict({
            gfm_command: vf.add_const(0.0),
            gfl_command: vf.add_const(1.0),
            transition_slew_rate: vf.add_const(2.0),
        }),
        mode_dict=dict({
            gfm_weight: vf.add_const(0.0),
            gfl_weight: vf.add_const(1.0),
            # The enabled phase Unit Delay blocks start from zero, update while
            # the primitive-GFM command is one and retain their difference
            # after that command falls.
            delta_theta_held: vf.add_const(0.0),
            # These values reproduce the enabled Unit Delay blocks located at
            # the outputs of the Simulink virtual-admittance subsystem.
            i_q_gfm_held: vf.add_const(0.0),
            i_d_gfm_held: vf.add_const(0.0),
        }),
        procedural_logic=list([
            gradlim_const(
                input_expr=gfm_command,
                gradmin=-transition_slew_rate,
                gradmax=transition_slew_rate,
                output=gfm_weight,
                name=f"gfm_slew_limit_{name}",
            ),
            gradlim_const(
                input_expr=gfl_command,
                gradmin=-transition_slew_rate,
                gradmax=transition_slew_rate,
                output=gfl_weight,
                name=f"gfl_slew_limit_{name}",
            ),
            sampled_value(
                output=delta_theta_held,
                source=delta_theta_sample,
                name=f"frozen_delta_theta_{name}",
            ),
            sampled_value(
                output=i_q_gfm_held,
                source=i_q_gfm_selected,
                name=f"frozen_i_q_gfm_{name}",
            ),
            sampled_value(
                output=i_d_gfm_held,
                source=i_d_gfm_selected,
                name=f"frozen_i_d_gfm_{name}",
            ),
        ]),
    )
    return template


def get_res_current_limiter(vf: VarFactory, name: str = "RES_current_limiter") -> EmtModelTemplate:
    """Build the d-priority RES current limiter.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: Current-limiter template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    i_q_ref: Var = vf.add_var(name=f"i_q_ref_{name}")
    i_d_ref: Var = vf.add_var(name=f"i_d_ref_{name}")
    i_q_limited: Var = vf.add_var(name=f"i_q_limited_{name}")
    i_d_limited: Var = vf.add_var(name=f"i_d_limited_{name}")
    i_max: Var = vf.add_var(name=f"i_max_emt_pu_{name}")
    i_d_expr: sym.Expr = sym.max(-i_max, sym.min(i_d_ref, i_max))
    i_q_capacity: sym.Expr = sym.sqrt(sym.max(i_max * i_max - i_d_expr * i_d_expr, vf.add_const(0.0)))
    i_q_expr: sym.Expr = sym.max(-i_q_capacity, sym.min(i_q_ref, i_q_capacity))

    template.block = Block(
        name=name,
        algebraic_vars=list([i_q_limited, i_d_limited]),
        algebraic_eqs=list([i_q_limited - i_q_expr, i_d_limited - i_d_expr]),
        in_vars=list([i_q_ref, i_d_ref]),
        out_vars=list([i_q_limited, i_d_limited]),
        init_eqs=dict({i_q_limited: i_q_expr, i_d_limited: i_d_expr}),
        event_dict=dict({i_max: vf.add_const(1.1 * np.sqrt(2.0))}),
    )
    return template


def get_res_current_controller(vf: VarFactory, name: str = "RES_current_controller") -> EmtModelTemplate:
    """Build the RES qd PI current controller and inverse Park transform.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: Current-controller template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    # The Simulink RES current loop reuses ``kp_cc_GFM``, ``ki_cc_GFM`` and
    # ``L_f_GFM`` rather than the first RES reactor values.
    r_filter: Var = vf.add_var(name=f"r_filter_emt_pu_{name}")
    x_filter: Var = vf.add_var(name=f"x_filter_emt_pu_{name}")
    omega_base: Var = vf.add_var(name=f"omega_base_{name}")
    tau_current: Var = vf.add_var(name=f"tau_current_{name}")
    l_filter: sym.Expr = x_filter / omega_base
    kp_current: sym.Expr = l_filter / tau_current
    ki_current: sym.Expr = r_filter / tau_current

    i_q: Var = vf.add_var(name=f"i_q_{name}")
    i_d: Var = vf.add_var(name=f"i_d_{name}")
    i_q_ref: Var = vf.add_var(name=f"i_q_ref_{name}")
    i_d_ref: Var = vf.add_var(name=f"i_d_ref_{name}")
    theta: Var = vf.add_var(name=f"theta_{name}")
    omega: Var = vf.add_var(name=f"omega_{name}")
    v_q_measurement: Var = vf.add_var(name=f"v_q_measurement_{name}")
    v_d_measurement: Var = vf.add_var(name=f"v_d_measurement_{name}")
    xi_q: Var = vf.add_var(name=f"xi_q_{name}")
    xi_d: Var = vf.add_var(name=f"xi_d_{name}")
    d_xi_q: Var = vf.add_diff_var(name=f"d_xi_q_{name}", base_var=xi_q)
    d_xi_d: Var = vf.add_diff_var(name=f"d_xi_d_{name}", base_var=xi_d)
    e_q: Var = vf.add_var(name=f"e_q_{name}")
    e_d: Var = vf.add_var(name=f"e_d_{name}")
    e_a: Var = vf.add_var(name=f"e_A_{name}")
    e_b: Var = vf.add_var(name=f"e_B_{name}")
    e_c: Var = vf.add_var(name=f"e_C_{name}")
    e_a_delayed: Var = vf.add_var(name=f"e_A_delayed_{name}")
    e_b_delayed: Var = vf.add_var(name=f"e_B_delayed_{name}")
    e_c_delayed: Var = vf.add_var(name=f"e_C_delayed_{name}")
    error_q: sym.Expr = i_q_ref - i_q
    error_d: sym.Expr = i_d_ref - i_d
    r_converter_plant: Var = vf.add_var(name=f"r_converter_plant_emt_pu_{name}")
    x_converter_plant: Var = vf.add_var(name=f"x_converter_plant_emt_pu_{name}")
    l_converter_plant: sym.Expr = x_converter_plant / omega_base
    # Simulink uses no PCC-voltage feed-forward in the RES current loop. Its
    # measured-current direction is opposite to VeraGrid's injection direction;
    # changing that sign converts the two negative PI paths to the expressions below.
    e_q_expr: sym.Expr = kp_current * error_q + xi_q + omega * l_filter * i_d
    e_d_expr: sym.Expr = kp_current * error_d + xi_d - omega * l_filter * i_q
    alpha: sym.Expr = e_q * cos(theta) + e_d * sin(theta)
    beta: sym.Expr = -e_q * sin(theta) + e_d * cos(theta)

    template.block = Block(
        name=name,
        state_vars=list([xi_q, xi_d]),
        diff_vars=list([d_xi_q, d_xi_d]),
        state_eqs=list([ki_current * error_q, ki_current * error_d]),
        algebraic_vars=list([e_q, e_d, e_a, e_b, e_c]),
        algebraic_eqs=list([
            e_q - e_q_expr,
            e_d - e_d_expr,
            e_a - alpha,
            e_b - 0.5 * (-alpha - np.sqrt(3.0) * beta),
            e_c - 0.5 * (-alpha + np.sqrt(3.0) * beta),
        ]),
        in_vars=list([
            i_q, i_d, i_q_ref, i_d_ref, theta, omega,
            v_q_measurement, v_d_measurement,
        ]),
        # Delay5/6/7 in the SLX model retain the three phase commands for one
        # 10 us sample before applying them to the converter voltage source.
        out_vars=list([e_a_delayed, e_b_delayed, e_c_delayed]),
        init_eqs=dict({
            # Initialize the PI outputs at the voltage required behind the
            # converter-side Simulink RL section. This avoids restarting an
            # already-operational converter with an unenergized controller.
            xi_q: (
                v_q_measurement
                + r_converter_plant * i_q
                + omega * (l_converter_plant - l_filter) * i_d
                - kp_current * error_q
            ),
            xi_d: (
                v_d_measurement
                + r_converter_plant * i_d
                - omega * (l_converter_plant - l_filter) * i_q
                - kp_current * error_d
            ),
            e_q: e_q_expr,
            e_d: e_d_expr,
            e_a: alpha,
            e_b: 0.5 * (-alpha - np.sqrt(3.0) * beta),
            e_c: 0.5 * (-alpha + np.sqrt(3.0) * beta),
        }),
        diff_init_eqs=dict({d_xi_q: ki_current * error_q, d_xi_d: ki_current * error_d}),
        event_dict=dict({
            r_filter: vf.add_const(0.02),
            x_filter: vf.add_const(0.20),
            omega_base: vf.add_const(2.0 * np.pi * 50.0),
            tau_current: vf.add_const(0.001),
            r_converter_plant: vf.add_const(0.01),
            x_converter_plant: vf.add_const(0.10),
        }),
        mode_dict=dict({
            e_a_delayed: alpha,
            e_b_delayed: 0.5 * (-alpha - np.sqrt(3.0) * beta),
            e_c_delayed: 0.5 * (-alpha + np.sqrt(3.0) * beta),
        }),
        procedural_logic=list([
            sampled_value(output=e_a_delayed, source=e_a, name=f"sample_voltage_a_{name}"),
            sampled_value(output=e_b_delayed, source=e_b, name=f"sample_voltage_b_{name}"),
            sampled_value(output=e_c_delayed, source=e_c, name=f"sample_voltage_c_{name}"),
        ]),
    )
    return template


def get_complete_res_converter(vf: VarFactory, name: str = "RES_complete_converter") -> EmtModelTemplate:
    """Assemble the complete RES plant and its individually inspectable controls.

    The final operating-state model initializes the mode transition at 100 %
    GFL, matching the requested already-operational study rather than the black
    start sequence.

    :param vf: EMT variable factory.
    :param name: Composite model name.
    :return: Complete RES converter template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.GeneratorDevice
    template.name = name
    template.block.name = name

    plant: Block = get_res_electrical_plant(vf=vf).block
    pll: Block = get_res_pll(vf=vf).block
    oscillator: Block = get_res_internal_oscillator(vf=vf).block
    measurement: Block = get_res_measurement_transform(vf=vf).block
    power_reference: Block = get_res_power_reference(vf=vf).block
    virtual_admittance: Block = get_res_virtual_admittance(vf=vf).block
    transition: Block = get_res_mode_transition(vf=vf).block
    limiter: Block = get_res_current_limiter(vf=vf).block
    current_controller: Block = get_res_current_controller(vf=vf).block

    # Simulink measures voltage at the intermediate node between its two
    # active series RL sections. The plant exports that explicit DAE node.
    for phase_index in range(3):
        _connect_signal(vf, pll.in_vars[phase_index], plant.out_vars[phase_index + 5], f"{name}_v_measurement_{phase_index}")
        _connect_signal(
            vf,
            measurement.in_vars[phase_index],
            plant.out_vars[phase_index + 5],
            f"{name}_v_measurement_{phase_index}",
        )
        _connect_signal(vf, measurement.in_vars[phase_index + 3], plant.out_vars[phase_index], f"{name}_i_{phase_index}")

    # Simulink evaluates both voltage and current feedback in the active
    # converter-control frame.  During GFM operation this is the internal
    # oscillator angle; during GFL operation it is the PLL angle; and during
    # mode transfer it is the same blended angle used by the current loop.
    # Using the PLL angle unconditionally would mix feedback and actuation
    # frames during black start and introduce a non-physical feedback path.
    _connect_signal(vf, measurement.in_vars[6], transition.out_vars[0], f"{name}_theta_control")
    # The benchmark diagram calculates the P/Q follower orders but leaves them
    # outside the active current selector. Keep the child observable without
    # feeding those orders into the GFM-to-PLL frame transition.
    _connect_signal(vf, power_reference.in_vars[0], measurement.out_vars[0], f"{name}_v_q")
    _connect_signal(vf, power_reference.in_vars[1], measurement.out_vars[1], f"{name}_v_d")
    _connect_signal(vf, virtual_admittance.in_vars[0], measurement.out_vars[0], f"{name}_v_q")
    _connect_signal(vf, virtual_admittance.in_vars[1], measurement.out_vars[1], f"{name}_v_d")
    _connect_signal(vf, virtual_admittance.in_vars[2], oscillator.out_vars[1], f"{name}_omega_gfm")

    _connect_signal(vf, transition.in_vars[0], pll.out_vars[0], f"{name}_theta_pll")
    _connect_signal(vf, transition.in_vars[1], pll.out_vars[1], f"{name}_omega_pll")
    _connect_signal(vf, transition.in_vars[2], oscillator.out_vars[0], f"{name}_theta_gfm")
    _connect_signal(vf, transition.in_vars[3], oscillator.out_vars[1], f"{name}_omega_gfm")
    _connect_signal(vf, transition.in_vars[4], virtual_admittance.out_vars[0], f"{name}_i_q_gfm")
    _connect_signal(vf, transition.in_vars[5], virtual_admittance.out_vars[1], f"{name}_i_d_gfm")
    _connect_signal(vf, limiter.in_vars[0], transition.out_vars[2], f"{name}_i_q_ref")
    _connect_signal(vf, limiter.in_vars[1], transition.out_vars[3], f"{name}_i_d_ref")

    _connect_signal(vf, current_controller.in_vars[0], measurement.out_vars[2], f"{name}_i_q")
    _connect_signal(vf, current_controller.in_vars[1], measurement.out_vars[3], f"{name}_i_d")
    _connect_signal(vf, current_controller.in_vars[2], limiter.out_vars[0], f"{name}_i_q_limited")
    _connect_signal(vf, current_controller.in_vars[3], limiter.out_vars[1], f"{name}_i_d_limited")
    _connect_signal(vf, current_controller.in_vars[4], transition.out_vars[0], f"{name}_theta_control")
    _connect_signal(vf, current_controller.in_vars[5], transition.out_vars[1], f"{name}_omega_control")
    _connect_signal(vf, current_controller.in_vars[6], measurement.out_vars[0], f"{name}_v_q_measurement")
    _connect_signal(vf, current_controller.in_vars[7], measurement.out_vars[1], f"{name}_v_d_measurement")

    for phase_index in range(3):
        _connect_signal(
            vf,
            plant.in_vars[phase_index + 3],
            current_controller.out_vars[phase_index],
            f"{name}_converter_voltage_{phase_index}",
        )

    template.block.in_vars = list(plant.in_vars[0:3])
    template.block.out_vars = list(plant.out_vars[0:3])
    template.block.children = list([
        plant,
        pll,
        oscillator,
        measurement,
        power_reference,
        virtual_admittance,
        transition,
        limiter,
        current_controller,
    ])
    template.block.external_mapping = dict(plant.external_mapping)
    return template
