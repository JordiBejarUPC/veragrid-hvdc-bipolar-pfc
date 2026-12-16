# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CHSVCT2 static var compensator RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class Chsvct2Parameters:
    """Store core constants from the CHSVCT2 parameter table."""

    __slots__ = (
        'xc', 'v1', 'v2', 'td2', 't1', 't2', 't3', 't4', 'k',
        'bfmax', 'bfmin', 'td1', 'bmax', 'bmin',
    )

    def __init__(
            self,
            xc: float = 0.03,
            v1: float = 0.9,
            v2: float = 1.1,
            td2: float = 0.02,
            t1: float = 0.0,
            t2: float = 0.02,
            t3: float = 0.0,
            t4: float = 0.02,
            k: float = 100.0,
            bfmax: float = 1.2,
            bfmin: float = -1.2,
            td1: float = 0.02,
            bmax: float = 1.0,
            bmin: float = -1.0,
    ) -> None:
        """Store CHSVCT2 droop, lead-lag, gain, and susceptance limits."""
        self.xc: float = xc
        self.v1: float = v1
        self.v2: float = v2
        self.td2: float = td2
        self.t1: float = t1
        self.t2: float = t2
        self.t3: float = t3
        self.t4: float = t4
        self.k: float = k
        self.bfmax: float = bfmax
        self.bfmin: float = bfmin
        self.td1: float = td1
        self.bmax: float = bmax
        self.bmin: float = bmin


def build_chsvct2_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Chsvct2Parameters | None = None,
        s_b: float = 100.0e6,
        mbase: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the CHSVCT2 static var compensator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CHSVCT2 parameter container.
    :param s_b: System apparent-power base in VA.
    :param mbase: Device apparent-power base in VA.
    :return: Configured CHSVCT2 RMS model template.
    """
    label: str = 'CHSVCT2' if name is None else name
    selected: Chsvct2Parameters = Chsvct2Parameters() if parameters is None else parameters
    if min(selected.td2, selected.t1, selected.t2, selected.t3, selected.t4, selected.td1) < 0.0:
        raise ValueError('CHSVCT2 time constants must be nonnegative')
    elif selected.bmin >= selected.bmax or selected.bfmin >= selected.bfmax:
        raise ValueError('CHSVCT2 requires BMIN < BMAX and BFMIN < BFMAX')
    elif selected.k == 0.0 or not math.isfinite(selected.k):
        raise ValueError('CHSVCT2 requires nonzero finite K')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vr: Var = c.input('Vr', Const(1.0))
    vi: Var = c.input('Vi', Const(0.0))
    vothsg: Var = c.input('Vothsg', Const(0.0))

    xc_v: Var = c.parameter('XC', selected.xc)
    td2_v: Var = c.parameter('TD2', selected.td2)
    t1_v: Var = c.parameter('T1', selected.t1)
    t2_v: Var = c.parameter('T2', selected.t2)
    t3_v: Var = c.parameter('T3', selected.t3)
    t4_v: Var = c.parameter('T4', selected.t4)
    k_v: Var = c.parameter('K', selected.k)
    bfmax_v: Var = c.parameter('BFMAX', selected.bfmax)
    bfmin_v: Var = c.parameter('BFMIN', selected.bfmin)
    td1_v: Var = c.parameter('TD1', selected.td1)
    bmax_v: Var = c.parameter('BMAX', selected.bmax)
    bmin_v: Var = c.parameter('BMIN', selected.bmin)

    base_scale: float = mbase / s_b
    eps_v: Const = Const(1e-4)
    vm_sq: Expr = sym.max(vr * vr + vi * vi, eps_v * eps_v)
    vm: Var = c.algebraic('Vm', sym.sqrt(vm_sq), Const(1.0))

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)

    b0_expr: Expr = q_out / (vm_sq * Const(base_scale))
    c.block.init_eqs[vref] = vm + b0_expr / k_v + xc_v * b0_expr * vm

    vt_lag: Var = c.lag('Vt_lag', vm, td2_v, selected.td2, vm)
    b_state: Var = vf.add_var('B_' + label)
    err: Expr = vref + vothsg - vt_lag - xc_v * b_state * vm
    ll1: Var = c.lead_lag('LeadLag1', err, t1_v, t2_v, selected.t1, selected.t2, b0_expr / k_v)
    ll2: Var = c.lead_lag('LeadLag2', ll1, t3_v, t4_v, selected.t3, selected.t4, b0_expr / k_v)
    b_inner: Expr = sym.hard_sat(k_v * ll2, bfmin_v, bfmax_v)
    c.lag('B_lag', sym.hard_sat(b_inner, bmin_v, bmax_v), td1_v, selected.td1, b0_expr, output=b_state)

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out)
    c.block.algebraic_eqs.append(q_out - b_state * vm_sq * Const(base_scale))
    c.block.init_eqs[p_out] = Const(0.0)

    template: RmsModelTemplate = c.finish((p_out, q_out, b_state), 'CHSVCT2 static var compensator RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
