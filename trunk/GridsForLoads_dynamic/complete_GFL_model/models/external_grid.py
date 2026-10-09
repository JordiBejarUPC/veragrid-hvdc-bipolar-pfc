# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""External-grid EMT blocks matching the GridForLoads Simulink benchmark."""

import numpy as np

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.enumerations import (
    DeviceType,
    ParamPowerFlowReferenceType,
    VarPowerFlowReferenceType,
)
from trunk.GridsForLoads_dynamic.GFM_Load_no_constraints.gridsforloads_converter_template_V3 import (
    get_PLL_GFL,
)


def get_simulink_ideal_grid_source_emt_template(
        vf: VarFactory,
        sample_time_seconds: float = 1.0e-5,
        name: str = "Simulink_ideal_grid_source",
) -> EmtModelTemplate:
    """Build the ideal balanced voltage source used by the Simulink grid.

    Simulink connects three controlled voltage sources directly to the grid.
    The current is therefore an MNA unknown fixed by the network KCL, while
    the three source equations constrain the terminal voltages. The source
    angle starts half a fixed step ahead because the original trapezoidal
    Discrete-Time Integrator uses automatic initialization.

    :param vf: Variable factory shared by the benchmark circuit.
    :param sample_time_seconds: Fixed source-integrator step in seconds.
    :param name: Symbolic model name.
    :return: Ideal three-phase grid-source EMT template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.GeneratorDevice
    template.name = name
    template.block.name = name

    voltage_references: list[VarPowerFlowReferenceType] = list([
        VarPowerFlowReferenceType.v_A,
        VarPowerFlowReferenceType.v_B,
        VarPowerFlowReferenceType.v_C,
    ])
    current_references: list[VarPowerFlowReferenceType] = list([
        VarPowerFlowReferenceType.i_A,
        VarPowerFlowReferenceType.i_B,
        VarPowerFlowReferenceType.i_C,
    ])
    phase_offsets: list[float] = list([0.0, -2.0 * np.pi / 3.0, 2.0 * np.pi / 3.0])
    phase_labels: list[str] = list(["A", "B", "C"])

    terminal_voltages: list[Var] = list()
    source_currents: list[Var] = list()
    phase_index: int
    for phase_index in range(3):
        phase_label: str = phase_labels[phase_index]
        terminal_voltages.append(vf.add_var(
            name="v_" + phase_label + "_" + name,
            reference=voltage_references[phase_index],
        ))
        source_currents.append(vf.add_var(
            name="i_" + phase_label + "_" + name,
            reference=current_references[phase_index],
        ))

    theta: Var = vf.add_var(name="theta_" + name)
    d_theta: Var = vf.add_diff_var(name="d_theta_" + name, base_var=theta)
    omega_base: Var = vf.add_var(name="omega_base")
    voltage_peak: Var = vf.add_var(name="Vpk")
    voltage_scale: Var = vf.add_var(name="E_scale")
    initial_phase: Var = vf.add_var(name="phi_v")
    sample_time: Var = vf.add_var(name="sample_time_" + name)

    source_equations: list[Expr] = list()
    for phase_index in range(3):
        source_voltage: Expr = (
            voltage_scale
            * voltage_peak
            * sym.cos(theta + vf.add_const(phase_offsets[phase_index]))
        )
        source_equations.append(terminal_voltages[phase_index] - source_voltage)

    block: Block = Block(
        name=name,
        in_vars=terminal_voltages,
        state_vars=list([theta]),
        diff_vars=list([d_theta]),
        state_eqs=list([omega_base]),
        algebraic_vars=source_currents,
        algebraic_eqs=source_equations,
        out_vars=source_currents,
        init_eqs=dict({
            theta: initial_phase + 0.5 * omega_base * sample_time,
        }),
        diff_init_eqs=dict({d_theta: omega_base}),
        event_dict=dict({
            voltage_peak: vf.add_const(None),
            voltage_scale: vf.add_const(1.0),
            initial_phase: vf.add_const(None),
            sample_time: vf.add_const(sample_time_seconds),
        }),
    )
    block.api_obj_mapping[ParamPowerFlowReferenceType.omega_base] = omega_base
    block.parameters[omega_base] = vf.add_const(None)
    block.external_mapping = dict({
        VarPowerFlowReferenceType.v_A: terminal_voltages[0],
        VarPowerFlowReferenceType.v_B: terminal_voltages[1],
        VarPowerFlowReferenceType.v_C: terminal_voltages[2],
        VarPowerFlowReferenceType.i_A: source_currents[0],
        VarPowerFlowReferenceType.i_B: source_currents[1],
        VarPowerFlowReferenceType.i_C: source_currents[2],
        VarPowerFlowReferenceType.phi_v: initial_phase,
        VarPowerFlowReferenceType.Vpk: voltage_peak,
        VarPowerFlowReferenceType.d_v_A: None,
        VarPowerFlowReferenceType.d_v_B: None,
        VarPowerFlowReferenceType.d_v_C: None,
        VarPowerFlowReferenceType.P_A: None,
        VarPowerFlowReferenceType.Q_A: None,
        VarPowerFlowReferenceType.P_B: None,
        VarPowerFlowReferenceType.Q_B: None,
        VarPowerFlowReferenceType.P_C: None,
        VarPowerFlowReferenceType.Q_C: None,
    })
    template.block = block
    return template


def get_three_phase_series_rl_emt_template(
        vf: VarFactory,
        name: str = "Three_phase_series_RL",
) -> EmtModelTemplate:
    """Build the exact three-phase series-RL branch used by Simulink.

    Unlike the generic pi-line template, this model has no terminal charge
    states. This is essential when the source block is configured as an RL
    branch: retaining zero-capacitance charge states creates an undamped
    alternating mode under trapezoidal integration.

    :param vf: Variable factory shared by the benchmark circuit.
    :param name: Symbolic model name.
    :return: Three-phase series-RL EMT template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.LineDevice
    template.name = name
    template.block.name = name

    phase_labels: list[str] = list(["A", "B", "C"])
    global_phase_indices: list[int] = list([1, 2, 3])
    parameter_labels: list[str] = list(["n", "a", "b", "c"])

    resistance_references: list[list[ParamPowerFlowReferenceType]] = list([
        list([ParamPowerFlowReferenceType.Rnn, ParamPowerFlowReferenceType.Rna,
              ParamPowerFlowReferenceType.Rnb, ParamPowerFlowReferenceType.Rnc]),
        list([ParamPowerFlowReferenceType.Ran, ParamPowerFlowReferenceType.Raa,
              ParamPowerFlowReferenceType.Rab, ParamPowerFlowReferenceType.Rac]),
        list([ParamPowerFlowReferenceType.Rbn, ParamPowerFlowReferenceType.Rba,
              ParamPowerFlowReferenceType.Rbb, ParamPowerFlowReferenceType.Rbc]),
        list([ParamPowerFlowReferenceType.Rcn, ParamPowerFlowReferenceType.Rca,
              ParamPowerFlowReferenceType.Rcb, ParamPowerFlowReferenceType.Rcc]),
    ])
    inductance_inverse_references: list[list[ParamPowerFlowReferenceType]] = list([
        list([ParamPowerFlowReferenceType.Linv_nn, ParamPowerFlowReferenceType.Linv_na,
              ParamPowerFlowReferenceType.Linv_nb, ParamPowerFlowReferenceType.Linv_nc]),
        list([ParamPowerFlowReferenceType.Linv_an, ParamPowerFlowReferenceType.Linv_aa,
              ParamPowerFlowReferenceType.Linv_ab, ParamPowerFlowReferenceType.Linv_ac]),
        list([ParamPowerFlowReferenceType.Linv_bn, ParamPowerFlowReferenceType.Linv_ba,
              ParamPowerFlowReferenceType.Linv_bb, ParamPowerFlowReferenceType.Linv_bc]),
        list([ParamPowerFlowReferenceType.Linv_cn, ParamPowerFlowReferenceType.Linv_ca,
              ParamPowerFlowReferenceType.Linv_cb, ParamPowerFlowReferenceType.Linv_cc]),
    ])

    block: Block = Block(name=name)
    resistance_full: list[list[Var]] = list()
    inductance_inverse_full: list[list[Var]] = list()
    row_index: int
    column_index: int
    for row_index in range(4):
        resistance_row: list[Var] = list()
        inductance_inverse_row: list[Var] = list()
        for column_index in range(4):
            resistance: Var = vf.add_var(
                name="R" + parameter_labels[row_index] + parameter_labels[column_index] + "_" + name,
            )
            inductance_inverse: Var = vf.add_var(
                name="Linv_" + parameter_labels[row_index] + parameter_labels[column_index] + "_" + name,
            )
            block.parameters[resistance] = vf.add_const(0.0)
            block.parameters[inductance_inverse] = vf.add_const(0.0)
            block.api_obj_mapping[resistance_references[row_index][column_index]] = resistance
            block.api_obj_mapping[inductance_inverse_references[row_index][column_index]] = inductance_inverse
            resistance_row.append(resistance)
            inductance_inverse_row.append(inductance_inverse)
        resistance_full.append(resistance_row)
        inductance_inverse_full.append(inductance_inverse_row)

    from_voltage_references: list[VarPowerFlowReferenceType] = list([
        VarPowerFlowReferenceType.vf_A,
        VarPowerFlowReferenceType.vf_B,
        VarPowerFlowReferenceType.vf_C,
    ])
    to_voltage_references: list[VarPowerFlowReferenceType] = list([
        VarPowerFlowReferenceType.vt_A,
        VarPowerFlowReferenceType.vt_B,
        VarPowerFlowReferenceType.vt_C,
    ])
    from_current_references: list[VarPowerFlowReferenceType] = list([
        VarPowerFlowReferenceType.if_A,
        VarPowerFlowReferenceType.if_B,
        VarPowerFlowReferenceType.if_C,
    ])
    to_current_references: list[VarPowerFlowReferenceType] = list([
        VarPowerFlowReferenceType.it_A,
        VarPowerFlowReferenceType.it_B,
        VarPowerFlowReferenceType.it_C,
    ])

    from_voltages: list[Var] = list()
    to_voltages: list[Var] = list()
    series_currents: list[Var] = list()
    series_current_derivatives: list[Var] = list()
    from_currents: list[Var] = list()
    to_currents: list[Var] = list()
    phase_index: int
    for phase_index in range(3):
        phase_label: str = phase_labels[phase_index]
        from_voltage: Var = vf.add_var(
            name="vf_" + phase_label,
            reference=from_voltage_references[phase_index],
        )
        to_voltage: Var = vf.add_var(
            name="vt_" + phase_label,
            reference=to_voltage_references[phase_index],
        )
        series_current: Var = vf.add_var(name="i_ser_" + phase_label + "_" + name)
        series_current_derivative: Var = vf.add_diff_var(
            name="di_ser_" + phase_label + "_" + name,
            base_var=series_current,
        )
        from_current: Var = vf.add_var(
            name="if_" + phase_label,
            reference=from_current_references[phase_index],
        )
        to_current: Var = vf.add_var(
            name="it_" + phase_label,
            reference=to_current_references[phase_index],
        )
        from_voltages.append(from_voltage)
        to_voltages.append(to_voltage)
        series_currents.append(series_current)
        series_current_derivatives.append(series_current_derivative)
        from_currents.append(from_current)
        to_currents.append(to_current)

    # The physical branch contains only the three series-current states. The
    # full resistance and inverse-inductance matrices retain the standard Line
    # API contract, including mutual coupling if it is supplied by the device.
    state_equations: list[Expr] = list()
    for row_index in range(3):
        derivative_expression: Expr = vf.add_const(0.0)
        global_row_index: int = global_phase_indices[row_index]
        for column_index in range(3):
            global_column_index: int = global_phase_indices[column_index]
            voltage_drop: Expr = from_voltages[column_index] - to_voltages[column_index]
            resistance_index: int
            for resistance_index in range(3):
                global_resistance_index: int = global_phase_indices[resistance_index]
                voltage_drop = voltage_drop - (
                    resistance_full[global_column_index][global_resistance_index]
                    * series_currents[resistance_index]
                )
            derivative_expression = derivative_expression + (
                inductance_inverse_full[global_row_index][global_column_index]
                * voltage_drop
            )
        state_equations.append(derivative_expression)

    # Keep residual ordering aligned with the unknown ordering. This is not a
    # mathematical requirement, but it makes Jacobian diagnostics and manual
    # inspection of the branch equations unambiguous.
    algebraic_equations: list[Expr] = list()
    for phase_index in range(3):
        algebraic_equations.append(from_currents[phase_index] - series_currents[phase_index])
    for phase_index in range(3):
        algebraic_equations.append(to_currents[phase_index] + series_currents[phase_index])

    block.in_vars = from_voltages + to_voltages
    block.state_vars = series_currents
    block.diff_vars = series_current_derivatives
    block.state_eqs = state_equations
    block.algebraic_vars = from_currents + to_currents
    block.algebraic_eqs = algebraic_equations
    block.out_vars = from_currents + to_currents

    block.external_mapping = dict({
        VarPowerFlowReferenceType.vf_N: None,
        VarPowerFlowReferenceType.vt_N: None,
        VarPowerFlowReferenceType.if_N: None,
        VarPowerFlowReferenceType.it_N: None,
    })
    for phase_index in range(3):
        block.external_mapping[from_voltage_references[phase_index]] = from_voltages[phase_index]
        block.external_mapping[to_voltage_references[phase_index]] = to_voltages[phase_index]
        block.external_mapping[from_current_references[phase_index]] = from_currents[phase_index]
        block.external_mapping[to_current_references[phase_index]] = to_currents[phase_index]

    # Seed the physical current from both terminal-current conventions. This
    # remains valid for an open breaker because its finite snubber supplies the
    # small current present in the Simulink initialization.
    for phase_index in range(3):
        block.init_eqs[series_currents[phase_index]] = 0.5 * (
            from_currents[phase_index] - to_currents[phase_index]
        )
        block.diff_init_eqs[series_current_derivatives[phase_index]] = state_equations[phase_index]

    template.block.children.append(block)
    template.block.external_mapping = block.external_mapping
    template.block.in_vars = block.in_vars
    template.block.out_vars = block.out_vars
    return template


