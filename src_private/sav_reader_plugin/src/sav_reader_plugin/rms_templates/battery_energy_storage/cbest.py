# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
# SPDX-License-Identifier: MPL-2.0
"""CBEST battery energy storage RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class CbestParameters:
    """Store all 12 constants from the CBEST parameter table."""

    __slots__ = (
        'pmax', 'outeff', 'inpeff', 'iacmax', 'kavr',
        't1', 't2', 't3', 't4', 'vmax', 'vmin', 'droop',
    )

    def __init__(
            self,
            pmax: float = 1.0,
            outeff: float = 1.0,
            inpeff: float = 1.0,
            iacmax: float = 1.2,
            kavr: float = 10.0,
            t1: float = 0.02,
            t2: float = 0.1,
            t3: float = 0.1,
            t4: float = 0.02,
            vmax: float = 1.0,
            vmin: float = -1.0,
            droop: float = 0.05,
    ) -> None:
        """Store source-order CBEST storage, current limit, and AVR constants.

        :param pmax: Maximum active power (pu on MBASE).
        :param outeff: Output efficiency (>= 1).
        :param inpeff: Input efficiency (<= 1).
        :param iacmax: Maximum AC current (pu).
        :param kavr: AVR gain.
        :param t1: AVR first lead time constant (s).
        :param t2: AVR first lag time constant (s).
        :param t3: AVR second lead time constant (s, > 0).
        :param t4: AVR second lag time constant (s).
        :param vmax: AVR upper limit (pu).
        :param vmin: AVR lower limit (pu, < 0).
        :param droop: Reactive current droop (pu).
        """
        self.pmax: float = pmax
        self.outeff: float = outeff
        self.inpeff: float = inpeff
        self.iacmax: float = iacmax
        self.kavr: float = kavr
        self.t1: float = t1
        self.t2: float = t2
        self.t3: float = t3
        self.t4: float = t4
        self.vmax: float = vmax
        self.vmin: float = vmin
        self.droop: float = droop


def build_cbest_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: CbestParameters | None = None,
) -> RmsModelTemplate:
    """Build the CBEST battery energy storage RMS template.

    :param vf: Symbol factory owning the model equations.
    :param name: Optional unique model label.
    :param parameters: Optional 12-constant CBEST parameter container.
    :return: Configured RmsModelTemplate for CBEST.
    """
    label: str = 'CBEST' if name is None else name
    selected: CbestParameters = CbestParameters() if parameters is None else parameters
    values: tuple[float, ...] = (
        selected.pmax, selected.outeff, selected.inpeff, selected.iacmax,
        selected.kavr, selected.t1, selected.t2, selected.t3,
        selected.t4, selected.vmax, selected.vmin, selected.droop,
    )
    if not all(math.isfinite(val) for val in values):
        raise ValueError('CBEST parameters must be finite')
    elif selected.pmax <= 0.0 or selected.iacmax <= 0.0:
        raise ValueError('CBEST requires positive PMAX and IACMAX')
    elif selected.outeff < 1.0 or selected.inpeff <= 0.0 or selected.inpeff > 1.0:
        raise ValueError('CBEST requires OUTEFF >= 1 and 0 < INPEFF <= 1')
    elif selected.t3 <= 0.0 or min(selected.t1, selected.t2, selected.t4) < 0.0:
        raise ValueError('CBEST requires T3 > 0 and nonnegative T1, T2, T4')
    elif selected.vmin >= selected.vmax:
        raise ValueError('CBEST requires VMIN < VMAX')
    else:
        pass

    templ: RmsModelTemplate = RmsModelTemplate(name=label)
    templ.tpe = DeviceType.GeneratorDevice

    vr: Var = vf.add_var('Vr_' + label, reference=VarPowerFlowReferenceType.Vr)
    vi: Var = vf.add_var('Vi_' + label, reference=VarPowerFlowReferenceType.Vi)
    paux: Var = vf.add_var('Paux_' + label)
    vothsg: Var = vf.add_var('Vothsg_' + label)

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    vm: Var = vf.add_var('Vm_' + label)
    ip: Var = vf.add_var('Ip_' + label)
    iq: Var = vf.add_var('Iq_' + label)
    e_out: Var = vf.add_var('EnergyOut_' + label)
    e_in: Var = vf.add_var('EnergyIn_' + label)
    e_total: Var = vf.add_var('EnergyTotal_' + label)
    vref: Var = vf.add_var('Vref_' + label)
    pinit: Var = vf.add_var('Pinit_' + label)

    pmax_v: Var = vf.add_var('PMAX_' + label)
    outeff_v: Var = vf.add_var('OUTEFF_' + label)
    inpeff_v: Var = vf.add_var('INPEFF_' + label)
    iacmax_v: Var = vf.add_var('IACMAX_' + label)
    kavr_v: Var = vf.add_var('KAVR_' + label)
    t1_v: Var = vf.add_var('T1_' + label)
    t2_v: Var = vf.add_var('T2_' + label)
    t3_v: Var = vf.add_var('T3_' + label)
    t4_v: Var = vf.add_var('T4_' + label)
    vmax_v: Var = vf.add_var('VMAX_' + label)
    vmin_v: Var = vf.add_var('VMIN_' + label)
    droop_v: Var = vf.add_var('DROOP_' + label)

    zero: Const = Const(0.0)
    eps_v: Const = Const(1e-4)
    vm_expr: Expr = sym.sqrt(sym.max(vr * vr + vi * vi, eps_v * eps_v))
    p_cmd: Expr = sym.hard_sat(pinit + paux, -pmax_v, pmax_v)
    ip_cmd: Expr = sym.hard_sat(p_cmd / vm, -iacmax_v, iacmax_v)

    err: Expr = (vref + vothsg - vm) - droop_v * iq
    avr_drive: Expr = sym.hard_sat(kavr_v * err, vmin_v, vmax_v)

    state_vars: list[Var] = list()
    diff_vars: list[Var] = list()
    state_eqs: list[Expr] = list()
    algebraic_vars: list[Var] = list((p_out, q_out, vm, ip, e_total))
    algebraic_eqs: list[Expr] = list()
    init_eqs: dict[Var, Expr] = dict()

    # Terminal voltage and power relationships
    algebraic_eqs.append(vm - vm_expr)
    algebraic_eqs.append(ip - ip_cmd)
    algebraic_eqs.append(p_out - vm * ip)
    algebraic_eqs.append(q_out - vm * iq)
    algebraic_eqs.append(e_total - (e_out + e_in))

    # Reactive current state driven by AVR output
    d_iq: Var = vf.add_diff_var('d_' + iq.name, base_var=iq)
    state_vars.append(iq)
    diff_vars.append(d_iq)
    state_eqs.append((avr_drive - iq) / t3_v)

    # Energy integration states (charging and discharging)
    d_e_out: Var = vf.add_diff_var('d_' + e_out.name, base_var=e_out)
    d_e_in: Var = vf.add_diff_var('d_' + e_in.name, base_var=e_in)
    state_vars.append(e_out)
    state_vars.append(e_in)
    diff_vars.append(d_e_out)
    diff_vars.append(d_e_in)
    state_eqs.append(sym.max(p_out, zero) * outeff_v)
    state_eqs.append(-sym.max(-p_out, zero) * inpeff_v)

    event_dict: dict[Var, Expr] = dict((
        (pmax_v, Const(selected.pmax)),
        (outeff_v, Const(selected.outeff)),
        (inpeff_v, Const(selected.inpeff)),
        (iacmax_v, Const(selected.iacmax)),
        (kavr_v, Const(selected.kavr)),
        (t1_v, Const(selected.t1)),
        (t2_v, Const(selected.t2)),
        (t3_v, Const(selected.t3)),
        (t4_v, Const(selected.t4)),
        (vmax_v, Const(selected.vmax)),
        (vmin_v, Const(selected.vmin)),
        (droop_v, Const(selected.droop)),
        (pinit, p_out),
        (vref, vm + droop_v * (q_out / vm)),
    ))

    init_eqs[vm] = vm_expr
    init_eqs[ip] = p_out / vm_expr
    init_eqs[iq] = q_out / vm_expr
    init_eqs[e_out] = zero
    init_eqs[e_in] = zero
    init_eqs[e_total] = zero

    block: Block = Block(
        state_vars=state_vars,
        state_eqs=state_eqs,
        diff_vars=diff_vars,
        algebraic_vars=algebraic_vars,
        algebraic_eqs=algebraic_eqs,
        in_vars=list((vr, vi, paux, vothsg)),
        out_vars=list((p_out, q_out, iq, e_total)),
        init_eqs=init_eqs,
        event_dict=event_dict,
    )
    templ.block = block
    templ.comment = 'CBEST battery energy storage model'
    return templ
