# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CDC4T two-terminal LCC HVDC with 3-segment VDCOL and block/bypass RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Cdc4tParameters:
    """Store all 22 constants from the CDC4T parameter table."""

    __slots__ = (
        'alfdy', 'gamdya', 'tvdc', 'tidc', 'vblock', 'vunbl', 'tblock',
        'vbypas', 'vunby', 'tbypas', 'rsvolt', 'rscur', 'vramp', 'cramp',
        'c0', 'v1', 'c1', 'v2', 'c2', 'v3', 'c3', 'tcmode',
    )

    def __init__(
            self,
            alfdy: float = 5.0,
            gamdya: float = 17.0,
            tvdc: float = 0.02,
            tidc: float = 0.02,
            vblock: float = 0.3,
            vunbl: float = 0.6,
            tblock: float = 0.05,
            vbypas: float = 0.4,
            vunby: float = 0.7,
            tbypas: float = 0.05,
            rsvolt: float = 0.0,
            rscur: float = 0.0,
            vramp: float = 0.2,
            cramp: float = 1.0,
            c0: float = 0.2,
            v1: float = 0.4,
            c1: float = 0.3,
            v2: float = 0.7,
            c2: float = 0.8,
            v3: float = 0.9,
            c3: float = 1.1,
            tcmode: float = 0.0,
    ) -> None:
        """Store CDC4T firing-angle, transducer, block/bypass, and 3-segment VDCOL constants."""
        self.alfdy: float = alfdy
        self.gamdya: float = gamdya
        self.tvdc: float = tvdc
        self.tidc: float = tidc
        self.vblock: float = vblock
        self.vunbl: float = vunbl
        self.tblock: float = tblock
        self.vbypas: float = vbypas
        self.vunby: float = vunby
        self.tbypas: float = tbypas
        self.rsvolt: float = rsvolt
        self.rscur: float = rscur
        self.vramp: float = vramp
        self.cramp: float = cramp
        self.c0: float = c0
        self.v1: float = v1
        self.c1: float = c1
        self.v2: float = v2
        self.c2: float = c2
        self.v3: float = v3
        self.c3: float = c3
        self.tcmode: float = tcmode


def _vdcol_three_segment(
        v_meas: Expr,
        c0: Var,
        v1: Var,
        c1: Var,
        v2: Var,
        c2: Var,
        v3: Var,
        c3: Var,
) -> Expr:
    """Evaluate 3-breakpoint piecewise-linear VDCOL current ceiling."""
    eps: Const = Const(1e-4)
    s1: Expr = sym.hard_sat((v_meas - v1) / sym.max(v2 - v1, eps), Const(0.0), Const(1.0))
    s2: Expr = sym.hard_sat((v_meas - v2) / sym.max(v3 - v2, eps), Const(0.0), Const(1.0))
    low_gate: Expr = sym.heaviside(v_meas - v1)
    seg1: Expr = c1 + (c2 - c1) * s1 + (c3 - c2) * s2
    return c0 + low_gate * (seg1 - c0)


def build_cdc4t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Cdc4tParameters | None = None,
) -> RmsModelTemplate:
    """Build the CDC4T two-terminal LCC HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 22-constant CDC4T parameter container.
    :return: Configured CDC4T RMS model template.
    """
    label: str = 'CDC4T' if name is None else name
    selected: Cdc4tParameters = Cdc4tParameters() if parameters is None else parameters
    if min(selected.tvdc, selected.tidc, selected.tblock, selected.tbypas) < 0.0:
        raise ValueError('CDC4T time constants must be nonnegative')
    elif not math.isfinite(selected.c0 + selected.c1 + selected.c2 + selected.c3):
        raise ValueError('CDC4T VDCOL limits must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm_rec: Var = c.input('VmRec', Const(1.0))
    vm_inv: Var = c.input('VmInv', Const(1.0))
    pf0: Var = c.input('Pf0', Const(1.0))

    tvdc_v: Var = c.parameter('TVDC', selected.tvdc)
    tidc_v: Var = c.parameter('TIDC', selected.tidc)
    vblock_v: Var = c.parameter('VBLOCK', selected.vblock)
    vbypas_v: Var = c.parameter('VBYPAS', selected.vbypas)
    c0_v: Var = c.parameter('C0', selected.c0)
    v1_v: Var = c.parameter('V1', selected.v1)
    c1_v: Var = c.parameter('C1', selected.c1)
    v2_v: Var = c.parameter('V2', selected.v2)
    c2_v: Var = c.parameter('C2', selected.c2)
    v3_v: Var = c.parameter('V3', selected.v3)
    c3_v: Var = c.parameter('C3', selected.c3)

    vdc: Var = c.lag('Vdc', vm_inv, tvdc_v, selected.tvdc, vm_inv)
    i_vdcol: Expr = _vdcol_three_segment(vdc, c0_v, v1_v, c1_v, v2_v, c2_v, v3_v, c3_v)
    gate_unblocked: Expr = sym.heaviside(vm_rec - vblock_v) * sym.heaviside(vm_inv - vbypas_v)
    i_ord: Expr = gate_unblocked * sym.min(pf0 / sym.max(vdc, Const(0.1)), i_vdcol)
    idc: Var = c.lag('Idc', i_ord, tidc_v, selected.tidc, pf0 / sym.max(vm_inv, Const(0.1)))

    pf: Var = c.algebraic('Pf', idc * vdc * sym.min(Const(1.0), vm_rec / Const(0.8)), pf0)
    pt: Var = c.algebraic('Pt', -pf, -pf0)
    qf: Var = c.algebraic('Qf', Const(0.5) * pf, Const(0.5) * pf0)
    qt: Var = c.algebraic('Qt', Const(0.5) * pf, Const(0.5) * pf0)

    template: RmsModelTemplate = c.finish((pf, pt, qf, qt, idc), 'CDC4T two-terminal HVDC RMS model')
    template.tpe = DeviceType.HVDCLineDevice
    return template
