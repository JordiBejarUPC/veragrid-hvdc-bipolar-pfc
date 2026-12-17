# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CSTATT STATCOM RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class CstattParameters:
    """Store all 14 constants from the CSTATT parameter table."""

    __slots__ = (
        't1', 't2', 't3', 't4', 'k', 'droop', 'vmax', 'vmin',
        'icmax', 'ilmax', 'vcutout', 'elimit', 'xt', 'acc',
    )

    def __init__(
            self,
            t1: float = 0.0,
            t2: float = 0.0,
            t3: float = 0.02,
            t4: float = 0.02,
            k: float = 100.0,
            droop: float = 0.03,
            vmax: float = 1.0,
            vmin: float = -1.0,
            icmax: float = 1.0,
            ilmax: float = 1.0,
            vcutout: float = 0.2,
            elimit: float = 0.8,
            xt: float = 0.1,
            acc: float = 0.5,
    ) -> None:
        """Store CSTATT regulator, current limit, and transformer constants.

        :param t1: First lead time constant in seconds.
        :param t2: Second lead time constant in seconds.
        :param t3: First lag time constant in seconds.
        :param t4: Second lag time constant in seconds.
        :param k: Voltage regulator gain.
        :param droop: Reactive current droop in per unit.
        :param vmax: Upper regulator voltage limit in per unit.
        :param vmin: Lower regulator voltage limit in per unit.
        :param icmax: Maximum capacitive current in per unit.
        :param ilmax: Maximum inductive current in per unit.
        :param vcutout: Low-voltage cutout threshold in per unit.
        :param elimit: Voltage threshold for current limit derating in per unit.
        :param xt: Coupling transformer reactance in per unit.
        :param acc: Acceleration factor.
        """
        self.t1: float = t1
        self.t2: float = t2
        self.t3: float = t3
        self.t4: float = t4
        self.k: float = k
        self.droop: float = droop
        self.vmax: float = vmax
        self.vmin: float = vmin
        self.icmax: float = icmax
        self.ilmax: float = ilmax
        self.vcutout: float = vcutout
        self.elimit: float = elimit
        self.xt: float = xt
        self.acc: float = acc


def build_cstatt_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: CstattParameters | None = None,
        s_b: float = 100.0e6,
        mbase: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the CSTATT STATCOM RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 14-constant CSTATT parameter container.
    :param s_b: System apparent-power base in VA.
    :param mbase: Device apparent-power base in VA.
    :return: Configured CSTATT RMS model template.
    """
    label: str = 'CSTATT' if name is None else name
    selected: CstattParameters = CstattParameters() if parameters is None else parameters
    vals: tuple[float, ...] = (
        selected.t1, selected.t2, selected.t3, selected.t4, selected.k,
        selected.droop, selected.vmax, selected.vmin, selected.icmax,
        selected.ilmax, selected.vcutout, selected.elimit, selected.xt, selected.acc,
    )
    if not all(math.isfinite(val) for val in vals):
        raise ValueError('CSTATT parameters must be finite')
    elif min(selected.t1, selected.t2, selected.t3, selected.t4, selected.vcutout, selected.elimit) < 0.0:
        raise ValueError('CSTATT time constants and voltage thresholds must be nonnegative')
    elif selected.icmax <= 0.0 or selected.ilmax <= 0.0 or selected.k == 0.0:
        raise ValueError('CSTATT requires positive ICMAX, ILMAX and nonzero K')
    elif selected.vmin >= selected.vmax:
        raise ValueError('CSTATT requires VMIN < VMAX')
    elif s_b <= 0.0 or mbase <= 0.0:
        raise ValueError('CSTATT requires positive S_b and MBASE')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vr: Var = c.input('Vr', Const(1.0))
    vi: Var = c.input('Vi', Const(0.0))
    vothsg: Var = c.input('Vothsg', Const(0.0))

    t1_v: Var = c.parameter('T1', selected.t1)
    t2_v: Var = c.parameter('T2', selected.t2)
    t3_v: Var = c.parameter('T3', selected.t3)
    t4_v: Var = c.parameter('T4', selected.t4)
    k_v: Var = c.parameter('K', selected.k)
    droop_v: Var = c.parameter('DROOP', selected.droop)
    vmax_v: Var = c.parameter('VMAX', selected.vmax)
    vmin_v: Var = c.parameter('VMIN', selected.vmin)
    icmax_v: Var = c.parameter('ICMAX', selected.icmax)
    ilmax_v: Var = c.parameter('ILMAX', selected.ilmax)
    vcut_v: Var = c.parameter('VCUTOUT', selected.vcutout)
    elim_v: Var = c.parameter('ELIMIT', selected.elimit)
    xt_v: Var = c.parameter('XT', selected.xt)
    acc_v: Var = c.parameter('ACC', selected.acc)
    _ = (xt_v, acc_v)

    base_scale: float = mbase / s_b
    eps_v: Const = Const(1e-4)
    vm_expr: Expr = sym.sqrt(sym.max(vr * vr + vi * vi, eps_v * eps_v))
    vm: Var = c.algebraic('Vm', vm_expr, Const(1.0))

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)

    iq0_expr: Expr = q_out / (vm * Const(base_scale))
    c.block.init_eqs[vref] = vm + droop_v * iq0_expr

    iq_state: Var = vf.add_var('Iq_' + label)
    err: Expr = vref + vothsg - vm - droop_v * iq_state
    ll1: Var = c.lead_lag('LeadLag1', err, t1_v, t3_v, selected.t1, selected.t3, Const(0.0))
    ll2: Var = c.lead_lag('LeadLag2', ll1, t2_v, t4_v, selected.t2, selected.t4, Const(0.0))
    v_reg: Expr = sym.hard_sat(k_v * ll2 + vm, vmin_v, vmax_v)

    # Derate reactive current ceiling below ELIMIT and cut out below VCUTOUT.
    derate: Expr = sym.min(Const(1.0), vm / sym.max(elim_v, eps_v))
    cutout_gate: Expr = sym.heaviside(vm - vcut_v)
    iq_cmd: Expr = cutout_gate * sym.hard_sat(
        (v_reg - vm) / sym.max(droop_v, Const(1e-4)),
        -ilmax_v * derate,
        icmax_v * derate,
    )
    c.differential(iq_state, (iq_cmd - iq_state) / Const(0.02), iq0_expr)

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out)
    c.block.algebraic_eqs.append(q_out - vm * iq_state * Const(base_scale))
    c.block.init_eqs[p_out] = Const(0.0)

    template: RmsModelTemplate = c.finish((p_out, q_out, iq_state), 'CSTATT STATCOM RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
