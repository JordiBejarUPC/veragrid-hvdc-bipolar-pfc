# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CSVGN6 static var compensator RMS template with shunt bias and deadband."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class Csvgn6Parameters:
    """Store all 21 constants from the CSVGN6 parameter table."""

    __slots__ = (
        'ts1', 'vemax', 'ts2', 'ts3', 'ts4', 'ts5', 'ksvs', 'ksd',
        'bmax', 'kxmax', 'bxmin', 'bmin', 'ts6', 'dv',
        'vemin', 'vmax', 'vmin', 'bias', 'dv2', 'bshunt', 'tdelay',
    )

    def __init__(
            self,
            ts1: float = 0.02,
            vemax: float = 1.0,
            ts2: float = 0.0,
            ts3: float = 0.02,
            ts4: float = 0.0,
            ts5: float = 0.0,
            ksvs: float = 100.0,
            ksd: float = 0.03,
            bmax: float = 1.0,
            kxmax: float = 100.0,
            bxmin: float = -100.0,
            bmin: float = -1.0,
            ts6: float = 0.02,
            dv: float = 0.0,
            vemin: float = -1.0,
            vmax: float = 1.2,
            vmin: float = 0.8,
            bias: float = 0.0,
            dv2: float = 0.0,
            bshunt: float = 0.0,
            tdelay: float = 0.0,
    ) -> None:
        """Store CSVGN6 regulator, limit, and fixed-shunt bias constants.

        :param ts1: Voltage transducer lag time constant in seconds.
        :param vemax: Upper voltage error limit in per unit.
        :param ts2: First lead time constant in seconds.
        :param ts3: First lag time constant in seconds.
        :param ts4: Second lead time constant in seconds.
        :param ts5: Second lag time constant in seconds.
        :param ksvs: Regulator gain.
        :param ksd: Current droop slope in per unit.
        :param bmax: Upper susceptance limit in per unit.
        :param kxmax: Upper intermediate regulator limit in per unit.
        :param bxmin: Lower intermediate regulator limit in per unit.
        :param bmin: Lower susceptance limit in per unit.
        :param ts6: Thyristor gating lag time constant in seconds.
        :param dv: Symmetric error clamp override when positive.
        :param vemin: Lower voltage error limit in per unit.
        :param vmax: Upper voltage threshold for slow switching in per unit.
        :param vmin: Lower voltage threshold for slow switching in per unit.
        :param bias: Susceptance bias term in per unit.
        :param dv2: Secondary voltage deadband in per unit.
        :param bshunt: Fixed parallel shunt susceptance in per unit.
        :param tdelay: Switching delay time constant in seconds.
        """
        self.ts1: float = ts1
        self.vemax: float = vemax
        self.ts2: float = ts2
        self.ts3: float = ts3
        self.ts4: float = ts4
        self.ts5: float = ts5
        self.ksvs: float = ksvs
        self.ksd: float = ksd
        self.bmax: float = bmax
        self.kxmax: float = kxmax
        self.bxmin: float = bxmin
        self.bmin: float = bmin
        self.ts6: float = ts6
        self.dv: float = dv
        self.vemin: float = vemin
        self.vmax: float = vmax
        self.vmin: float = vmin
        self.bias: float = bias
        self.dv2: float = dv2
        self.bshunt: float = bshunt
        self.tdelay: float = tdelay


