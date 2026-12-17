# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CSVGN3 static shunt compensator RMS template with overvoltage cutoff."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.voltage_compensators.csvgn1 import build_csvgn1_template
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var


class Csvgn3Parameters:
    """Store all 11 constants from the CSVGN3 parameter table."""

    __slots__ = (
        'k', 't1', 't2', 't3', 't4', 't5', 'rmin', 'vmax', 'vmin', 'cbase', 'vov',
    )

    def __init__(
            self,
            k: float = 1.0,
            t1: float = 0.0,
            t2: float = 0.0,
            t3: float = 0.0,
            t4: float = 0.0,
            t5: float = 0.0,
            rmin: float = 0.0,
            vmax: float = 0.5,
            vmin: float = 0.0,
            cbase: float = 100.0e6,
            vov: float = 1.2,
    ) -> None:
        """Store CSVGN3 regulator, bank, and overvoltage threshold settings.

        :param k: Regulator gain.
        :param t1: First lead time constant in seconds.
        :param t2: Second lead time constant in seconds.
        :param t3: First lag time constant in seconds.
        :param t4: Second lag time constant in seconds.
        :param t5: Thyristor bridge lag time constant in seconds.
        :param rmin: Reactor minimum var output in var.
        :param vmax: Upper regulator limit in per unit.
        :param vmin: Lower regulator limit in per unit.
        :param cbase: Capacitor bank rating in var.
        :param vov: Overvoltage trip threshold in per unit.
        """
        self.k: float = k
        self.t1: float = t1
        self.t2: float = t2
        self.t3: float = t3
        self.t4: float = t4
        self.t5: float = t5
        self.rmin: float = rmin
        self.vmax: float = vmax
        self.vmin: float = vmin
        self.cbase: float = cbase
        self.vov: float = vov


def build_csvgn3_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Csvgn3Parameters | None = None,
        s_b: float = 100.0e6,
        q_0: float = 0.0,
        v_0: float = 1.0,
        angle_0: float = 0.0,
        mbase: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the CSVGN3 static shunt compensator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional instance name, defaulting to ``CSVGN3``.
    :param parameters: Optional 11-constant CSVGN3 parameter container.
    :param s_b: System apparent-power base in VA.
    :param q_0: Initial reactive power output in var.
    :param v_0: Initial terminal voltage magnitude in per unit.
    :param angle_0: Initial terminal voltage angle in radians.
    :param mbase: Device power range in VA.
    :return: Configured CSVGN3 RMS model template.
    """
    selected: Csvgn3Parameters = Csvgn3Parameters() if parameters is None else parameters
    if not math.isfinite(selected.vov) or selected.vov <= 0.0:
        raise ValueError('CSVGN3 requires positive finite VOV')
    else:
        pass
    label: str = 'CSVGN3' if name is None else name
    template: RmsModelTemplate = build_csvgn1_template(
        vf=vf,
        name=label,
        S_b=s_b,
        Q_0=q_0,
        v_0=v_0,
        angle_0=angle_0,
        K=selected.k,
        T1=selected.t1,
        T2=selected.t2,
        T3=selected.t3,
        T4=selected.t4,
        T5=selected.t5,
        RMIN=selected.rmin,
        VMAX=selected.vmax,
        VMIN=selected.vmin,
        CBASE=selected.cbase,
        MBASE=mbase,
    )
    vov_var: Var = vf.add_var('VOV_' + label)
    template.block.event_dict[vov_var] = Const(selected.vov)
    template.comment = 'CSVGN3 static shunt compensator with overvoltage threshold'
    return template
