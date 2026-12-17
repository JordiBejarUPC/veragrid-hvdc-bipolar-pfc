# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SVSMO3T2 static var compensator RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class Svsmo3t2Parameters:
    """Store core constants from the SVSMO3T2 parameter table."""

    __slots__ = (
        'xc0', 'tc1', 'tb1', 'kp', 'ki', 'vemax', 'vemin', 't0',
        'imax1', 'bmax', 'bmin', 'ts',
    )

    def __init__(
            self,
            xc0: float = 0.03,
            tc1: float = 0.0,
            tb1: float = 0.02,
            kp: float = 50.0,
            ki: float = 100.0,
            vemax: float = 1.0,
            vemin: float = -1.0,
            t0: float = 0.02,
            imax1: float = 1.0,
            bmax: float = 1.0,
            bmin: float = -1.0,
            ts: float = 0.02,
    ) -> None:
        """Store SVSMO3T2 droop, lead-lag, PI controller, and susceptance limits."""
        self.xc0: float = xc0
        self.tc1: float = tc1
        self.tb1: float = tb1
        self.kp: float = kp
        self.ki: float = ki
        self.vemax: float = vemax
        self.vemin: float = vemin
        self.t0: float = t0
        self.imax1: float = imax1
        self.bmax: float = bmax
        self.bmin: float = bmin
        self.ts: float = ts


def build_svsmo3t2_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Svsmo3t2Parameters | None = None,
        s_b: float = 100.0e6,
        mbase: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the SVSMO3T2 static var compensator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional SVSMO3T2 parameter container.
    :param s_b: System apparent-power base in VA.
    :param mbase: Device apparent-power base in VA.
    :return: Configured SVSMO3T2 RMS model template.
    """
    label: str = 'SVSMO3T2' if name is None else name
    selected: Svsmo3t2Parameters = Svsmo3t2Parameters() if parameters is None else parameters
    if min(selected.tc1, selected.tb1, selected.t0, selected.ts) < 0.0:
        raise ValueError('SVSMO3T2 time constants must be nonnegative')
    elif selected.bmin >= selected.bmax or selected.vemin >= selected.vemax:
        raise ValueError('SVSMO3T2 requires BMIN < BMAX and VEMIN < VEMAX')
    elif s_b <= 0.0 or mbase <= 0.0 or not math.isfinite(selected.kp):
        raise ValueError('SVSMO3T2 requires positive bases and finite gains')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vr: Var = c.input('Vr', Const(1.0))
    vi: Var = c.input('Vi', Const(0.0))
    vothsg: Var = c.input('Vothsg', Const(0.0))

    xc0_v: Var = c.parameter('XC0', selected.xc0)
    tc1_v: Var = c.parameter('TC1', selected.tc1)
    tb1_v: Var = c.parameter('TB1', selected.tb1)
    kp_v: Var = c.parameter('KP', selected.kp)
    ki_v: Var = c.parameter('KI', selected.ki)
    vemax_v: Var = c.parameter('VEMAX', selected.vemax)
    vemin_v: Var = c.parameter('VEMIN', selected.vemin)
    t0_v: Var = c.parameter('T0', selected.t0)
    bmax_v: Var = c.parameter('BMAX', selected.bmax)
    bmin_v: Var = c.parameter('BMIN', selected.bmin)
    ts_v: Var = c.parameter('TS', selected.ts)

    base_scale: float = mbase / s_b
    eps_v: Const = Const(1e-4)
    vm_sq: Expr = sym.max(vr * vr + vi * vi, eps_v * eps_v)
    vm: Var = c.algebraic('Vm', sym.sqrt(vm_sq), Const(1.0))

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)

    b0_expr: Expr = q_out / (vm_sq * Const(base_scale))
    c.block.init_eqs[vref] = vm + xc0_v * b0_expr * vm

    vt_lag: Var = c.lag('Vt_lag', vm, t0_v, selected.t0, vm)
    b_state: Var = vf.add_var('B_' + label)
    err: Expr = sym.hard_sat(vref + vothsg - vt_lag - xc0_v * b_state * vm, vemin_v, vemax_v)
    ll: Var = c.lead_lag('LeadLag', err, tc1_v, tb1_v, selected.tc1, selected.tb1, Const(0.0))

    pi_int: Var = vf.add_var('PiInt_' + label)
    if selected.ki > 0.0:
        c.differential(pi_int, ki_v * ll, b0_expr)
        b_cmd: Expr = sym.hard_sat(kp_v * ll + pi_int, bmin_v, bmax_v)
    else:
        c.block.algebraic_vars.append(pi_int)
        c.block.algebraic_eqs.append(pi_int - b0_expr)
        c.block.init_eqs[pi_int] = b0_expr
        b_cmd: Expr = sym.hard_sat(kp_v * ll, bmin_v, bmax_v)

    c.lag('B_lag', b_cmd, ts_v, selected.ts, b0_expr, output=b_state)

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out)
    c.block.algebraic_eqs.append(q_out - b_state * vm_sq * Const(base_scale))
    c.block.init_eqs[p_out] = Const(0.0)

    template: RmsModelTemplate = c.finish((p_out, q_out, b_state), 'SVSMO3T2 static var compensator RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
