# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CSVGN5 static var compensator RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class Csvgn5Parameters:
    """Store all 14 constants from the CSVGN5 parameter table."""

    __slots__ = (
        'ts1', 'vemax', 'ts2', 'ts3', 'ts4', 'ts5', 'ksvs', 'ksd',
        'bmax', 'kxmax', 'bxmin', 'bmin', 'ts6', 'dv',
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
    ) -> None:
        """Store CSVGN5 transducer, lead-lag, gain, and susceptance limits.

        :param ts1: Voltage transducer lag time constant in seconds.
        :param vemax: Maximum voltage error limit in per unit.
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


def build_csvgn5_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Csvgn5Parameters | None = None,
        s_b: float = 100.0e6,
        mbase: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the CSVGN5 static var compensator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 14-constant CSVGN5 parameter container.
    :param s_b: System apparent-power base in VA.
    :param mbase: Device apparent-power base in VA.
    :return: Configured CSVGN5 RMS model template.
    """
    label: str = 'CSVGN5' if name is None else name
    selected: Csvgn5Parameters = Csvgn5Parameters() if parameters is None else parameters
    vals: tuple[float, ...] = (
        selected.ts1, selected.vemax, selected.ts2, selected.ts3, selected.ts4,
        selected.ts5, selected.ksvs, selected.ksd, selected.bmax, selected.kxmax,
        selected.bxmin, selected.bmin, selected.ts6, selected.dv,
    )
    if not all(math.isfinite(val) for val in vals):
        raise ValueError('CSVGN5 parameters must be finite')
    elif min(selected.ts1, selected.ts2, selected.ts3, selected.ts4, selected.ts5, selected.ts6, selected.dv) < 0.0:
        raise ValueError('CSVGN5 time constants and DV must be nonnegative')
    elif selected.ksvs == 0.0:
        raise ValueError('CSVGN5 requires nonzero KSVS')
    elif selected.bmin >= selected.bmax:
        raise ValueError('CSVGN5 requires BMIN < BMAX')
    elif s_b <= 0.0 or mbase <= 0.0:
        raise ValueError('CSVGN5 requires positive S_b and MBASE')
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

    base_scale: float = mbase / s_b
    eps_v: Const = Const(1e-4)
    vm_sq: Expr = sym.max(vr * vr + vi * vi, eps_v * eps_v)
    vm: Var = c.algebraic('Vm', sym.sqrt(vm_sq), Const(1.0))

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)

    b0_expr: Expr = q_out / (vm_sq * Const(base_scale))
    c.block.init_eqs[vref] = vm + b0_expr / ksvs_v + ksd_v * b0_expr * vm

    vt_lag: Var = c.lag('Vt_lag', vm, ts1_v, selected.ts1, vm)
    b_state: Var = vf.add_var('B_' + label)
    raw_err: Expr = vref + vothsg - vt_lag - ksd_v * b_state * vm
    if selected.dv > 0.0:
        err_lim: Expr = sym.hard_sat(raw_err, -dv_v, dv_v)
    else:
        err_lim: Expr = sym.hard_sat(raw_err, bxmin_v / ksvs_v, kxmax_v / ksvs_v)
    err_clamped: Expr = sym.hard_sat(err_lim, -vemax_v, vemax_v)

    ll1: Var = c.lead_lag('LeadLag1', err_clamped, ts2_v, ts3_v, selected.ts2, selected.ts3, b0_expr / ksvs_v)
    ll2: Var = c.lead_lag('LeadLag2', ll1, ts4_v, ts5_v, selected.ts4, selected.ts5, b0_expr / ksvs_v)

    b_cmd: Expr = sym.hard_sat(ksvs_v * ll2, bmin_v, bmax_v)
    c.lag('B_lag', b_cmd, ts6_v, selected.ts6, b0_expr, output=b_state)

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out)
    c.block.algebraic_eqs.append(q_out - b_state * vm_sq * Const(base_scale))
    c.block.init_eqs[p_out] = Const(0.0)

    template: RmsModelTemplate = c.finish((p_out, q_out, b_state), 'CSVGN5 static var compensator RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
