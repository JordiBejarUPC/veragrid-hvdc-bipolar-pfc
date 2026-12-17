# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SWCAPT switched capacitor bank auxiliary RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.voltage_compensators.swshnt2 import build_swshnt2_template


def build_swcapt_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the SWCAPT switched capacitor bank RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured SWCAPT RMS model template.
    """
    label: str = 'SWCAPT' if name is None else name
    return build_swshnt2_template(vf=vf, name=label)
