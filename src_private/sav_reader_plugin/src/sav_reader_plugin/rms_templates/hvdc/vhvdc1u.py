# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""VHVDC1U VSC-HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.hvdc.vscdct import VscdctParameters, build_vscdct_template


class Vhvdc1uParameters(VscdctParameters):
    """Store VHVDC1U VSC-HVDC parameters."""

    __slots__ = ()


def build_vhvdc1u_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Vhvdc1uParameters | None = None,
) -> RmsModelTemplate:
    """Build the VHVDC1U VSC-HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional VHVDC1U parameter container.
    :return: Configured VHVDC1U RMS model template.
    """
    label: str = 'VHVDC1U' if name is None else name
    selected: Vhvdc1uParameters = Vhvdc1uParameters() if parameters is None else parameters
    return build_vscdct_template(vf=vf, name=label, parameters=selected)
