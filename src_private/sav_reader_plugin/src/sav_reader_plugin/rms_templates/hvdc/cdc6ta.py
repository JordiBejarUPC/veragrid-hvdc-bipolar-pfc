# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CDC6TA two-terminal LCC HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.hvdc.cdc6t import Cdc6tParameters, build_cdc6t_template


class Cdc6taParameters(Cdc6tParameters):
    """Store all 32 constants from the CDC6TA parameter table."""

    __slots__ = ()


def build_cdc6ta_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Cdc6taParameters | None = None,
) -> RmsModelTemplate:
    """Build the CDC6TA two-terminal LCC HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 32-constant CDC6TA parameter container.
    :return: Configured CDC6TA RMS model template.
    """
    label: str = 'CDC6TA' if name is None else name
    selected: Cdc6taParameters = Cdc6taParameters() if parameters is None else parameters
    return build_cdc6t_template(vf=vf, name=label, parameters=selected)
