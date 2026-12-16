# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""WT4E2 Type-4 wind electrical controller RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Wt4e2Parameters:
    """Store core constants from the WT4E2 34-CON parameter table."""

    __slots__ = (
        'tfv', 'kpv', 'kiv', 'kpp', 'kip', 'kf', 'tf', 'qmx', 'qmn',
        'ipmax', 'trv', 'dpmx', 'dpmn', 'tpwr', 'kqi', 'kvi', 'tv', 'tp',
    )

    def __init__(
            self,
            tfv: float = 0.05,
            kpv: float = 18.0,
            kiv: float = 5.0,
            kpp: float = 0.05,
            kip: float = 0.1,
            kf: float = 0.0,
            tf: float = 0.08,
            qmx: float = 0.4,
            qmn: float = -0.4,
            ipmax: float = 1.1,
            trv: float = 0.02,
            dpmx: float = 0.5,
            dpmn: float = -0.5,
            tpwr: float = 0.05,
            kqi: float = 0.0,
            kvi: float = 20.0,
            tv: float = 0.02,
            tp: float = 0.05,
    ) -> None:
        """Store WT4E2 voltage/reactive PI, active-power PI, and current limit constants."""
        self.tfv: float = tfv
        self.kpv: float = kpv
        self.kiv: float = kiv
        self.kpp: float = kpp
        self.kip: float = kip
        self.kf: float = kf
        self.tf: float = tf
        self.qmx: float = qmx
        self.qmn: float = qmn
        self.ipmax: float = ipmax
        self.trv: float = trv
        self.dpmx: float = dpmx
        self.dpmn: float = dpmn
        self.tpwr: float = tpwr
        self.kqi: float = kqi
        self.kvi: float = kvi
        self.tv: float = tv
        self.tp: float = tp


def build_wt4e2_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Wt4e2Parameters | None = None,
) -> RmsModelTemplate:
    """Build the WT4E2 Type-4 wind electrical controller RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional WT4E2 parameter container.
    :return: Configured WT4E2 RMS model template.
    """
    label: str = 'WT4E2' if name is None else name
    selected: Wt4e2Parameters = Wt4e2Parameters() if parameters is None else parameters
    if min(selected.tfv, selected.trv, selected.tpwr, selected.tv, selected.tp) < 0.0:
        raise ValueError('WT4E2 time constants must be nonnegative')
    elif selected.qmn >= selected.qmx or not math.isfinite(selected.kpv + selected.ipmax):
        raise ValueError('WT4E2 requires QMN < QMX and finite gains')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    vm: Var = c.input('Vm', Const(1.0))
    pelec: Var = c.input('Pelec', Const(0.5))
    qref: Var = c.input('Qref', Const(0.0))
    pref: Var = c.input('Pref', Const(0.5))

    trv_v: Var = c.parameter('TRV', selected.trv)
    tpwr_v: Var = c.parameter('TPWR', selected.tpwr)
    kpv_v: Var = c.parameter('KPV', selected.kpv)
    kiv_v: Var = c.parameter('KIV', selected.kiv)
    qmx_v: Var = c.parameter('QMX', selected.qmx)
    qmn_v: Var = c.parameter('QMN', selected.qmn)
    ipmax_v: Var = c.parameter('IPMAX', selected.ipmax)
    tp_v: Var = c.parameter('TP', selected.tp)

    vm_f: Var = c.lag('Vm_f', vm, trv_v, selected.trv, vm)
    p_f: Var = c.lag('P_f', pelec, tpwr_v, selected.tpwr, pelec)
    q_err: Expr = qref - vm_f + vm
    iq_int: Var = vf.add_var('IqInt_' + label)
    if selected.kiv > 0.0:
        c.differential(iq_int, kiv_v * q_err, Const(0.0))
        iq_cmd: Var = c.algebraic('IqCmd', sym.hard_sat(kpv_v * q_err + iq_int, qmn_v, qmx_v), Const(0.0))
    else:
        c.block.algebraic_vars.append(iq_int)
        c.block.algebraic_eqs.append(iq_int)
        c.block.init_eqs[iq_int] = Const(0.0)
        iq_cmd = c.algebraic('IqCmd', sym.hard_sat(kpv_v * q_err, qmn_v, qmx_v), Const(0.0))

    ip_cmd: Var = c.lag('IpCmd', sym.hard_sat(pref / sym.max(vm_f, Const(0.1)), Const(0.0), ipmax_v), tp_v, selected.tp, p_f)

    template: RmsModelTemplate = c.finish((ip_cmd, iq_cmd), 'WT4E2 Type-4 electrical controller RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
