# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Equation-backed CGMES SynchronousMachineSimplified template."""

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Templates.Rms.CGMES.synchronous_machine_simplified import (
    build_cgmes_synchronous_machine_simplified,
)


def build_synchronous_machine_simplified_template(
        vfactory: VarFactory,
        name: str | None = None,
) -> RmsModelTemplate:
    """Build CGMES simplified-machine equations and keep RDF parameter events.

    :param vfactory: Factory used to allocate the equation and parameter symbols.
    :param name: Optional unique runtime model name.
    :return: Complete fixed-internal-voltage synchronous-machine model.
    """
    template_name: str = 'SynchronousMachineSimplified' if name is None else name
    template: RmsModelTemplate = build_cgmes_synchronous_machine_simplified(
        vfactory=vfactory,
        name=template_name,
    )
    parameter_block: Block = Block(name=f'{template_name}_CGMES_parameters')
    for parameter_name in (
            'enabled', 'damping', 'inertia', 'saturationFactor',
            'saturationFactor120', 'statorLeakageReactance', 'statorResistance',
    ):
        variable_name: str = f'SynchronousMachineSimplified.{parameter_name}_{template_name}'
        parameter_variable: Var = vfactory.add_var(variable_name)
        parameter_block.event_dict[parameter_variable] = vfactory.add_const(
            value=None,
            name=variable_name,
        )
    template.block.children.insert(0, parameter_block)
    template.comment = 'CGMES SynchronousMachineSimplified equations and RDF parameters.'
    return template
