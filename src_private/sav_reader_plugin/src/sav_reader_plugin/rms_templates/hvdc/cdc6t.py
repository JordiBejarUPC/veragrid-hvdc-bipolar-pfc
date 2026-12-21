# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CDC6T two-terminal LCC HVDC with AC-voltage commutation/recovery RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from sav_reader_plugin.rms_templates.hvdc.cdc4t import Cdc4tParameters, _vdcol_three_segment
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Cdc6tParameters(Cdc4tParameters):
    """Store all 32 constants from the CDC6T parameter table."""

    __slots__ = (
        'vdeblk', 'tdeblk', 'treblk', 'vinblk', 'tcomb',
        'vacbyp', 'tdebyp', 'tinblk', 'tinbyp', 'tvrdc',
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
            vdeblk: float = 0.7,
            tdeblk: float = 0.05,
            treblk: float = 0.05,
            vinblk: float = 0.3,
            tcomb: float = 0.02,
            vacbyp: float = 0.5,
            tdebyp: float = 0.05,
            tinblk: float = 0.05,
            tinbyp: float = 0.05,
            tvrdc: float = 0.02,
    ) -> None:
        """Store CDC6T parameters including AC block/bypass and commutation recovery lags."""
        super().__init__(
            alfdy=alfdy, gamdya=gamdya, tvdc=tvdc, tidc=tidc, vblock=vblock,
            vunbl=vunbl, tblock=tblock, vbypas=vbypas, vunby=vunby, tbypas=tbypas,
            rsvolt=rsvolt, rscur=rscur, vramp=vramp, cramp=cramp, c0=c0,
            v1=v1, c1=c1, v2=v2, c2=c2, v3=v3, c3=c3, tcmode=tcmode,
        )
        self.vdeblk: float = vdeblk
        self.tdeblk: float = tdeblk
        self.treblk: float = treblk
        self.vinblk: float = vinblk
        self.tcomb: float = tcomb
        self.vacbyp: float = vacbyp
        self.tdebyp: float = tdebyp
        self.tinblk: float = tinblk
        self.tinbyp: float = tinbyp
        self.tvrdc: float = tvrdc


def build_cdc6t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Cdc6tParameters | None = None,
) -> RmsModelTemplate:
    """Build the CDC6T two-terminal LCC HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 32-constant CDC6T parameter container.
    :return: Configured CDC6T RMS model template.
    """
    label: str = 'CDC6T' if name is None else name
    selected: Cdc6tParameters = Cdc6tParameters() if parameters is None else parameters
    if min(selected.tvdc, selected.tidc, selected.tcomb, selected.tvrdc) < 0.0:
        raise ValueError('CDC6T time constants must be nonnegative')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm_rec: Var = c.input('VmRec', Const(1.0))
    vm_inv: Var = c.input('VmInv', Const(1.0))
    pf0: Var = c.input('Pf0', Const(1.0))

    tvdc_v: Var = c.parameter('TVDC', selected.tvdc)
    tidc_v: Var = c.parameter('TIDC', selected.tidc)
    tvrdc_v: Var = c.parameter('TVRDC', selected.tvrdc)
    vblock_v: Var = c.parameter('VBLOCK', selected.vblock)
    vacbyp_v: Var = c.parameter('VACBYP', selected.vacbyp)
    c0_v: Var = c.parameter('C0', selected.c0)
    v1_v: Var = c.parameter('V1', selected.v1)
    c1_v: Var = c.parameter('C1', selected.c1)
    v2_v: Var = c.parameter('V2', selected.v2)
    c2_v: Var = c.parameter('C2', selected.c2)
    v3_v: Var = c.parameter('V3', selected.v3)
    c3_v: Var = c.parameter('C3', selected.c3)

    vrec_f: Var = c.lag('Vrec_f', vm_rec, tvrdc_v, selected.tvrdc, vm_rec)
    vdc: Var = c.lag('Vdc', vm_inv, tvdc_v, selected.tvdc, vm_inv)
    i_vdcol: Expr = _vdcol_three_segment(vdc, c0_v, v1_v, c1_v, v2_v, c2_v, v3_v, c3_v)
    gate_active: Expr = sym.heaviside(vrec_f - vblock_v) * sym.heaviside(vm_inv - vacbyp_v)
    i_ord: Expr = gate_active * sym.min(pf0 / sym.max(vdc, Const(0.1)), i_vdcol)
    idc: Var = c.lag('Idc', i_ord, tidc_v, selected.tidc, pf0 / sym.max(vm_inv, Const(0.1)))

    pf: Var = c.algebraic('Pf', idc * vdc * sym.min(Const(1.0), vrec_f / Const(0.8)), pf0)
    pt: Var = c.algebraic('Pt', -pf, -pf0)
    qf: Var = c.algebraic('Qf', Const(0.5) * pf, Const(0.5) * pf0)
    qt: Var = c.algebraic('Qt', Const(0.5) * pf, Const(0.5) * pf0)

    template: RmsModelTemplate = c.finish((pf, pt, qf, qt, idc), 'CDC6T two-terminal HVDC RMS model')
    template.tpe = DeviceType.HVDCLineDevice
    return template
