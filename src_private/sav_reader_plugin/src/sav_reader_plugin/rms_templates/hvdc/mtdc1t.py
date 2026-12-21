# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""MTDC1T multi-terminal HVDC RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Mtdc1tParameters:
    """Store terminal transducer and ramp constants from MTDC1T."""

    __slots__ = (
        'tvac1', 'tvdc1', 'tidc1', 'tvac2', 'tvdc2', 'tidc2',
        'vrmp1', 'crmp1', 'vrmp2', 'crmp2',
    )

    def __init__(
            self,
            tvac1: float = 0.02,
            tvdc1: float = 0.02,
            tidc1: float = 0.02,
            tvac2: float = 0.02,
            tvdc2: float = 0.02,
            tidc2: float = 0.02,
            vrmp1: float = 0.2,
            crmp1: float = 1.0,
            vrmp2: float = 0.2,
            crmp2: float = 1.0,
    ) -> None:
        """Store MTDC1T per-terminal AC/DC transducer and recovery ramp constants."""
        self.tvac1: float = tvac1
        self.tvdc1: float = tvdc1
        self.tidc1: float = tidc1
        self.tvac2: float = tvac2
        self.tvdc2: float = tvdc2
        self.tidc2: float = tidc2
        self.vrmp1: float = vrmp1
        self.crmp1: float = crmp1
        self.vrmp2: float = vrmp2
        self.crmp2: float = crmp2


def build_mtdc1t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Mtdc1tParameters | None = None,
) -> RmsModelTemplate:
    """Build the MTDC1T multi-terminal HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional MTDC1T parameter container.
    :return: Configured MTDC1T RMS model template.
    """
    label: str = 'MTDC1T' if name is None else name
    selected: Mtdc1tParameters = Mtdc1tParameters() if parameters is None else parameters
    if min(selected.tvac1, selected.tvdc1, selected.tidc1, selected.tvac2, selected.tvdc2, selected.tidc2) < 0.0:
        raise ValueError('MTDC1T time constants must be nonnegative')
    elif not math.isfinite(selected.crmp1 + selected.crmp2):
        raise ValueError('MTDC1T ramp parameters must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm_rec: Var = c.input('VmRec', Const(1.0))
    vm_inv: Var = c.input('VmInv', Const(1.0))
    pf0: Var = c.input('Pf0', Const(1.0))

    tvac1_v: Var = c.parameter('TVAC1', selected.tvac1)
    tvdc1_v: Var = c.parameter('TVDC1', selected.tvdc1)
    tidc1_v: Var = c.parameter('TIDC1', selected.tidc1)
    tvac2_v: Var = c.parameter('TVAC2', selected.tvac2)
    tvdc2_v: Var = c.parameter('TVDC2', selected.tvdc2)
    tidc2_v: Var = c.parameter('TIDC2', selected.tidc2)

    vac1: Var = c.lag('Vac1', vm_rec, tvac1_v, selected.tvac1, vm_rec)
    vac2: Var = c.lag('Vac2', vm_inv, tvac2_v, selected.tvac2, vm_inv)
    vdc1: Var = c.lag('Vdc1', vac1, tvdc1_v, selected.tvdc1, vm_rec)
    vdc2: Var = c.lag('Vdc2', vac2, tvdc2_v, selected.tvdc2, vm_inv)

    idc1: Var = c.lag('Idc1', pf0 / sym.max(vdc1, Const(0.1)), tidc1_v, selected.tidc1, pf0 / sym.max(vm_rec, Const(0.1)))
    idc2: Var = c.lag('Idc2', idc1, tidc2_v, selected.tidc2, pf0 / sym.max(vm_inv, Const(0.1)))

    pf: Var = c.algebraic('Pf', idc1 * vdc1, pf0)
    pt: Var = c.algebraic('Pt', -idc2 * vdc2, -pf0)
    qf: Var = c.algebraic('Qf', Const(0.5) * pf, Const(0.5) * pf0)
    qt: Var = c.algebraic('Qt', Const(0.5) * pf, Const(0.5) * pf0)

    template: RmsModelTemplate = c.finish((pf, pt, qf, qt), 'MTDC1T multi-terminal HVDC RMS model')
    template.tpe = DeviceType.HVDCLineDevice
    return template
