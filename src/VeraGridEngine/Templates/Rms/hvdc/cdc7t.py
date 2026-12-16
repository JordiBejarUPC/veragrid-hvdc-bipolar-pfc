# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CDC7T detailed RLC DC-circuit two-terminal LCC HVDC RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Cdc7tParameters:
    """Store DC-circuit and transducer constants from the CDC7T parameter table."""

    __slots__ = (
        'ts_vdc', 'ts_idc', 'lrr', 'rrr', 'lri', 'rri',
        'lohr', 'rohr', 'lohi', 'rohi', 'ldcc', 'rdcc', 'cdcc',
    )

    def __init__(
            self,
            ts_vdc: float = 0.02,
            ts_idc: float = 0.02,
            lrr: float = 0.3,
            rrr: float = 0.01,
            lri: float = 0.3,
            rri: float = 0.01,
            lohr: float = 0.2,
            rohr: float = 0.02,
            lohi: float = 0.2,
            rohi: float = 0.02,
            ldcc: float = 0.1,
            rdcc: float = 0.01,
            cdcc: float = 0.05,
    ) -> None:
        """Store CDC7T transducer lags and rectifier/line/cable/inverter RLC constants."""
        self.ts_vdc: float = ts_vdc
        self.ts_idc: float = ts_idc
        self.lrr: float = lrr
        self.rrr: float = rrr
        self.lri: float = lri
        self.rri: float = rri
        self.lohr: float = lohr
        self.rohr: float = rohr
        self.lohi: float = lohi
        self.rohi: float = rohi
        self.ldcc: float = ldcc
        self.rdcc: float = rdcc
        self.cdcc: float = cdcc


def build_cdc7t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Cdc7tParameters | None = None,
) -> RmsModelTemplate:
    """Build the CDC7T detailed DC-circuit two-terminal HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CDC7T parameter container.
    :return: Configured CDC7T RMS model template.
    """
    label: str = 'CDC7T' if name is None else name
    selected: Cdc7tParameters = Cdc7tParameters() if parameters is None else parameters
    if min(selected.ts_vdc, selected.ts_idc, selected.cdcc) < 0.0:
        raise ValueError('CDC7T time constants and capacitance must be nonnegative')
    elif not math.isfinite(selected.lrr + selected.lri + selected.cdcc):
        raise ValueError('CDC7T circuit parameters must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm_rec: Var = c.input('VmRec', Const(1.0))
    vm_inv: Var = c.input('VmInv', Const(1.0))
    pf0: Var = c.input('Pf0', Const(1.0))

    ts_vdc_v: Var = c.parameter('TS_VDC', selected.ts_vdc)
    ts_idc_v: Var = c.parameter('TS_IDC', selected.ts_idc)
    lr_tot_v: Var = c.parameter('LR_TOT', max(selected.lrr + selected.lohr, 0.05))
    rr_tot_v: Var = c.parameter('RR_TOT', selected.rrr + selected.rohr)
    li_tot_v: Var = c.parameter('LI_TOT', max(selected.lri + selected.lohi + selected.ldcc, 0.05))
    ri_tot_v: Var = c.parameter('RI_TOT', selected.rri + selected.rohi + selected.rdcc)
    cdcc_v: Var = c.parameter('CDCC', max(selected.cdcc, 0.01))

    idc0: Expr = pf0 / sym.max(vm_inv, Const(0.1))
    vdc_mid: Var = vf.add_var('VdcMid_' + label)
    idc_rec: Var = vf.add_var('IdcRec_' + label)
    idc_inv: Var = vf.add_var('IdcInv_' + label)

    vrec_f: Var = c.lag('Vrec_f', vm_rec, ts_vdc_v, selected.ts_vdc, vm_rec)
    vinv_f: Var = c.lag('Vinv_f', vm_inv, ts_vdc_v, selected.ts_vdc, vm_inv)
    vdc_ord_rec: Expr = vinv_f + (rr_tot_v + ri_tot_v) * idc0
    c.differential(idc_rec, (vdc_ord_rec * vrec_f - vdc_mid - rr_tot_v * idc_rec) / lr_tot_v, idc0)
    c.differential(vdc_mid, (idc_rec - idc_inv) / cdcc_v, vinv_f + ri_tot_v * idc0)
    c.differential(idc_inv, (vdc_mid - vinv_f - ri_tot_v * idc_inv) / li_tot_v, idc0)

    idc_meas: Var = c.lag('IdcMeas', idc_inv, ts_idc_v, selected.ts_idc, idc0)
    pf: Var = c.algebraic('Pf', idc_rec * vrec_f, pf0)
    pt: Var = c.algebraic('Pt', -idc_inv * vinv_f, -pf0)
    qf: Var = c.algebraic('Qf', Const(0.5) * pf, Const(0.5) * pf0)
    qt: Var = c.algebraic('Qt', Const(0.5) * pf, Const(0.5) * pf0)

    template: RmsModelTemplate = c.finish((pf, pt, qf, qt, idc_meas), 'CDC7T detailed DC-circuit HVDC RMS model')
    template.tpe = DeviceType.HVDCLineDevice
    return template
