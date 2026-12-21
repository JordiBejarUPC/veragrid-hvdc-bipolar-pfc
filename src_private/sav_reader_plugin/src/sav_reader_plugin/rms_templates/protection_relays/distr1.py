# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""DISTR1 three-zone mho distance relay RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Distr1Parameters:
    """Store 3-zone mho distance relay reach and timer constants."""

    __slots__ = ('z1', 't1', 'z2', 't2', 'z3', 't3')

    def __init__(
            self,
            z1: float = 0.8,
            t1: float = 0.0,
            z2: float = 1.2,
            t2: float = 0.3,
            z3: float = 2.0,
            t3: float = 0.8,
    ) -> None:
        """Store Zone-1, Zone-2, and Zone-3 impedance reaches and trip delays."""
        self.z1: float = z1
        self.t1: float = t1
        self.z2: float = z2
        self.t2: float = t2
        self.z3: float = z3
        self.t3: float = t3


def build_distr1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Distr1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the DISTR1 three-zone distance relay RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional DISTR1 reach and timer container.
    :return: Configured DISTR1 RMS model template.
    """
    label: str = 'DISTR1' if name is None else name
    selected: Distr1Parameters = Distr1Parameters() if parameters is None else parameters
    if min(selected.z1, selected.t1, selected.z2, selected.t2, selected.z3, selected.t3) < 0.0:
        raise ValueError('DISTR1 reaches and timers must be nonnegative')
    elif not math.isfinite(selected.z1 + selected.z2 + selected.z3):
        raise ValueError('DISTR1 reaches must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm: Var = c.input('Vm', Const(1.0))
    im: Var = c.input('Im', Const(0.5))

    z1_v: Var = c.parameter('Z1', selected.z1)
    t1_v: Var = c.parameter('T1', selected.t1)
    z2_v: Var = c.parameter('Z2', selected.z2)
    t2_v: Var = c.parameter('T2', selected.t2)
    z3_v: Var = c.parameter('Z3', selected.z3)
    t3_v: Var = c.parameter('T3', selected.t3)

    z_app: Expr = vm / sym.max(im, Const(1e-4))
    z1_pick: Var = c.lag('Z1_timer', sym.heaviside(z1_v - z_app), t1_v, selected.t1, Const(0.0))
    z2_pick: Var = c.lag('Z2_timer', sym.heaviside(z2_v - z_app), t2_v, selected.t2, Const(0.0))
    z3_pick: Var = c.lag('Z3_timer', sym.heaviside(z3_v - z_app), t3_v, selected.t3, Const(0.0))
    trip: Var = c.algebraic('Trip', sym.heaviside(sym.max(z1_pick, sym.max(z2_pick, z3_pick)) - Const(0.5)), Const(0.0))

    template: RmsModelTemplate = c.finish((trip,), 'DISTR1 three-zone distance relay RMS model')
    template.tpe = DeviceType.LineDevice
    return template
