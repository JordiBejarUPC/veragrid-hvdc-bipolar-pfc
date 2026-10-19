# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Hierarchical EMT model of the two-megavolt-ampere GFM load."""

import numpy as np

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Utils.procedural_logic import (
    bool_and,
    flipflop,
    gradlim_const,
    pickup_dropoff,
    sampled_value,
)
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType

from trunk.GridsForLoads_dynamic.GFM_Load_no_constraints.gridsforloads_converter_template_V3 import (
    get_PLL_GFL,
    get_clark_park_transforms_qd_GFL,
    get_current_limiter_GFL,
    get_virtual_admittance_GFL,
)


def _connect_signal(vf: VarFactory, target_var: Var, source_var: Var, shared_name: str) -> None:
    """Connect two child ports and expose the connection in the editor.

    :param vf: Variable factory shared by the composite template.
    :param target_var: Receiving child input.
    :param source_var: Driving child output.
    :param shared_name: Semantic connection name.
    :return: None.
    """
    if source_var.shared_ref is None or source_var.shared_ref.name != shared_name:
        vf.add_shared_ref_to_var(source_var, shared_name)
    else:
        pass

    if target_var.shared_ref is None or target_var.shared_ref.name != shared_name:
        vf.add_shared_ref_to_var(target_var, shared_name)
    else:
        pass

    vf.add_connection(var_to_subs=target_var, incoming_var=source_var)


