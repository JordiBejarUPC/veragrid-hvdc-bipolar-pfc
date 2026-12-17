# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""TIOCR1 time-inverse overcurrent relay RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Tiocr1Parameters:
    """Store pickup current, time dial, and curve constants for TIOCR1."""

    __slots__ = ('i_pickup', 't_dial', 't_reset')

    def __init__(
            self,
            i_pickup: float = 1.5,
            t_dial: float = 0.5,
            t_reset: float = 0.1,
    ) -> None:
        """Store TIOCR1 overcurrent pickup threshold and time-dial settings."""
        self.i_pickup: float = i_pickup
        self.t_dial: float = t_dial
        self.t_reset: float = t_reset


def build_tiocr1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Tiocr1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the TIOCR1 time-inverse overcurrent relay RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional TIOCR1 parameter container.
    :return: Configured TIOCR1 RMS model template.
    """
    label: str = 'TIOCR1' if name is None else name
    selected: Tiocr1Parameters = Tiocr1Parameters() if parameters is None else parameters
    if selected.i_pickup <= 0.0 or selected.t_dial <= 0.0 or not math.isfinite(selected.t_reset):
        raise ValueError('TIOCR1 requires positive IPICKUP and TDIAL')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    im: Var = c.input('Im', Const(0.5))

    ip_v: Var = c.parameter('IPICKUP', selected.i_pickup)
    td_v: Var = c.parameter('TDIAL', selected.t_dial)

    # Inverse-time integrator: accumulates when Im > IPICKUP.
    excess: Expr = sym.max(im / ip_v - Const(1.0), Const(0.0))
    timer: Var = vf.add_var('Timer_' + label)
    c.differential(timer, excess / td_v - Const(0.1) * sym.heaviside(ip_v - im) * timer, Const(0.0), Const(0.0), Const(2.0))
    trip: Var = c.algebraic('Trip', sym.heaviside(timer - Const(1.0)), Const(0.0))

    template: RmsModelTemplate = c.finish((trip,), 'TIOCR1 time-inverse overcurrent relay RMS model')
    template.tpe = DeviceType.LineDevice
    return template
