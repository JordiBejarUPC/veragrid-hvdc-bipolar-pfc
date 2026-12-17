# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""GEWTGCU1 Type-3 wind generator/converter RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.wind_generation.ge_type3_wind_turbine import (
    build_ge_type3_wind_turbine_template,
)


def build_gewtgcu1_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the GEWTGCU1 Type-3 wind generator/converter RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured GEWTGCU1 RMS model template.
    """
    label: str = 'GEWTGCU1' if name is None else name
    return build_ge_type3_wind_turbine_template(vf=vf, name=label)
