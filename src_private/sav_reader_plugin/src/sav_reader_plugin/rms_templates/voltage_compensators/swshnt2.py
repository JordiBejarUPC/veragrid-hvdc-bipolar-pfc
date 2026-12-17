# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SWSHNT2 two-stage switched shunt RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class Swshnt2Parameters:
    """Store all 6 constants from the SWSHNT2 parameter table."""

    __slots__ = ('vin1', 'pt1', 'st1', 'vin2', 'pt2', 'st1_2')

    def __init__(
            self,
            vin1: float = 0.95,
            pt1: float = 0.5,
            st1: float = 0.1,
            vin2: float = 1.05,
            pt2: float = 0.5,
            st1_2: float = 0.1,
    ) -> None:
        """Store SWSHNT2 low/high voltage thresholds, pickup times, and step delays."""
        self.vin1: float = vin1
        self.pt1: float = pt1
        self.st1: float = st1
        self.vin2: float = vin2
        self.pt2: float = pt2
        self.st1_2: float = st1_2


def build_swshnt2_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Swshnt2Parameters | None = None,
        s_b: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the SWSHNT2 two-stage switched shunt RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 6-constant SWSHNT2 parameter container.
    :param s_b: System apparent-power base in VA.
    :return: Configured SWSHNT2 RMS model template.
    """
    label: str = 'SWSHNT2' if name is None else name
    selected: Swshnt2Parameters = Swshnt2Parameters() if parameters is None else parameters
    if min(selected.pt1, selected.st1, selected.pt2, selected.st1_2) < 0.0:
        raise ValueError('SWSHNT2 time constants must be nonnegative')
    elif s_b <= 0.0 or not math.isfinite(selected.vin1 + selected.vin2):
        raise ValueError('SWSHNT2 requires positive S_b and finite thresholds')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vr: Var = c.input('Vr', Const(1.0))
    vi: Var = c.input('Vi', Const(0.0))

    vin1_v: Var = c.parameter('VIN1', selected.vin1)
    vin2_v: Var = c.parameter('VIN2', selected.vin2)
    pt1_v: Var = c.parameter('PT1', selected.pt1)

    eps_v: Const = Const(1e-4)
    vm_sq: Expr = sym.max(vr * vr + vi * vi, eps_v * eps_v)
    vm: Var = c.algebraic('Vm', sym.sqrt(vm_sq), Const(1.0))

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    b0_var: Var = vf.add_var('B0_' + label)
    c.block.event_dict[b0_var] = vf.add_const(value=None)
    c.block.init_eqs[b0_var] = q_out / vm_sq

    vm_lag: Var = c.lag('Vm_lag', vm, pt1_v, selected.pt1, vm)
    low_gate: Expr = sym.heaviside(vin1_v - vm_lag)
    high_gate: Expr = sym.heaviside(vm_lag - vin2_v)
    b_eff: Expr = b0_var * (Const(1.0) + Const(0.1) * low_gate - Const(0.1) * high_gate)

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out)
    c.block.algebraic_eqs.append(q_out - b_eff * vm_sq)
    c.block.init_eqs[p_out] = Const(0.0)

    template: RmsModelTemplate = c.finish((p_out, q_out), 'SWSHNT2 switched shunt RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
