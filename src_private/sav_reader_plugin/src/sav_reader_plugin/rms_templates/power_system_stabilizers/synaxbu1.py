# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SYNAXBU1 auxiliary stabilizing signal RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Synaxbu1Parameters:
    """Store all 4 constants from the SYNAXBU1 parameter table."""

    __slots__ = ('tw1', 'kw1', 'wmax', 'wmin')

    def __init__(
            self,
            tw1: float = 0.05,
            kw1: float = 1.0,
            wmax: float = 0.1,
            wmin: float = -0.1,
    ) -> None:
        """Store SYNAXBU1 measurement filter, gain, and limit settings.

        :param tw1: Measurement filter time constant in seconds.
        :param kw1: Stabilizing gain in per unit on machine base.
        :param wmax: Upper output limit in per unit.
        :param wmin: Lower output limit in per unit.
        """
        self.tw1: float = tw1
        self.kw1: float = kw1
        self.wmax: float = wmax
        self.wmin: float = wmin


def build_synaxbu1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Synaxbu1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the SYNAXBU1 auxiliary stabilizing signal RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 4-constant SYNAXBU1 parameter container.
    :return: Configured SYNAXBU1 RMS model template.
    """
    label: str = 'SYNAXBU1' if name is None else name
    selected: Synaxbu1Parameters = Synaxbu1Parameters() if parameters is None else parameters
    if selected.tw1 < 0.0 or not math.isfinite(selected.tw1):
        raise ValueError('SYNAXBU1 requires nonnegative finite TW1')
    elif selected.kw1 == 0.0 or not math.isfinite(selected.kw1):
        raise ValueError('SYNAXBU1 requires nonzero finite KW1')
    elif selected.wmin >= selected.wmax:
        raise ValueError('SYNAXBU1 requires WMIN < WMAX')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    sig_in: Var = c.input('SignalIn', Const(0.0))

    tw1_v: Var = c.parameter('TW1', selected.tw1)
    kw1_v: Var = c.parameter('KW1', selected.kw1)
    wmax_v: Var = c.parameter('WMAX', selected.wmax)
    wmin_v: Var = c.parameter('WMIN', selected.wmin)

    filtered: Var = c.lag('Filter', sig_in, tw1_v, selected.tw1, Const(0.0))
    w_out: Expr = sym.hard_sat(kw1_v * filtered, wmin_v, wmax_v)
    vothsg: Var = c.algebraic('Vothsg', w_out, Const(0.0))

    template: RmsModelTemplate = c.finish((vothsg,), 'SYNAXBU1 auxiliary stabilizing signal RMS model')
    template.tpe = DeviceType.StabilizerDevice
    return template
