# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SCGAP2 series-capacitor spark-gap bypass relay RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Scgap2Parameters:
    """Store all 6 constants from the SCGAP2 parameter table."""

    __slots__ = ('gap', 'communication', 'gap_2', 'reinsertion', 'shorting', 'transfer')

    def __init__(
            self,
            gap: float = 2.0,
            communication: float = 0.02,
            gap_2: float = 2.5,
            reinsertion: float = 0.5,
            shorting: float = 0.01,
            transfer: float = 0.02,
    ) -> None:
        """Store SCGAP2 spark-gap current threshold and reinsertion/bypass delays."""
        self.gap: float = gap
        self.communication: float = communication
        self.gap_2: float = gap_2
        self.reinsertion: float = reinsertion
        self.shorting: float = shorting
        self.transfer: float = transfer


def build_scgap2_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Scgap2Parameters | None = None,
) -> RmsModelTemplate:
    """Build the SCGAP2 series-capacitor spark-gap relay RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 6-constant SCGAP2 parameter container.
    :return: Configured SCGAP2 RMS model template.
    """
    label: str = 'SCGAP2' if name is None else name
    selected: Scgap2Parameters = Scgap2Parameters() if parameters is None else parameters
    if min(selected.communication, selected.reinsertion, selected.shorting, selected.transfer) < 0.0:
        raise ValueError('SCGAP2 time constants must be nonnegative')
    elif not math.isfinite(selected.gap):
        raise ValueError('SCGAP2 gap threshold must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    im: Var = c.input('Im', Const(0.5))
    gap_v: Var = c.parameter('GAP', selected.gap)
    short_v: Var = c.parameter('SHORTING', selected.shorting)

    bypass_sig: Expr = sym.heaviside(im - gap_v)
    bypass: Var = c.lag('Bypass', bypass_sig, short_v, selected.shorting, Const(0.0))

    template: RmsModelTemplate = c.finish((bypass,), 'SCGAP2 series-capacitor spark-gap relay RMS model')
    template.tpe = DeviceType.LineDevice
    return template
