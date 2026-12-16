# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""WT4G2 Type-4 full-converter wind generator RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class Wt4g2Parameters:
    """Store all 9 constants from the WT4G2 parameter table."""

    __slots__ = (
        'tiqcmd', 'tipcmd', 'vlvpl1', 'vlvpl2', 'glvpl',
        'vhvrcr', 'curhvrcr', 'rip_lvpl', 't_lvpl',
    )

    def __init__(
            self,
            tiqcmd: float = 0.02,
            tipcmd: float = 0.02,
            vlvpl1: float = 0.5,
            vlvpl2: float = 0.9,
            glvpl: float = 1.2,
            vhvrcr: float = 1.2,
            curhvrcr: float = 1.2,
            rip_lvpl: float = 1.0,
            t_lvpl: float = 0.02,
    ) -> None:
        """Store WT4G2 current-order lags, LVPL, and HV reactive current limits."""
        self.tiqcmd: float = tiqcmd
        self.tipcmd: float = tipcmd
        self.vlvpl1: float = vlvpl1
        self.vlvpl2: float = vlvpl2
        self.glvpl: float = glvpl
        self.vhvrcr: float = vhvrcr
        self.curhvrcr: float = curhvrcr
        self.rip_lvpl: float = rip_lvpl
        self.t_lvpl: float = t_lvpl


def build_wt4g2_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Wt4g2Parameters | None = None,
) -> RmsModelTemplate:
    """Build the WT4G2 Type-4 wind generator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 9-constant WT4G2 parameter container.
    :return: Configured WT4G2 RMS model template.
    """
    label: str = 'WT4G2' if name is None else name
    selected: Wt4g2Parameters = Wt4g2Parameters() if parameters is None else parameters
    if min(selected.tiqcmd, selected.tipcmd, selected.t_lvpl) < 0.0 or not math.isfinite(selected.glvpl):
        raise ValueError('WT4G2 time constants must be nonnegative and gains finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vr: Var = c.input('Vr', Const(1.0))
    vi: Var = c.input('Vi', Const(0.0))
    ip_cmd: Var = c.input('IpCmd', Const(0.5))
    iq_cmd: Var = c.input('IqCmd', Const(0.0))

    tip_v: Var = c.parameter('TIPCMD', selected.tipcmd)
    tiq_v: Var = c.parameter('TIQCMD', selected.tiqcmd)
    vlv1_v: Var = c.parameter('VLVPL1', selected.vlvpl1)
    vlv2_v: Var = c.parameter('VLVPL2', selected.vlvpl2)
    glv_v: Var = c.parameter('GLVPL', selected.glvpl)

    eps_v: Const = Const(1e-4)
    vm: Var = c.algebraic('Vm', sym.sqrt(sym.max(vr * vr + vi * vi, eps_v * eps_v)), Const(1.0))
    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)

    lvpl_ceil: Expr = glv_v * sym.hard_sat((vm - vlv1_v) / sym.max(vlv2_v - vlv1_v, eps_v), Const(0.0), Const(1.0))
    ip_eff: Var = c.lag('Ip', sym.min(ip_cmd, lvpl_ceil), tip_v, selected.tipcmd, ip_cmd)
    iq_eff: Var = c.lag('Iq', iq_cmd, tiq_v, selected.tiqcmd, iq_cmd)

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out - vm * ip_eff)
    c.block.algebraic_eqs.append(q_out - vm * iq_eff)
    c.block.init_eqs[p_out] = Const(0.5)
    c.block.init_eqs[q_out] = Const(0.0)

    template: RmsModelTemplate = c.finish((p_out, q_out, ip_eff, iq_eff), 'WT4G2 Type-4 wind generator RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
