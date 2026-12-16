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
    """Store core constants for the VSCDCT VSC-HVDC model."""

    __slots__ = (
        't_p', 't_q', 'k_pv', 'k_iv', 'imax', 'pmax', 'pmin', 'qmax', 'qmin', 'cdc',
    )

    def __init__(
            self,
            t_p: float = 0.02,
            t_q: float = 0.02,
            k_pv: float = 10.0,
            k_iv: float = 50.0,
            imax: float = 1.2,
            pmax: float = 1.2,
            pmin: float = -1.2,
            qmax: float = 0.6,
            qmin: float = -0.6,
            cdc: float = 0.05,
    ) -> None:
        """Store VSCDCT current-loop, DC-link capacitor, and power limit constants."""
        self.t_p: float = t_p
        self.t_q: float = t_q
        self.k_pv: float = k_pv
        self.k_iv: float = k_iv
        self.imax: float = imax
        self.pmax: float = pmax
        self.pmin: float = pmin
        self.qmax: float = qmax
        self.qmin: float = qmin
        self.cdc: float = cdc


def build_vscdct_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: VscdctParameters | None = None,
) -> RmsModelTemplate:
    """Build the VSCDCT voltage-source converter HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional VSCDCT parameter container.
    :return: Configured VSCDCT RMS model template.
    """
    label: str = 'VSCDCT' if name is None else name
    selected: VscdctParameters = VscdctParameters() if parameters is None else parameters
    if min(selected.t_p, selected.t_q, selected.cdc) < 0.0:
        raise ValueError('VSCDCT time constants and CDC must be nonnegative')
    elif selected.pmin >= selected.pmax or selected.qmin >= selected.qmax:
        raise ValueError('VSCDCT requires PMIN < PMAX and QMIN < QMAX')
    elif not math.isfinite(selected.imax):
        raise ValueError('VSCDCT IMAX must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm_rec: Var = c.input('VmRec', Const(1.0))
    vm_inv: Var = c.input('VmInv', Const(1.0))
    pf0: Var = c.input('Pf0', Const(0.5))
    qf0: Var = c.input('Qf0', Const(0.0))
    qt0: Var = c.input('Qt0', Const(0.0))

    tp_v: Var = c.parameter('TP', selected.t_p)
    tq_v: Var = c.parameter('TQ', selected.t_q)
    pmax_v: Var = c.parameter('PMAX', selected.pmax)
    pmin_v: Var = c.parameter('PMIN', selected.pmin)
    qmax_v: Var = c.parameter('QMAX', selected.qmax)
    qmin_v: Var = c.parameter('QMIN', selected.qmin)

    p_cmd: Expr = sym.hard_sat(pf0, pmin_v, pmax_v)
    qf_cmd: Expr = sym.hard_sat(qf0, qmin_v, qmax_v)
    qt_cmd: Expr = sym.hard_sat(qt0, qmin_v, qmax_v)

    pf: Var = c.lag('Pf', p_cmd * sym.min(Const(1.0), vm_rec), tp_v, selected.t_p, pf0)
    pt: Var = c.algebraic('Pt', -pf * sym.min(Const(1.0), vm_inv), -pf0)
    qf: Var = c.lag('Qf', qf_cmd, tq_v, selected.t_q, qf0)
    qt: Var = c.lag('Qt', qt_cmd, tq_v, selected.t_q, qt0)

    template: RmsModelTemplate = c.finish((pf, pt, qf, qt), 'VSCDCT VSC-HVDC RMS model')
    template.tpe = DeviceType.HVDCLineDevice
    return template