def attach_external_grid_pll(vf: VarFactory, line_model: Block,
                             name: str = "External_grid_PLL") -> Block:
    """Attach the Simulink grid PLL to the measured receiving-end voltage.

    :param vf: Variable factory shared by the benchmark circuit.
    :param line_model: External-grid series-RL wrapper block.
    :param name: Symbolic PLL name.
    :return: Attached PLL block.
    """
    line_equations: Block = line_model.children[0]
    pll: Block = get_PLL_GFL(vf=vf, name=name).block

    # The PLL is an internal measurement block. Clearing its device-facing
    # mapping prevents its abc inputs from being mistaken for extra Line ports.
    pll.external_mapping = dict()
    for phase_index in range(3):
        vf.add_connection(pll.in_vars[phase_index], line_equations.in_vars[3 + phase_index])

    # Simulink measures a cosine source, so its PLL angle state starts at the
    # measured alpha-beta phase rather than the -pi/2 sine-wave default.
    measured_voltage_a: Var = line_equations.in_vars[3]
    measured_voltage_b: Var = line_equations.in_vars[4]
    measured_voltage_c: Var = line_equations.in_vars[5]
    measured_alpha: Expr = (
        2.0 * measured_voltage_a - measured_voltage_b - measured_voltage_c
    ) / 3.0
    measured_beta: Expr = (
        -np.sqrt(3.0) * measured_voltage_b + np.sqrt(3.0) * measured_voltage_c
    ) / 3.0
    initial_angle: Expr = sym.atan2(-measured_beta, measured_alpha)
    pll.init_eqs[pll.state_vars[1]] = initial_angle
    delayed_angle: Var = list(pll.mode_dict.keys())[0]
    # The explicit Simulink Delay has its default zero initial condition. Its
    # first update then stores the angle-integrator output for the next sample.
    pll.mode_dict[delayed_angle] = vf.add_const(0.0)

    line_model.children.append(pll)
    return pll


