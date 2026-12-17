# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""HVDCPL1 auxiliary power modulation controller RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.power_system_stabilizers.synaxbu1 import (
    Synaxbu1Parameters,
    build_synaxbu1_template,
)


class Hvdcpl1Parameters(Synaxbu1Parameters):
    """Store HVDCPL1 auxiliary modulation controller parameters."""

    __slots__ = ()


def build_hvdcpl1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Hvdcpl1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the HVDCPL1 auxiliary power modulation RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional HVDCPL1 parameter container.
    :return: Configured HVDCPL1 RMS model template.
    """
    label: str = 'HVDCPL1' if name is None else name
    selected: Hvdcpl1Parameters = Hvdcpl1Parameters() if parameters is None else parameters
    return build_synaxbu1_template(vf=vf, name=label, parameters=selected)
