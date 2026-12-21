# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""REAX4BU1 renewable auxiliary stabilizing signal RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.power_system_stabilizers.synaxbu1 import (
    Synaxbu1Parameters,
    build_synaxbu1_template,
)


class Reax4bu1Parameters(Synaxbu1Parameters):
    """Store REAX4BU1 renewable auxiliary signal parameters."""

    __slots__ = ()


def build_reax4bu1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Reax4bu1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the REAX4BU1 renewable auxiliary stabilizing signal RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional REAX4BU1 parameter container.
    :return: Configured REAX4BU1 RMS model template.
    """
    label: str = 'REAX4BU1' if name is None else name
    selected: Reax4bu1Parameters = Reax4bu1Parameters() if parameters is None else parameters
    return build_synaxbu1_template(vf=vf, name=label, parameters=selected)
