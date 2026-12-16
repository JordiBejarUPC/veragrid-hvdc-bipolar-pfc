# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SLLP1 line-loss and directional power relay RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Sllp1Parameters:
    """Store core constants from the SLLP1 14-CON parameter table."""

    __slots__ = ('t1', 't2', 't3', 't4', 'r1', 'x1', 'threshold')

    def __init__(
            self,
            t1: float = 0.05,
            t2: float = 0.1,
            t3: float = 0.2,
            t4: float = 0.5,
            r1: float = 0.5,
            x1: float = 1.0,
            threshold: float = 0.8,
    ) -> None:
        """Store SLLP1 timers, impedance reach, and threshold."""
        self.t1: float = t1
        self.t2: float = t2
        self.t3: float = t3
        self.t4: float = t4
        self.r1: float = r1
        self.x1: float = x1
        self.threshold: float = threshold


def build_sllp1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Sllp1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the SLLP1 line protection relay RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional SLLP1 parameter container.
    :return: Configured SLLP1 RMS model template.
    """
    label: str = 'SLLP1' if name is None else name
    selected: Sllp1Parameters = Sllp1Parameters() if parameters is None else parameters
    if min(selected.t1, selected.t2, selected.t3, selected.t4) < 0.0:
        raise ValueError('SLLP1 timers must be nonnegative')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm: Var = c.input('Vm', Const(1.0))
    im: Var = c.input('Im', Const(0.5))

    t1_v: Var = c.parameter('T1', selected.t1)
    r1_v: Var = c.parameter('R1', selected.r1)
    x1_v: Var = c.parameter('X1', selected.x1)
    z_reach: Expr = sym.sqrt(r1_v * r1_v + x1_v * x1_v)
    z_app: Expr = vm / sym.max(im, Const(1e-4))
    timer: Var = c.lag('TripTimer', sym.heaviside(z_reach - z_app), t1_v, selected.t1, Const(0.0))
    trip: Var = c.algebraic('Trip', sym.heaviside(timer - Const(0.5)), Const(0.0))

    template: RmsModelTemplate = c.finish((trip,), 'SLLP1 line protection relay RMS model')
    template.tpe = DeviceType.LineDevice
    return template
