# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""ACMTBLU1 single-phase air-conditioner induction motor load RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class Acmtblu1Parameters:
    """Store core stall, restart, and power-exponent constants from ACMTBLU1."""

    __slots__ = ('tv', 'tf', 'vstall', 'rstall', 'xstall', 'vrst', 'vbrk', 'trst')

    def __init__(
            self,
            tv: float = 0.02,
            tf: float = 0.05,
            vstall: float = 0.6,
            rstall: float = 0.1,
            xstall: float = 0.1,
            vrst: float = 0.9,
            vbrk: float = 0.86,
            trst: float = 0.4,
    ) -> None:
        """Store ACMTBLU1 voltage measurement, stall, and restart constants."""
        self.tv: float = tv
        self.tf: float = tf
        self.vstall: float = vstall
        self.rstall: float = rstall
        self.xstall: float = xstall
        self.vrst: float = vrst
        self.vbrk: float = vbrk
        self.trst: float = trst


def build_acmtblu1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Acmtblu1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the ACMTBLU1 single-phase air-conditioner motor load RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional ACMTBLU1 parameter container.
    :return: Configured ACMTBLU1 RMS model template.
    """
    label: str = 'ACMTBLU1' if name is None else name
    selected: Acmtblu1Parameters = Acmtblu1Parameters() if parameters is None else parameters
    if min(selected.tv, selected.tf, selected.trst) < 0.0 or not math.isfinite(selected.vstall):
        raise ValueError('ACMTBLU1 time constants must be nonnegative and thresholds finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vr: Var = c.input('Vr', Const(1.0))
    vi: Var = c.input('Vi', Const(0.0))

    tv_v: Var = c.parameter('TV', selected.tv)
    vstall_v: Var = c.parameter('VSTALL', selected.vstall)
    rstall_v: Var = c.parameter('RSTALL', selected.rstall)
    xstall_v: Var = c.parameter('XSTALL', selected.xstall)

    eps_v: Const = Const(1e-4)
    vm_sq: Expr = sym.max(vr * vr + vi * vi, eps_v * eps_v)
    vm: Var = c.algebraic('Vm', sym.sqrt(vm_sq), Const(1.0))
    vm_f: Var = c.lag('Vm_f', vm, tv_v, selected.tv, vm)

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    p0_var: Var = vf.add_var('P0_' + label)
    q0_var: Var = vf.add_var('Q0_' + label)
    c.block.event_dict[p0_var] = vf.add_const(value=None)
    c.block.event_dict[q0_var] = vf.add_const(value=None)
    c.block.init_eqs[p0_var] = p_out
    c.block.init_eqs[q0_var] = q_out

    z_stall_sq: Expr = sym.max(rstall_v * rstall_v + xstall_v * xstall_v, eps_v)
    run_gate: Expr = sym.heaviside(vm_f - vstall_v)
    p_stall: Expr = vm_sq * rstall_v / z_stall_sq
    q_stall: Expr = vm_sq * xstall_v / z_stall_sq

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out - (run_gate * p0_var + (Const(1.0) - run_gate) * p_stall))
    c.block.algebraic_eqs.append(q_out - (run_gate * q0_var + (Const(1.0) - run_gate) * q_stall))

    template: RmsModelTemplate = c.finish((p_out, q_out), 'ACMTBLU1 single-phase motor load RMS model')
    template.tpe = DeviceType.LoadDevice
    return template
