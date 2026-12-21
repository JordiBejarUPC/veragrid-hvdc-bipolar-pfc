# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""EXELI static excitation system with power-washout stabilizer RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class ExeliParameters:
    """Store all 16 constants from the EXELI parameter table."""

    __slots__ = (
        'tfv', 'tfi', 'tnu', 'vpu', 'vpi', 'vpnf', 'dpnf',
        'efdmin', 'efdmax', 'xe', 'tw', 'ks1', 'ks2', 'ts1', 'ts2', 'smax',
    )

    def __init__(
            self,
            tfv: float = 0.02,
            tfi: float = 0.02,
            tnu: float = 0.05,
            vpu: float = 100.0,
            vpi: float = 10.0,
            vpnf: float = 1.0,
            dpnf: float = 1.0,
            efdmin: float = -5.0,
            efdmax: float = 5.0,
            xe: float = 0.05,
            tw: float = 5.0,
            ks1: float = 0.0,
            ks2: float = 0.0,
            ts1: float = 0.1,
            ts2: float = 0.1,
            smax: float = 0.1,
    ) -> None:
        """Store EXELI transducer, voltage/current compounding, and washout constants."""
        self.tfv: float = tfv
        self.tfi: float = tfi
        self.tnu: float = tnu
        self.vpu: float = vpu
        self.vpi: float = vpi
        self.vpnf: float = vpnf
        self.dpnf: float = dpnf
        self.efdmin: float = efdmin
        self.efdmax: float = efdmax
        self.xe: float = xe
        self.tw: float = tw
        self.ks1: float = ks1
        self.ks2: float = ks2
        self.ts1: float = ts1
        self.ts2: float = ts2
        self.smax: float = smax


def build_exeli_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: ExeliParameters | None = None,
) -> RmsModelTemplate:
    """Build the EXELI static excitation system RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 16-constant EXELI parameter container.
    :return: Configured EXELI RMS model template.
    """
    label: str = 'EXELI' if name is None else name
    selected: ExeliParameters = ExeliParameters() if parameters is None else parameters
    if min(selected.tfv, selected.tfi, selected.tnu, selected.tw, selected.ts1, selected.ts2, selected.xe) < 0.0:
        raise ValueError('EXELI time constants and XE must be nonnegative')
    elif selected.efdmin >= selected.efdmax:
        raise ValueError('EXELI requires EFDMIN < EFDMAX')
    elif not math.isfinite(selected.vpu):
        raise ValueError('EXELI parameters must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    ec: Var = c.input('Ec', Const(1.0))
    pelec: Var = c.input('Pelec', Const(0.5))
    ifd: Var = c.input('Ifd', Const(1.0))
    vothsg: Var = c.input('Vothsg', Const(0.0))
    efd0: Var = c.input('Efd0', Const(1.0))

    tfv_v: Var = c.parameter('TFV', selected.tfv)
    tfi_v: Var = c.parameter('TFI', selected.tfi)
    tnu_v: Var = c.parameter('TNU', selected.tnu)
    vpu_v: Var = c.parameter('VPU', selected.vpu)
    vpi_v: Var = c.parameter('VPI', selected.vpi)
    vpnf_v: Var = c.parameter('VPNF', selected.vpnf)
    dpnf_v: Var = c.parameter('DPNF', selected.dpnf)
    efdmin_v: Var = c.parameter('EFDMIN', selected.efdmin)
    efdmax_v: Var = c.parameter('EFDMAX', selected.efdmax)
    xe_v: Var = c.parameter('XE', selected.xe)
    tw_v: Var = c.parameter('TW', selected.tw)
    ks1_v: Var = c.parameter('KS1', selected.ks1)
    ks2_v: Var = c.parameter('KS2', selected.ks2)
    ts1_v: Var = c.parameter('TS1', selected.ts1)
    ts2_v: Var = c.parameter('TS2', selected.ts2)
    smax_v: Var = c.parameter('SMAX', selected.smax)
    _ = (vpi_v, vpnf_v, dpnf_v)

    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)
    c.block.init_eqs[vref] = ec + (efd0 + xe_v * ifd) / sym.max(vpu_v, Const(1e-4))

    ec_lag: Var = c.lag('Ec_lag', ec, tfv_v, selected.tfv, ec)
    ifd_lag: Var = c.lag('Ifd_lag', ifd, tfi_v, selected.tfi, ifd)
    p_lag: Var = c.lag('P_lag', pelec, tw_v, selected.tw, pelec)
    p_wash: Var = c.washout('P_wash', p_lag, ts1_v, selected.ts1, ks1_v, Const(0.0))
    p_pss: Var = c.lag('P_pss', ks2_v * p_wash, ts2_v, selected.ts2, Const(0.0))
    pss_lim: Expr = sym.hard_sat(p_pss, -smax_v, smax_v)

    err: Expr = vref + vothsg + pss_lim - ec_lag
    v_reg: Var = c.lag('Vreg', vpu_v * err, tnu_v, selected.tnu, efd0 + xe_v * ifd)
    efd_expr: Expr = sym.hard_sat(v_reg - xe_v * ifd_lag, efdmin_v * ec, efdmax_v * ec)
    efd: Var = c.algebraic('Efd', efd_expr, efd0)

    template: RmsModelTemplate = c.finish((efd,), 'EXELI static excitation system RMS model')
    template.tpe = DeviceType.ExciterDevice
    return template
