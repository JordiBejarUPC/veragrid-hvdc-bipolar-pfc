# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CLOD composite load family RMS template with motor, discharge, and static shares."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class ClodParameters:
    """Store all 8 constants from the CLOD composite load parameter table."""

    __slots__ = ('pct_lm', 'pct_sm', 'pct_t', 'pct_d', 'pct_p', 'kp', 'branch', 'branch_2')

    def __init__(
            self,
            pct_lm: float = 0.2,
            pct_sm: float = 0.2,
            pct_t: float = 0.0,
            pct_d: float = 0.2,
            pct_p: float = 0.2,
            kp: float = 1.0,
            branch: float = 0.0,
            branch_2: float = 0.0,
    ) -> None:
        """Store CLOD large-motor, small-motor, transformer, discharge, and constant-P shares."""
        self.pct_lm: float = pct_lm
        self.pct_sm: float = pct_sm
        self.pct_t: float = pct_t
        self.pct_d: float = pct_d
        self.pct_p: float = pct_p
        self.kp: float = kp
        self.branch: float = branch
        self.branch_2: float = branch_2


def build_clod_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: ClodParameters | None = None,
) -> RmsModelTemplate:
    """Build the CLOD composite load RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 8-constant CLOD parameter container.
    :return: Configured CLOD RMS model template.
    """
    label: str = 'CLODBL' if name is None else name
    selected: ClodParameters = ClodParameters() if parameters is None else parameters
    vals: tuple[float, ...] = (
        selected.pct_lm, selected.pct_sm, selected.pct_t,
        selected.pct_d, selected.pct_p, selected.kp,
    )
    if not all(math.isfinite(val) for val in vals):
        raise ValueError('CLOD parameters must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vr: Var = c.input('Vr', Const(1.0))
    vi: Var = c.input('Vi', Const(0.0))

    lm_v: Var = c.parameter('PCT_LM', selected.pct_lm)
    sm_v: Var = c.parameter('PCT_SM', selected.pct_sm)
    d_v: Var = c.parameter('PCT_D', selected.pct_d)
    p_v: Var = c.parameter('PCT_P', selected.pct_p)
    kp_v: Var = c.parameter('KP', selected.kp)

    eps_v: Const = Const(1e-4)
    vm: Var = c.algebraic('Vm', sym.sqrt(sym.max(vr * vr + vi * vi, eps_v * eps_v)), Const(1.0))
    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    p0_var: Var = vf.add_var('P0_' + label)
    q0_var: Var = vf.add_var('Q0_' + label)
    c.block.event_dict[p0_var] = vf.add_const(value=None)
    c.block.event_dict[q0_var] = vf.add_const(value=None)
    c.block.init_eqs[p0_var] = p_out
    c.block.init_eqs[q0_var] = q_out

    # Motor slip recovery lag and discharge/static voltage-exponent terms.
    vm_mot: Var = c.lag('Vm_mot', vm, Const(0.05), 0.05, vm)
    rem_share: Expr = sym.max(Const(1.0) - lm_v - sm_v - d_v - p_v, Const(0.0))
    p_factor: Expr = (
        p_v
        + d_v * sym.heaviside(vm - Const(0.75)) * vm
        + (lm_v + sm_v) * (vm / sym.max(vm_mot, Const(0.1)))
        + rem_share * (vm ** kp_v)
    )
    q_factor: Expr = vm * vm * (Const(1.0) - lm_v - sm_v) + (lm_v + sm_v) * (vm / sym.max(vm_mot, Const(0.1)))

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out - p0_var * p_factor)
    c.block.algebraic_eqs.append(q_out - q0_var * q_factor)

    template: RmsModelTemplate = c.finish((p_out, q_out), 'CLOD composite load RMS model')
    template.tpe = DeviceType.LoadDevice
    return template
