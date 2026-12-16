# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""OLTC1T on-load tap-changing transformer RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var
from VeraGridEngine.enumerations import DeviceType


class Oltc1tParameters:
    """Store all 3 constants from the OLTC1T parameter table."""

    __slots__ = ('td', 'tc', 'tsd')

    def __init__(self, td: float = 10.0, tc: float = 1.0, tsd: float = 2.0) -> None:
        """Store OLTC1T delay, control, and step-delay time constants."""
        self.td: float = td
        self.tc: float = tc
        self.tsd: float = tsd


def build_oltc1t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Oltc1tParameters | None = None,
) -> RmsModelTemplate:
    """Build the OLTC1T on-load tap-changing transformer RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 3-constant OLTC1T parameter container.
    :return: Configured OLTC1T RMS model template.
    """
    label: str = 'OLTC1T' if name is None else name
    selected: Oltc1tParameters = Oltc1tParameters() if parameters is None else parameters
    if min(selected.td, selected.tc, selected.tsd) < 0.0 or not math.isfinite(selected.td):
        raise ValueError('OLTC1T time constants must be nonnegative and finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm: Var = c.input('Vm', Const(1.0))
    td_v: Var = c.parameter('TD', selected.td)
    tc_v: Var = c.parameter('TC', selected.tc)
    _ = c.parameter('TSD', selected.tsd)

    vm_f: Var = c.lag('Vm_filt', vm, td_v, selected.td, vm)
    tap: Var = c.lag('Tap', vm_f, tc_v, selected.tc, vm)

    template: RmsModelTemplate = c.finish((tap,), 'OLTC1T on-load tap-changer RMS model')
    template.tpe = DeviceType.Transformer2WDevice
    return template
