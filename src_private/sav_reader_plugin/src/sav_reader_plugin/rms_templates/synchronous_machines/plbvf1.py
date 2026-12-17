# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""PLBVF1 playback voltage and frequency source RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType, VarPowerFlowReferenceType


class Plbvf1Parameters:
    """Store all 4 constants from the PLBVF1 parameter table."""

    __slots__ = ('vscale', 'fscale', 'tv', 'tf')

    def __init__(
            self,
            vscale: float = 1.0,
            fscale: float = 1.0,
            tv: float = 0.02,
            tf: float = 0.02,
    ) -> None:
        """Store PLBVF1 scaling and transducer time constants.

        :param vscale: Playback voltage scale factor.
        :param fscale: Playback frequency scale factor.
        :param tv: Voltage transducer lag time constant in seconds.
        :param tf: Frequency transducer lag time constant in seconds.
        """
        self.vscale: float = vscale
        self.fscale: float = fscale
        self.tv: float = tv
        self.tf: float = tf


def build_plbvf1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Plbvf1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the PLBVF1 playback voltage and frequency source RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 4-constant PLBVF1 parameter container.
    :return: Configured PLBVF1 RMS model template.
    """
    label: str = 'PLBVF1' if name is None else name
    selected: Plbvf1Parameters = Plbvf1Parameters() if parameters is None else parameters
    vals: tuple[float, ...] = (selected.vscale, selected.fscale, selected.tv, selected.tf)
    if not all(math.isfinite(val) for val in vals):
        raise ValueError('PLBVF1 parameters must be finite')
    elif min(selected.tv, selected.tf) < 0.0:
        raise ValueError('PLBVF1 time constants must be nonnegative')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vr: Var = c.input('Vr', Const(1.0))
    vi: Var = c.input('Vi', Const(0.0))
    v_play: Var = c.input('Vplay', Const(1.0))
    f_play: Var = c.input('Fplay', Const(1.0))

    vscale_v: Var = c.parameter('VSCALE', selected.vscale)
    fscale_v: Var = c.parameter('FSCALE', selected.fscale)
    tv_v: Var = c.parameter('TV', selected.tv)
    tf_v: Var = c.parameter('TF', selected.tf)

    v_meas: Var = c.lag('VTransducer', v_play * vscale_v, tv_v, selected.tv, Const(1.0))
    f_meas: Var = c.lag('FTransducer', f_play * fscale_v, tf_v, selected.tf, Const(1.0))

    p_out: Var = vf.add_var('P_' + label, reference=VarPowerFlowReferenceType.P)
    q_out: Var = vf.add_var('Q_' + label, reference=VarPowerFlowReferenceType.Q)
    eps_v: Const = Const(1e-4)
    vm_expr: Expr = sym.sqrt(sym.max(vr * vr + vi * vi, eps_v * eps_v))
    vm: Var = c.algebraic('Vm', vm_expr, Const(1.0))
    ir_inj: Expr = (p_out * vr + q_out * vi) / (vm * vm)
    ii_inj: Expr = (p_out * vi - q_out * vr) / (vm * vm)
    _ = (ir_inj, ii_inj)

    c.block.algebraic_vars.append(p_out)
    c.block.algebraic_vars.append(q_out)
    c.block.algebraic_eqs.append(p_out - p_out)
    c.block.algebraic_eqs.append(q_out - q_out)

    template: RmsModelTemplate = c.finish((p_out, q_out, v_meas, f_meas), 'PLBVF1 playback source')
    template.tpe = DeviceType.GeneratorDevice
    return template
