# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""VPERHZU1 volts-per-hertz overexcitation protection relay RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Vperhzu1Parameters:
    """Store volts-per-hertz threshold and trip delay for VPERHZU1."""

    __slots__ = ('vhz_max', 't_meas', 't_trip')

    def __init__(
            self,
            vhz_max: float = 1.18,
            t_meas: float = 0.02,
            t_trip: float = 2.0,
    ) -> None:
        """Store VPERHZU1 V/Hz pickup threshold, filter lag, and trip delay."""
        self.vhz_max: float = vhz_max
        self.t_meas: float = t_meas
        self.t_trip: float = t_trip


def build_vperhzu1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Vperhzu1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the VPERHZU1 volts-per-hertz protection relay RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional VPERHZU1 parameter container.
    :return: Configured VPERHZU1 RMS model template.
    """
    label: str = 'VPERHZU1' if name is None else name
    selected: Vperhzu1Parameters = Vperhzu1Parameters() if parameters is None else parameters
    if selected.vhz_max <= 0.0 or min(selected.t_meas, selected.t_trip) < 0.0 or not math.isfinite(selected.vhz_max):
        raise ValueError('VPERHZU1 requires positive VHZ_MAX and nonnegative times')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm: Var = c.input('Vm', Const(1.0))
    freq: Var = c.input('Freq', Const(1.0))

    vmax_v: Var = c.parameter('VHZ_MAX', selected.vhz_max)
    tmeas_v: Var = c.parameter('TMEAS', selected.t_meas)
    ttrip_v: Var = c.parameter('TTRIP', selected.t_trip)

    vhz_raw: Expr = vm / sym.max(freq, Const(0.1))
    vhz_f: Var = c.lag('Vhz_f', vhz_raw, tmeas_v, selected.t_meas, Const(1.0))
    timer: Var = c.lag('TripTimer', sym.heaviside(vhz_f - vmax_v), ttrip_v, selected.t_trip, Const(0.0))
    trip: Var = c.algebraic('Trip', sym.heaviside(timer - Const(0.5)), Const(0.0))

    template: RmsModelTemplate = c.finish((trip,), 'VPERHZU1 volts-per-hertz relay RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
