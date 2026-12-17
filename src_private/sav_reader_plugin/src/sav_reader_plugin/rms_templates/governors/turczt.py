# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""TURCZT steam/gas turbine governor RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class TurcztParameters:
    """Store core constants from the TURCZT turbine-governor parameter table."""

    __slots__ = (
        'fdead', 'fmin', 'fmax', 'kkor', 'km', 'kp', 'sdead', 'kstat',
        'khp', 'tc', 'ti', 'tehp', 'pmax', 'pmin',
    )

    def __init__(
            self,
            fdead: float = 0.0,
            fmin: float = -0.05,
            fmax: float = 0.05,
            kkor: float = 1.0,
            km: float = 1.0,
            kp: float = 1.0,
            sdead: float = 0.0,
            kstat: float = 20.0,
            khp: float = 0.3,
            tc: float = 0.2,
            ti: float = 5.0,
            tehp: float = 0.1,
            pmax: float = 1.0,
            pmin: float = 0.0,
    ) -> None:
        """Store TURCZT speed deadband, droop, HP fraction, and turbine time constants."""
        self.fdead: float = fdead
        self.fmin: float = fmin
        self.fmax: float = fmax
        self.kkor: float = kkor
        self.km: float = km
        self.kp: float = kp
        self.sdead: float = sdead
        self.kstat: float = kstat
        self.khp: float = khp
        self.tc: float = tc
        self.ti: float = ti
        self.tehp: float = tehp
        self.pmax: float = pmax
        self.pmin: float = pmin


def build_turczt_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: TurcztParameters | None = None,
) -> RmsModelTemplate:
    """Build the TURCZT turbine-governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional TURCZT parameter container.
    :return: Configured TURCZT RMS model template.
    """
    label: str = 'TURCZT' if name is None else name
    selected: TurcztParameters = TurcztParameters() if parameters is None else parameters
    if min(selected.tc, selected.ti, selected.tehp) < 0.0:
        raise ValueError('TURCZT time constants must be nonnegative')
    elif selected.pmin >= selected.pmax:
        raise ValueError('TURCZT requires PMIN < PMAX')
    elif not math.isfinite(selected.kstat):
        raise ValueError('TURCZT gain must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    omega: Var = c.input('omega', Const(1.0))
    tm0: Var = c.input('Tm0', Const(0.5))

    kstat_v: Var = c.parameter('KSTAT', selected.kstat)
    khp_v: Var = c.parameter('KHP', selected.khp)
    tc_v: Var = c.parameter('TC', selected.tc)
    ti_v: Var = c.parameter('TI', selected.ti)
    tehp_v: Var = c.parameter('TEHP', selected.tehp)
    pmax_v: Var = c.parameter('PMAX', selected.pmax)
    pmin_v: Var = c.parameter('PMIN', selected.pmin)

    pref: Var = vf.add_var('Pref_' + label)
    c.block.event_dict[pref] = vf.add_const(value=None)
    c.block.init_eqs[pref] = tm0

    valve_cmd: Expr = sym.hard_sat(pref - kstat_v * (omega - Const(1.0)), pmin_v, pmax_v)
    hp_steam: Var = c.lag('HpSteam', valve_cmd, tehp_v, selected.tehp, tm0)
    rh_steam: Var = c.lag('Reheat', hp_steam, ti_v, selected.ti, tm0)
    lp_steam: Var = c.lag('LpSteam', rh_steam, tc_v, selected.tc, tm0)
    tm: Var = c.algebraic('Tm', khp_v * hp_steam + (Const(1.0) - khp_v) * lp_steam, tm0)

    template: RmsModelTemplate = c.finish((tm,), 'TURCZT turbine-governor RMS model')
    template.tpe = DeviceType.GovernorDevice
    return template
