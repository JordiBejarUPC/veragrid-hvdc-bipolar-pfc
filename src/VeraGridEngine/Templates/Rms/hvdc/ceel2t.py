# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CEEL2T two-terminal HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.hvdc.cdc1t import Cdc1tParameters, build_cdc1t_template


class Ceel2tParameters(Cdc1tParameters):
    """Store CEEL2T two-terminal HVDC parameters."""

    __slots__ = ()


def build_ceel2t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Ceel2tParameters | None = None,
) -> RmsModelTemplate:
    """Build the CEEL2T two-terminal HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CEEL2T parameter container.
    :return: Configured CEEL2T RMS model template.
    """
    label: str = 'CEEL2T' if name is None else name
    selected: Ceel2tParameters = Ceel2tParameters() if parameters is None else parameters
    return build_cdc1t_template(vf=vf, name=label, parameters=selected)
