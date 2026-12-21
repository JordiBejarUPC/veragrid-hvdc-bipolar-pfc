# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""HYG3 PID hydro governor and turbine RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Hyg3Parameters:
    """Store core constants from the HYG3 PID hydro governor parameter table."""

    __slots__ = (
        'rgate', 'relec', 'tt', 'td', 'k2', 'ki', 'kd', 'tf', 'kg', 'tp',
        'velopen', 'velclose', 'gmax', 'gmin', 'tw', 'at', 'dturb', 'qnl',
    )

    def __init__(
            self,
            rgate: float = 0.04,
            relec: float = 0.04,
            tt: float = 0.05,
            td: float = 0.05,
            k2: float = 2.0,
            ki: float = 0.5,
            kd: float = 1.0,
            tf: float = 0.05,
            kg: float = 1.0,
            tp: float = 0.05,
            velopen: float = 0.2,
            velclose: float = -0.2,
            gmax: float = 1.0,
            gmin: float = 0.0,
            tw: float = 1.0,
            at: float = 1.2,
            dturb: float = 0.2,
            qnl: float = 0.08,
    ) -> None:
        """Store HYG3 droop, PID, gate servo, and water-column parameters."""
        self.rgate: float = rgate
        self.relec: float = relec
        self.tt: float = tt
        self.td: float = td
        self.k2: float = k2
        self.ki: float = ki
        self.kd: float = kd
        self.tf: float = tf
        self.kg: float = kg
        self.tp: float = tp
        self.velopen: float = velopen
        self.velclose: float = velclose
        self.gmax: float = gmax
        self.gmin: float = gmin
        self.tw: float = tw
        self.at: float = at
        self.dturb: float = dturb
        self.qnl: float = qnl


def build_hyg3_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Hyg3Parameters | None = None,
) -> RmsModelTemplate:
    """Build the HYG3 PID hydro governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional HYG3 parameter container.
    :return: Configured HYG3 RMS model template.
    """
    label: str = 'HYG3' if name is None else name
    selected: Hyg3Parameters = Hyg3Parameters() if parameters is None else parameters
    if min(selected.tt, selected.td, selected.tf, selected.tp, selected.tw) < 0.0:
        raise ValueError('HYG3 time constants must be nonnegative')
    elif selected.gmin >= selected.gmax or selected.velclose >= selected.velopen:
        raise ValueError('HYG3 requires GMIN < GMAX and VELCLOSE < VELOPEN')
    elif selected.tw <= 0.0 or not math.isfinite(selected.k2):
        raise ValueError('HYG3 requires positive TW and finite gains')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    omega: Var = c.input('omega', Const(1.0))
    pelec: Var = c.input('Pelec', Const(0.5))
    tm0: Var = c.input('Tm0', Const(0.5))

    rgate_v: Var = c.parameter('RGATE', selected.rgate)
    relec_v: Var = c.parameter('RELEC', selected.relec)
    tt_v: Var = c.parameter('TT', selected.tt)
    td_v: Var = c.parameter('TD', selected.td)
    k2_v: Var = c.parameter('K2', selected.k2)
    ki_v: Var = c.parameter('KI', selected.ki)
    kd_v: Var = c.parameter('KD', selected.kd)
    tf_v: Var = c.parameter('TF', selected.tf)
    kg_v: Var = c.parameter('KG', selected.kg)
    tp_v: Var = c.parameter('TP', selected.tp)
    vopen_v: Var = c.parameter('VELOPEN', selected.velopen)
    vclose_v: Var = c.parameter('VELCLOSE', selected.velclose)
    gmax_v: Var = c.parameter('GMAX', selected.gmax)
    gmin_v: Var = c.parameter('GMIN', selected.gmin)
    tw_v: Var = c.parameter('TW', selected.tw)
    at_v: Var = c.parameter('AT', selected.at)
    dturb_v: Var = c.parameter('DTURB', selected.dturb)
    qnl_v: Var = c.parameter('QNL', selected.qnl)

    g_init: Expr = tm0 / at_v + qnl_v
    pref: Var = vf.add_var('Pref_' + label)
    c.block.event_dict[pref] = vf.add_const(value=None)
    c.block.init_eqs[pref] = rgate_v * g_init + relec_v * pelec

    g_state: Var = vf.add_var('G_' + label)
    q_state: Var = vf.add_var('Q_' + label)
    p_lag: Var = c.lag('P_lag', pelec, tt_v, selected.tt, pelec)
    w_lag: Var = c.lag('W_lag', omega - Const(1.0), tf_v, selected.tf, Const(0.0))

    err: Expr = pref - w_lag - rgate_v * g_state - relec_v * p_lag
    deriv: Var = c.washout('Deriv', err, td_v, selected.td, kd_v, Const(0.0))
    ki_int: Var = vf.add_var('KiInt_' + label)
    if selected.ki > 0.0:
        c.differential(ki_int, ki_v * err, g_init)
    else:
        c.block.algebraic_vars.append(ki_int)
        c.block.algebraic_eqs.append(ki_int - g_init)
        c.block.init_eqs[ki_int] = g_init

    pid_out: Expr = k2_v * err + ki_int + deriv
    gate_cmd: Expr = sym.hard_sat(kg_v * (pid_out - g_state), vclose_v, vopen_v)
    c.differential(g_state, gate_cmd / sym.max(tp_v, Const(1e-4)), g_init, gmin_v, gmax_v)

    h_head: Expr = sym.safe_divide(q_state * q_state, sym.max(g_state * g_state, Const(1e-6)), Const(1.0))
    c.differential(q_state, (Const(1.0) - h_head) / tw_v, g_init)

    tm_expr: Expr = at_v * h_head * (q_state - qnl_v) - dturb_v * g_state * (omega - Const(1.0))
    tm: Var = c.algebraic('Tm', tm_expr, tm0)

    template: RmsModelTemplate = c.finish((tm, g_state, q_state), 'HYG3 PID hydro governor RMS model')
    template.tpe = DeviceType.GovernorDevice
    return template
