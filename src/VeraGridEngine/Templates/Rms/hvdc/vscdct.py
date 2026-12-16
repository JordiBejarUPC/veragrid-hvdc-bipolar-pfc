# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""VSCDCT voltage-source converter HVDC RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class VscdctParameters:
    """Store all 28 constants from the VSCDCT parameter table."""

    __slots__ = (
        'tpo_1', 'ac_vc_limits_1', 'ac_vctrl_kp_1', 'tac_1', 'tacm_1', 'iacmax_1',
        'droop_1', 'vcmx_1', 'xreact_1', 'qmax_1', 'qmin_1', 'ac_vc_kt_1', 'ac_vc_ktp_1',
        'tpo_2', 'ac_vc_limits_2', 'ac_vctrl_kp_2', 'tac_2', 'tacm_2', 'iacmax_2',
        'droop_2', 'vcmx_2', 'xreact_2', 'qmax_2', 'qmin_2', 'ac_vc_kt_2', 'ac_vc_ktp_2',
        'tpo_dcl', 'tpo_lim',
    )

    def __init__(
            self,
            tpo_1: float = 0.02,
            ac_vc_limits_1: float = 1.1,
            ac_vctrl_kp_1: float = 5.0,
            tac_1: float = 0.02,
            tacm_1: float = 0.02,
            iacmax_1: float = 1.2,
            droop_1: float = 0.03,
            vcmx_1: float = 1.1,
            xreact_1: float = 0.1,
            qmax_1: float = 0.6,
            qmin_1: float = -0.6,
            ac_vc_kt_1: float = 1.0,
            ac_vc_ktp_1: float = 0.0,
            tpo_2: float = 0.02,
            ac_vc_limits_2: float = 1.1,
            ac_vctrl_kp_2: float = 5.0,
            tac_2: float = 0.02,
            tacm_2: float = 0.02,
            iacmax_2: float = 1.2,
            droop_2: float = 0.03,
            vcmx_2: float = 1.1,
            xreact_2: float = 0.1,
            qmax_2: float = 0.6,
            qmin_2: float = -0.6,
            ac_vc_kt_2: float = 1.0,
            ac_vc_ktp_2: float = 0.0,
            tpo_dcl: float = 0.05,
            tpo_lim: float = 1.2,
    ) -> None:
        """Store VSCDCT converter-1, converter-2, and DC-link constants."""
        self.tpo_1: float = tpo_1
        self.ac_vc_limits_1: float = ac_vc_limits_1
        self.ac_vctrl_kp_1: float = ac_vctrl_kp_1
        self.tac_1: float = tac_1
        self.tacm_1: float = tacm_1
        self.iacmax_1: float = iacmax_1
        self.droop_1: float = droop_1
        self.vcmx_1: float = vcmx_1
        self.xreact_1: float = xreact_1
        self.qmax_1: float = qmax_1
        self.qmin_1: float = qmin_1
        self.ac_vc_kt_1: float = ac_vc_kt_1
        self.ac_vc_ktp_1: float = ac_vc_ktp_1
        self.tpo_2: float = tpo_2
        self.ac_vc_limits_2: float = ac_vc_limits_2
        self.ac_vctrl_kp_2: float = ac_vctrl_kp_2
        self.tac_2: float = tac_2
        self.tacm_2: float = tacm_2
        self.iacmax_2: float = iacmax_2
        self.droop_2: float = droop_2
        self.vcmx_2: float = vcmx_2
        self.xreact_2: float = xreact_2
        self.qmax_2: float = qmax_2
        self.qmin_2: float = qmin_2
        self.ac_vc_kt_2: float = ac_vc_kt_2
        self.ac_vc_ktp_2: float = ac_vc_ktp_2
        self.tpo_dcl: float = tpo_dcl
        self.tpo_lim: float = tpo_lim


