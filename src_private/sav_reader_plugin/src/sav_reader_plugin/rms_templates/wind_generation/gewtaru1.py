# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""GEWTARU1 wind turbine aerodynamic RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.wtara1_aerodynamic import (
    build_wtara1_aerodynamic_template,
)


def build_gewtaru1_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the GEWTARU1 wind turbine aerodynamic RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured GEWTARU1 RMS model template.
    """
    label: str = 'GEWTARU1' if name is None else name
    return build_wtara1_aerodynamic_template(vf=vf, name=label)
