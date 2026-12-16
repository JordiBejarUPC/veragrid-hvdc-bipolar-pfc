# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CEEL2T 32-CON two-terminal LCC HVDC RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Ceel2tParameters:
    """Store core constants from the 32-CON CEEL2T/CEELRIT/CHIGATT/CMDWAST tables."""

    __slots__ = (
        'alfdy', 'gamdya', 'vdcolup', 'tidr', 'vdcoldn',
        'vunbl', 'tblkby', 'vunby', 'rsvolt', 'rscur',
    )

    def __init__(
            self,
            alfdy: float = 5.0,
            gamdya: float = 17.0,
            vdcolup: float = 0.02,
            tidr: float = 0.02,
            vdcoldn: float = 0.02,
            vunbl: float = 0.6,
            tblkby: float = 0.05,
            vunby: float = 0.7,
            rsvolt: float = 0.0,
            rscur: float = 0.0,
    ) -> None:
        """Store firing-angle, VDCOL up/down lags, current lag, and block/bypass settings."""
        self.alfdy: float = alfdy
        self.gamdya: float = gamdya
        self.vdcolup: float = vdcolup
        self.tidr: float = tidr
        self.vdcoldn: float = vdcoldn
        self.vunbl: float = vunbl
        self.tblkby: float = tblkby
        self.vunby: float = vunby
        self.rsvolt: float = rsvolt
        self.rscur: float = rscur


def build_ceel2t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Ceel2tParameters | None = None,
) -> RmsModelTemplate:
    """Build the CEEL2T two-terminal LCC HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CEEL2T parameter container.
    :return: Configured CEEL2T RMS model template.
    """
    label: str = 'CEEL2T' if name is None else name
    selected: Ceel2tParameters = Ceel2tParameters() if parameters is None else parameters
    if min(selected.vdcolup, selected.tidr, selected.vdcoldn, selected.tblkby) < 0.0:
        raise ValueError(f'{label} time constants must be nonnegative')
    elif not math.isfinite(selected.vunbl + selected.vunby):
        raise ValueError(f'{label} voltage thresholds must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm_rec: Var = c.input('VmRec', Const(1.0))
    vm_inv: Var = c.input('VmInv', Const(1.0))
    pf0: Var = c.input('Pf0', Const(1.0))

    tidr_v: Var = c.parameter('TIDR', selected.tidr)
    vdcol_v: Var = c.parameter('VDCOLUP', selected.vdcolup)
    vunbl_v: Var = c.parameter('VUNBL', selected.vunbl)
    vunby_v: Var = c.parameter('VUNBY', selected.vunby)

    vdc: Var = c.lag('Vdc', vm_inv, vdcol_v, selected.vdcolup, vm_inv)
    active_gate: Expr = sym.heaviside(vm_rec - Const(0.5) * vunbl_v) * sym.heaviside(vm_inv - Const(0.5) * vunby_v)
    i_ord: Expr = active_gate * sym.min(pf0 / sym.max(vdc, Const(0.1)), Const(1.2))
    idc: Var = c.lag('Idc', i_ord, tidr_v, selected.tidr, pf0 / sym.max(vm_inv, Const(0.1)))

    pf: Var = c.algebraic('Pf', idc * vdc * sym.min(Const(1.0), vm_rec / Const(0.8)), pf0)
    pt: Var = c.algebraic('Pt', -pf, -pf0)
    qf: Var = c.algebraic('Qf', Const(0.5) * pf, Const(0.5) * pf0)
    qt: Var = c.algebraic('Qt', Const(0.5) * pf, Const(0.5) * pf0)

    template: RmsModelTemplate = c.finish((pf, pt, qf, qt, idc), f'{label} two-terminal HVDC RMS model')
    template.tpe = DeviceType.HVDCLineDevice
    return template
