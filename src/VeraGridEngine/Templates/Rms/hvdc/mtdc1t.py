# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""MTDC1T multi-terminal HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.hvdc.cdc1t import Cdc1tParameters, build_cdc1t_template


class Mtdc1tParameters(Cdc1tParameters):
    """Store MTDC1T multi-terminal HVDC parameters."""

    __slots__ = ()


def build_mtdc1t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Mtdc1tParameters | None = None,
) -> RmsModelTemplate:
    """Build the MTDC1T multi-terminal HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional MTDC1T parameter container.
    :return: Configured MTDC1T RMS model template.
    """
    label: str = 'MTDC1T' if name is None else name
    selected: Mtdc1tParameters = Mtdc1tParameters() if parameters is None else parameters
    return build_cdc1t_template(vf=vf, name=label, parameters=selected)
