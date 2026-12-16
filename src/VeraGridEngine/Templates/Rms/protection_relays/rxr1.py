# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""RXR1 impedance mho/blinder relay RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Rxr1Parameters:
    """Store core polygon vertex constants from the RXR1 parameter table."""

    __slots__ = ('r1', 'x1', 'r2', 'x2', 't_delay')

    def __init__(
            self,
            r1: float = 1.0,
            x1: float = 1.0,
            r2: float = -1.0,
            x2: float = -1.0,
            t_delay: float = 0.05,
    ) -> None:
        """Store RXR1 R-X bounding box and trip delay."""
        self.r1: float = r1
        self.x1: float = x1
        self.r2: float = r2
        self.x2: float = x2
        self.t_delay: float = t_delay


def build_rxr1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Rxr1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the RXR1 impedance relay RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional RXR1 parameter container.
    :return: Configured RXR1 RMS model template.
    """
    label: str = 'RXR1' if name is None else name
    selected: Rxr1Parameters = Rxr1Parameters() if parameters is None else parameters
    if selected.t_delay < 0.0:
        raise ValueError('RXR1 delay must be nonnegative')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    r_app: Var = c.input('Rapp', Const(1.0))
    x_app: Var = c.input('Xapp', Const(0.5))

    r1_v: Var = c.parameter('R1', selected.r1)
    x1_v: Var = c.parameter('X1', selected.x1)
    r2_v: Var = c.parameter('R2', selected.r2)
    x2_v: Var = c.parameter('X2', selected.x2)
    td_v: Var = c.parameter('TDELAY', selected.t_delay)

    in_box: Expr = (
        sym.heaviside(r1_v - r_app) * sym.heaviside(r_app - r2_v)
        * sym.heaviside(x1_v - x_app) * sym.heaviside(x_app - x2_v)
    )
    timer: Var = c.lag('TripTimer', in_box, td_v, selected.t_delay, Const(0.0))
    trip: Var = c.algebraic('Trip', sym.heaviside(timer - Const(0.5)), Const(0.0))

    template: RmsModelTemplate = c.finish((trip,), 'RXR1 impedance relay RMS model')
    template.tpe = DeviceType.LineDevice
    return template
