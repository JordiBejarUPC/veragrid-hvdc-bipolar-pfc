# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Pi-line wrapper with sample-domain damping restricted to Nyquist modes."""

from VeraGridEngine.Devices.Dynamic.emt_template import EmtModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Emt.line.pi_line_emt_template import get_pi_line_emt_template
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Utils.procedural_logic import sampled_value
from VeraGridEngine.enumerations import VarPowerFlowReferenceType


def get_nyquist_damped_pi_line_emt_template(
        vf: VarFactory,
        damping_conductance: float,
        name: str = "Nyquist_damped_pi_line",
) -> EmtModelTemplate:
    """Build a zero-shunt three-phase pi line with second-difference damping.

    The physical line equations remain those of the standard EMT template.
    An additional terminal current proportional to
    ``v[n] - 2*v[n-1] + v[n-2]`` damps only the alternating trapezoidal mode.
    Its fundamental-frequency admittance is second order in the 10 us sample
    angle, unlike a resistive numerical shunt that consumes steady-state power.

    :param vf: Variable factory shared by the benchmark circuit.
    :param damping_conductance: Sample-domain damping gain in pu.
    :param name: Stable symbolic model name.
    :return: Pi-line template with high-frequency terminal damping.
    """
    template: EmtModelTemplate = get_pi_line_emt_template(
        vf=vf,
        name=name,
        numerical_damping_conductance=0.0,
    )
    line_block: Block = template.block.children[0]
    damping_gain: Var = vf.add_var(name=f"nyquist_damping_gain_{name}")
    line_block.event_dict[damping_gain] = vf.add_const(damping_conductance)

    from_voltage_keys: list[VarPowerFlowReferenceType] = list([
        VarPowerFlowReferenceType.vf_A,
        VarPowerFlowReferenceType.vf_B,
        VarPowerFlowReferenceType.vf_C,
    ])
    to_voltage_keys: list[VarPowerFlowReferenceType] = list([
        VarPowerFlowReferenceType.vt_A,
        VarPowerFlowReferenceType.vt_B,
        VarPowerFlowReferenceType.vt_C,
    ])
    phase_names: list[str] = list(["A", "B", "C"])

    phase_index: int
    for phase_index in range(3):
        from_voltage: Var | None = line_block.external_mapping[from_voltage_keys[phase_index]]
        to_voltage: Var | None = line_block.external_mapping[to_voltage_keys[phase_index]]
        if from_voltage is not None and to_voltage is not None:
            phase_name: str = phase_names[phase_index]
            from_previous: Var = vf.add_var(name=f"vf_previous_{phase_name}_{name}")
            from_previous_2: Var = vf.add_var(name=f"vf_previous_2_{phase_name}_{name}")
            to_previous: Var = vf.add_var(name=f"vt_previous_{phase_name}_{name}")
            to_previous_2: Var = vf.add_var(name=f"vt_previous_2_{phase_name}_{name}")

            # The generic three-phase line places its terminal current equations
            # after six zero-capacitance charge equations, ordered from/to.
            from_equation_index: int = 6 + 2 * phase_index
            to_equation_index: int = from_equation_index + 1
            from_damping_current: sym.Expr = damping_gain * (
                from_voltage - 2.0 * from_previous + from_previous_2
            )
            to_damping_current: sym.Expr = damping_gain * (
                to_voltage - 2.0 * to_previous + to_previous_2
            )
            line_block.algebraic_eqs[from_equation_index] = (
                line_block.algebraic_eqs[from_equation_index] - from_damping_current
            )
            line_block.algebraic_eqs[to_equation_index] = (
                line_block.algebraic_eqs[to_equation_index] - to_damping_current
            )

            # Equal history samples make the damping current exactly zero at
            # initialization for both dead and energized steady-state networks.
            line_block.mode_dict[from_previous] = from_voltage
            line_block.mode_dict[from_previous_2] = from_voltage
            line_block.mode_dict[to_previous] = to_voltage
            line_block.mode_dict[to_previous_2] = to_voltage
            line_block.procedural_logic.extend(list([
                sampled_value(
                    output=from_previous_2,
                    source=from_previous,
                    name=f"sample_vf_previous_{phase_name}_{name}",
                ),
                sampled_value(
                    output=from_previous,
                    source=from_voltage,
                    name=f"sample_vf_{phase_name}_{name}",
                ),
                sampled_value(
                    output=to_previous_2,
                    source=to_previous,
                    name=f"sample_vt_previous_{phase_name}_{name}",
                ),
                sampled_value(
                    output=to_previous,
                    source=to_voltage,
                    name=f"sample_vt_{phase_name}_{name}",
                ),
            ]))
        else:
            pass

    return template
