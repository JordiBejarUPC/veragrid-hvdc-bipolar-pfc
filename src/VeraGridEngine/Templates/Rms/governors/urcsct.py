# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""URCSCT cross-compound steam turbine power transfer RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
from VeraGridEngine.enumerations import DeviceType


class UrcsctParameters:
    """Store all 7 constants from the URCSCT parameter table."""

    __slots__ = ('st', 'pouta', 'stout', 'poutb', 'stout_2', 'pout', 'stout_3')

    def __init__(
            self,
            st: float = 0.2,
            pouta: float = 0.5,
            stout: float = 0.1,
            poutb: float = 0.5,
            stout_2: float = 0.1,
            pout: float = 1.0,
            stout_3: float = 0.1,
    ) -> None:
        """Store URCSCT steam transfer and split time constants."""
        self.st: float = st
        self.pouta: float = pouta
        self.stout: float = stout
        self.poutb: float = poutb
        self.stout_2: float = stout_2
        self.pout: float = pout
        self.stout_3: float = stout_3


def build_urcsct_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: UrcsctParameters | None = None,
) -> RmsModelTemplate:
    """Build the URCSCT cross-compound steam turbine RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 7-constant URCSCT parameter container.
    :return: Configured URCSCT RMS model template.
    """
    label: str = 'URCSCT' if name is None else name
    selected: UrcsctParameters = UrcsctParameters() if parameters is None else parameters
    if min(selected.st, selected.stout, selected.stout_2, selected.stout_3) < 0.0:
        raise ValueError('URCSCT time constants must be nonnegative')
    elif not math.isfinite(selected.pouta + selected.poutb + selected.pout):
        raise ValueError('URCSCT parameters must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    tm0: Var = c.input('Tm0', Const(0.5))
    cmd_in: Var = c.input('Cmd', Const(0.5))

    st_v: Var = c.parameter('ST', selected.st)
    pouta_v: Var = c.parameter('POUTA', selected.pouta)
    stout_v: Var = c.parameter('STOUT', selected.stout)
    poutb_v: Var = c.parameter('POUTB', selected.poutb)
    stout2_v: Var = c.parameter('STOUT_2', selected.stout_2)
    _ = (pouta_v, stout_v, poutb_v, stout2_v)

    tm: Var = c.lag('Tm_lag', cmd_in, st_v, selected.st, tm0)

    template: RmsModelTemplate = c.finish((tm,), 'URCSCT cross-compound steam turbine RMS model')
    template.tpe = DeviceType.GovernorDevice
    return template
