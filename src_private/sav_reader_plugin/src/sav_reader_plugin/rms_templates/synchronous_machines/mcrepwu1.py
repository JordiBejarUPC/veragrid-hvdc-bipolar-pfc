# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""MCREPWU1 multi-machine electrical power auxiliary signal RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.power_system_stabilizers.synaxbu1 import build_synaxbu1_template


def build_mcrepwu1_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the MCREPWU1 multi-machine power signal RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured MCREPWU1 RMS model template.
    """
    label: str = 'MCREPWU1' if name is None else name
    return build_synaxbu1_template(vf=vf, name=label)
