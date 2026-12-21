# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""IRRADU1 solar irradiance profile RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.control_realization import ControlRealization
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var
from VeraGridEngine.enumerations import DeviceType


class Irradu1Parameters:
    """Store solar irradiance initial level and filter time constant."""

    __slots__ = ('irrad0', 'tirrad')

    def __init__(self, irrad0: float = 1000.0, tirrad: float = 0.05) -> None:
        """Store IRRADU1 initial irradiance and smoothing lag.

        :param irrad0: Initial solar irradiance in W/m^2.
        :param tirrad: Irradiance filter time constant in seconds.
        """
        self.irrad0: float = irrad0
        self.tirrad: float = tirrad


def build_irradu1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Irradu1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the IRRADU1 solar irradiance profile RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional IRRADU1 parameter container.
    :return: Configured IRRADU1 RMS model template.
    """
    label: str = 'IRRADU1' if name is None else name
    selected: Irradu1Parameters = Irradu1Parameters() if parameters is None else parameters
    if selected.tirrad < 0.0 or not math.isfinite(selected.irrad0):
        raise ValueError('IRRADU1 requires nonnegative TIRRAD and finite IRRAD0')
    else:
        pass

    c: ControlRealization = ControlRealization(vf, label)
    irrad_ref: Var = c.input('IrradRef', Const(selected.irrad0))
    tirrad_v: Var = c.parameter('TIRRAD', selected.tirrad)
    irrad_out: Var = c.lag('Irrad', irrad_ref, tirrad_v, selected.tirrad, Const(selected.irrad0))

    template: RmsModelTemplate = c.finish((irrad_out,), 'IRRADU1 solar irradiance profile RMS model')
    template.tpe = DeviceType.GeneratorDevice
    return template
