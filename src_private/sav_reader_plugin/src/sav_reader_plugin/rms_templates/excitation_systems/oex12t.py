# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""OEX12T static excitation system RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Oex12tParameters:
    """Store all 28 constants from the OEX12T parameter table."""

    __slots__ = (
        'tr', 'vimax', 'vimin', 'tc', 'tb', 'ka', 'ta', 'vrmax', 'vrmin',
        'kc', 'kf', 'tf', 'etmin', 'vtmax', 'vtmin', 'limout', 'acon',
        'bcon', 'vemax', 'vemin', 'iflmt', 'kifl', 'etlmt', 'ketl',
        'tl1', 'tl2', 'vomx', 'vomn',
    )

    def __init__(
            self,
            tr: float = 0.02,
            vimax: float = 0.2,
            vimin: float = -0.2,
            tc: float = 1.0,
            tb: float = 5.0,
            ka: float = 200.0,
            ta: float = 0.05,
            vrmax: float = 6.0,
            vrmin: float = -6.0,
            kc: float = 0.1,
            kf: float = 0.0,
            tf: float = 1.0,
            etmin: float = 0.5,
            vtmax: float = 1.2,
            vtmin: float = 0.8,
            limout: float = 0.0,
            acon: float = 0.0,
            bcon: float = 0.0,
            vemax: float = 6.0,
            vemin: float = -6.0,
            iflmt: float = 5.0,
            kifl: float = 1.0,
            etlmt: float = 1.2,
            ketl: float = 1.0,
            tl1: float = 0.0,
            tl2: float = 0.1,
            vomx: float = 6.0,
            vomn: float = -6.0,
    ) -> None:
        """Store OEX12T transducer, AVR, rate feedback, and limiter constants."""
        self.tr: float = tr
        self.vimax: float = vimax
        self.vimin: float = vimin
        self.tc: float = tc
        self.tb: float = tb
        self.ka: float = ka
        self.ta: float = ta
        self.vrmax: float = vrmax
        self.vrmin: float = vrmin
        self.kc: float = kc
        self.kf: float = kf
        self.tf: float = tf
        self.etmin: float = etmin
        self.vtmax: float = vtmax
        self.vtmin: float = vtmin
        self.limout: float = limout
        self.acon: float = acon
        self.bcon: float = bcon
        self.vemax: float = vemax
        self.vemin: float = vemin
        self.iflmt: float = iflmt
        self.kifl: float = kifl
        self.etlmt: float = etlmt
        self.ketl: float = ketl
        self.tl1: float = tl1
        self.tl2: float = tl2
        self.vomx: float = vomx
        self.vomn: float = vomn


def build_oex12t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Oex12tParameters | None = None,
) -> RmsModelTemplate:
    """Build the OEX12T static excitation system RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 28-constant OEX12T parameter container.
    :return: Configured OEX12T RMS model template.
    """
    label: str = 'OEX12T' if name is None else name
    selected: Oex12tParameters = Oex12tParameters() if parameters is None else parameters
    if min(selected.tr, selected.tc, selected.tb, selected.ta, selected.tf, selected.tl1, selected.tl2) < 0.0:
        raise ValueError('OEX12T time constants must be nonnegative')
    elif selected.vrmin >= selected.vrmax or selected.vimin >= selected.vimax:
        raise ValueError('OEX12T requires VRMIN < VRMAX and VIMIN < VIMAX')
    elif selected.ka == 0.0 or not math.isfinite(selected.ka):
        raise ValueError('OEX12T requires nonzero finite KA')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    ec: Var = c.input('Ec', Const(1.0))
    vothsg: Var = c.input('Vothsg', Const(0.0))
    ifd: Var = c.input('Ifd', Const(1.0))
    vuel: Var = c.input('Vuel', Const(0.0))
    voel: Var = c.input('Voel', Const(0.0))
    efd0: Var = c.input('Efd0', Const(1.0))

    tr_v: Var = c.parameter('TR', selected.tr)
    vimax_v: Var = c.parameter('VIMAX', selected.vimax)
    vimin_v: Var = c.parameter('VIMIN', selected.vimin)
    tc_v: Var = c.parameter('TC', selected.tc)
    tb_v: Var = c.parameter('TB', selected.tb)
    ka_v: Var = c.parameter('KA', selected.ka)
    ta_v: Var = c.parameter('TA', selected.ta)
    vrmax_v: Var = c.parameter('VRMAX', selected.vrmax)
    vrmin_v: Var = c.parameter('VRMIN', selected.vrmin)
    kc_v: Var = c.parameter('KC', selected.kc)
    kf_v: Var = c.parameter('KF', selected.kf)
    tf_v: Var = c.parameter('TF', selected.tf)
    vemax_v: Var = c.parameter('VEMAX', selected.vemax)
    vemin_v: Var = c.parameter('VEMIN', selected.vemin)
    vomx_v: Var = c.parameter('VOMX', selected.vomx)
    vomn_v: Var = c.parameter('VOMN', selected.vomn)

    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)
    vr0: Expr = efd0 + kc_v * ifd
    c.block.init_eqs[vref] = ec + vr0 / ka_v

    ec_lag: Var = c.lag('Ec_lag', ec, tr_v, selected.tr, ec)
    vr_state: Var = vf.add_var('Vr_' + label)
    fb_wash: Var = c.washout('Fb_wash', vr_state, tf_v, selected.tf, kf_v, vr0)
    err_raw: Expr = vref + vothsg + vuel + voel - ec_lag - fb_wash
    err: Expr = sym.hard_sat(err_raw, vimin_v, vimax_v)
    ll: Var = c.lead_lag('LeadLag', err, tc_v, tb_v, selected.tc, selected.tb, vr0 / ka_v)
    c.lag('Vr_lag', ka_v * ll, ta_v, selected.ta, vr0, vrmin_v, vrmax_v, output=vr_state)

    efd_raw: Expr = sym.hard_sat(vr_state, vemin_v, vemax_v) - kc_v * ifd
    efd: Var = c.algebraic('Efd', sym.hard_sat(efd_raw, vomn_v, vomx_v), efd0)

    template: RmsModelTemplate = c.finish((efd,), 'OEX12T static excitation system RMS model')
    template.tpe = DeviceType.ExciterDevice
    return template
