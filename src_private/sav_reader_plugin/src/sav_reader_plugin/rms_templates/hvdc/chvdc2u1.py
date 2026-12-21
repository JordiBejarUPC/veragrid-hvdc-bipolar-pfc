# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CHVDC2U1 two-terminal HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.hvdc.cdc1t import Cdc1tParameters, build_cdc1t_template


class Chvdc2u1Parameters(Cdc1tParameters):
    """Store CHVDC2U1 two-terminal HVDC parameters."""

    __slots__ = ()


def build_chvdc2u1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Chvdc2u1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the CHVDC2U1 two-terminal HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CHVDC2U1 parameter container.
    :return: Configured CHVDC2U1 RMS model template.
    """
    label: str = 'CHVDC2U1' if name is None else name
    selected: Chvdc2u1Parameters = Chvdc2u1Parameters() if parameters is None else parameters
    return build_cdc1t_template(vf=vf, name=label, parameters=selected)