def get_gfm_load_electrical_plant(
        vf: VarFactory,
        name: str = "GFM_load_electrical_plant",
) -> EmtModelTemplate:
    """Build the GFM-load average converter, series RL filter and DC link.

    The model is expressed on the 4 MVA system base. The original device is
    rated 2 MVA, so the physical Simulink impedances and DC capacitance are
    converted before being inserted into the equations. The three AC-side RC
    branches drawn in the Simulink subsystem are commented out. However, the
    three 1 MOhm resistors placed in parallel with the converter-side RL
    branches are active and must be retained. Consequently, the converter-side
    and grid-side RL currents are distinct states joined by an algebraic KCL at
    the controller measurement node.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: GFM-load electrical-plant template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.LoadDevice
    template.name = name
    template.block.name = name

    omega_base: float = 2.0 * np.pi * 50.0
    r_section_pu: float = 0.02
    x_section_pu: float = 0.20
    c_dc_pu_seconds: float = 0.02
    rated_power_va: float = 4.0e6
    rated_voltage_ll_v: float = 33.0e3
    parallel_resistance_ohm: float = 1.0e6
    base_impedance_ohm: float = rated_voltage_ll_v * rated_voltage_ll_v / rated_power_va
    parallel_conductance_pu: float = base_impedance_ohm / parallel_resistance_ohm

    r_section: Var = vf.add_var(name=f"R_section_{name}")
    l_section_inv: Var = vf.add_var(name=f"L_section_inv_{name}")
    parallel_conductance: Var = vf.add_var(name=f"G_converter_parallel_{name}")
    c_dc: Var = vf.add_var(name=f"C_dc_{name}")
    omega_initial: Var = vf.add_var(name=f"omega_initial_{name}")

    v_a: Var = vf.add_var(name=f"v_A_{name}", reference=VarPowerFlowReferenceType.v_A)
    v_b: Var = vf.add_var(name=f"v_B_{name}", reference=VarPowerFlowReferenceType.v_B)
    v_c: Var = vf.add_var(name=f"v_C_{name}", reference=VarPowerFlowReferenceType.v_C)
    e_a: Var = vf.add_var(name=f"e_A_{name}")
    e_b: Var = vf.add_var(name=f"e_B_{name}")
    e_c: Var = vf.add_var(name=f"e_C_{name}")
    i_dc_load: Var = vf.add_var(name=f"i_dc_load_{name}")

    i_a: Var = vf.add_var(name=f"i_A_{name}", reference=VarPowerFlowReferenceType.i_A)
    i_b: Var = vf.add_var(name=f"i_B_{name}", reference=VarPowerFlowReferenceType.i_B)
    i_c: Var = vf.add_var(name=f"i_C_{name}", reference=VarPowerFlowReferenceType.i_C)
    d_i_a: Var = vf.add_diff_var(name=f"d_i_A_{name}", base_var=i_a)
    d_i_b: Var = vf.add_diff_var(name=f"d_i_B_{name}", base_var=i_b)
    d_i_c: Var = vf.add_diff_var(name=f"d_i_C_{name}", base_var=i_c)

    # Simulink retains one current state for each converter-side RL branch.
    # The terminal current is not identical because the active 1 MOhm branch
    # carries the difference between the two RL-section currents.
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

    q_dc: Var = vf.add_var(name=f"q_dc_{name}")
    d_q_dc: Var = vf.add_diff_var(name=f"d_q_dc_{name}", base_var=q_dc)
    v_dc: Var = vf.add_var(name=f"v_dc_{name}", reference=VarPowerFlowReferenceType.Vdc)
    i_dc_converter: Var = vf.add_var(name=f"i_dc_converter_{name}")
    i_dc_capacitor: Var = vf.add_var(name=f"i_dc_capacitor_{name}")

    p_bus: Var = vf.add_var(name=f"P_bus_{name}")
    p_converter: Var = vf.add_var(name=f"P_converter_{name}")
    epsilon: sym.Expr = vf.add_const(1.0e-8)

    # Preserve both physical RL sections exactly. The grid-side current flows
    # from the measured midpoint towards the external terminal. The
    # converter-side current flows from the controlled source towards that
    # midpoint, in the same direction as the corresponding Simulink branch.
    d_i_a_expr: sym.Expr = l_section_inv * (
        v_measurement_a - v_a - r_section * i_a
    )
    d_i_b_expr: sym.Expr = l_section_inv * (
        v_measurement_b - v_b - r_section * i_b
    )
    d_i_c_expr: sym.Expr = l_section_inv * (
        v_measurement_c - v_c - r_section * i_c
    )
    d_i_converter_a_expr: sym.Expr = l_section_inv * (
        e_a - v_measurement_a - r_section * i_converter_a
    )
    d_i_converter_b_expr: sym.Expr = l_section_inv * (
        e_b - v_measurement_b - r_section * i_converter_b
    )
    d_i_converter_c_expr: sym.Expr = l_section_inv * (
        e_c - v_measurement_c - r_section * i_converter_c
    )

    # Initialize the internal measurement node from the balanced steady-state
    # current derivatives. This is physically identical at t=0 and prevents
    # an artificial explicit-initialization cycle through the current loop.
    d_i_a_initial: sym.Expr = omega_initial * (i_c - i_b) / np.sqrt(3.0)
    d_i_b_initial: sym.Expr = omega_initial * (i_a - i_c) / np.sqrt(3.0)
    d_i_c_initial: sym.Expr = omega_initial * (i_b - i_a) / np.sqrt(3.0)
    v_measurement_a_initial: sym.Expr = v_a + r_section * i_a + d_i_a_initial / l_section_inv
    v_measurement_b_initial: sym.Expr = v_b + r_section * i_b + d_i_b_initial / l_section_inv
    v_measurement_c_initial: sym.Expr = v_c + r_section * i_c + d_i_c_initial / l_section_inv
    i_converter_a_initial: sym.Expr = (
        i_a - parallel_conductance * (e_a - v_measurement_a)
    )
    i_converter_b_initial: sym.Expr = (
        i_b - parallel_conductance * (e_b - v_measurement_b)
    )
    i_converter_c_initial: sym.Expr = (
        i_c - parallel_conductance * (e_c - v_measurement_c)
    )

    template.block = Block(
        name=name,
        state_vars=list([
            i_a, i_b, i_c,
            i_converter_a, i_converter_b, i_converter_c,
            q_dc,
        ]),
        diff_vars=list([
            d_i_a, d_i_b, d_i_c,
            d_i_converter_a, d_i_converter_b, d_i_converter_c,
            d_q_dc,
        ]),
        state_eqs=list([
            d_i_a_expr,
            d_i_b_expr,
            d_i_c_expr,
            d_i_converter_a_expr,
            d_i_converter_b_expr,
            d_i_converter_c_expr,
            i_dc_capacitor,
        ]),
        algebraic_vars=list([
            v_measurement_a, v_measurement_b, v_measurement_c,
            v_dc, i_dc_converter, i_dc_capacitor,
            p_bus, p_converter,
        ]),
        algebraic_eqs=list([
            i_converter_a + parallel_conductance * (e_a - v_measurement_a) - i_a,
            i_converter_b + parallel_conductance * (e_b - v_measurement_b) - i_b,
            i_converter_c + parallel_conductance * (e_c - v_measurement_c) - i_c,
            q_dc - c_dc * v_dc,
            i_dc_converter + p_converter / sym.max(v_dc, epsilon),
            i_dc_capacitor - (i_dc_converter - i_dc_load),
            p_bus - (v_a * i_a + v_b * i_b + v_c * i_c) / 3.0,
            p_converter - (e_a * i_a + e_b * i_b + e_c * i_c) / 3.0,
        ]),
        in_vars=list([v_a, v_b, v_c, e_a, e_b, e_c, i_dc_load]),
        out_vars=list([
            i_a, i_b, i_c, p_bus, v_dc, i_dc_converter, p_converter,
            v_measurement_a, v_measurement_b, v_measurement_c,
        ]),
        init_eqs=dict({
            i_converter_a: i_converter_a_initial,
            i_converter_b: i_converter_b_initial,
            i_converter_c: i_converter_c_initial,
            v_measurement_a: v_measurement_a_initial,
            v_measurement_b: v_measurement_b_initial,
            v_measurement_c: v_measurement_c_initial,
            v_dc: vf.add_const(1.0),
            q_dc: c_dc,
            p_bus: (v_a * i_a + v_b * i_b + v_c * i_c) / 3.0,
            # At a balanced operating point, the summed inductor-energy
            # derivatives are zero. Reconstruct the source-side power from the
            # two copper-loss terms and the three active 1 MOhm branches. The
            # KCL current difference avoids adding a second dependency on the
            # current-controller voltage during initialization.
            p_converter: p_bus + r_section * (
                i_a * i_a + i_b * i_b + i_c * i_c
                + i_converter_a * i_converter_a
                + i_converter_b * i_converter_b
                + i_converter_c * i_converter_c
            ) / 3.0 + (
                (i_a - i_converter_a) * (i_a - i_converter_a)
                + (i_b - i_converter_b) * (i_b - i_converter_b)
                + (i_c - i_converter_c) * (i_c - i_converter_c)
            ) / (3.0 * parallel_conductance),
            i_dc_converter: -p_converter / sym.max(v_dc, epsilon),
            i_dc_capacitor: i_dc_converter - i_dc_load,
        }),
        diff_init_eqs=dict({
            d_i_a: d_i_a_expr,
            d_i_b: d_i_b_expr,
            d_i_c: d_i_c_expr,
            d_i_converter_a: d_i_converter_a_expr,
            d_i_converter_b: d_i_converter_b_expr,
            d_i_converter_c: d_i_converter_c_expr,
            d_q_dc: i_dc_capacitor,
        }),
        event_dict=dict({
            r_section: vf.add_const(r_section_pu),
            l_section_inv: vf.add_const(omega_base / x_section_pu),
            parallel_conductance: vf.add_const(parallel_conductance_pu),
            c_dc: vf.add_const(c_dc_pu_seconds),
            omega_initial: vf.add_const(omega_base),
        }),
    )
    template.block.external_mapping = dict({
        VarPowerFlowReferenceType.v_A: v_a,
        VarPowerFlowReferenceType.v_B: v_b,
        VarPowerFlowReferenceType.v_C: v_c,
        VarPowerFlowReferenceType.i_A: i_a,
        VarPowerFlowReferenceType.i_B: i_b,
        VarPowerFlowReferenceType.i_C: i_c,
        VarPowerFlowReferenceType.P: p_bus,
        VarPowerFlowReferenceType.Vdc: v_dc,
        VarPowerFlowReferenceType.Idc: i_dc_converter,
    })
    return template


def get_gfm_dc_load_control(vf: VarFactory, name: str = "GFM_dc_load_control") -> EmtModelTemplate:
    """Build the Simulink DC-load ramp and energy-feedback controller.

    The Simulink controller works on the 2 MVA converter base. Its output is
    multiplied by 0.5 here because the complete VeraGrid case uses a 4 MVA
    system base. The squared DC-voltage feedback, limiter, ramp slopes and
    one-sample output delay are otherwise kept unchanged.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: DC-load controller template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    k_h_value: float = (1.0 / 50.0) / (1.0 - 665.0 * 665.0 / (850.0 * 850.0))
    # This branch uses the lower-case ``k_p`` value from the Simulink
    # workspace. It is the 20 pu DC-voltage feedback gain, not the separately
    # calculated upper-case ``kP`` gain used inside the LAGFM frequency loop.
    k_p_value: float = 20.0

    v_dc: Var = vf.add_var(name=f"v_dc_{name}")
    power_command: Var = vf.add_var(name=f"power_command_{name}")
    k_h: Var = vf.add_var(name=f"k_h_{name}")
    k_p: Var = vf.add_var(name=f"k_p_{name}")
    power_minimum: Var = vf.add_var(name=f"power_minimum_{name}")
    power_maximum: Var = vf.add_var(name=f"power_maximum_{name}")
    device_to_system_power_scale: Var = vf.add_var(name=f"device_to_system_power_scale_{name}")
    power_ramp_rate: Var = vf.add_var(name=f"power_ramp_rate_{name}")
    power_ramp: Var = vf.add_var(name=f"power_ramp_{name}")
    p_device: Var = vf.add_var(name=f"P_device_{name}")
    p_system: Var = vf.add_var(name=f"P_system_{name}")
    i_dc_load_command: Var = vf.add_var(name=f"i_dc_load_command_{name}")
    i_dc_load: Var = vf.add_var(name=f"i_dc_load_{name}")
    voltage_correction: sym.Expr = k_h * k_p * (v_dc * v_dc - vf.add_const(1.0))
    p_device_expr: sym.Expr = sym.max(
        power_minimum,
        sym.min(power_ramp + voltage_correction, power_maximum),
    )
    p_system_expr: sym.Expr = device_to_system_power_scale * p_device
    i_expr: sym.Expr = p_system / sym.max(v_dc, vf.add_const(1.0e-8))

    template.block = Block(
        name=name,
        algebraic_vars=list([p_device, p_system, i_dc_load_command]),
        algebraic_eqs=list([
            p_device - p_device_expr,
            p_system - p_system_expr,
            i_dc_load_command - i_expr,
        ]),
        in_vars=list([v_dc]),
        out_vars=list([i_dc_load, p_system]),
        init_eqs=dict({
            p_device: p_device_expr,
            p_system: p_system_expr,
            i_dc_load_command: i_expr,
        }),
        event_dict=dict({
            power_command: vf.add_const(1.0),
            k_h: vf.add_const(k_h_value),
            k_p: vf.add_const(k_p_value),
            power_minimum: vf.add_const(0.1),
            power_maximum: vf.add_const(1.05),
            device_to_system_power_scale: vf.add_const(0.5),
            power_ramp_rate: vf.add_const(1.0 / 1.5),
        }),
        mode_dict=dict({
            power_ramp: vf.add_const(1.0),
            i_dc_load: vf.add_const(0.0),
        }),
        procedural_logic=list([
            gradlim_const(
                input_expr=power_command,
                gradmin=vf.add_const(0.0),
                gradmax=power_ramp_rate,
                output=power_ramp,
                name=f"power_ramp_{name}",
            ),
            # The Simulink ``Delay2`` block applies the calculated DC-load
            # current one fixed controller sample later.
            sampled_value(
                output=i_dc_load,
                source=i_dc_load_command,
                name=f"sample_i_dc_load_{name}",
            ),
        ]),
    )
    return template


