# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CDC4T two-terminal LCC HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.hvdc.cdc1t import Cdc1tParameters, build_cdc1t_template


class Cdc4tParameters(Cdc1tParameters):
    """Store CDC4T two-terminal LCC HVDC parameters."""

    __slots__ = ()


def build_cdc4t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Cdc4tParameters | None = None,
) -> RmsModelTemplate:
    """Build the CDC4T two-terminal LCC HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CDC4T parameter container.
    :return: Configured CDC4T RMS model template.
    """
    label: str = 'CDC4T' if name is None else name
    selected: Cdc4tParameters = Cdc4tParameters() if parameters is None else parameters
    return build_cdc1t_template(vf=vf, name=label, parameters=selected)
