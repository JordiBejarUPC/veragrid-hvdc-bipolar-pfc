# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Six-pulse diode rectifier EMT model used by the GRACE system."""

import numpy as np

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.enumerations import (
    DeviceType,
    VarPowerFlowReferenceType,
)


def _connect_signal(vf: VarFactory, target_var: Var, source_var: Var, shared_name: str) -> None:
    """Connect an internal rectifier port using an explicit shared reference.

    :param vf: Variable factory shared by the complete rectifier.
    :param target_var: Input variable receiving the internal signal.
    :param source_var: Variable driving the internal signal.
    :param shared_name: Editor-visible semantic connection name.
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


def get_rectifier_memoryless_diode(
        vf: VarFactory,
        on_resistance_pu_value: float,
        snubber_conductance_pu_value: float,
        name: str,
) -> EmtModelTemplate:
    """Build one memoryless diode matching the Simulink Universal Bridge branch.

    The GRACE Universal Bridge uses diodes with zero forward voltage and zero
    on-state inductance. Consequently, the conducting state is an algebraic
    consequence of the terminal voltage and must be resolved inside the same
    nonlinear network solution. Retaining a procedural conduction mode until
    the next accepted EMT boundary introduces an artificial one-sample delay.

    The parallel snubber is the pure 100-kilohm resistance configured in the
    Simulink bridge because its capacitance is infinite. Its current remains
    bidirectional while the semiconductor current is restricted to the forward
    direction.

    :param vf: Variable factory shared by the complete rectifier.
    :param on_resistance_pu_value: Diode forward resistance in per unit.
    :param snubber_conductance_pu_value: Parallel snubber conductance in per unit.
    :param name: Unique symbolic block name.
    :return: Two-terminal algebraic diode template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    on_resistance_pu: Var = vf.add_var(name=f"on_resistance_pu_{name}")
    snubber_conductance_pu: Var = vf.add_var(name=f"snubber_conductance_pu_{name}")
    v_from: Var = vf.add_var(name=f"v_from_{name}")
    v_to: Var = vf.add_var(name=f"v_to_{name}")
    i_from: Var = vf.add_var(name=f"i_from_{name}")
    i_to: Var = vf.add_var(name=f"i_to_{name}")

    # The semiconductor and the resistive snubber share the same terminal
    # voltage. Only the semiconductor current is clamped to the forward path.
    voltage_difference: Expr = v_from - v_to
    semiconductor_current: Expr = sym.max(
        voltage_difference / on_resistance_pu,
        vf.add_const(0.0),
    )
    snubber_current: Expr = snubber_conductance_pu * voltage_difference
    total_current: Expr = semiconductor_current + snubber_current

    template.block = Block(
        name=name,
        algebraic_vars=list([i_from, i_to]),
        algebraic_eqs=list([
            i_from - total_current,
            i_to + i_from,
        ]),
        in_vars=list([v_from, v_to]),
        out_vars=list([i_from, i_to]),
        init_eqs=dict({
            i_from: total_current,
            i_to: -total_current,
        }),
        event_dict=dict({
            on_resistance_pu: vf.add_const(on_resistance_pu_value),
            snubber_conductance_pu: vf.add_const(snubber_conductance_pu_value),
        }),
    )
    return template


