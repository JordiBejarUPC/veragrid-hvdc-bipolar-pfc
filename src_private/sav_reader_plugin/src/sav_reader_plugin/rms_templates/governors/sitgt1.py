# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SITGT1 gas turbine governor RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Sitgt1Parameters:
    """Store all 16 constants from the SITGT1 parameter table."""

    __slots__ = (
        'r', 'rtup1', 'rtdn1', 'rtup2', 'rtdn2', 'lmup1', 'lmdn1',
        'tld', 'tlg', 'kp', 'ki', 'tf', 'pmax', 'pmin', 'kfuel', 'tdb',
    )

    def __init__(
            self,
            r: float = 0.05,
            rtup1: float = 0.1,
            rtdn1: float = -0.1,
            rtup2: float = 0.1,
            rtdn2: float = -0.1,
            lmup1: float = 1.0,
            lmdn1: float = 0.0,
            tld: float = 0.1,
            tlg: float = 0.2,
            kp: float = 2.0,
            ki: float = 1.0,
            tf: float = 0.3,
            pmax: float = 1.0,
            pmin: float = 0.0,
            kfuel: float = 1.0,
            tdb: float = 0.0,
    ) -> None:
        """Store SITGT1 droop, ramp rates, lead-lag, PI controller, and fuel lag."""
        self.r: float = r
        self.rtup1: float = rtup1
        self.rtdn1: float = rtdn1
        self.rtup2: float = rtup2
        self.rtdn2: float = rtdn2
        self.lmup1: float = lmup1
        self.lmdn1: float = lmdn1
        self.tld: float = tld
        self.tlg: float = tlg
        self.kp: float = kp
        self.ki: float = ki
        self.tf: float = tf
        self.pmax: float = pmax
        self.pmin: float = pmin
        self.kfuel: float = kfuel
        self.tdb: float = tdb


def build_sitgt1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Sitgt1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the SITGT1 gas turbine governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 16-constant SITGT1 parameter container.
    :return: Configured SITGT1 RMS model template.
    """
    label: str = 'SITGT1' if name is None else name
    selected: Sitgt1Parameters = Sitgt1Parameters() if parameters is None else parameters
    if min(selected.tld, selected.tlg, selected.tf, selected.tdb) < 0.0:
        raise ValueError('SITGT1 time constants must be nonnegative')
    elif selected.pmin >= selected.pmax:
        raise ValueError('SITGT1 requires PMIN < PMAX')
    elif selected.r == 0.0 or not math.isfinite(selected.r):
        raise ValueError('SITGT1 requires nonzero finite droop R')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    omega: Var = c.input('omega', Const(1.0))
    tm0: Var = c.input('Tm0', Const(0.5))

    r_v: Var = c.parameter('R', selected.r)
    tld_v: Var = c.parameter('TLD', selected.tld)
    tlg_v: Var = c.parameter('TLG', selected.tlg)
    kp_v: Var = c.parameter('KP', selected.kp)
    ki_v: Var = c.parameter('KI', selected.ki)
    tf_v: Var = c.parameter('TF', selected.tf)
    pmax_v: Var = c.parameter('PMAX', selected.pmax)
    pmin_v: Var = c.parameter('PMIN', selected.pmin)

    pref: Var = vf.add_var('Pref_' + label)
    c.block.event_dict[pref] = vf.add_const(value=None)
    c.block.init_eqs[pref] = r_v * tm0

    tm_state: Var = vf.add_var('Tm_' + label)
    err: Expr = pref - (omega - Const(1.0)) - r_v * tm_state
    ll: Var = c.lead_lag('LeadLag', err, tld_v, tlg_v, selected.tld, selected.tlg, Const(0.0))

    pi_int: Var = vf.add_var('PiInt_' + label)
    if selected.ki > 0.0:
        c.differential(pi_int, ki_v * ll, tm0)
        pi_out: Expr = sym.hard_sat(kp_v * ll + pi_int, pmin_v, pmax_v)
    else:
        c.block.algebraic_vars.append(pi_int)
        c.block.algebraic_eqs.append(pi_int - tm0)
        c.block.init_eqs[pi_int] = tm0
        pi_out: Expr = sym.hard_sat(kp_v * ll, pmin_v, pmax_v)

    c.lag('Fuel_lag', pi_out, tf_v, selected.tf, tm0, output=tm_state)

    template: RmsModelTemplate = c.finish((tm_state,), 'SITGT1 gas turbine governor RMS model')
    template.tpe = DeviceType.GovernorDevice
    return template
