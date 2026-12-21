# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""URHIDT Hydro static excitation system with IFD and commutation drop RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class UrhidtParameters:
    """Store all 30 constants from the URHIDT parameter table."""

    __slots__ = (
        'kdv', 'tdv', 'ki', 'tdi', 'tie', 'kdi', 'kd2i', 'kdifd', 'tdifd',
        'tr', 'vimax', 'vimin', 'tb', 'tc', 'tb1', 'tc1', 'ka', 'taw',
        'vamax', 'vamin', 'a', 'tb2', 'kir', 'ilr', 'xe',
        'vlothrsh', 'tlodelay', 'taf', 'vhithrsh', 'b',
    )

    def __init__(
            self,
            kdv: float = 0.0,
            tdv: float = 0.0,
            ki: float = 0.0,
            tdi: float = 0.0,
            tie: float = 0.0,
            kdi: float = 0.0,
            kd2i: float = 0.0,
            kdifd: float = 0.0,
            tdifd: float = 0.0,
            tr: float = 0.02,
            vimax: float = 0.2,
            vimin: float = -0.2,
            tb: float = 5.0,
            tc: float = 1.0,
            tb1: float = 0.0,
            tc1: float = 0.0,
            ka: float = 200.0,
            taw: float = 0.05,
            vamax: float = 6.0,
            vamin: float = -6.0,
            a: float = 0.0,
            tb2: float = 0.0,
            kir: float = 0.0,
            ilr: float = 5.0,
            xe: float = 0.05,
            vlothrsh: float = 0.7,
            tlodelay: float = 0.1,
            taf: float = 0.05,
            vhithrsh: float = 1.2,
            b: float = 0.0,
    ) -> None:
        """Store URHIDT transducer, dual lead-lag, AVR, and field-current limiter constants."""
        self.kdv: float = kdv
        self.tdv: float = tdv
        self.ki: float = ki
        self.tdi: float = tdi
        self.tie: float = tie
        self.kdi: float = kdi
        self.kd2i: float = kd2i
        self.kdifd: float = kdifd
        self.tdifd: float = tdifd
        self.tr: float = tr
        self.vimax: float = vimax
        self.vimin: float = vimin
        self.tb: float = tb
        self.tc: float = tc
        self.tb1: float = tb1
        self.tc1: float = tc1
        self.ka: float = ka
        self.taw: float = taw
        self.vamax: float = vamax
        self.vamin: float = vamin
        self.a: float = a
        self.tb2: float = tb2
        self.kir: float = kir
        self.ilr: float = ilr
        self.xe: float = xe
        self.vlothrsh: float = vlothrsh
        self.tlodelay: float = tlodelay
        self.taf: float = taf
        self.vhithrsh: float = vhithrsh
        self.b: float = b


def build_urhidt_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: UrhidtParameters | None = None,
) -> RmsModelTemplate:
    """Build the URHIDT static excitation system RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 30-constant URHIDT parameter container.
    :return: Configured URHIDT RMS model template.
    """
    label: str = 'URHIDT' if name is None else name
    selected: UrhidtParameters = UrhidtParameters() if parameters is None else parameters
    if min(selected.tr, selected.tb, selected.tc, selected.tb1, selected.tc1, selected.taw, selected.xe) < 0.0:
        raise ValueError('URHIDT time constants and XE must be nonnegative')
    elif selected.vamin >= selected.vamax or selected.vimin >= selected.vimax:
        raise ValueError('URHIDT requires VAMIN < VAMAX and VIMIN < VIMAX')
    elif selected.ka == 0.0 or not math.isfinite(selected.ka):
        raise ValueError('URHIDT requires nonzero finite KA')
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
    tb_v: Var = c.parameter('TB', selected.tb)
    tc_v: Var = c.parameter('TC', selected.tc)
    tb1_v: Var = c.parameter('TB1', selected.tb1)
    tc1_v: Var = c.parameter('TC1', selected.tc1)
    ka_v: Var = c.parameter('KA', selected.ka)
    taw_v: Var = c.parameter('TAW', selected.taw)
    vamax_v: Var = c.parameter('VAMAX', selected.vamax)
    vamin_v: Var = c.parameter('VAMIN', selected.vamin)
    kir_v: Var = c.parameter('KIR', selected.kir)
    ilr_v: Var = c.parameter('ILR', selected.ilr)
    xe_v: Var = c.parameter('XE', selected.xe)

    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)
    va0: Expr = efd0 + xe_v * ifd
    c.block.init_eqs[vref] = ec + va0 / ka_v

    ec_lag: Var = c.lag('Ec_lag', ec, tr_v, selected.tr, ec)
    err: Expr = sym.hard_sat(vref + vothsg + vuel + voel - ec_lag, vimin_v, vimax_v)
    ll1: Var = c.lead_lag('LeadLag1', err, tc_v, tb_v, selected.tc, selected.tb, va0 / ka_v)
    ll2: Var = c.lead_lag('LeadLag2', ll1, tc1_v, tb1_v, selected.tc1, selected.tb1, va0 / ka_v)
    va: Var = c.lag('Va_lag', ka_v * ll2, taw_v, selected.taw, va0, vamin_v, vamax_v)

    ifd_lim: Expr = kir_v * sym.max(ifd - ilr_v, Const(0.0))
    efd: Var = c.algebraic('Efd', va * ec - xe_v * ifd - ifd_lim, efd0)

    template: RmsModelTemplate = c.finish((efd,), 'URHIDT static excitation system RMS model')
    template.tpe = DeviceType.ExciterDevice
    return template
