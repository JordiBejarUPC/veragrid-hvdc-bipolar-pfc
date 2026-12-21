# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""EXNEBB two-stage second-order brushless excitation system RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class ExnebbParameters:
    """Store all 14 constants from the EXNEBB parameter table."""

    __slots__ = (
        'tr', 'k1', 't11', 't12', 't13', 'k2', 't21', 't22', 't23',
        'vrmax', 'vrmin', 'ifmax', 'ifmin', 'flag',
    )

    def __init__(
            self,
            tr: float = 0.02,
            k1: float = 10.0,
            t11: float = 0.1,
            t12: float = 0.5,
            t13: float = 0.05,
            k2: float = 10.0,
            t21: float = 0.1,
            t22: float = 0.5,
            t23: float = 0.05,
            vrmax: float = 6.0,
            vrmin: float = -6.0,
            ifmax: float = 5.0,
            ifmin: float = -5.0,
            flag: float = 0.0,
    ) -> None:
        """Store EXNEBB transducer, dual second-order stage, and limit constants."""
        self.tr: float = tr
        self.k1: float = k1
        self.t11: float = t11
        self.t12: float = t12
        self.t13: float = t13
        self.k2: float = k2
        self.t21: float = t21
        self.t22: float = t22
        self.t23: float = t23
        self.vrmax: float = vrmax
        self.vrmin: float = vrmin
        self.ifmax: float = ifmax
        self.ifmin: float = ifmin
        self.flag: float = flag


def build_exnebb_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: ExnebbParameters | None = None,
) -> RmsModelTemplate:
    """Build the EXNEBB two-stage brushless excitation system RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 14-constant EXNEBB parameter container.
    :return: Configured EXNEBB RMS model template.
    """
    label: str = 'EXNEBB' if name is None else name
    selected: ExnebbParameters = ExnebbParameters() if parameters is None else parameters
    if min(selected.tr, selected.t11, selected.t12, selected.t13, selected.t21, selected.t22, selected.t23) < 0.0:
        raise ValueError('EXNEBB time constants must be nonnegative')
    elif selected.vrmin >= selected.vrmax or selected.ifmin >= selected.ifmax:
        raise ValueError('EXNEBB requires VRMIN < VRMAX and IFMIN < IFMAX')
    elif selected.k1 == 0.0 or selected.k2 == 0.0 or not math.isfinite(selected.k1 * selected.k2):
        raise ValueError('EXNEBB requires nonzero finite K1 and K2')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    ec: Var = c.input('Ec', Const(1.0))
    vothsg: Var = c.input('Vothsg', Const(0.0))
    ifd: Var = c.input('Ifd', Const(1.0))
    efd0: Var = c.input('Efd0', Const(1.0))

    tr_v: Var = c.parameter('TR', selected.tr)
    k1_v: Var = c.parameter('K1', selected.k1)
    t11_v: Var = c.parameter('T11', selected.t11)
    t12_v: Var = c.parameter('T12', selected.t12)
    t13_v: Var = c.parameter('T13', selected.t13)
    k2_v: Var = c.parameter('K2', selected.k2)
    t21_v: Var = c.parameter('T21', selected.t21)
    t22_v: Var = c.parameter('T22', selected.t22)
    t23_v: Var = c.parameter('T23', selected.t23)
    vrmax_v: Var = c.parameter('VRMAX', selected.vrmax)
    vrmin_v: Var = c.parameter('VRMIN', selected.vrmin)
    ifmax_v: Var = c.parameter('IFMAX', selected.ifmax)
    ifmin_v: Var = c.parameter('IFMIN', selected.ifmin)
    _ = (ifd, ifmax_v, ifmin_v)

    vref: Var = vf.add_var('Vref_' + label)
    c.block.event_dict[vref] = vf.add_const(value=None)
    c.block.init_eqs[vref] = ec + efd0 / (k1_v * k2_v)

    ec_lag: Var = c.lag('Ec_lag', ec, tr_v, selected.tr, ec)
    err: Expr = vref + vothsg - ec_lag
    s1_a: Var = c.lead_lag('Stage1_a', k1_v * err, t11_v, t12_v, selected.t11, selected.t12, efd0 / k2_v)
    s1_b: Var = c.lag('Stage1_b', s1_a, t13_v, selected.t13, efd0 / k2_v)
    s2_a: Var = c.lead_lag('Stage2_a', k2_v * s1_b, t21_v, t22_v, selected.t21, selected.t22, efd0)
    efd: Var = c.lag('Efd_lag', s2_a, t23_v, selected.t23, efd0, vrmin_v, vrmax_v)

    template: RmsModelTemplate = c.finish((efd,), 'EXNEBB brushless excitation system RMS model')
    template.tpe = DeviceType.ExciterDevice
    return template
