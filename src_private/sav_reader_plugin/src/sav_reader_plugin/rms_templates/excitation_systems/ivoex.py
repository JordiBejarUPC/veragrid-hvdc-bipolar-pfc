# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""IVOEX three-stage generalized excitation system RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class IvoexParameters:
    """Store all 21 constants from the IVOEX parameter table."""

    __slots__ = (
        'k1', 'a1', 'a2', 't1', 't2', 'max1', 'min1',
        'k3', 'a3', 'a4', 't3', 't4', 'max3', 'min3',
        'k5', 'a5', 'a6', 't5', 't6', 'max5', 'min5',
    )

    def __init__(
            self,
            k1: float = 10.0,
            a1: float = 1.0,
            a2: float = 1.0,
            t1: float = 0.0,
            t2: float = 0.02,
            max1: float = 10.0,
            min1: float = -10.0,
            k3: float = 10.0,
            a3: float = 1.0,
            a4: float = 1.0,
            t3: float = 0.0,
            t4: float = 0.02,
            max3: float = 10.0,
            min3: float = -10.0,
            k5: float = 1.0,
            a5: float = 1.0,
            a6: float = 1.0,
            t5: float = 0.0,
            t6: float = 0.02,
            max5: float = 6.0,
            min5: float = -6.0,
    ) -> None:
        """Store three cascaded generalized lead-lag/PI block parameter groups."""
        self.k1: float = k1
        self.a1: float = a1
        self.a2: float = a2
        self.t1: float = t1
        self.t2: float = t2
        self.max1: float = max1
        self.min1: float = min1
        self.k3: float = k3
        self.a3: float = a3
        self.a4: float = a4
        self.t3: float = t3
        self.t4: float = t4
        self.max3: float = max3
        self.min3: float = min3
        self.k5: float = k5
        self.a5: float = a5
        self.a6: float = a6
        self.t5: float = t5
        self.t6: float = t6
        self.max5: float = max5
        self.min5: float = min5


def _build_generalized_stage(
        c: ControlRealization,
        vf: VarFactory,
        stage_name: str,
        u_expr: Expr,
        k_v: Var,
        a_num_v: Var,
        a_den_v: Var,
        t_num_v: Var,
        t_den_v: Var,
        t_den_val: float,
        a_den_val: float,
        min_v: Var,
        max_v: Var,
        y_init: Expr,
) -> Var:
    """Realize K*(a_num + s*t_num)/(a_den + s*t_den) with non-windup limits."""
    ku_expr: Expr = k_v * u_expr
    if t_den_val == 0.0:
        out_expr: Expr = sym.hard_sat(ku_expr * a_num_v / Const(a_den_val), min_v, max_v)
        return c.algebraic(stage_name, out_expr, y_init)
    else:
        state: Var = vf.add_var(stage_name + '_st_' + c.name)
        y_expr: Expr = sym.hard_sat((t_num_v * ku_expr + state) / t_den_v, min_v, max_v)
        out_var: Var = c.algebraic(stage_name, y_expr, y_init)
        c.differential(
            state,
            a_num_v * ku_expr - a_den_v * out_var,
            t_den_v * y_init - t_num_v * ku_expr,
        )
        return out_var


def build_ivoex_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: IvoexParameters | None = None,
) -> RmsModelTemplate:
    """Build the IVOEX three-stage generalized excitation system RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 21-constant IVOEX parameter container.
    :return: Configured IVOEX RMS model template.
    """
    label: str = 'IVOEX' if name is None else name
    selected: IvoexParameters = IvoexParameters() if parameters is None else parameters
    if min(selected.t1, selected.t2, selected.t3, selected.t4, selected.t5, selected.t6) < 0.0:
        raise ValueError('IVOEX time constants must be nonnegative')
    elif selected.min1 >= selected.max1 or selected.min3 >= selected.max3 or selected.min5 >= selected.max5:
        raise ValueError('IVOEX requires MIN < MAX for all stages')
    elif not math.isfinite(selected.k1 * selected.k3 * selected.k5):
        raise ValueError('IVOEX gains must be finite')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    ec: Var = c.input('Ec', Const(1.0))
    vothsg: Var = c.input('Vothsg', Const(0.0))
    vuel: Var = c.input('Vuel', Const(0.0))
    voel: Var = c.input('Voel', Const(0.0))
    efd0: Var = c.input('Efd0', Const(1.0))

    k1_v: Var = c.parameter('K1', selected.k1)
    a1_v: Var = c.parameter('A1', selected.a1)
    a2_v: Var = c.parameter('A2', selected.a2)
    t1_v: Var = c.parameter('T1', selected.t1)
    t2_v: Var = c.parameter('T2', selected.t2)
    max1_v: Var = c.parameter('MAX1', selected.max1)
    min1_v: Var = c.parameter('MIN1', selected.min1)
    k3_v: Var = c.parameter('K3', selected.k3)
    a3_v: Var = c.parameter('A3', selected.a3)
    a4_v: Var = c.parameter('A4', selected.a4)
    t3_v: Var = c.parameter('T3', selected.t3)
    t4_v: Var = c.parameter('T4', selected.t4)
    max3_v: Var = c.parameter('MAX3', selected.max3)
    min3_v: Var = c.parameter('MIN3', selected.min3)
    k5_v: Var = c.parameter('K5', selected.k5)
    a5_v: Var = c.parameter('A5', selected.a5)
    a6_v: Var = c.parameter('A6', selected.a6)
    t5_v: Var = c.parameter('T5', selected.t5)
    t6_v: Var = c.parameter('T6', selected.t6)
    max5_v: Var = c.parameter('MAX5', selected.max5)
    min5_v: Var = c.parameter('MIN5', selected.min5)

    y2_init: Expr = efd0 * (a6_v / sym.max(k5_v * a5_v, Const(1e-6))) if selected.a5 != 0.0 else Const(0.0)
    y1_init: Expr = y2_init * (a4_v / sym.max(k3_v * a3_v, Const(1e-6))) if selected.a3 != 0.0 else Const(0.0)
    u1_init: Expr = y1_init * (a2_v / sym.max(k1_v * a1_v, Const(1e-6))) if selected.a1 != 0.0 else Const(0.0)

    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)
    c.block.init_eqs[vref] = ec + u1_init

    err: Expr = vref - ec + vothsg + vuel + voel
    y1: Var = _build_generalized_stage(
        c, vf, 'Stage1', err, k1_v, a1_v, a2_v, t1_v, t2_v,
        selected.t2, selected.a2, min1_v, max1_v, y1_init,
    )
    y2: Var = _build_generalized_stage(
        c, vf, 'Stage2', y1, k3_v, a3_v, a4_v, t3_v, t4_v,
        selected.t4, selected.a4, min3_v, max3_v, y2_init,
    )
    efd: Var = _build_generalized_stage(
        c, vf, 'Efd', y2, k5_v, a5_v, a6_v, t5_v, t6_v,
        selected.t6, selected.a6, min5_v, max5_v, efd0,
    )

    template: RmsModelTemplate = c.finish((efd,), 'IVOEX three-stage generalized excitation system RMS model')
    template.tpe = DeviceType.ExciterDevice
    return template
