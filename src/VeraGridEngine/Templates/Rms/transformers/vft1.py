# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""VFT1 variable frequency transformer RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.Utils.Symbolic.symbolic as sym
from VeraGridEngine.enumerations import DeviceType


class Vft1Parameters:
    """Store core constants from the VFT1 42-CON parameter table."""

    __slots__ = (
        'h', 'xth1', 'xth2', 'tfx', 'kpp', 'kpi', 'fplim', 'fplimi',
        'tfsrx', 'fsrlim', 'fratelim', 'kpstab',
    )

    def __init__(
            self,
            h: float = 4.0,
            xth1: float = 0.1,
            xth2: float = 0.1,
            tfx: float = 0.05,
            kpp: float = 2.0,
            kpi: float = 1.0,
            fplim: float = 1.2,
            fplimi: float = -1.2,
            tfsrx: float = 0.05,
            fsrlim: float = 1.2,
            fratelim: float = 0.5,
            kpstab: float = 1.0,
    ) -> None:
        """Store VFT1 rotor inertia, reactance, PI power regulator, and damping constants."""
        self.h: float = h
        self.xth1: float = xth1
        self.xth2: float = xth2
        self.tfx: float = tfx
        self.kpp: float = kpp
        self.kpi: float = kpi
        self.fplim: float = fplim
        self.fplimi: float = fplimi
        self.tfsrx: float = tfsrx
        self.fsrlim: float = fsrlim
        self.fratelim: float = fratelim
        self.kpstab: float = kpstab


def build_vft1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Vft1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the VFT1 variable frequency transformer RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional VFT1 parameter container.
    :return: Configured VFT1 RMS model template.
    """
    label: str = 'VFT1' if name is None else name
    selected: Vft1Parameters = Vft1Parameters() if parameters is None else parameters
    if selected.h <= 0.0 or min(selected.tfx, selected.tfsrx) < 0.0:
        raise ValueError('VFT1 requires positive inertia H and nonnegative time constants')
    elif selected.fplimi >= selected.fplim or not math.isfinite(selected.kpp):
        raise ValueError('VFT1 requires FPLIMI < FPLIM and finite gains')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    p0: Var = c.input('P0', Const(0.5))
    dw: Var = c.input('DeltaOmega', Const(0.0))

    h_v: Var = c.parameter('H', selected.h)
    tfx_v: Var = c.parameter('TFX', selected.tfx)
    kpp_v: Var = c.parameter('KPP', selected.kpp)
    kpi_v: Var = c.parameter('KPI', selected.kpi)
    fplim_v: Var = c.parameter('FPLIM', selected.fplim)
    fplimi_v: Var = c.parameter('FPLIMI', selected.fplimi)
    kpstab_v: Var = c.parameter('KPSTAB', selected.kpstab)

    p_ref: Var = vf.add_var('Pref_' + label)
    c.block.event_dict[p_ref] = vf.add_const(value=None)
    c.block.init_eqs[p_ref] = p0

    p_meas: Var = vf.add_var('Pmeas_' + label)
    err: Expr = p_ref + kpstab_v * dw - p_meas
    pi_int: Var = vf.add_var('PiInt_' + label)
    if selected.kpi > 0.0:
        c.differential(pi_int, kpi_v * err, p0)
        p_cmd: Expr = sym.hard_sat(kpp_v * err + pi_int, fplimi_v, fplim_v)
    else:
        c.block.algebraic_vars.append(pi_int)
        c.block.algebraic_eqs.append(pi_int - p0)
        c.block.init_eqs[pi_int] = p0
        p_cmd: Expr = sym.hard_sat(p0 + kpp_v * err, fplimi_v, fplim_v)

    w_rotor: Var = vf.add_var('Wrotor_' + label)
    c.differential(w_rotor, (p_cmd - p_meas) / (Const(2.0) * h_v), Const(1.0))
    c.lag('P_lag', p_cmd * w_rotor, tfx_v, selected.tfx, p0, output=p_meas)

    template: RmsModelTemplate = c.finish((p_meas, w_rotor), 'VFT1 variable frequency transformer RMS model')
    template.tpe = DeviceType.Transformer2WDevice
    return template