def get_lagfm_controller(vf: VarFactory, name: str = "GFM_LAGFM_controller") -> EmtModelTemplate:
    """Build the energy-to-frequency LAGFM controller from the Simulink gains.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: LAGFM angle/frequency controller template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    omega_base_value: float = 2.0 * np.pi * 50.0
    k_h_value: float = (1.0 / 50.0) / (1.0 - 665.0 * 665.0 / (850.0 * 850.0))
    c_device_pu: float = 0.04
    z_apparent: float = 0.5
    damping: float = 0.8
    k_p_value: float = (
        damping * 2.0 * np.sqrt(k_h_value * (1.0 / z_apparent) * omega_base_value * 2.0 / c_device_pu)
        / (k_h_value * (1.0 / z_apparent) * omega_base_value)
    )

    v_dc: Var = vf.add_var(name=f"v_dc_{name}")
    p_ac: Var = vf.add_var(name=f"P_ac_{name}")
    i_dc: Var = vf.add_var(name=f"i_dc_{name}")
    sync_adjustment: Var = vf.add_var(name=f"sync_adjustment_{name}")
    omega_generator: Var = vf.add_var(name=f"omega_generator_{name}")
    internal_frequency_selected: Var = vf.add_var(name=f"internal_frequency_selected_{name}")
    omega_base: Var = vf.add_var(name=f"omega_base_{name}")
    k_h: Var = vf.add_var(name=f"k_h_{name}")
    k_p: Var = vf.add_var(name=f"k_p_{name}")
    power_base_scale: Var = vf.add_var(name=f"power_base_scale_{name}")
    power_feedback_gain: Var = vf.add_var(name=f"power_feedback_gain_{name}")
    theta: Var = vf.add_var(name=f"theta_{name}")
    d_theta: Var = vf.add_diff_var(name=f"d_theta_{name}", base_var=theta)
    omega: Var = vf.add_var(name=f"omega_{name}")
    energy_error: Var = vf.add_var(name=f"energy_error_{name}")
    power_error: Var = vf.add_var(name=f"power_error_{name}")
    normalized_frequency: Var = vf.add_var(name=f"normalized_frequency_{name}")
    # Simulink squares Vdc and Vdc_ref, subtracts ``Vdc_ref^2`` from
    # ``Vdc^2`` and then normalizes by ``Vdc_ref^2``.
    energy_error_expr: sym.Expr = v_dc * v_dc - vf.add_const(1.0)
    # Both measured powers are on the 4 MVA VeraGrid base, whereas the
    # Simulink LAGFM divides them by the 2 MVA converter rating.
    power_error_expr: sym.Expr = power_base_scale * (p_ac + v_dc * i_dc)
    normalized_frequency_expr: sym.Expr = vf.add_const(1.0) + k_h * (
        sync_adjustment + energy_error - power_feedback_gain * k_p * power_error
    )
    internal_omega_expr: sym.Expr = omega_base * normalized_frequency
    omega_expr: sym.Expr = (
        internal_frequency_selected * internal_omega_expr
        + (vf.add_const(1.0) - internal_frequency_selected) * omega_generator
    )

    template.block = Block(
        name=name,
        state_vars=list([theta]),
        diff_vars=list([d_theta]),
        state_eqs=list([omega]),
        algebraic_vars=list([energy_error, power_error, normalized_frequency, omega]),
        algebraic_eqs=list([
            energy_error - energy_error_expr,
            power_error - power_error_expr,
            normalized_frequency - normalized_frequency_expr,
            omega - omega_expr,
        ]),
        in_vars=list([v_dc, p_ac, i_dc, sync_adjustment, omega_generator]),
        out_vars=list([theta, omega]),
        init_eqs=dict({
            theta: vf.add_const(0.0),
            energy_error: energy_error_expr,
            power_error: power_error_expr,
            normalized_frequency: normalized_frequency_expr,
            # The already-synchronized case starts exactly at nominal
            # frequency. Using the full feedback expression here would create
            # an explicit-initialization loop through converter power and the
            # current-controller voltage, although the dynamic equation itself
            # remains the unmodified Simulink LAGFM expression below.
            omega: omega_base,
        }),
        diff_init_eqs=dict({d_theta: omega}),
        event_dict=dict({
            internal_frequency_selected: vf.add_const(1.0),
            omega_base: vf.add_const(omega_base_value),
            k_h: vf.add_const(k_h_value),
            k_p: vf.add_const(k_p_value),
            power_base_scale: vf.add_const(2.0),
            power_feedback_gain: vf.add_const(0.5),
        }),
    )
    return template


def get_gfm_synchronizer(vf: VarFactory, name: str = "GFM_synchronizer") -> EmtModelTemplate:
    """Build the frequency/angle synchronizer used by the Simulink GFM load.

    The synchronizer applies the same frequency and phase tolerances, 0.5 s
    qualification delay, latched close command and rate-limited frequency
    correction as the source model. The operational case starts with the
    breaker already synchronized; a future black-start script can set the
    corresponding event input to zero.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: Synchronizer interface template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    theta_grid: Var = vf.add_var(name=f"theta_grid_{name}")
    theta_gfm: Var = vf.add_var(name=f"theta_gfm_{name}")
    omega_grid: Var = vf.add_var(name=f"omega_grid_{name}")
    omega_gfm: Var = vf.add_var(name=f"omega_gfm_{name}")
    breaker_closed: Var = vf.add_var(name=f"breaker_closed_{name}")
    frequency_adjustment: Var = vf.add_var(name=f"frequency_adjustment_{name}")
    sync_start_command: Var = vf.add_var(name=f"sync_start_command_{name}")
    initially_synchronized: Var = vf.add_var(name=f"initially_synchronized_{name}")
    omega_nominal: Var = vf.add_var(name=f"omega_nominal_{name}")
    frequency_tolerance: Var = vf.add_var(name=f"frequency_tolerance_{name}")
    phase_tolerance: Var = vf.add_var(name=f"phase_tolerance_{name}")
    frequency_gain: Var = vf.add_var(name=f"frequency_gain_{name}")
    phase_gain: Var = vf.add_var(name=f"phase_gain_{name}")
    adjustment_limit: Var = vf.add_var(name=f"adjustment_limit_{name}")
    sync_start_ramp_rate: Var = vf.add_var(name=f"sync_start_ramp_rate_{name}")
    qualification_time: Var = vf.add_var(name=f"qualification_time_{name}")
    adjustment_slew_rate: Var = vf.add_var(name=f"adjustment_slew_rate_{name}")
    sync_start_ramp: Var = vf.add_var(name=f"sync_start_ramp_{name}")
    qualified_delay: Var = vf.add_var(name=f"qualified_delay_{name}")
    close_latch: Var = vf.add_var(name=f"close_latch_{name}")
    limited_adjustment: Var = vf.add_var(name=f"limited_adjustment_{name}")
    frequency_error: sym.Expr = (omega_grid - omega_gfm) / omega_nominal
    phase_error: sym.Expr = theta_grid - theta_gfm
    qualified: sym.Expr = bool_and(
        sym.abs(frequency_error) <= frequency_tolerance,
        sym.abs(phase_error) <= phase_tolerance,
        sync_start_command >= vf.add_const(0.5),
    )
    # Simulink's Switch2 gates the phase term with Step2 plus the S0 close
    # latch; it does not select by the sign of the phase error. The equivalent
    # pre-sync and post-close gating is applied by sync_start_command and
    # breaker_closed in adjustment_expr below.
    desired_adjustment: sym.Expr = (
        frequency_gain * frequency_error
        + phase_gain * phase_error * sync_start_ramp
    )
    breaker_expr: sym.Expr = sym.max(initially_synchronized, close_latch)
    adjustment_expr: sym.Expr = (
        (vf.add_const(1.0) - breaker_closed)
        * sync_start_command
        * sym.max(-adjustment_limit, sym.min(limited_adjustment, adjustment_limit))
    )

    template.block = Block(
        name=name,
        algebraic_vars=list([breaker_closed, frequency_adjustment]),
        algebraic_eqs=list([
            breaker_closed - breaker_expr,
            frequency_adjustment - adjustment_expr,
        ]),
        in_vars=list([theta_grid, theta_gfm, omega_grid, omega_gfm]),
        out_vars=list([breaker_closed, frequency_adjustment]),
        init_eqs=dict({breaker_closed: breaker_expr, frequency_adjustment: adjustment_expr}),
        event_dict=dict({
            sync_start_command: vf.add_const(1.0),
            initially_synchronized: vf.add_const(1.0),
            omega_nominal: vf.add_const(2.0 * np.pi * 50.0),
            frequency_tolerance: vf.add_const(0.001),
            phase_tolerance: vf.add_const(np.pi / 180.0),
            frequency_gain: vf.add_const(2.0),
            phase_gain: vf.add_const(0.2),
            adjustment_limit: vf.add_const(0.1),
            sync_start_ramp_rate: vf.add_const(1.0),
            qualification_time: vf.add_const(0.5),
            adjustment_slew_rate: vf.add_const(0.1),
        }),
        mode_dict=dict({
            sync_start_ramp: vf.add_const(1.0),
            qualified_delay: vf.add_const(0.0),
            close_latch: vf.add_const(0.0),
            limited_adjustment: vf.add_const(0.0),
        }),
        procedural_logic=list([
            gradlim_const(
                input_expr=sync_start_command,
                gradmin=-sync_start_ramp_rate,
                gradmax=sync_start_ramp_rate,
                output=sync_start_ramp,
                name=f"sync_start_ramp_{name}",
            ),
            pickup_dropoff(
                output=qualified_delay,
                boolexpr=qualified,
                Tpick=qualification_time,
                Tdrop=vf.add_const(0.0),
                name=f"sync_qualification_delay_{name}",
            ),
            flipflop(
                boolset=qualified_delay >= vf.add_const(0.5),
                boolreset=vf.add_const(0.0) >= vf.add_const(0.5),
                output=close_latch,
                name=f"sync_close_latch_{name}",
            ),
            gradlim_const(
                input_expr=desired_adjustment,
                gradmin=-adjustment_slew_rate,
                gradmax=adjustment_slew_rate,
                output=limited_adjustment,
                name=f"limited_adjustment_{name}",
            ),
        ]),
    )
    return template


