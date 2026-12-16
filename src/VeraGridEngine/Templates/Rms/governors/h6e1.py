# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""H6E1 PID hydro governor with electrical/gate droop RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class H6e1Parameters:
    """Store core constants from the H6E1 62-CON hydro governor parameter table."""

    __slots__ = (
        're', 'rg', 'tpe', 'tsp', 'kp', 'ki', 'kd', 'td', 'velm',
        'gmax', 'gmin', 'tp', 'tw', 'at', 'dturb', 'qnl',
    )

    def __init__(
            self,
            re: float = 0.04,
            rg: float = 0.04,
            tpe: float = 0.05,
            tsp: float = 0.05,
            kp: float = 2.0,
            ki: float = 0.5,
            kd: float = 1.0,
            td: float = 0.05,
            velm: float = 0.2,
            gmax: float = 1.0,
            gmin: float = 0.0,
            tp: float = 0.05,
            tw: float = 1.0,
            at: float = 1.2,
            dturb: float = 0.2,
            qnl: float = 0.08,
    ) -> None:
        """Store H6E1 electrical/gate droop, PID, servo, and water-column constants."""
        self.re: float = re
        self.rg: float = rg
        self.tpe: float = tpe
        self.tsp: float = tsp
        self.kp: float = kp
        self.ki: float = ki
        self.kd: float = kd
        self.td: float = td
        self.velm: float = velm
        self.gmax: float = gmax
        self.gmin: float = gmin
        self.tp: float = tp
        self.tw: float = tw
        self.at: float = at
        self.dturb: float = dturb
        self.qnl: float = qnl


def build_h6e1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: H6e1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the H6E1 PID hydro governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional H6E1 parameter container.
    :return: Configured H6E1 RMS model template.
    """
    label: str = 'H6E1' if name is None else name
    selected: H6e1Parameters = H6e1Parameters() if parameters is None else parameters
    if min(selected.tpe, selected.tsp, selected.td, selected.tp, selected.tw) < 0.0:
        raise ValueError('H6E1 time constants must be nonnegative')
    elif selected.gmin >= selected.gmax or selected.tw <= 0.0:
        raise ValueError('H6E1 requires GMIN < GMAX and positive TW')
    elif not math.isfinite(selected.kp):
        raise ValueError('H6E1 gains must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    omega: Var = c.input('omega', Const(1.0))
    pelec: Var = c.input('Pelec', Const(0.5))
    tm0: Var = c.input('Tm0', Const(0.5))

    re_v: Var = c.parameter('RE', selected.re)
    rg_v: Var = c.parameter('RG', selected.rg)
    tpe_v: Var = c.parameter('TPE', selected.tpe)
    tsp_v: Var = c.parameter('TSP', selected.tsp)
    kp_v: Var = c.parameter('KP', selected.kp)
    ki_v: Var = c.parameter('KI', selected.ki)
    kd_v: Var = c.parameter('KD', selected.kd)
    td_v: Var = c.parameter('TD', selected.td)
    velm_v: Var = c.parameter('VELM', selected.velm)
    gmax_v: Var = c.parameter('GMAX', selected.gmax)
    gmin_v: Var = c.parameter('GMIN', selected.gmin)
    tp_v: Var = c.parameter('TP', selected.tp)
    tw_v: Var = c.parameter('TW', selected.tw)
    at_v: Var = c.parameter('AT', selected.at)
    dturb_v: Var = c.parameter('DTURB', selected.dturb)
    qnl_v: Var = c.parameter('QNL', selected.qnl)

    g_init: Expr = tm0 / at_v + qnl_v
    pref: Var = vf.add_var('Pref_' + label)
    c.block.event_dict[pref] = vf.add_const(value=None)
    c.block.init_eqs[pref] = rg_v * g_init + re_v * pelec

    g_state: Var = vf.add_var('G_' + label)
    q_state: Var = vf.add_var('Q_' + label)
    p_lag: Var = c.lag('P_lag', pelec, tpe_v, selected.tpe, pelec)
    w_lag: Var = c.lag('W_lag', omega - Const(1.0), tsp_v, selected.tsp, Const(0.0))

    err: Expr = pref - w_lag - rg_v * g_state - re_v * p_lag
    deriv: Var = c.washout('Deriv', err, td_v, selected.td, kd_v, Const(0.0))
    ki_int: Var = vf.add_var('KiInt_' + label)
    if selected.ki > 0.0:
        c.differential(ki_int, ki_v * err, g_init)
    else:
        c.block.algebraic_vars.append(ki_int)
        c.block.algebraic_eqs.append(ki_int - g_init)
        c.block.init_eqs[ki_int] = g_init

    pid_out: Expr = kp_v * err + ki_int + deriv
    gate_rate: Expr = sym.hard_sat((pid_out - g_state) / sym.max(tp_v, Const(1e-4)), -velm_v, velm_v)
    c.differential(g_state, gate_rate, g_init, gmin_v, gmax_v)

    h_head: Expr = sym.safe_divide(q_state * q_state, sym.max(g_state * g_state, Const(1e-6)), Const(1.0))
    c.differential(q_state, (Const(1.0) - h_head) / tw_v, g_init)

    tm_expr: Expr = at_v * h_head * (q_state - qnl_v) - dturb_v * g_state * (omega - Const(1.0))
    tm: Var = c.algebraic('Tm', tm_expr, tm0)

    template: RmsModelTemplate = c.finish((tm, g_state, q_state), 'H6E1 PID hydro governor RMS model')
    template.tpe = DeviceType.GovernorDevice
    return template
