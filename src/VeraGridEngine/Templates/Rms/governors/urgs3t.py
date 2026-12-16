# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""URGS3T gas turbine-governor RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Urgs3tParameters:
    """Store core constants from the URGS3T gas turbine-governor parameter table."""

    __slots__ = (
        'r', 't1', 't2', 't3', 'lmax', 'kt', 'vmax', 'vmin', 'dturb',
        'fidle', 'rmax', 'linc', 'ka', 't4', 't5', 'mwcap',
    )

    def __init__(
            self,
            r: float = 0.04,
            t1: float = 10.0,
            t2: float = 0.1,
            t3: float = 2.0,
            lmax: float = 1.0,
            kt: float = 2.0,
            vmax: float = 1.0,
            vmin: float = 0.0,
            dturb: float = 0.0,
            fidle: float = 0.2,
            rmax: float = 1.0,
            linc: float = 1.0,
            ka: float = 0.0,
            t4: float = 0.5,
            t5: float = 2.0,
            mwcap: float = 100.0,
    ) -> None:
        """Store URGS3T droop, governor lag, fuel/turbine dynamics, and temperature limit."""
        self.r: float = r
        self.t1: float = t1
        self.t2: float = t2
        self.t3: float = t3
        self.lmax: float = lmax
        self.kt: float = kt
        self.vmax: float = vmax
        self.vmin: float = vmin
        self.dturb: float = dturb
        self.fidle: float = fidle
        self.rmax: float = rmax
        self.linc: float = linc
        self.ka: float = ka
        self.t4: float = t4
        self.t5: float = t5
        self.mwcap: float = mwcap


def build_urgs3t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Urgs3tParameters | None = None,
) -> RmsModelTemplate:
    """Build the URGS3T gas turbine-governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional URGS3T parameter container.
    :return: Configured URGS3T RMS model template.
    """
    label: str = 'URGS3T' if name is None else name
    selected: Urgs3tParameters = Urgs3tParameters() if parameters is None else parameters
    if min(selected.t1, selected.t2, selected.t3, selected.t4, selected.t5) < 0.0:
        raise ValueError('URGS3T time constants must be nonnegative')
    elif selected.vmin >= selected.vmax:
        raise ValueError('URGS3T requires VMIN < VMAX')
    elif selected.r == 0.0 or not math.isfinite(selected.r):
        raise ValueError('URGS3T requires nonzero finite droop R')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    omega: Var = c.input('omega', Const(1.0))
    tm0: Var = c.input('Tm0', Const(0.5))

    r_v: Var = c.parameter('R', selected.r)
    t1_v: Var = c.parameter('T1', selected.t1)
    t2_v: Var = c.parameter('T2', selected.t2)
    t3_v: Var = c.parameter('T3', selected.t3)
    lmax_v: Var = c.parameter('LMAX', selected.lmax)
    kt_v: Var = c.parameter('KT', selected.kt)
    vmax_v: Var = c.parameter('VMAX', selected.vmax)
    vmin_v: Var = c.parameter('VMIN', selected.vmin)
    dturb_v: Var = c.parameter('DTURB', selected.dturb)
    _ = (t1_v, kt_v, lmax_v)

    pref: Var = vf.add_var('Pref_' + label)
    c.block.event_dict[pref] = vf.add_const(value=None)
    c.block.init_eqs[pref] = tm0

    gov_cmd: Expr = sym.hard_sat(pref - (omega - Const(1.0)) / r_v, vmin_v, vmax_v)
    fuel: Var = c.lag('Fuel', gov_cmd, t2_v, selected.t2, tm0)
    turb: Var = c.lag('Turbine', fuel, t3_v, selected.t3, tm0)
    tm: Var = c.algebraic('Tm', turb - dturb_v * (omega - Const(1.0)), tm0)

    template: RmsModelTemplate = c.finish((tm,), 'URGS3T gas turbine-governor RMS model')
    template.tpe = DeviceType.GovernorDevice
    return template
