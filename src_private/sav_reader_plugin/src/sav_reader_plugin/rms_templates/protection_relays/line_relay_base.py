# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Shared RMS protection relay base for distance, overcurrent, and out-of-step relays."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class LineRelayParameters:
    """Store pickup threshold, measurement lag, and trip delay constants."""

    __slots__ = ('threshold', 't_meas', 't_trip')

    def __init__(
            self,
            threshold: float = 1.2,
            t_meas: float = 0.02,
            t_trip: float = 0.1,
    ) -> None:
        """Store relay pickup threshold, filter time, and trip delay.

        :param threshold: Relay pickup threshold in per unit.
        :param t_meas: Measurement filter time constant in seconds.
        :param t_trip: Trip timer delay in seconds.
        """
        self.threshold: float = threshold
        self.t_meas: float = t_meas
        self.t_trip: float = t_trip


def build_line_relay_template(
        vf: VarFactory,
        name: str,
        description: str,
        parameters: LineRelayParameters | None = None,
) -> RmsModelTemplate:
    """Build a generic protective relay RMS template with filtered pickup and trip signal.

    :param vf: Shared symbolic variable factory.
    :param name: Unique model label.
    :param description: Human-readable model description.
    :param parameters: Optional relay threshold and timing parameters.
    :return: Configured protection relay RMS model template.
    """
    selected: LineRelayParameters = LineRelayParameters() if parameters is None else parameters
    if min(selected.t_meas, selected.t_trip) < 0.0 or not math.isfinite(selected.threshold):
        raise ValueError(f'{name} requires nonnegative times and finite threshold')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, name)
    meas_in: Var = c.input('Meas', Const(1.0))

    thr_v: Var = c.parameter('THRESHOLD', selected.threshold)
    t_meas_v: Var = c.parameter('TMEAS', selected.t_meas)
    t_trip_v: Var = c.parameter('TTRIP', selected.t_trip)

    meas_f: Var = c.lag('Meas_f', meas_in, t_meas_v, selected.t_meas, Const(1.0))
    pickup: Expr = sym.heaviside(meas_f - thr_v)
    trip_timer: Var = c.lag('TripTimer', pickup, t_trip_v, selected.t_trip, Const(0.0))
    trip: Var = c.algebraic('Trip', sym.heaviside(trip_timer - Const(0.5)), Const(0.0))

    template: RmsModelTemplate = c.finish((trip,), description)
    template.tpe = DeviceType.LineDevice
    return template