def get_gfm_current_controller(
        vf: VarFactory,
        name: str = "GFM_current_controller",
) -> EmtModelTemplate:
    """Build the black-start GFM current controller from the active Simulink path.

    The source subsystem contains two trapezoidal discrete PI integrators. Its
    q-axis feed-forward is the constant ``Vac`` reference and its d-axis
    feed-forward is zero. Separate synchronization steps gate the PI errors and
    the qd output, and no measured-voltage feed-forward filters are present.
    Expressing the two integrators as continuous states is exactly equivalent
    when the complete EMT problem is integrated with trapezoidal rule at the
    Simulink sample time.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: Black-start GFM current-controller template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    omega_base_value: float = 2.0 * np.pi * 50.0
    current_control_time_constant: float = 0.001

    # Simulink keeps the Vac feed-forward constant and applies two independent
    # Step blocks at synchronization: one gates both PI errors and the other
    # gates both qd output commands before the qd-to-abc transform.
    v_q_feedforward: Var = vf.add_var(name=f"v_q_feedforward_{name}")
    v_d_feedforward: Var = vf.add_var(name=f"v_d_feedforward_{name}")
    pi_enable: Var = vf.add_var(name=f"pi_enable_{name}")
    output_enable: Var = vf.add_var(name=f"output_enable_{name}")
    i_q: Var = vf.add_var(name=f"i_q_{name}")
    i_d: Var = vf.add_var(name=f"i_d_{name}")
    phase: Var = vf.add_var(name=f"phase_{name}")
    omega: Var = vf.add_var(name=f"omega_{name}")
    i_q_limited: Var = vf.add_var(name=f"i_q_limited_{name}")
    i_d_limited: Var = vf.add_var(name=f"i_d_limited_{name}")

    r_filter: Var = vf.add_var(name=f"r_filter_emt_pu_{name}")
    x_filter: Var = vf.add_var(name=f"x_filter_emt_pu_{name}")
    filter_inductance: sym.Expr = x_filter / omega_base_value
    proportional_gain: sym.Expr = filter_inductance / current_control_time_constant
    integral_gain: sym.Expr = r_filter / current_control_time_constant

    xi_q: Var = vf.add_var(name=f"xi_q_{name}")
    xi_d: Var = vf.add_var(name=f"xi_d_{name}")
    d_xi_q: Var = vf.add_diff_var(name=f"d_xi_q_{name}", base_var=xi_q)
    d_xi_d: Var = vf.add_diff_var(name=f"d_xi_d_{name}", base_var=xi_d)

    error_q: Var = vf.add_var(name=f"error_q_{name}")
    error_d: Var = vf.add_var(name=f"error_d_{name}")
    pi_q: Var = vf.add_var(name=f"pi_q_{name}")
    pi_d: Var = vf.add_var(name=f"pi_d_{name}")
    v_converter_q: Var = vf.add_var(name=f"v_converter_q_{name}")
    v_converter_d: Var = vf.add_var(name=f"v_converter_d_{name}")
    alpha: Var = vf.add_var(name=f"alpha_{name}")
    beta: Var = vf.add_var(name=f"beta_{name}")
    v_converter_a: Var = vf.add_var(name=f"v_converter_A_{name}")
    v_converter_b: Var = vf.add_var(name=f"v_converter_B_{name}")
    v_converter_c: Var = vf.add_var(name=f"v_converter_C_{name}")
    v_converter_a_delayed: Var = vf.add_var(name=f"v_converter_A_delayed_{name}")
    v_converter_b_delayed: Var = vf.add_var(name=f"v_converter_B_delayed_{name}")
    v_converter_c_delayed: Var = vf.add_var(name=f"v_converter_C_delayed_{name}")

    error_q_expression: sym.Expr = pi_enable * (i_q_limited - i_q)
    error_d_expression: sym.Expr = pi_enable * (i_d_limited - i_d)
    d_xi_q_expression: sym.Expr = integral_gain * error_q
    d_xi_d_expression: sym.Expr = integral_gain * error_d
    pi_q_expression: sym.Expr = proportional_gain * error_q + xi_q
    pi_d_expression: sym.Expr = proportional_gain * error_d + xi_d

    # VeraGrid currents use the opposite reference direction to the Simulink
    # measurements.  Reversing both reference and feedback currents converts
    # the Simulink negative PI and decoupling paths into these positive-error
    # equations without changing the physical converter voltage.
    v_converter_q_expression: sym.Expr = output_enable * (
        v_q_feedforward + pi_q + omega * filter_inductance * i_d
    )
    v_converter_d_expression: sym.Expr = output_enable * (
        v_d_feedforward + pi_d - omega * filter_inductance * i_q
    )
    alpha_expression: sym.Expr = (
        v_converter_q * sym.cos(phase) + v_converter_d * sym.sin(phase)
    )
    beta_expression: sym.Expr = (
        -v_converter_q * sym.sin(phase) + v_converter_d * sym.cos(phase)
    )

    template.block = Block(
        name=name,
        state_vars=list([xi_q, xi_d]),
        diff_vars=list([d_xi_q, d_xi_d]),
        state_eqs=list([d_xi_q_expression, d_xi_d_expression]),
        algebraic_vars=list([
            error_q, error_d, pi_q, pi_d, v_converter_q, v_converter_d,
            alpha, beta, v_converter_a, v_converter_b, v_converter_c,
        ]),
        algebraic_eqs=list([
            error_q - error_q_expression,
            error_d - error_d_expression,
            pi_q - pi_q_expression,
            pi_d - pi_d_expression,
            v_converter_q - v_converter_q_expression,
            v_converter_d - v_converter_d_expression,
            alpha - alpha_expression,
            beta - beta_expression,
            v_converter_a - alpha,
            v_converter_b - 0.5 * (-alpha - np.sqrt(3.0) * beta),
            v_converter_c - 0.5 * (-alpha + np.sqrt(3.0) * beta),
        ]),
        in_vars=list([
            i_q, i_d, phase, omega, i_q_limited, i_d_limited,
        ]),
        # Simulink's Delay block holds every three-phase voltage command for
        # exactly one 10 us controller sample before the ideal sources use it.
        out_vars=list([
            v_converter_a_delayed,
            v_converter_b_delayed,
            v_converter_c_delayed,
        ]),
        init_eqs=dict({
            xi_q: vf.add_const(0.0),
            xi_d: vf.add_const(0.0),
            error_q: error_q_expression,
            error_d: error_d_expression,
            pi_q: pi_q_expression,
            pi_d: pi_d_expression,
            v_converter_q: v_converter_q_expression,
            v_converter_d: v_converter_d_expression,
            alpha: alpha_expression,
            beta: beta_expression,
            v_converter_a: alpha,
            v_converter_b: 0.5 * (-alpha - np.sqrt(3.0) * beta),
            v_converter_c: 0.5 * (-alpha + np.sqrt(3.0) * beta),
        }),
        diff_init_eqs=dict({
            d_xi_q: d_xi_q_expression,
            d_xi_d: d_xi_d_expression,
        }),
        event_dict=dict({
            r_filter: vf.add_const(0.02),
            x_filter: vf.add_const(0.20),
            v_q_feedforward: vf.add_const(np.sqrt(2.0)),
            v_d_feedforward: vf.add_const(0.0),
            pi_enable: vf.add_const(1.0),
            output_enable: vf.add_const(1.0),
        }),
        mode_dict=dict({
            v_converter_a_delayed: vf.add_const(0.0),
            v_converter_b_delayed: vf.add_const(0.0),
            v_converter_c_delayed: vf.add_const(0.0),
        }),
        procedural_logic=list([
            sampled_value(
                output=v_converter_a_delayed,
                source=v_converter_a,
                name=f"sample_voltage_a_{name}",
            ),
            sampled_value(
                output=v_converter_b_delayed,
                source=v_converter_b,
                name=f"sample_voltage_b_{name}",
            ),
            sampled_value(
                output=v_converter_c_delayed,
                source=v_converter_c,
                name=f"sample_voltage_c_{name}",
            ),
        ]),
    )
    return template


def get_complete_gfm_load(vf: VarFactory, name: str = "GFM_complete_load") -> EmtModelTemplate:
    """Assemble the complete GFM load from separate plant and control blocks.

    :param vf: EMT variable factory.
    :param name: Composite model name.
    :return: Complete GFM-load template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.LoadDevice
    template.name = name
    template.block.name = name

    plant: Block = get_gfm_load_electrical_plant(vf=vf).block
    dc_control: Block = get_gfm_dc_load_control(vf=vf).block
    pll: Block = get_PLL_GFL(vf=vf, name="GFM_grid_PLL").block
    synchronizer: Block = get_gfm_synchronizer(vf=vf).block
    lagfm: Block = get_lagfm_controller(vf=vf).block
    measurement: Block = get_clark_park_transforms_qd_GFL(vf=vf, name="GFM_qd_measurement").block
    virtual_admittance: Block = get_virtual_admittance_GFL(
        vf=vf,
        name="GFM_virtual_admittance",
    ).block
    limiter: Block = get_current_limiter_GFL(
        vf=vf,
        name="GFM_current_limiter",
    ).block
    current_controller: Block = get_gfm_current_controller(
        vf=vf,
        name="GFM_current_controller",
    ).block

    # The reused PLL and qd-transform templates can also operate as standalone
    # device-facing blocks, so they publish abc terminal mappings by default.
    # In this composite they measure the plant's internal midpoint and current;
    # only the electrical plant owns the physical device terminal contract.
    # Removing the child mappings prevents those internal measurement signals
    # from being exported as a second set of v_A/v_B/v_C device terminals.
    pll.external_mapping = dict()
    measurement.external_mapping = dict()

    # The shared PLL defaults to the black-start angle. This script represents
    # an already energized system, so align this instance with the measured
    # midpoint voltage and retain the same value in its one-sample delay.
    midpoint_voltage_a: Var = plant.out_vars[7]
    midpoint_voltage_b: Var = plant.out_vars[8]
    midpoint_voltage_c: Var = plant.out_vars[9]
    midpoint_alpha: sym.Expr = (
        2.0 * midpoint_voltage_a - midpoint_voltage_b - midpoint_voltage_c
    ) / 3.0
    midpoint_beta: sym.Expr = (
        -np.sqrt(3.0) * midpoint_voltage_b + np.sqrt(3.0) * midpoint_voltage_c
    ) / 3.0
    pll_angle_initial: sym.Expr = sym.atan2(-midpoint_beta, midpoint_alpha)
    pll_integrator_state: Var = pll.state_vars[0]
    pll_angle_state: Var = pll.state_vars[1]
    pll_delayed_angle: Var = list(pll.mode_dict.keys())[0]
    pll.init_eqs[pll_integrator_state] = vf.add_const(2.0 * np.pi * 50.0)
    pll.init_eqs[pll_angle_state] = pll_angle_initial
    pll.mode_dict[pll_delayed_angle] = pll_angle_initial

    # Start the synchronized GFM angle on the same electrical phase. The
    # LAGFM frequency equation remains unchanged and takes over immediately.
    lagfm.init_eqs[lagfm.state_vars[0]] = pll_angle_initial

    # Initialize the four validated virtual-admittance transfer paths at their
    # continuous steady state. The original zero state is correct for black
    # start but creates a large artificial derivative in an energized case.
    virtual_parameters: list[Var] = list(virtual_admittance.event_dict.keys())
    virtual_voltage_q_reference: Var = virtual_parameters[0]
    virtual_voltage_d_reference: Var = virtual_parameters[1]
    virtual_resistance: Var = virtual_parameters[2]
    virtual_reactance: Var = virtual_parameters[3]
    virtual_error_q: sym.Expr = virtual_voltage_q_reference - virtual_admittance.in_vars[0]
    virtual_error_d: sym.Expr = virtual_voltage_d_reference - virtual_admittance.in_vars[1]
    virtual_denominator: sym.Expr = (
        virtual_resistance * virtual_resistance
        + virtual_reactance * virtual_reactance
    )
    virtual_admittance.init_eqs[virtual_admittance.state_vars[0]] = (
        virtual_error_q / virtual_denominator
    )
    virtual_admittance.init_eqs[virtual_admittance.state_vars[1]] = vf.add_const(0.0)
    virtual_admittance.init_eqs[virtual_admittance.state_vars[2]] = (
        virtual_error_d / virtual_denominator
    )
    virtual_admittance.init_eqs[virtual_admittance.state_vars[3]] = vf.add_const(0.0)
    virtual_admittance.init_eqs[virtual_admittance.state_vars[4]] = (
        virtual_error_q / virtual_denominator
    )
    virtual_admittance.init_eqs[virtual_admittance.state_vars[5]] = vf.add_const(0.0)
    virtual_admittance.init_eqs[virtual_admittance.state_vars[6]] = (
        virtual_error_d / virtual_denominator
    )
    virtual_admittance.init_eqs[virtual_admittance.state_vars[7]] = vf.add_const(0.0)

    # Seed the two active Simulink PI integrators.  The voltage feed-forward is
    # algebraic in the source model and therefore does not add controller state.
    current_pi_q_state: Var = current_controller.state_vars[0]
    current_pi_d_state: Var = current_controller.state_vars[1]

    # Seed the two PI outputs with the voltage drop required by both physical
    # RL sections.  This initialization is used by an already-operational
    # instance; the black-start scripts explicitly replace both seeds by zero.
    plant_parameters: list[Var] = list(plant.event_dict.keys())
    controller_parameters: list[Var] = list(current_controller.event_dict.keys())
    plant_section_resistance: Var = plant_parameters[0]
    plant_inductance_inverse: Var = plant_parameters[1]
    controller_reactance: Var = controller_parameters[1]
    omega_base: sym.Expr = vf.add_const(2.0 * np.pi * 50.0)
    controller_inductance: sym.Expr = controller_reactance / omega_base
    controller_proportional_gain: sym.Expr = controller_inductance / vf.add_const(0.001)
    current_q: Var = current_controller.in_vars[0]
    current_d: Var = current_controller.in_vars[1]
    omega_control: Var = current_controller.in_vars[3]
    current_q_error: sym.Expr = current_controller.in_vars[4] - current_q
    current_d_error: sym.Expr = current_controller.in_vars[5] - current_d
    total_plant_resistance: sym.Expr = 2.0 * plant_section_resistance
    inductance_difference: sym.Expr = (
        2.0 / plant_inductance_inverse - controller_inductance
    )
    current_controller.init_eqs[current_pi_q_state] = (
        total_plant_resistance * current_q
        + omega_control * inductance_difference * current_d
        - controller_proportional_gain * current_q_error
    )
    current_controller.init_eqs[current_pi_d_state] = (
        total_plant_resistance * current_d
        - omega_control * inductance_difference * current_q
        - controller_proportional_gain * current_d_error
    )

    # The Simulink voltage measurement is located between the two active RL
    # sections, not directly at the external terminal.
    for phase_index in range(3):
        _connect_signal(
            vf,
            pll.in_vars[phase_index],
            plant.out_vars[phase_index + 7],
            f"{name}_v_measurement_{phase_index}",
        )
        _connect_signal(
            vf,
            measurement.in_vars[phase_index],
            plant.out_vars[phase_index + 7],
            f"{name}_v_measurement_{phase_index}",
        )
        _connect_signal(vf, measurement.in_vars[phase_index + 3], plant.out_vars[phase_index], f"{name}_i_{phase_index}")

    _connect_signal(vf, dc_control.in_vars[0], plant.out_vars[4], f"{name}_v_dc")
    _connect_signal(vf, plant.in_vars[6], dc_control.out_vars[0], f"{name}_i_dc_load")

    _connect_signal(vf, synchronizer.in_vars[0], pll.out_vars[0], f"{name}_theta_grid")
    _connect_signal(vf, synchronizer.in_vars[1], lagfm.out_vars[0], f"{name}_theta_gfm")
    _connect_signal(vf, synchronizer.in_vars[2], pll.out_vars[1], f"{name}_omega_grid")
    _connect_signal(vf, synchronizer.in_vars[3], lagfm.out_vars[1], f"{name}_omega_gfm")
    _connect_signal(vf, lagfm.in_vars[0], plant.out_vars[4], f"{name}_v_dc")
    # Simulink's ``Pac`` meter multiplies ``Vcon_abc`` by ``Iabc``. Therefore,
    # the LAGFM must receive the ideal converter-source power, before both RL
    # sections. Using the intermediate-node voltage adds a non-existent RL
    # stored-energy term to the frequency loop and reduces its damping.
    _connect_signal(vf, lagfm.in_vars[1], plant.out_vars[6], f"{name}_p_converter")
    # The source ``Idc`` measurement is the current drawn by the controlled
    # DC load after its one-sample delay. It is not the ideal converter current
    # reconstructed from AC power.
    _connect_signal(vf, lagfm.in_vars[2], dc_control.out_vars[0], f"{name}_i_dc_load")
    _connect_signal(vf, lagfm.in_vars[3], synchronizer.out_vars[1], f"{name}_sync_adjustment")
    _connect_signal(vf, lagfm.in_vars[4], pll.out_vars[1], f"{name}_omega_generator")

    _connect_signal(vf, measurement.in_vars[6], lagfm.out_vars[0], f"{name}_theta_control")
    _connect_signal(vf, virtual_admittance.in_vars[0], measurement.out_vars[0], f"{name}_v_q")
    _connect_signal(vf, virtual_admittance.in_vars[1], measurement.out_vars[1], f"{name}_v_d")
    _connect_signal(vf, limiter.in_vars[0], virtual_admittance.out_vars[0], f"{name}_i_q_reference")
    _connect_signal(vf, limiter.in_vars[1], virtual_admittance.out_vars[1], f"{name}_i_d_reference")

    # The source controller owns its constant Vac/zero feed-forward pair.
    # Only measured currents, angle, frequency and limited references cross
    # child-block boundaries; the two synchronization gates are parameters.
    _connect_signal(vf, current_controller.in_vars[0], measurement.out_vars[2], f"{name}_i_q")
    _connect_signal(vf, current_controller.in_vars[1], measurement.out_vars[3], f"{name}_i_d")
    _connect_signal(vf, current_controller.in_vars[2], lagfm.out_vars[0], f"{name}_theta_control")
    _connect_signal(vf, current_controller.in_vars[3], lagfm.out_vars[1], f"{name}_omega_control")
    _connect_signal(vf, current_controller.in_vars[4], limiter.out_vars[0], f"{name}_i_q_limited")
    _connect_signal(vf, current_controller.in_vars[5], limiter.out_vars[1], f"{name}_i_d_limited")

    for phase_index in range(3):
        _connect_signal(
            vf,
            plant.in_vars[phase_index + 3],
            current_controller.out_vars[phase_index],
            f"{name}_converter_voltage_{phase_index}",
        )

    template.block.in_vars = list(plant.in_vars[0:3])
    # Export the synchronizer close command after the three terminal currents
    # so the system script can drive the separate physical breaker model.
    template.block.out_vars = list(plant.out_vars[0:3]) + list([synchronizer.out_vars[0]])
    template.block.children = list([
        plant,
        dc_control,
        pll,
        synchronizer,
        lagfm,
        measurement,
        virtual_admittance,
        limiter,
        current_controller,
    ])
    template.block.external_mapping = dict(plant.external_mapping)
    return template
