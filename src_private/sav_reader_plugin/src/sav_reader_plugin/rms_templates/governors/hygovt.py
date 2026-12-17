# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""HYGOVT hydro governor with elastic water-column wave lag RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from sav_reader_plugin.rms_templates.governors.hygovm import HygovmParameters
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class HygovtParameters(HygovmParameters):
    """Store HYGOVT hydro governor and elastic water-column parameters."""

    __slots__ = ('te_wave',)

    def __init__(
            self,
            r_perm: float = 0.04,
            r_temp: float = 0.3,
            tr: float = 5.0,
            tf: float = 0.05,
            tg: float = 0.5,
            velm: float = 0.2,
            gmax: float = 1.0,
            gmin: float = 0.0,
            tw: float = 1.0,
            at: float = 1.2,
            dturb: float = 0.2,
            qnl: float = 0.08,
            tsurge: float = 20.0,
            asurge: float = 0.05,
            te_wave: float = 0.5,
    ) -> None:
        """Store HYGOVT parameters including elastic wave travel time."""
        super().__init__(
            r_perm=r_perm, r_temp=r_temp, tr=tr, tf=tf, tg=tg, velm=velm,
            gmax=gmax, gmin=gmin, tw=tw, at=at, dturb=dturb, qnl=qnl,
            tsurge=tsurge, asurge=asurge,
        )
        self.te_wave: float = te_wave


def build_hygovt_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: HygovtParameters | None = None,
) -> RmsModelTemplate:
    """Build the HYGOVT hydro governor with elastic water column RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional HYGOVT parameter container.
    :return: Configured HYGOVT RMS model template.
    """
    label: str = 'HYGOVT' if name is None else name
    selected: HygovtParameters = HygovtParameters() if parameters is None else parameters
    if min(selected.tr, selected.tf, selected.tg, selected.tw, selected.tsurge, selected.te_wave) < 0.0:
        raise ValueError('HYGOVT time constants must be nonnegative')
    elif selected.gmin >= selected.gmax or selected.tw <= 0.0:
        raise ValueError('HYGOVT requires GMIN < GMAX and positive TW')
    elif not math.isfinite(selected.r_perm):
        raise ValueError('HYGOVT requires finite droop')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    omega: Var = c.input('omega', Const(1.0))
    tm0: Var = c.input('Tm0', Const(0.5))

    rp_v: Var = c.parameter('R', selected.r_perm)
    rt_v: Var = c.parameter('R_2', selected.r_temp)
    tr_v: Var = c.parameter('TR', selected.tr)
    tf_v: Var = c.parameter('TF', selected.tf)
    tg_v: Var = c.parameter('TG', selected.tg)
    velm_v: Var = c.parameter('VELM', selected.velm)
    gmax_v: Var = c.parameter('GMAX', selected.gmax)
    gmin_v: Var = c.parameter('GMIN', selected.gmin)
    tw_v: Var = c.parameter('TW', selected.tw)
    at_v: Var = c.parameter('AT', selected.at)
    dturb_v: Var = c.parameter('DTURB', selected.dturb)
    qnl_v: Var = c.parameter('QNL', selected.qnl)
    tsurge_v: Var = c.parameter('TSURGE', selected.tsurge)
    te_wave_v: Var = c.parameter('TE_WAVE', selected.te_wave)

    g_init: Expr = tm0 / at_v + qnl_v
    pref: Var = vf.add_var('Pref_' + label)
    c.block.event_dict[pref] = vf.add_const(value=None)
    c.block.init_eqs[pref] = rp_v * g_init

    g_state: Var = vf.add_var('G_' + label)
    q_state: Var = vf.add_var('Q_' + label)
    h_surge: Var = vf.add_var('Hsurge_' + label)

    err: Expr = pref - (omega - Const(1.0)) - rp_v * g_state
    filt: Var = c.lag('Filter', err, tf_v, selected.tf, Const(0.0))
    droop_fb: Var = c.washout('TempDroop', g_state, tr_v, selected.tr, rt_v, g_init)
    gate_rate: Expr = sym.hard_sat((filt - droop_fb - g_state) / sym.max(tg_v, Const(1e-4)), -velm_v, velm_v)
    c.differential(g_state, gate_rate, g_init, gmin_v, gmax_v)

    h_head: Expr = sym.safe_divide(q_state * q_state, sym.max(g_state * g_state, Const(1e-6)), Const(1.0))
    c.differential(q_state, (Const(1.0) + h_surge - h_head) / tw_v, g_init)
    if selected.tsurge > 0.0:
        c.differential(h_surge, (g_init - q_state) / tsurge_v, Const(0.0))
    else:
        c.block.algebraic_vars.append(h_surge)
        c.block.algebraic_eqs.append(h_surge)
        c.block.init_eqs[h_surge] = Const(0.0)

    # First-order Padé / elastic-wave delay on turbine mechanical power.
    tm_raw: Expr = at_v * h_head * (q_state - qnl_v) - dturb_v * g_state * (omega - Const(1.0))
    tm: Var = c.lag('Tm_wave', tm_raw, te_wave_v, selected.te_wave, tm0)

    template: RmsModelTemplate = c.finish((tm, g_state, q_state), 'HYGOVT elastic-column hydro governor RMS model')
    template.tpe = DeviceType.GovernorDevice
    return template
