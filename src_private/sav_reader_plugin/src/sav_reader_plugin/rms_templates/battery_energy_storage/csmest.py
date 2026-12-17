# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CSMEST superconducting magnetic energy storage RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class CsmestParameters:
    """Store all 20 constants from the CSMEST parameter table."""

    __slots__ = (
        'l', 'pmax', 'vdcmax', 'vdcmin', 'idcmax1', 'idcmax2', 'idcmin1', 'idcmin2',
        'iacmax', 'k', 'idc0', 'kr', 'kavr', 't1', 't2', 't3', 't4',
        'vmax', 'vmin', 'droop',
    )

    def __init__(
            self,
            l: float = 1.0,
            pmax: float = 1.0,
            vdcmax: float = 1.2,
            vdcmin: float = -1.2,
            idcmax1: float = 1.2,
            idcmax2: float = 1.0,
            idcmin1: float = 0.1,
            idcmin2: float = 0.2,
            iacmax: float = 1.2,
            k: float = 1.0,
            idc0: float = 0.8,
            kr: float = 0.01,
            kavr: float = 10.0,
            t1: float = 0.02,
            t2: float = 0.1,
            t3: float = 0.1,
            t4: float = 0.02,
            vmax: float = 1.0,
            vmin: float = -1.0,
            droop: float = 0.05,
    ) -> None:
        """Store CSMEST coil, converter limits, and AVR constants.

        :param l: Coil inductance in H.
        :param pmax: Maximum active power in pu on MBASE.
        :param vdcmax: Maximum DC voltage in pu.
        :param vdcmin: Minimum DC voltage in pu.
        :param idcmax1: Maximum DC current limit 1 in pu.
        :param idcmax2: Maximum DC current limit 2 in pu.
        :param idcmin1: Minimum DC current limit 1 in pu.
        :param idcmin2: Minimum DC current limit 2 in pu.
        :param iacmax: Maximum AC current in pu.
        :param k: Power-order gain.
        :param idc0: Initial DC coil current in pu.
        :param kr: Coil resistance factor.
        :param kavr: AVR gain.
        :param t1: AVR first lead time constant in seconds.
        :param t2: AVR first lag time constant in seconds.
        :param t3: AVR second lead time constant in seconds.
        :param t4: AVR second lag time constant in seconds.
        :param vmax: AVR upper limit in pu.
        :param vmin: AVR lower limit in pu.
        :param droop: Reactive current droop in pu.
        """
        self.l: float = l
        self.pmax: float = pmax
        self.vdcmax: float = vdcmax
        self.vdcmin: float = vdcmin
        self.idcmax1: float = idcmax1
        self.idcmax2: float = idcmax2
        self.idcmin1: float = idcmin1
        self.idcmin2: float = idcmin2
        self.iacmax: float = iacmax
        self.k: float = k
        self.idc0: float = idc0
        self.kr: float = kr
        self.kavr: float = kavr
        self.t1: float = t1
        self.t2: float = t2
        self.t3: float = t3
        self.t4: float = t4
        self.vmax: float = vmax
        self.vmin: float = vmin
        self.droop: float = droop


