# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""EXTL external load modulation family RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class ExtlParameters:
    """Store all 6 constants from the EXTL parameter table."""

    __slots__ = ('kp', 'pmltmx', 'pmltmn', 'kq', 'qmltmx', 'qmltmn')

    def __init__(
            self,
            kp: float = 1.0,
            pmltmx: float = 2.0,
            pmltmn: float = 0.0,
            kq: float = 1.0,
            qmltmx: float = 2.0,
            qmltmn: float = 0.0,
    ) -> None:
        """Store EXTL active/reactive multiplier gains and limits."""
        self.kp: float = kp
        self.pmltmx: float = pmltmx
        self.pmltmn: float = pmltmn
        self.kq: float = kq
        self.qmltmx: float = qmltmx
        self.qmltmn: float = qmltmn


def build_extl_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: ExtlParameters | None = None,
) -> RmsModelTemplate:
    """Build the EXTL external load modulation RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 6-constant EXTL parameter container.
    :return: Configured EXTL RMS model template.
    """
    label: str = 'EXTLBL' if name is None else name
    selected: ExtlParameters = ExtlParameters() if parameters is None else parameters
    if selected.pmltmn > selected.pmltmx or selected.qmltmn > selected.qmltmx:
        raise ValueError('EXTL requires PMLTMN <= PMLTMX and QMLTMN <= QMLTMX')
    elif not math.isfinite(selected.kp + selected.kq):
        raise ValueError('EXTL gains must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    p_sig: Var = c.input('Psig', Const(0.0))
    q_sig: Var = c.input('Qsig', Const(0.0))

    kp_v: Var = c.parameter('KP', selected.kp)
    pmax_v: Var = c.parameter('PMLTMX', selected.pmltmx)
    pmin_v: Var = c.parameter('PMLTMN', selected.pmltmn)
    kq_v: Var = c.parameter('KQ', selected.kq)
    qmax_v: Var = c.parameter('QMLTMX', selected.qmltmx)
    qmin_v: Var = c.parameter('QMLTMN', selected.qmltmn)

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    p0_var: Var = vf.add_var('P0_' + label)
    q0_var: Var = vf.add_var('Q0_' + label)
    c.block.event_dict[p0_var] = vf.add_const(value=None)
    c.block.event_dict[q0_var] = vf.add_const(value=None)
    c.block.init_eqs[p0_var] = p_out
    c.block.init_eqs[q0_var] = q_out

    p_mult: Expr = sym.hard_sat(Const(1.0) + kp_v * p_sig, pmin_v, pmax_v)
    q_mult: Expr = sym.hard_sat(Const(1.0) + kq_v * q_sig, qmin_v, qmax_v)

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out - p0_var * p_mult)
    c.block.algebraic_eqs.append(q_out - q0_var * q_mult)

    template: RmsModelTemplate = c.finish((p_out, q_out), 'EXTL external load modulation RMS model')
    template.tpe = DeviceType.LoadDevice
    return template
