# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SAT2T two-point transformer/reactor saturation auxiliary RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


def build_sat2t_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the SAT2T two-point saturation auxiliary RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured SAT2T RMS model template.
    """
    label: str = 'SAT2T' if name is None else name
    c: ControlRealization = ControlRealization(vf, label)
    vm: Var = c.input('Vm', Const(1.0))
    vknee: Var = c.parameter('VKNEE', 1.1)
    ksat: Var = c.parameter('KSAT', 0.1)
    isat: Expr = ksat * sym.max(vm - vknee, Const(0.0)) ** 2
    out: Var = c.algebraic('Isat', isat, Const(0.0))
    template: RmsModelTemplate = c.finish((out,), 'SAT2T two-point saturation RMS model')
    template.tpe = DeviceType.Transformer2WDevice
    return template