def build_csmest_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: CsmestParameters | None = None,
) -> RmsModelTemplate:
    """Build the CSMEST superconducting magnetic energy storage RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 20-constant CSMEST parameter container.
    :return: Configured CSMEST RMS model template.
    """
    label: str = 'CSMEST' if name is None else name
    selected: CsmestParameters = CsmestParameters() if parameters is None else parameters
    vals: tuple[float, ...] = (
        selected.l, selected.pmax, selected.vdcmax, selected.vdcmin,
        selected.idcmax1, selected.idcmax2, selected.idcmin1, selected.idcmin2,
        selected.iacmax, selected.k, selected.idc0, selected.kr, selected.kavr,
        selected.t1, selected.t2, selected.t3, selected.t4, selected.vmax,
        selected.vmin, selected.droop,
    )
    if not all(math.isfinite(val) for val in vals):
        raise ValueError('CSMEST parameters must be finite')
    elif selected.l <= 0.0 or selected.pmax <= 0.0 or selected.iacmax <= 0.0 or selected.t3 <= 0.0:
        raise ValueError('CSMEST requires positive L, PMAX, IACMAX and T3')
    elif selected.vdcmin >= selected.vdcmax or selected.vmin >= selected.vmax:
        raise ValueError('CSMEST voltage limits must be ordered')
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
    idc: Var = vf.add_var('Idc_' + label)
    vdc: Var = vf.add_var('Vdc_' + label)
    vref: Var = vf.add_var('Vref_' + label)
    pinit: Var = vf.add_var('Pinit_' + label)

    l_v: Var = vf.add_var('L_' + label)
    pmax_v: Var = vf.add_var('PMAX_' + label)
    vdcmax_v: Var = vf.add_var('VDCMAX_' + label)
    vdcmin_v: Var = vf.add_var('VDCMIN_' + label)
    idc0_v: Var = vf.add_var('IDC0_' + label)
    kr_v: Var = vf.add_var('KR_' + label)
    iacmax_v: Var = vf.add_var('IACMAX_' + label)
    kavr_v: Var = vf.add_var('KAVR_' + label)
    t3_v: Var = vf.add_var('T3_' + label)
    vmax_v: Var = vf.add_var('VMAX_' + label)
    vmin_v: Var = vf.add_var('VMIN_' + label)
    droop_v: Var = vf.add_var('DROOP_' + label)

    eps_v: Const = Const(1e-4)
    vm_expr: Expr = sym.sqrt(sym.max(vr * vr + vi * vi, eps_v * eps_v))
    p_cmd: Expr = sym.hard_sat(pinit + paux, -pmax_v, pmax_v)
    vdc_expr: Expr = sym.hard_sat(-p_cmd / sym.max(idc, eps_v), vdcmin_v, vdcmax_v)
    p_actual: Expr = -vdc * idc
    ip_expr: Expr = sym.hard_sat(p_actual / vm, -iacmax_v, iacmax_v)
    iq_drive: Expr = sym.hard_sat(kavr_v * (vref + vothsg - vm - droop_v * iq), vmin_v, vmax_v)

    d_idc: Var = vf.add_diff_var('d_' + idc.name, base_var=idc)
    d_iq: Var = vf.add_diff_var('d_' + iq.name, base_var=iq)

    block: Block = Block(
        state_vars=list((idc, iq)),
        diff_vars=list((d_idc, d_iq)),
        state_eqs=list((
            (vdc - kr_v * idc) / l_v,
            (iq_drive - iq) / t3_v,
        )),
        algebraic_vars=list((p_out, q_out, vm, ip, vdc)),
        algebraic_eqs=list((
            vm - vm_expr,
            vdc - vdc_expr,
            ip - ip_expr,
            p_out - vm * ip,
            q_out - vm * iq,
        )),
        in_vars=list((vr, vi, paux, vothsg)),
        out_vars=list((p_out, q_out, iq, idc)),
        init_eqs=dict((
            (vm, vm_expr),
            (idc, idc0_v),
            (vdc, -p_out / sym.max(idc0_v, eps_v)),
            (ip, p_out / vm_expr),
            (iq, q_out / vm_expr),
        )),
        event_dict=dict((
            (l_v, Const(selected.l)),
            (pmax_v, Const(selected.pmax)),
            (vdcmax_v, Const(selected.vdcmax)),
            (vdcmin_v, Const(selected.vdcmin)),
            (idc0_v, Const(selected.idc0)),
            (kr_v, Const(selected.kr)),
            (iacmax_v, Const(selected.iacmax)),
            (kavr_v, Const(selected.kavr)),
            (t3_v, Const(selected.t3)),
            (vmax_v, Const(selected.vmax)),
            (vmin_v, Const(selected.vmin)),
            (droop_v, Const(selected.droop)),
            (pinit, p_out),
            (vref, vm + droop_v * (q_out / vm)),
        )),
    )
    templ.block = block
    templ.comment = 'CSMEST superconducting magnetic energy storage model'
    return templ
