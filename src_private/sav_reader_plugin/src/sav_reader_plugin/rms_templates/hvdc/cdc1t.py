# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CDC1T two-terminal LCC HVDC RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Cdc1tParameters:
    """Store core constants from the two-terminal LCC HVDC parameter table."""

    __slots__ = (
        'almin', 'gamn', 'tdc', 'rampr', 'vlow', 'vhigh', 'imin', 'imax',
        'k_p', 't_v', 't_r', 't_i', 'p_ord_max', 'p_ord_min',
    )

    def __init__(
            self,
            almin: float = 5.0,
            gamn: float = 17.0,
            tdc: float = 0.05,
            rampr: float = 1.0,
            vlow: float = 0.4,
            vhigh: float = 0.9,
            imin: float = 0.2,
            imax: float = 1.2,
            k_p: float = 1.0,
            t_v: float = 0.02,
            t_r: float = 0.02,
            t_i: float = 0.02,
            p_ord_max: float = 1.5,
            p_ord_min: float = 0.0,
    ) -> None:
        """Store two-terminal LCC HVDC firing-angle, VDCOL, and DC-line constants."""
        self.almin: float = almin
        self.gamn: float = gamn
        self.tdc: float = tdc
        self.rampr: float = rampr
        self.vlow: float = vlow
        self.vhigh: float = vhigh
        self.imin: float = imin
        self.imax: float = imax
        self.k_p: float = k_p
        self.t_v: float = t_v
        self.t_r: float = t_r
        self.t_i: float = t_i
        self.p_ord_max: float = p_ord_max
        self.p_ord_min: float = p_ord_min


def build_cdc1t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Cdc1tParameters | None = None,
) -> RmsModelTemplate:
    """Build the CDC1T two-terminal LCC HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CDC1T parameter container.
    :return: Configured CDC1T RMS model template.
    """
    label: str = 'CDC1T' if name is None else name
    selected: Cdc1tParameters = Cdc1tParameters() if parameters is None else parameters
    if min(selected.tdc, selected.t_v, selected.t_r, selected.t_i) < 0.0:
        raise ValueError('CDC1T time constants must be nonnegative')
    elif selected.imin >= selected.imax or selected.vlow >= selected.vhigh:
        raise ValueError('CDC1T requires IMIN < IMAX and VLOW < VHIGH')
    elif not math.isfinite(selected.k_p):
        raise ValueError('CDC1T gain must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm_rec: Var = c.input('VmRec', Const(1.0))
    vm_inv: Var = c.input('VmInv', Const(1.0))
    pf0: Var = c.input('Pf0', Const(1.0))

    tdc_v: Var = c.parameter('TDC', selected.tdc)
    tv_v: Var = c.parameter('TV', selected.t_v)
    tr_v: Var = c.parameter('TR', selected.t_r)
    ti_v: Var = c.parameter('TI', selected.t_i)
    vlow_v: Var = c.parameter('VLOW', selected.vlow)
    vhigh_v: Var = c.parameter('VHIGH', selected.vhigh)
    imin_v: Var = c.parameter('IMIN', selected.imin)
    imax_v: Var = c.parameter('IMAX', selected.imax)
    pmax_v: Var = c.parameter('PORDMAX', selected.p_ord_max)
    pmin_v: Var = c.parameter('PORDMIN', selected.p_ord_min)

    vrec_f: Var = c.lag('Vrec_f', vm_rec, tr_v, selected.t_r, vm_rec)
    vinv_f: Var = c.lag('Vinv_f', vm_inv, ti_v, selected.t_i, vm_inv)
    vdc: Var = c.lag('Vdc', vinv_f, tv_v, selected.t_v, vm_inv)

    p_ord: Expr = sym.hard_sat(pf0, pmin_v, pmax_v)
    vdcol_frac: Expr = sym.hard_sat((vdc - vlow_v) / sym.max(vhigh_v - vlow_v, Const(1e-4)), Const(0.0), Const(1.0))
    i_vdcol: Expr = imin_v + (imax_v - imin_v) * vdcol_frac
    i_cmd: Expr = sym.min(p_ord / sym.max(vdc, Const(0.1)), i_vdcol)
    idc: Var = c.lag('Idc', i_cmd, tdc_v, selected.tdc, pf0 / sym.max(vm_inv, Const(0.1)))

    pf: Var = c.algebraic('Pf', idc * vdc * sym.min(Const(1.0), vrec_f / Const(0.8)), pf0)
    pt: Var = c.algebraic('Pt', -pf, -pf0)
    qf: Var = c.algebraic('Qf', Const(0.5) * pf, Const(0.5) * pf0)
    qt: Var = c.algebraic('Qt', Const(0.5) * pf, Const(0.5) * pf0)

    template: RmsModelTemplate = c.finish((pf, pt, qf, qt, idc), 'CDC1T two-terminal HVDC RMS model')
    template.tpe = DeviceType.HVDCLineDevice
    return template
