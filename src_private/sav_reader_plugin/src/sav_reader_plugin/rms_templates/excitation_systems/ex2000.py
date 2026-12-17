# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""EX2000 digital excitation system RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Templates.Rms.excitation_systems.ieeex1_ieeest_rms_template import (
    quadratic_saturation_coefficients,
)
from VeraGridEngine.Templates.Rms.synchronous_machines.genrou_exc_gov_rms_template import (
    esst3a_fex,
)
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Ex2000Parameters:
    """Store all 45 constants from the EX2000 parameter table."""

    __slots__ = (
        'kpr', 'kir', 'vrmax', 'vrmin', 'kpa', 'kia', 'vamax', 'vamin',
        'kp', 'kl', 'te', 'vfemax', 'ke', 'kc', 'kd', 'kf1', 'kf2',
        'e1', 's1', 'e2', 's2', 'kvhz', 'krcc', 'tr',
        'ifdref1', 'ifdref2', 'ifdref3', 'ifdref4',
        'i1', 't1', 'i2', 't2', 'i3', 't3', 'i4', 't4',
        'tlead', 'tlag', 'kpifd', 'kiifd', 'ifdlimp', 'ifdlimn',
        'ifdadvlim', 'vemin', 'reflimp',
    )

    def __init__(
            self,
            kpr: float = 10.0,
            kir: float = 5.0,
            vrmax: float = 5.0,
            vrmin: float = -5.0,
            kpa: float = 5.0,
            kia: float = 2.0,
            vamax: float = 6.0,
            vamin: float = -6.0,
            kp: float = 1.0,
            kl: float = 0.0,
            te: float = 0.5,
            vfemax: float = 6.0,
            ke: float = 1.0,
            kc: float = 0.1,
            kd: float = 0.1,
            kf1: float = 0.0,
            kf2: float = 0.0,
            e1: float = 3.0,
            s1: float = 0.1,
            e2: float = 4.0,
            s2: float = 0.3,
            kvhz: float = 1.0,
            krcc: float = 0.0,
            tr: float = 0.02,
            ifdref1: float = 2.0,
            ifdref2: float = 2.0,
            ifdref3: float = 2.0,
            ifdref4: float = 2.0,
            i1: float = 2.5,
            t1: float = 10.0,
            i2: float = 3.0,
            t2: float = 5.0,
            i3: float = 3.5,
            t3: float = 2.0,
            i4: float = 4.0,
            t4: float = 1.0,
            tlead: float = 0.0,
            tlag: float = 0.0,
            kpifd: float = 1.0,
            kiifd: float = 1.0,
            ifdlimp: float = 5.0,
            ifdlimn: float = -5.0,
            ifdadvlim: float = 5.0,
            vemin: float = 0.0,
            reflimp: float = 1.15,
    ) -> None:
        """Store EX2000 dual-PI regulator, exciter field, and OEL/IFD limiter constants."""
        self.kpr: float = kpr
        self.kir: float = kir
        self.vrmax: float = vrmax
        self.vrmin: float = vrmin
        self.kpa: float = kpa
        self.kia: float = kia
        self.vamax: float = vamax
        self.vamin: float = vamin
        self.kp: float = kp
        self.kl: float = kl
        self.te: float = te
        self.vfemax: float = vfemax
        self.ke: float = ke
        self.kc: float = kc
        self.kd: float = kd
        self.kf1: float = kf1
        self.kf2: float = kf2
        self.e1: float = e1
        self.s1: float = s1
        self.e2: float = e2
        self.s2: float = s2
        self.kvhz: float = kvhz
        self.krcc: float = krcc
        self.tr: float = tr
        self.ifdref1: float = ifdref1
        self.ifdref2: float = ifdref2
        self.ifdref3: float = ifdref3
        self.ifdref4: float = ifdref4
        self.i1: float = i1
        self.t1: float = t1
        self.i2: float = i2
        self.t2: float = t2
        self.i3: float = i3
        self.t3: float = t3
        self.i4: float = i4
        self.t4: float = t4
        self.tlead: float = tlead
        self.tlag: float = tlag
        self.kpifd: float = kpifd
        self.kiifd: float = kiifd
        self.ifdlimp: float = ifdlimp
        self.ifdlimn: float = ifdlimn
        self.ifdadvlim: float = ifdadvlim
        self.vemin: float = vemin
        self.reflimp: float = reflimp