def get_rectifier_ac_reactor(vf: VarFactory, name: str = "Rectifier_AC_reactor") -> EmtModelTemplate:
    """Build the three individual 10-ohm, 0.4314-henry input reactors.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: Three-phase rectifier input-reactor template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    voltage_base_phase_rms: float = 33000.0 / np.sqrt(3.0)
    current_base: float = 4.0e6 / (3.0 * voltage_base_phase_rms)
    impedance_base: float = voltage_base_phase_rms / current_base
    resistance_pu: float = 10.0 / impedance_base
    inductive_reactance_pu: float = 2.0 * np.pi * 50.0 * 0.4313956 / impedance_base
    inductance_inverse_value: float = 2.0 * np.pi * 50.0 / inductive_reactance_pu

    resistance: Var = vf.add_var(name=f"resistance_emt_pu_{name}")
    inductance_inverse: Var = vf.add_var(name=f"inductance_inverse_{name}")
    # Mark the grid-side voltages as the three physical EMT terminal phases.
    # The complete rectifier exposes these same variables at its root, so the
    # topology validator can count the rectifier connection at the AC bus.
    v_grid_a: Var = vf.add_var(
        name=f"v_grid_A_{name}",
        reference=VarPowerFlowReferenceType.v_A,
    )
    v_grid_b: Var = vf.add_var(
        name=f"v_grid_B_{name}",
        reference=VarPowerFlowReferenceType.v_B,
    )
    v_grid_c: Var = vf.add_var(
        name=f"v_grid_C_{name}",
        reference=VarPowerFlowReferenceType.v_C,
    )
    v_bridge_a: Var = vf.add_var(name=f"v_bridge_A_{name}")
    v_bridge_b: Var = vf.add_var(name=f"v_bridge_B_{name}")
    v_bridge_c: Var = vf.add_var(name=f"v_bridge_C_{name}")
    i_a: Var = vf.add_var(name=f"i_A_{name}")
    i_b: Var = vf.add_var(name=f"i_B_{name}")
    i_c: Var = vf.add_var(name=f"i_C_{name}")
    d_i_a: Var = vf.add_diff_var(name=f"d_i_A_{name}", base_var=i_a)
    d_i_b: Var = vf.add_diff_var(name=f"d_i_B_{name}", base_var=i_b)
    d_i_c: Var = vf.add_diff_var(name=f"d_i_C_{name}", base_var=i_c)
    # Only the signed grid-side currents are physical terminal currents. The
    # reactor state currents below remain internal to the rectifier model.
    i_terminal_a: Var = vf.add_var(
        name=f"i_terminal_A_{name}",
        reference=VarPowerFlowReferenceType.i_A,
    )
    i_terminal_b: Var = vf.add_var(
        name=f"i_terminal_B_{name}",
        reference=VarPowerFlowReferenceType.i_B,
    )
    i_terminal_c: Var = vf.add_var(
        name=f"i_terminal_C_{name}",
        reference=VarPowerFlowReferenceType.i_C,
    )

    template.block = Block(
        name=name,
        state_vars=list([i_a, i_b, i_c]),
        diff_vars=list([d_i_a, d_i_b, d_i_c]),
        state_eqs=list([
            inductance_inverse * (v_grid_a - v_bridge_a - resistance * i_a),
            inductance_inverse * (v_grid_b - v_bridge_b - resistance * i_b),
            inductance_inverse * (v_grid_c - v_bridge_c - resistance * i_c),
        ]),
        algebraic_vars=list([i_terminal_a, i_terminal_b, i_terminal_c]),
        algebraic_eqs=list([
            i_terminal_a + i_a,
            i_terminal_b + i_b,
            i_terminal_c + i_c,
        ]),
        in_vars=list([v_grid_a, v_grid_b, v_grid_c, v_bridge_a, v_bridge_b, v_bridge_c]),
        out_vars=list([i_terminal_a, i_terminal_b, i_terminal_c, i_a, i_b, i_c]),
        init_eqs=dict({
            i_a: vf.add_const(0.0),
            i_b: vf.add_const(0.0),
            i_c: vf.add_const(0.0),
            i_terminal_a: -i_a,
            i_terminal_b: -i_b,
            i_terminal_c: -i_c,
        }),
        diff_init_eqs=dict({
            d_i_a: inductance_inverse * (v_grid_a - v_bridge_a - resistance * i_a),
            d_i_b: inductance_inverse * (v_grid_b - v_bridge_b - resistance * i_b),
            d_i_c: inductance_inverse * (v_grid_c - v_bridge_c - resistance * i_c),
        }),
        event_dict=dict({
            resistance: vf.add_const(resistance_pu),
            inductance_inverse: vf.add_const(inductance_inverse_value),
        }),
    )
    return template


def get_rectifier_dc_capacitor(vf: VarFactory, name: str = "Rectifier_DC_capacitor") -> EmtModelTemplate:
    """Build the physical 21.008-microfarad rectifier DC capacitor.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: DC-capacitor template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    voltage_base_phase_rms: float = 33000.0 / np.sqrt(3.0)
    capacitance_pu_seconds_value: float = (
        3.0 * 2.100845e-5 * voltage_base_phase_rms * voltage_base_phase_rms / 4.0e6
    )
    initial_dc_voltage_value: float = 3.0 * np.sqrt(6.0) / np.pi
    dc_resistance_base: float = 3.0 * voltage_base_phase_rms * voltage_base_phase_rms / 4.0e6
    dc_resistance_pu: float = 3972.1957 / dc_resistance_base
    initial_load_current_value: float = initial_dc_voltage_value / dc_resistance_pu
    capacitance_pu_seconds: Var = vf.add_var(name=f"capacitance_pu_seconds_{name}")
    initial_dc_voltage: Var = vf.add_var(name=f"initial_dc_voltage_pu_{name}")
    initial_load_current: Var = vf.add_var(name=f"initial_load_current_pu_{name}")
    v_positive: Var = vf.add_var(name=f"v_positive_{name}")
    v_negative: Var = vf.add_var(name=f"v_negative_{name}")
    charge: Var = vf.add_var(name=f"charge_{name}")
    d_charge: Var = vf.add_diff_var(name=f"d_charge_{name}", base_var=charge)
    current_positive: Var = vf.add_var(name=f"i_positive_{name}")
    current_negative: Var = vf.add_var(name=f"i_negative_{name}")

    template.block = Block(
        name=name,
        state_vars=list([charge]),
        diff_vars=list([d_charge]),
        state_eqs=list([current_positive]),
        algebraic_vars=list([current_positive, current_negative]),
        algebraic_eqs=list([
            charge - capacitance_pu_seconds * (v_positive - v_negative),
            current_negative + current_positive,
        ]),
        in_vars=list([v_positive, v_negative]),
        out_vars=list([current_positive, current_negative]),
        init_eqs=dict({
            charge: capacitance_pu_seconds * initial_dc_voltage,
            # At the selected initial electrical angle all six diodes are
            # blocked. The charged capacitor therefore supplies the DC
            # resistor instead of starting from an inconsistent zero current.
            current_positive: -initial_load_current,
            current_negative: initial_load_current,
        }),
        diff_init_eqs=dict({d_charge: current_positive}),
        event_dict=dict({
            capacitance_pu_seconds: vf.add_const(capacitance_pu_seconds_value),
            initial_dc_voltage: vf.add_const(initial_dc_voltage_value),
            initial_load_current: vf.add_const(initial_load_current_value),
        }),
    )
    return template


