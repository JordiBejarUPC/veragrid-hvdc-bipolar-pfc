# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SWSAXBU1 auxiliary switched-shunt signal RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.power_system_stabilizers.synaxbu1 import (
    Synaxbu1Parameters,
    build_synaxbu1_template,
)


class Swsaxbu1Parameters(Synaxbu1Parameters):
    """Store SWSAXBU1 auxiliary switched-shunt signal parameters."""

    __slots__ = ()


def build_swsaxbu1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Swsaxbu1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the SWSAXBU1 auxiliary switched-shunt signal RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional SWSAXBU1 parameter container.
    :return: Configured SWSAXBU1 RMS model template.
    """
    label: str = 'SWSAXBU1' if name is None else name
    selected: Swsaxbu1Parameters = Swsaxbu1Parameters() if parameters is None else parameters
    return build_synaxbu1_template(vf=vf, name=label, parameters=selected)
