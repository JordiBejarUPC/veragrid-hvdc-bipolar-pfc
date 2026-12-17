# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CRANIT cyclic crane load pulse RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var
from VeraGridEngine.enumerations import DeviceType


def build_cranit_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the CRANIT cyclic crane load pulse RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured CRANIT RMS model template.
    """
    label: str = 'CRANIT' if name is None else name
    c: ControlRealization = ControlRealization(vf, label)
    p_in: Var = c.input('P0', Const(0.0))
    t_lag: Var = c.parameter('TLAG', 0.05)
    p_out: Var = c.lag('Pout', p_in, t_lag, 0.05, p_in)
    template: RmsModelTemplate = c.finish((p_out,), 'CRANIT cyclic load pulse RMS model')
    template.tpe = DeviceType.LoadDevice
    return template