def build_ex2000_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Ex2000Parameters | None = None,
) -> RmsModelTemplate:
    """Build the EX2000 digital excitation system RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 45-constant EX2000 parameter container.
    :return: Configured EX2000 RMS model template.
    """
    label: str = 'EX2000' if name is None else name
    selected: Ex2000Parameters = Ex2000Parameters() if parameters is None else parameters
    if selected.te <= 0.0:
        raise ValueError('EX2000 requires positive TE')
    elif selected.vrmin >= selected.vrmax or selected.vamin >= selected.vamax:
        raise ValueError('EX2000 requires VRMIN < VRMAX and VAMIN < VAMAX')
    elif not math.isfinite(selected.kpr) or not math.isfinite(selected.kpa):
        raise ValueError('EX2000 gains must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    ec: Var = c.input('Ec', Const(1.0))
    vothsg: Var = c.input('Vothsg', Const(0.0))
    ifd: Var = c.input('Ifd', Const(1.0))
    vuel: Var = c.input('Vuel', Const(-1e4))
    voel: Var = c.input('Voel', Const(1e4))
    efd0: Var = c.input('Efd0', Const(1.0))

    kpr_v: Var = c.parameter('KPR', selected.kpr)
    kir_v: Var = c.parameter('KIR', selected.kir)
    vrmax_v: Var = c.parameter('VRMAX', selected.vrmax)
    vrmin_v: Var = c.parameter('VRMIN', selected.vrmin)
    kpa_v: Var = c.parameter('KPA', selected.kpa)
    kia_v: Var = c.parameter('KIA', selected.kia)
    vamax_v: Var = c.parameter('VAMAX', selected.vamax)
    vamin_v: Var = c.parameter('VAMIN', selected.vamin)
    kp_v: Var = c.parameter('KP', selected.kp)
    te_v: Var = c.parameter('TE', selected.te)
    vfemax_v: Var = c.parameter('VFEMAX', selected.vfemax)
    ke_v: Var = c.parameter('KE', selected.ke)
    kc_v: Var = c.parameter('KC', selected.kc)
    kd_v: Var = c.parameter('KD', selected.kd)
    tr_v: Var = c.parameter('TR', selected.tr)
    vemin_v: Var = c.parameter('VEMIN', selected.vemin)
    _ = (vuel, voel, kp_v)

    sat_a: float
    sat_b: float
    sat_a, sat_b = quadratic_saturation_coefficients(selected.e1, selected.s1, selected.e2, selected.s2)

    ve_state: Var = vf.add_var('Ve_' + label)
    ve_init: Expr = efd0
    vr_init: Expr = ke_v * ve_init + kd_v * ifd
    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)
    c.block.init_eqs[vref] = ec

    ec_lag: Var = c.lag('Ec_lag', ec, tr_v, selected.tr, ec)
    err: Expr = vref + vothsg - ec_lag
    vr_int: Var = vf.add_var('VrInt_' + label)
    vr_val: Expr = sym.hard_sat(kpr_v * err + vr_int, vrmin_v, vrmax_v)
    if selected.kir > 0.0:
        c.differential(vr_int, kir_v * err, vr_init)
    else:
        c.block.algebraic_vars.append(vr_int)
        c.block.algebraic_eqs.append(vr_int - vr_init)
        c.block.init_eqs[vr_int] = vr_init

    va_err: Expr = vr_val - vr_init
    va_int: Var = vf.add_var('VaInt_' + label)
    va_val: Expr = sym.hard_sat(kpa_v * va_err + va_int, vamin_v, vamax_v)
    if selected.kia > 0.0:
        c.differential(va_int, kia_v * va_err, vr_init)
    else:
        c.block.algebraic_vars.append(va_int)
        c.block.algebraic_eqs.append(va_int - vr_init)
        c.block.init_eqs[va_int] = vr_init

    sat_expr: Expr = Const(sat_b) * sym.max(ve_state - Const(sat_a), Const(0.0)) ** 2
    vfe_expr: Expr = ke_v * ve_state + kd_v * ifd + sat_expr
    c.differential(ve_state, (va_val - vfe_expr) / te_v, ve_init, vemin_v, vfemax_v)

    efd_expr: Expr = ve_state * esst3a_fex(sym.safe_divide(kc_v * ifd, ve_state, Const(1.0)))
    efd: Var = c.algebraic('Efd', efd_expr, efd0)

    template: RmsModelTemplate = c.finish((efd, ve_state), 'EX2000 digital excitation system RMS model')
    template.tpe = DeviceType.ExciterDevice
    return template
