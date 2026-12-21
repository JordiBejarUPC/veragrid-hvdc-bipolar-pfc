# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""OLPS1T on-load phase-shifting transformer RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var
from VeraGridEngine.enumerations import DeviceType


class Olps1tParameters:
    """Store all 3 constants from the OLPS1T parameter table."""

    __slots__ = ('td', 'tc', 'tsd')

    def __init__(self, td: float = 10.0, tc: float = 1.0, tsd: float = 2.0) -> None:
        """Store OLPS1T delay, control, and step-delay time constants."""
        self.td: float = td
        self.tc: float = tc
        self.tsd: float = tsd


def build_olps1t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Olps1tParameters | None = None,
) -> RmsModelTemplate:
    """Build the OLPS1T on-load phase-shifting transformer RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 3-constant OLPS1T parameter container.
    :return: Configured OLPS1T RMS model template.
    """
    label: str = 'OLPS1T' if name is None else name
    selected: Olps1tParameters = Olps1tParameters() if parameters is None else parameters
    if min(selected.td, selected.tc, selected.tsd) < 0.0 or not math.isfinite(selected.td):
        raise ValueError('OLPS1T time constants must be nonnegative and finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    p_flow: Var = c.input('Pflow', Const(0.0))
    td_v: Var = c.parameter('TD', selected.td)
    tc_v: Var = c.parameter('TC', selected.tc)
    _ = c.parameter('TSD', selected.tsd)

    p_f: Var = c.lag('P_filt', p_flow, td_v, selected.td, p_flow)
    theta: Var = c.lag('Theta', p_f, tc_v, selected.tc, p_flow)

    template: RmsModelTemplate = c.finish((theta,), 'OLPS1T on-load phase-shifter RMS model')
    template.tpe = DeviceType.Transformer2WDevice
    return template
