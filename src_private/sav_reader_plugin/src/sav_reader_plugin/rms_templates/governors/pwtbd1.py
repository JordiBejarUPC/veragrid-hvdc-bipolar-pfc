# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""PWTBD1 twin-spool gas turbine governor RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Pwtbd1Parameters:
    """Store core constants from the PWTBD1 gas turbine governor parameter table."""

    __slots__ = (
        'trate', 'k', 'ki', 'vrmax', 'vrmin', 'tv', 'lo', 'lc',
        'vmax', 'vmin', 'tb1', 'tb2', 'tf', 'teng',
    )

    def __init__(
            self,
            trate: float = 100.0,
            k: float = 20.0,
            ki: float = 0.0,
            vrmax: float = 1.0,
            vrmin: float = 0.0,
            tv: float = 0.05,
            lo: float = 0.5,
            lc: float = -0.5,
            vmax: float = 1.0,
            vmin: float = 0.0,
            tb1: float = 0.1,
            tb2: float = 0.2,
            tf: float = 0.1,
            teng: float = 0.3,
    ) -> None:
        """Store PWTBD1 droop, PI, fuel valve, and turbine dynamics constants."""
        self.trate: float = trate
        self.k: float = k
        self.ki: float = ki
        self.vrmax: float = vrmax
        self.vrmin: float = vrmin
        self.tv: float = tv
        self.lo: float = lo
        self.lc: float = lc
        self.vmax: float = vmax
        self.vmin: float = vmin
        self.tb1: float = tb1
        self.tb2: float = tb2
        self.tf: float = tf
        self.teng: float = teng


def build_pwtbd1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Pwtbd1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the PWTBD1 twin-spool gas turbine governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional PWTBD1 parameter container.
    :return: Configured PWTBD1 RMS model template.
    """
    label: str = 'PWTBD1' if name is None else name
    selected: Pwtbd1Parameters = Pwtbd1Parameters() if parameters is None else parameters
    if min(selected.tv, selected.tb1, selected.tb2, selected.tf, selected.teng) < 0.0:
        raise ValueError('PWTBD1 time constants must be nonnegative')
    elif selected.vmin >= selected.vmax or selected.vrmin >= selected.vrmax:
        raise ValueError('PWTBD1 requires VMIN < VMAX and VRMIN < VRMAX')
    elif not math.isfinite(selected.k):
        raise ValueError('PWTBD1 gain must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    omega: Var = c.input('omega', Const(1.0))
    tm0: Var = c.input('Tm0', Const(0.5))

    k_v: Var = c.parameter('K', selected.k)
    ki_v: Var = c.parameter('KI', selected.ki)
    vrmax_v: Var = c.parameter('VRMAX', selected.vrmax)
    vrmin_v: Var = c.parameter('VRMIN', selected.vrmin)
    tv_v: Var = c.parameter('TV', selected.tv)
    vmax_v: Var = c.parameter('VMAX', selected.vmax)
    vmin_v: Var = c.parameter('VMIN', selected.vmin)
    tb1_v: Var = c.parameter('TB1', selected.tb1)
    tb2_v: Var = c.parameter('TB2', selected.tb2)
    tf_v: Var = c.parameter('TF', selected.tf)
    teng_v: Var = c.parameter('TENG', selected.teng)

    pref: Var = vf.add_var('Pref_' + label)
    c.block.event_dict[pref] = vf.add_const(value=None)
    c.block.init_eqs[pref] = tm0 / sym.max(k_v, Const(1e-4))

    err: Expr = pref - (omega - Const(1.0))
    int_st: Var = vf.add_var('Int_' + label)
    if selected.ki > 0.0:
        c.differential(int_st, ki_v * err, tm0)
        demand_raw: Expr = sym.hard_sat(k_v * err + int_st, vrmin_v, vrmax_v)
    else:
        c.block.algebraic_vars.append(int_st)
        c.block.algebraic_eqs.append(int_st - tm0)
        c.block.init_eqs[int_st] = tm0
        demand_raw: Expr = sym.hard_sat(k_v * err, vrmin_v, vrmax_v)

    valve: Var = c.lag('Valve', demand_raw, tv_v, selected.tv, tm0, vmin_v, vmax_v)
    fuel: Var = c.lag('Fuel', valve, tf_v, selected.tf, tm0)
    spool1: Var = c.lag('Spool1', fuel, tb1_v, selected.tb1, tm0)
    spool2: Var = c.lag('Spool2', spool1, tb2_v, selected.tb2, tm0)
    tm: Var = c.lag('Tm_lag', spool2, teng_v, selected.teng, tm0)

    template: RmsModelTemplate = c.finish((tm,), 'PWTBD1 gas turbine governor RMS model')
    template.tpe = DeviceType.GovernorDevice
    return template
