# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""LOEXR1T generator loss-of-excitation mho relay RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Loexr1tParameters:
    """Store mho circle offset, diameter, and trip delay for LOEXR1T."""

    __slots__ = ('z_offset', 'z_diam', 't_delay')

    def __init__(
            self,
            z_offset: float = 0.15,
            z_diam: float = 1.5,
            t_delay: float = 0.5,
    ) -> None:
        """Store LOEXR1T negative-X mho circle parameters and trip delay."""
        self.z_offset: float = z_offset
        self.z_diam: float = z_diam
        self.t_delay: float = t_delay


def build_loexr1t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Loexr1tParameters | None = None,
) -> RmsModelTemplate:
    """Build the LOEXR1T loss-of-excitation mho relay RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional LOEXR1T parameter container.
    :return: Configured LOEXR1T RMS model template.
    """
    label: str = 'LOEXR1T' if name is None else name
    selected: Loexr1tParameters = Loexr1tParameters() if parameters is None else parameters
    if selected.z_diam <= 0.0 or selected.t_delay < 0.0 or not math.isfinite(selected.z_offset):
        raise ValueError('LOEXR1T requires positive ZDIAM and nonnegative TDELAY')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    r_app: Var = c.input('Rapp', Const(1.0))
    x_app: Var = c.input('Xapp', Const(0.5))

    zoff_v: Var = c.parameter('ZOFFSET', selected.z_offset)
    zdiam_v: Var = c.parameter('ZDIAM', selected.z_diam)
    tdel_v: Var = c.parameter('TDELAY', selected.t_delay)

    x_center: Expr = -(zoff_v + Const(0.5) * zdiam_v)
    dist_sq: Expr = r_app * r_app + (x_app - x_center) * (x_app - x_center)
    radius_sq: Expr = Const(0.25) * zdiam_v * zdiam_v
    in_circle: Expr = sym.heaviside(radius_sq - dist_sq)
    timer: Var = c.lag('TripTimer', in_circle, tdel_v, selected.t_delay, Const(0.0))
    trip: Var = c.algebraic('Trip', sym.heaviside(timer - Const(0.5)), Const(0.0))

    template: RmsModelTemplate = c.finish((trip,), 'LOEXR1T loss-of-excitation mho relay RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
