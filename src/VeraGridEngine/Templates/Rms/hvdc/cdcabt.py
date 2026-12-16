# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CDCABT detailed LCC HVDC with rectifier/inverter PI loops RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class CdcabtParameters:
    """Store core rectifier, inverter, and DC-line constants from CDCABT."""

    __slots__ = (
        'gammacf', 'vac_no_cf', 'idn', 'curmarg',
        'tidc_r', 'tvdc_r', 'rs_r', 'ls_r', 'l_r',
        'tidc_i', 'tvdc_i', 'rs_i', 'ls_i', 'l_i',
    )

    def __init__(
            self,
            gammacf: float = 10.0,
            vac_no_cf: float = 0.85,
            idn: float = 1.0,
            curmarg: float = 0.1,
            tidc_r: float = 0.02,
            tvdc_r: float = 0.02,
            rs_r: float = 0.01,
            ls_r: float = 0.2,
            l_r: float = 0.2,
            tidc_i: float = 0.02,
            tvdc_i: float = 0.02,
            rs_i: float = 0.01,
            ls_i: float = 0.2,
            l_i: float = 0.2,
    ) -> None:
        """Store CDCABT rectifier/inverter transducer, current-margin, and smoothing constants."""
        self.gammacf: float = gammacf
        self.vac_no_cf: float = vac_no_cf
        self.idn: float = idn
        self.curmarg: float = curmarg
        self.tidc_r: float = tidc_r
        self.tvdc_r: float = tvdc_r
        self.rs_r: float = rs_r
        self.ls_r: float = ls_r
        self.l_r: float = l_r
        self.tidc_i: float = tidc_i
        self.tvdc_i: float = tvdc_i
        self.rs_i: float = rs_i
        self.ls_i: float = ls_i
        self.l_i: float = l_i


def build_cdcabt_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: CdcabtParameters | None = None,
) -> RmsModelTemplate:
    """Build the CDCABT two-terminal LCC HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CDCABT parameter container.
    :return: Configured CDCABT RMS model template.
    """
    label: str = 'CDCABT' if name is None else name
    selected: CdcabtParameters = CdcabtParameters() if parameters is None else parameters
    if min(selected.tidc_r, selected.tvdc_r, selected.tidc_i, selected.tvdc_i) < 0.0:
        raise ValueError('CDCABT time constants must be nonnegative')
    elif not math.isfinite(selected.idn + selected.curmarg):
        raise ValueError('CDCABT current settings must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm_rec: Var = c.input('VmRec', Const(1.0))
    vm_inv: Var = c.input('VmInv', Const(1.0))
    pf0: Var = c.input('Pf0', Const(1.0))

    tidc_r_v: Var = c.parameter('TIDC_R', selected.tidc_r)
    tvdc_r_v: Var = c.parameter('TVDC_R', selected.tvdc_r)
    tidc_i_v: Var = c.parameter('TIDC_I', selected.tidc_i)
    tvdc_i_v: Var = c.parameter('TVDC_I', selected.tvdc_i)
    vac_no_cf_v: Var = c.parameter('VAC_NO_CF', selected.vac_no_cf)
    idn_v: Var = c.parameter('IDN', selected.idn)

    vdc_r: Var = c.lag('VdcR', vm_rec, tvdc_r_v, selected.tvdc_r, vm_rec)
    vdc_i: Var = c.lag('VdcI', vm_inv, tvdc_i_v, selected.tvdc_i, vm_inv)
    cf_gate: Expr = sym.heaviside(vm_inv - vac_no_cf_v)
    i_ord: Expr = cf_gate * sym.min(pf0 / sym.max(vdc_i, Const(0.1)), Const(1.2) * idn_v)
    idc_r: Var = c.lag('IdcR', i_ord, tidc_r_v, selected.tidc_r, pf0 / sym.max(vm_inv, Const(0.1)))
    idc_i: Var = c.lag('IdcI', idc_r, tidc_i_v, selected.tidc_i, pf0 / sym.max(vm_inv, Const(0.1)))

    pf: Var = c.algebraic('Pf', idc_r * vdc_r, pf0)
    pt: Var = c.algebraic('Pt', -idc_i * vdc_i, -pf0)
    qf: Var = c.algebraic('Qf', Const(0.5) * pf, Const(0.5) * pf0)
    qt: Var = c.algebraic('Qt', Const(0.5) * pf, Const(0.5) * pf0)

    template: RmsModelTemplate = c.finish((pf, pt, qf, qt, idc_i), 'CDCABT LCC HVDC RMS model')
    template.tpe = DeviceType.HVDCLineDevice
    return template