def build_vscdct_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: VscdctParameters | None = None,
) -> RmsModelTemplate:
    """Build the VSCDCT voltage-source converter HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 28-constant VSCDCT parameter container.
    :return: Configured VSCDCT RMS model template.
    """
    label: str = 'VSCDCT' if name is None else name
    selected: VscdctParameters = VscdctParameters() if parameters is None else parameters
    if min(selected.tpo_1, selected.tac_1, selected.tacm_1, selected.tpo_2, selected.tac_2, selected.tacm_2, selected.tpo_dcl) < 0.0:
        raise ValueError('VSCDCT time constants must be nonnegative')
    elif selected.qmin_1 >= selected.qmax_1 or selected.qmin_2 >= selected.qmax_2:
        raise ValueError('VSCDCT requires QMIN < QMAX for both converters')
    elif not math.isfinite(selected.tpo_lim):
        raise ValueError('VSCDCT TPO_LIM must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm_rec: Var = c.input('VmRec', Const(1.0))
    vm_inv: Var = c.input('VmInv', Const(1.0))
    pf0: Var = c.input('Pf0', Const(0.5))
    qf0: Var = c.input('Qf0', Const(0.0))
    qt0: Var = c.input('Qt0', Const(0.0))

    tpo1_v: Var = c.parameter('TPO_1', selected.tpo_1)
    kp1_v: Var = c.parameter('AC_VCTRL_KP_1', selected.ac_vctrl_kp_1)
    tac1_v: Var = c.parameter('TAC_1', selected.tac_1)
    tacm1_v: Var = c.parameter('TACM_1', selected.tacm_1)
    qmax1_v: Var = c.parameter('QMAX_1', selected.qmax_1)
    qmin1_v: Var = c.parameter('QMIN_1', selected.qmin_1)
    tpo2_v: Var = c.parameter('TPO_2', selected.tpo_2)
    kp2_v: Var = c.parameter('AC_VCTRL_KP_2', selected.ac_vctrl_kp_2)
    tac2_v: Var = c.parameter('TAC_2', selected.tac_2)
    tacm2_v: Var = c.parameter('TACM_2', selected.tacm_2)
    qmax2_v: Var = c.parameter('QMAX_2', selected.qmax_2)
    qmin2_v: Var = c.parameter('QMIN_2', selected.qmin_2)
    tpo_dcl_v: Var = c.parameter('TPO_DCL', selected.tpo_dcl)
    tpo_lim_v: Var = c.parameter('TPO_LIM', selected.tpo_lim)

    vm1_f: Var = c.lag('Vm1_f', vm_rec, tacm1_v, selected.tacm_1, vm_rec)
    vm2_f: Var = c.lag('Vm2_f', vm_inv, tacm2_v, selected.tacm_2, vm_inv)
    p_ord: Expr = sym.hard_sat(pf0, -tpo_lim_v, tpo_lim_v)
    p_dc: Var = c.lag('Pdc', p_ord, tpo_dcl_v, selected.tpo_dcl, pf0)
    pf: Var = c.lag('Pf', p_dc * sym.min(Const(1.0), vm1_f), tpo1_v, selected.tpo_1, pf0)
    pt: Var = c.lag('Pt', -p_dc * sym.min(Const(1.0), vm2_f), tpo2_v, selected.tpo_2, -pf0)

    qf_cmd: Expr = sym.hard_sat(qf0 + kp1_v * (vm_rec - vm1_f), qmin1_v, qmax1_v)
    qt_cmd: Expr = sym.hard_sat(qt0 + kp2_v * (vm_inv - vm2_f), qmin2_v, qmax2_v)
    qf: Var = c.lag('Qf', qf_cmd, tac1_v, selected.tac_1, qf0, qmin1_v, qmax1_v)
    qt: Var = c.lag('Qt', qt_cmd, tac2_v, selected.tac_2, qt0, qmin2_v, qmax2_v)

    template: RmsModelTemplate = c.finish((pf, pt, qf, qt), 'VSCDCT VSC-HVDC RMS model')
    template.tpe = DeviceType.HVDCLineDevice
    return template
