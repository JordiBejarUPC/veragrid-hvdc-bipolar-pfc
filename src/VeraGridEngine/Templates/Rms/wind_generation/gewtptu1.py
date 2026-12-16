# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""GEWTPTU1 wind turbine pitch controller RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.wtpta1_pitch import (
    build_wtpta1_pitch_template,
)


def build_gewtptu1_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the GEWTPTU1 wind turbine pitch controller RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured GEWTPTU1 RMS model template.
    """
    label: str = 'GEWTPTU1' if name is None else name
    return build_wtpta1_pitch_template(vf=vf, name=label)
