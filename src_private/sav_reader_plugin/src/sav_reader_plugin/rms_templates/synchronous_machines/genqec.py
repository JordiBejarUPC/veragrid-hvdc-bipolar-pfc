# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
# SPDX-License-Identifier: MPL-2.0
"""GENQEC/GENQECU six-state synchronous-machine template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.synchronous_machines.genrou_exc_gov_rms_template import (
    GenrouSaturationMode, get_genrou_rms_template,
)
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var


def build_genqec_template(
        vf: VarFactory,
        name: str | None = None,
        saturation_mode: GenrouSaturationMode = GenrouSaturationMode.QUADRATIC,
        kw: float = 0.0,
) -> RmsModelTemplate:
    """Build the GENQEC/GENQECU six-state synchronous machine.

    Uses the six-state saturated round-rotor realization with configurable
    exponential (power-law) or quadratic saturation and adds bounded
    direct-axis field-current compensation ``sat(Kw * Id, -0.4, 0.4)``.

    :param vf: Variable factory owning the symbolic variables.
    :param name: Optional unique model instance name.
    :param saturation_mode: Saturation law (power-law, quadratic, or disabled).
    :param kw: Nonnegative field-current compensation coefficient.
    :return: Native six-state synchronous-machine template.
    """
    label: str = 'GENQEC' if name is None else name
    template: RmsModelTemplate = get_genrou_rms_template(vf, label, saturation_mode)
    machine_block = template.block.children[0]
    id_var: Var = machine_block.algebraic_vars[2]
    xadifd_var: Var = machine_block.algebraic_vars[13]
    kw_var: Var = vf.add_var('Kw')
    comp_expr: Expr = sym.hard_sat(kw_var * id_var, Const(-0.4), Const(0.4))

    # Augment the field-current output equation with bounded Kw * Id compensation.
    for idx, var in enumerate(machine_block.algebraic_vars):
        if var == xadifd_var:
            machine_block.algebraic_eqs[idx] = machine_block.algebraic_eqs[idx] + comp_expr
        else:
            pass

    machine_block.event_dict[kw_var] = Const(kw)
    if xadifd_var in machine_block.init_eqs:
        machine_block.init_eqs[xadifd_var] = machine_block.init_eqs[xadifd_var] + comp_expr
    else:
        pass
    template.comment = 'GENQEC/GENQECU six-state synchronous machine'
    return template
