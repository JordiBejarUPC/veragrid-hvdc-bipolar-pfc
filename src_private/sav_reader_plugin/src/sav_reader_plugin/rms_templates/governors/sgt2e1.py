# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SGT2E1 industrial gas turbine governor RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Sgt2e1Parameters:
    """Store core constants for the SGT2E1 gas turbine governor."""

    __slots__ = (
        'ks', 'kp', 'drl', 'drs', 'tlt', 'tls', 'tdt', 'pls', 'tn', 'pmax', 'pmin',
    )

    def __init__(
            self,
            ks: float = 20.0,
            kp: float = 1.0,
            drl: float = 0.05,
            drs: float = 0.05,
            tlt: float = 0.1,
            tls: float = 0.2,
            tdt: float = 0.05,
            pls: float = 1.0,
            tn: float = 0.3,
            pmax: float = 1.0,
            pmin: float = 0.0,
    ) -> None:
        """Store SGT2E1 droop, speed/load gains, and turbine lag constants."""
        self.ks: float = ks
        self.kp: float = kp
        self.drl: float = drl
        self.drs: float = drs
        self.tlt: float = tlt
        self.tls: float = tls
        self.tdt: float = tdt
        self.pls: float = pls
        self.tn: float = tn
        self.pmax: float = pmax
        self.pmin: float = pmin


def build_sgt2e1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Sgt2e1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the SGT2E1 gas turbine governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional SGT2E1 parameter container.
    :return: Configured SGT2E1 RMS model template.
    """
    label: str = 'SGT2E1' if name is None else name
    selected: Sgt2e1Parameters = Sgt2e1Parameters() if parameters is None else parameters
    if min(selected.tlt, selected.tls, selected.tdt, selected.tn) < 0.0:
        raise ValueError('SGT2E1 time constants must be nonnegative')
    elif selected.pmin >= selected.pmax:
        raise ValueError('SGT2E1 requires PMIN < PMAX')
    elif not math.isfinite(selected.ks):
        raise ValueError('SGT2E1 gains must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    omega: Var = c.input('omega', Const(1.0))
    tm0: Var = c.input('Tm0', Const(0.5))

    ks_v: Var = c.parameter('KS', selected.ks)
    kp_v: Var = c.parameter('KP', selected.kp)
    tlt_v: Var = c.parameter('TLT', selected.tlt)
    tls_v: Var = c.parameter('TLS', selected.tls)
    tdt_v: Var = c.parameter('TDT', selected.tdt)
    tn_v: Var = c.parameter('TN', selected.tn)
    pmax_v: Var = c.parameter('PMAX', selected.pmax)
    pmin_v: Var = c.parameter('PMIN', selected.pmin)

    pref: Var = vf.add_var('Pref_' + label)
    c.block.event_dict[pref] = vf.add_const(value=None)
    c.block.init_eqs[pref] = tm0 / sym.max(kp_v, Const(1e-4))

    w_err: Expr = pref - ks_v * (omega - Const(1.0))
    cmd: Expr = sym.hard_sat(kp_v * w_err, pmin_v, pmax_v)
    s1: Var = c.lag('Valve', cmd, tlt_v, selected.tlt, tm0)
    s2: Var = c.lag('Fuel', s1, tls_v, selected.tls, tm0)
    s3: Var = c.lag('Comb', s2, tdt_v, selected.tdt, tm0)
    tm: Var = c.lag('Tm_lag', s3, tn_v, selected.tn, tm0)

    template: RmsModelTemplate = c.finish((tm,), 'SGT2E1 gas turbine governor RMS model')
    template.tpe = DeviceType.GovernorDevice
    return template