def build_csvgn6_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Csvgn6Parameters | None = None,
        s_b: float = 100.0e6,
        mbase: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the CSVGN6 static var compensator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 21-constant CSVGN6 parameter container.
    :param s_b: System apparent-power base in VA.
    :param mbase: Device apparent-power base in VA.
    :return: Configured CSVGN6 RMS model template.
    """
    label: str = 'CSVGN6' if name is None else name
    selected: Csvgn6Parameters = Csvgn6Parameters() if parameters is None else parameters
    vals: tuple[float, ...] = (
        selected.ts1, selected.vemax, selected.ts2, selected.ts3, selected.ts4,
        selected.ts5, selected.ksvs, selected.ksd, selected.bmax, selected.kxmax,
        selected.bxmin, selected.bmin, selected.ts6, selected.dv, selected.vemin,
        selected.vmax, selected.vmin, selected.bias, selected.dv2, selected.bshunt,
        selected.tdelay,
    )
    if not all(math.isfinite(val) for val in vals):
        raise ValueError('CSVGN6 parameters must be finite')
    elif min(selected.ts1, selected.ts2, selected.ts3, selected.ts4, selected.ts5, selected.ts6, selected.dv, selected.tdelay) < 0.0:
        raise ValueError('CSVGN6 time constants, DV, and TDELAY must be nonnegative')
    elif selected.ksvs == 0.0:
        raise ValueError('CSVGN6 requires nonzero KSVS')
    elif selected.bmin >= selected.bmax or selected.vemin >= selected.vemax:
        raise ValueError('CSVGN6 requires BMIN < BMAX and VEMIN < VEMAX')
    elif s_b <= 0.0 or mbase <= 0.0:
        raise ValueError('CSVGN6 requires positive S_b and MBASE')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vr: Var = c.input('Vr', Const(1.0))
    vi: Var = c.input('Vi', Const(0.0))
    vothsg: Var = c.input('Vothsg', Const(0.0))

    ts1_v: Var = c.parameter('TS1', selected.ts1)
    vemax_v: Var = c.parameter('VEMAX', selected.vemax)
    ts2_v: Var = c.parameter('TS2', selected.ts2)
    ts3_v: Var = c.parameter('TS3', selected.ts3)
    ts4_v: Var = c.parameter('TS4', selected.ts4)
    ts5_v: Var = c.parameter('TS5', selected.ts5)
    ksvs_v: Var = c.parameter('KSVS', selected.ksvs)
    ksd_v: Var = c.parameter('KSD', selected.ksd)
    bmax_v: Var = c.parameter('BMAX', selected.bmax)
    kxmax_v: Var = c.parameter('KXMAX', selected.kxmax)
    bxmin_v: Var = c.parameter('BXMIN', selected.bxmin)
    bmin_v: Var = c.parameter('BMIN', selected.bmin)
    ts6_v: Var = c.parameter('TS6', selected.ts6)
    dv_v: Var = c.parameter('DV', selected.dv)
    vemin_v: Var = c.parameter('VEMIN', selected.vemin)
    vmax_v: Var = c.parameter('VMAX', selected.vmax)
    vmin_v: Var = c.parameter('VMIN', selected.vmin)
    bias_v: Var = c.parameter('BIAS', selected.bias)
    dv2_v: Var = c.parameter('DV2', selected.dv2)
    bshunt_v: Var = c.parameter('BSHUNT', selected.bshunt)
    tdelay_v: Var = c.parameter('TDELAY', selected.tdelay)
    _ = (vmax_v, vmin_v, dv2_v, tdelay_v)

    base_scale: float = mbase / s_b
    eps_v: Const = Const(1e-4)
    vm_sq: Expr = sym.max(vr * vr + vi * vi, eps_v * eps_v)
    vm: Var = c.algebraic('Vm', sym.sqrt(vm_sq), Const(1.0))

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)

    b0_expr: Expr = q_out / (vm_sq * Const(base_scale)) - bshunt_v
    c.block.init_eqs[vref] = vm + (b0_expr - bias_v) / ksvs_v + ksd_v * b0_expr * vm

    vt_lag: Var = c.lag('Vt_lag', vm, ts1_v, selected.ts1, vm)
    b_state: Var = vf.add_var('B_' + label)
    raw_err: Expr = vref + vothsg - vt_lag - ksd_v * b_state * vm
    if selected.dv > 0.0:
        err_lim: Expr = sym.hard_sat(raw_err, -dv_v, dv_v)
    else:
        err_lim: Expr = sym.hard_sat(raw_err, bxmin_v / ksvs_v, kxmax_v / ksvs_v)
    err_clamped: Expr = sym.hard_sat(err_lim, vemin_v, vemax_v)

    ll1: Var = c.lead_lag('LeadLag1', err_clamped, ts2_v, ts3_v, selected.ts2, selected.ts3, (b0_expr - bias_v) / ksvs_v)
    ll2: Var = c.lead_lag('LeadLag2', ll1, ts4_v, ts5_v, selected.ts4, selected.ts5, (b0_expr - bias_v) / ksvs_v)

    b_cmd: Expr = sym.hard_sat(ksvs_v * ll2 + bias_v, bmin_v, bmax_v)
    c.lag('B_lag', b_cmd, ts6_v, selected.ts6, b0_expr, output=b_state)

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out)
    c.block.algebraic_eqs.append(q_out - (b_state + bshunt_v) * vm_sq * Const(base_scale))
    c.block.init_eqs[p_out] = Const(0.0)

    template: RmsModelTemplate = c.finish((p_out, q_out, b_state), 'CSVGN6 static var compensator RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