def attach_simulink_gfm_synchronization_angle(
        vf: VarFactory,
        gfm_model: Block,
        sample_time_seconds: float,
) -> Var:
    """Expose the LAGFM angle in the sampled Simulink coordinate.

    The converter equations use a sine-based angle shifted by ``-pi/2`` and
    advanced by 1.5 samples to reproduce Simulink's electrical waveform. The
    source model's synchronizer receives the output of an automatically
    initialized trapezoidal integrator, whose first output is half a sample
    ahead of its mathematical initial condition. The adapter therefore removes
    only the electrical ``-pi/2`` shift and one full sample of the 1.5-sample
    waveform advance, retaining Simulink's half-sample control-path advance.

    :param vf: Variable factory shared by the benchmark circuit.
    :param gfm_model: Complete GFM-load model.
    :param sample_time_seconds: Fixed benchmark sample time in seconds.
    :return: Normalized synchronization-angle variable.
    """
    lagfm: Block = gfm_model.children[4]
    raw_angle: Var = vf.add_var(name="raw_angle_GFM_synchronization_adapter")
    synchronization_angle: Var = vf.add_var(name="theta_synchronization_GFM")
    angle_offset: float = (
        np.pi / 2.0
        - 2.0 * np.pi * 50.0 * sample_time_seconds
    )
    adapter: Block = Block(
        name="GFM_synchronization_angle_adapter",
        in_vars=list([raw_angle]),
        algebraic_vars=list([synchronization_angle]),
        algebraic_eqs=list([
            synchronization_angle - (raw_angle + vf.add_const(angle_offset)),
        ]),
        out_vars=list([synchronization_angle]),
        init_eqs=dict({
            synchronization_angle: raw_angle + vf.add_const(angle_offset),
        }),
    )
    vf.add_connection(raw_angle, lagfm.out_vars[0])
    gfm_model.children.append(adapter)
    return synchronization_angle
