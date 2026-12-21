# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""HVDCLIGHT1 VSC-HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.hvdc.vscdct import VscdctParameters, build_vscdct_template


class Hvdclight1Parameters(VscdctParameters):
    """Store HVDCLIGHT1 VSC-HVDC parameters."""

    __slots__ = ()


def build_hvdclight1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Hvdclight1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the HVDCLIGHT1 VSC-HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional HVDCLIGHT1 parameter container.
    :return: Configured HVDCLIGHT1 RMS model template.
    """
    label: str = 'HVDCLIGHT1' if name is None else name
    selected: Hvdclight1Parameters = Hvdclight1Parameters() if parameters is None else parameters
    return build_vscdct_template(vf=vf, name=label, parameters=selected)
