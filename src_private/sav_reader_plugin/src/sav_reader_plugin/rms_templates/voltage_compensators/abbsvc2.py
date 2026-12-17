# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""ABBSVC2 static var compensator RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class Abbsvc2Parameters:
    """Store core constants from the ABBSVC2 parameter table."""

    __slots__ = (
        't4', 'ts', 'tth', 'xcc', 'xci', 'tll1', 'tll2',
        'b1max', 'b1min', 'b2max', 'b2min', 'k',
    )

    def __init__(
            self,
            t4: float = 0.02,
            ts: float = 0.02,
            tth: float = 0.01,
            xcc: float = 0.03,
            xci: float = 0.03,
            tll1: float = 0.0,
            tll2: float = 0.02,
            b1max: float = 1.0,
            b1min: float = -1.0,
            b2max: float = 1.0,
            b2min: float = -1.0,
            k: float = 100.0,
    ) -> None:
        """Store ABBSVC2 measurement, lead-lag, thyristor lag, slope, and bank limits."""
        self.t4: float = t4
        self.ts: float = ts
        self.tth: float = tth
        self.xcc: float = xcc
        self.xci: float = xci
        self.tll1: float = tll1
        self.tll2: float = tll2
        self.b1max: float = b1max
        self.b1min: float = b1min
        self.b2max: float = b2max
        self.b2min: float = b2min
        self.k: float = k


def build_abbsvc2_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Abbsvc2Parameters | None = None,
        s_b: float = 100.0e6,
        mbase: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the ABBSVC2 static var compensator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional ABBSVC2 parameter container.
    :param s_b: System apparent-power base in VA.
    :param mbase: Device apparent-power base in VA.
    :return: Configured ABBSVC2 RMS model template.
    """
    label: str = 'ABBSVC2' if name is None else name
    selected: Abbsvc2Parameters = Abbsvc2Parameters() if parameters is None else parameters
    if min(selected.t4, selected.ts, selected.tth, selected.tll1, selected.tll2) < 0.0:
        raise ValueError('ABBSVC2 time constants must be nonnegative')
    elif selected.b1min >= selected.b1max:
        raise ValueError('ABBSVC2 requires B1MIN < B1MAX')
    elif selected.k == 0.0 or not math.isfinite(selected.k):
        raise ValueError('ABBSVC2 requires nonzero finite K')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vr: Var = c.input('Vr', Const(1.0))
    vi: Var = c.input('Vi', Const(0.0))
    vothsg: Var = c.input('Vothsg', Const(0.0))

    t4_v: Var = c.parameter('T4', selected.t4)
    ts_v: Var = c.parameter('TS', selected.ts)
    tth_v: Var = c.parameter('TTH', selected.tth)
    xcc_v: Var = c.parameter('XCC', selected.xcc)
    tll1_v: Var = c.parameter('TLL1', selected.tll1)
    tll2_v: Var = c.parameter('TLL2', selected.tll2)
    b1max_v: Var = c.parameter('B1MAX', selected.b1max)
    b1min_v: Var = c.parameter('B1MIN', selected.b1min)
    k_v: Var = c.parameter('K', selected.k)

    base_scale: float = mbase / s_b
    eps_v: Const = Const(1e-4)
    vm_sq: Expr = sym.max(vr * vr + vi * vi, eps_v * eps_v)
    vm: Var = c.algebraic('Vm', sym.sqrt(vm_sq), Const(1.0))

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)

    b0_expr: Expr = q_out / (vm_sq * Const(base_scale))
    c.block.init_eqs[vref] = vm + b0_expr / k_v + xcc_v * b0_expr * vm

    vt_lag: Var = c.lag('Vt_lag', vm, t4_v, selected.t4, vm)
    b_state: Var = vf.add_var('B_' + label)
    err: Expr = vref + vothsg - vt_lag - xcc_v * b_state * vm
    ll: Var = c.lead_lag('LeadLag', err, tll1_v, tll2_v, selected.tll1, selected.tll2, b0_expr / k_v)
    b_reg: Var = c.lag('B_reg', sym.hard_sat(k_v * ll, b1min_v, b1max_v), ts_v, selected.ts, b0_expr)
    c.lag('B_thyr', b_reg, tth_v, selected.tth, b0_expr, output=b_state)

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out)
    c.block.algebraic_eqs.append(q_out - b_state * vm_sq * Const(base_scale))
    c.block.init_eqs[p_out] = Const(0.0)

    template: RmsModelTemplate = c.finish((p_out, q_out, b_state), 'ABBSVC2 static var compensator RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
