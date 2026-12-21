# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""DPDTR1 rate-of-change-of-power trip relay RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Dpdtr1Parameters:
    """Store all 5 constants from the DPDTR1 parameter table."""

    __slots__ = ('breaker', 'delay', 'derivative', 'power', 'filter_t')

    def __init__(
            self,
            breaker: float = 0.05,
            delay: float = 0.1,
            derivative: float = 1.0,
            power: float = 0.5,
            filter_t: float = 0.05,
    ) -> None:
        """Store DPDTR1 breaker, trip delay, dP/dt threshold, power threshold, and filter lag."""
        self.breaker: float = breaker
        self.delay: float = delay
        self.derivative: float = derivative
        self.power: float = power
        self.filter_t: float = filter_t


def build_dpdtr1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Dpdtr1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the DPDTR1 rate-of-change-of-power relay RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 5-constant DPDTR1 parameter container.
    :return: Configured DPDTR1 RMS model template.
    """
    label: str = 'DPDTR1' if name is None else name
    selected: Dpdtr1Parameters = Dpdtr1Parameters() if parameters is None else parameters
    if min(selected.breaker, selected.delay, selected.filter_t) < 0.0 or not math.isfinite(selected.derivative):
        raise ValueError('DPDTR1 times must be nonnegative and thresholds finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    p_in: Var = c.input('Pflow', Const(0.0))
    delay_v: Var = c.parameter('DELAY', selected.delay)
    deriv_v: Var = c.parameter('DERIVATIVE', selected.derivative)
    power_v: Var = c.parameter('POWER', selected.power)
    filt_v: Var = c.parameter('FILTER', selected.filter_t)

    dp_dt: Var = c.washout('dPdt', p_in, filt_v, selected.filter_t, Const(1.0), p_in)
    pickup: Expr = sym.heaviside(dp_dt - deriv_v) * sym.heaviside(p_in - power_v)
    timer: Var = c.lag('TripTimer', pickup, delay_v, selected.delay, Const(0.0))
    trip: Var = c.algebraic('Trip', sym.heaviside(timer - Const(0.5)), Const(0.0))

    template: RmsModelTemplate = c.finish((trip,), 'DPDTR1 rate-of-change-of-power relay RMS model')
    template.tpe = DeviceType.LineDevice
    return template