def get_rectifier_dc_resistor(vf: VarFactory, name: str = "Rectifier_DC_resistor") -> EmtModelTemplate:
    """Build the 3972.1957-ohm rectifier DC resistor.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: DC-resistor template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    voltage_base_phase_rms: float = 33000.0 / np.sqrt(3.0)
    current_base: float = 4.0e6 / (3.0 * voltage_base_phase_rms)
    resistance_base: float = voltage_base_phase_rms / current_base
    resistance_pu_value: float = 3972.1957 / resistance_base
    resistance_pu: Var = vf.add_var(name=f"resistance_emt_pu_{name}")
    initial_dc_voltage: Var = vf.add_var(name=f"initial_dc_voltage_pu_{name}")
    v_positive: Var = vf.add_var(name=f"v_positive_{name}")
    v_negative: Var = vf.add_var(name=f"v_negative_{name}")
    current_positive: Var = vf.add_var(name=f"i_positive_{name}")
    current_negative: Var = vf.add_var(name=f"i_negative_{name}")
    current_expr: Expr = (v_positive - v_negative) / resistance_pu

    template.block = Block(
        name=name,
        algebraic_vars=list([current_positive, current_negative]),
        algebraic_eqs=list([current_positive - current_expr, current_negative + current_positive]),
        in_vars=list([v_positive, v_negative]),
        out_vars=list([current_positive, current_negative]),
        init_eqs=dict({
            current_positive: initial_dc_voltage / resistance_pu,
            current_negative: -initial_dc_voltage / resistance_pu,
        }),
        event_dict=dict({
            resistance_pu: vf.add_const(resistance_pu_value),
            initial_dc_voltage: vf.add_const(3.0 * np.sqrt(6.0) / np.pi),
        }),
    )
    return template


def get_rectifier_node_balance(
        vf: VarFactory,
        name: str = "Rectifier_node_balance",
) -> EmtModelTemplate:
    """Build KCL equations for the three AC and two DC bridge nodes.

    :param vf: EMT variable factory.
    :param name: Symbolic block name.
    :return: Internal bridge-node balance template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.NoDevice
    template.name = name
    template.block.name = name

    currents: list[Var] = list()
    current_index: int
    for current_index in range(19):
        currents.append(vf.add_var(name=f"current_{current_index}_{name}"))

    v_bridge_a: Var = vf.add_var(name=f"v_bridge_A_{name}")
    v_bridge_b: Var = vf.add_var(name=f"v_bridge_B_{name}")
    v_bridge_c: Var = vf.add_var(name=f"v_bridge_C_{name}")
    v_positive: Var = vf.add_var(name=f"v_positive_{name}")
    v_negative: Var = vf.add_var(name=f"v_negative_{name}")
    initial_dc_voltage_pu: Var = vf.add_var(name=f"initial_dc_voltage_pu_{name}")

    # Current order: three reactor currents, six AC-side valve currents, three
    # upper DC-side currents, three lower DC-side currents, the two capacitor
    # currents and the two resistor currents.
    template.block = Block(
        name=name,
        algebraic_vars=list([v_bridge_a, v_bridge_b, v_bridge_c, v_positive, v_negative]),
        algebraic_eqs=list([
            -currents[0] + currents[3] + currents[4],
            -currents[1] + currents[5] + currents[6],
            -currents[2] + currents[7] + currents[8],
            currents[9] + currents[10] + currents[11] + currents[15] + currents[17],
            currents[12] + currents[13] + currents[14] + currents[16] + currents[18],
        ]),
        in_vars=currents,
        out_vars=list([v_bridge_a, v_bridge_b, v_bridge_c, v_positive, v_negative]),
        init_eqs=dict({
            v_bridge_a: vf.add_const(0.0),
            v_bridge_b: vf.add_const(0.0),
            v_bridge_c: vf.add_const(0.0),
            v_positive: 0.5 * initial_dc_voltage_pu,
            v_negative: -0.5 * initial_dc_voltage_pu,
        }),
        event_dict=dict({initial_dc_voltage_pu: vf.add_const(3.0 * np.sqrt(6.0) / np.pi)}),
    )
    return template


def get_complete_diode_rectifier(
        vf: VarFactory,
        name: str = "Complete_diode_rectifier",
) -> EmtModelTemplate:
    """Assemble the three reactors, six diodes, capacitor and DC resistor.

    :param vf: EMT variable factory.
    :param name: Composite model name.
    :return: Complete six-pulse rectifier template.
    """
    template: EmtModelTemplate = EmtModelTemplate()
    template.tpe = DeviceType.LoadDevice
    template.name = name
    template.block.name = name

    reactor: Block = get_rectifier_ac_reactor(vf=vf).block
    capacitor: Block = get_rectifier_dc_capacitor(vf=vf).block
    resistor: Block = get_rectifier_dc_resistor(vf=vf).block
    node_balance: Block = get_rectifier_node_balance(vf=vf).block
    impedance_base_ohm: float = 33.0 * 33.0 / 4.0
    diode_on_resistance_pu: float = 1.0e-3 / impedance_base_ohm
    snubber_conductance_pu: float = impedance_base_ohm / 1.0e5
    diodes: list[Block] = list()
    diode_index: int
    for diode_index in range(6):
        diode_name: str = f"{name}_diode_{diode_index + 1}"
        diode_template: EmtModelTemplate = get_rectifier_memoryless_diode(
            vf=vf,
            on_resistance_pu_value=diode_on_resistance_pu,
            snubber_conductance_pu_value=snubber_conductance_pu,
            name=diode_name,
        )
        diode_template.block.external_mapping = dict()
        diodes.append(diode_template.block)

    # The node-balance block owns all five internal node voltages. Connect the
    # reactor and each diode terminal to these single symbolic nodes.
    for phase_index in range(3):
        _connect_signal(
            vf,
            reactor.in_vars[phase_index + 3],
            node_balance.out_vars[phase_index],
            f"{name}_bridge_voltage_{phase_index}",
        )
        _connect_signal(
            vf,
            diodes[2 * phase_index].in_vars[0],
            node_balance.out_vars[phase_index],
            f"{name}_bridge_voltage_{phase_index}",
        )
        _connect_signal(
            vf,
            diodes[2 * phase_index + 1].in_vars[1],
            node_balance.out_vars[phase_index],
            f"{name}_bridge_voltage_{phase_index}",
        )

        # Upper diodes conduct from the AC node to DC+, while lower diodes
        # conduct from DC- to the AC node.
        _connect_signal(
            vf,
            diodes[2 * phase_index].in_vars[1],
            node_balance.out_vars[3],
            f"{name}_dc_positive",
        )
        _connect_signal(
            vf,
            diodes[2 * phase_index + 1].in_vars[0],
            node_balance.out_vars[4],
            f"{name}_dc_negative",
        )

    _connect_signal(vf, capacitor.in_vars[0], node_balance.out_vars[3], f"{name}_dc_positive")
    _connect_signal(vf, capacitor.in_vars[1], node_balance.out_vars[4], f"{name}_dc_negative")
    _connect_signal(vf, resistor.in_vars[0], node_balance.out_vars[3], f"{name}_dc_positive")
    _connect_signal(vf, resistor.in_vars[1], node_balance.out_vars[4], f"{name}_dc_negative")

    # Feed the KCL block with the reactor and individual diode terminal
    # currents. Each diode is solved algebraically with the complete bridge.
    for phase_index in range(3):
        _connect_signal(
            vf,
            node_balance.in_vars[phase_index],
            reactor.out_vars[phase_index + 3],
            f"{name}_reactor_i_{phase_index}",
        )
        _connect_signal(vf, node_balance.in_vars[3 + 2 * phase_index], diodes[2 * phase_index].out_vars[0], f"{name}_upper_i_{phase_index}")
        _connect_signal(vf, node_balance.in_vars[4 + 2 * phase_index], diodes[2 * phase_index + 1].out_vars[1], f"{name}_lower_i_{phase_index}")

    _connect_signal(vf, node_balance.in_vars[9], diodes[0].out_vars[1], f"{name}_dc_pos_i_a")
    _connect_signal(vf, node_balance.in_vars[10], diodes[2].out_vars[1], f"{name}_dc_pos_i_b")
    _connect_signal(vf, node_balance.in_vars[11], diodes[4].out_vars[1], f"{name}_dc_pos_i_c")
    _connect_signal(vf, node_balance.in_vars[12], diodes[1].out_vars[0], f"{name}_dc_neg_i_a")
    _connect_signal(vf, node_balance.in_vars[13], diodes[3].out_vars[0], f"{name}_dc_neg_i_b")
    _connect_signal(vf, node_balance.in_vars[14], diodes[5].out_vars[0], f"{name}_dc_neg_i_c")
    _connect_signal(vf, node_balance.in_vars[15], capacitor.out_vars[0], f"{name}_dc_cap_i_pos")
    _connect_signal(vf, node_balance.in_vars[16], capacitor.out_vars[1], f"{name}_dc_cap_i_neg")
    _connect_signal(vf, node_balance.in_vars[17], resistor.out_vars[0], f"{name}_dc_res_i_pos")
    _connect_signal(vf, node_balance.in_vars[18], resistor.out_vars[1], f"{name}_dc_res_i_neg")

    template.block.in_vars = list(reactor.in_vars[0:3])
    template.block.out_vars = list(reactor.out_vars)
    template.block.children = list([reactor])
    template.block.children.extend(diodes)
    template.block.children.extend([capacitor, resistor, node_balance])
    template.block.external_mapping = dict({
        VarPowerFlowReferenceType.v_A: reactor.in_vars[0],
        VarPowerFlowReferenceType.v_B: reactor.in_vars[1],
        VarPowerFlowReferenceType.v_C: reactor.in_vars[2],
        VarPowerFlowReferenceType.i_A: reactor.out_vars[0],
        VarPowerFlowReferenceType.i_B: reactor.out_vars[1],
        VarPowerFlowReferenceType.i_C: reactor.out_vars[2],
    })
    return template
