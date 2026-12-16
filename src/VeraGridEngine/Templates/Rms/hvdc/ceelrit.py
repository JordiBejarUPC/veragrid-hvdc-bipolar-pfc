# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CEELRIT two-terminal HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.hvdc.cdc1t import Cdc1tParameters, build_cdc1t_template


class CeelritParameters(Cdc1tParameters):
    """Store CEELRIT two-terminal HVDC parameters."""

    __slots__ = ()


def build_ceelrit_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: CeelritParameters | None = None,
) -> RmsModelTemplate:
    """Build the CEELRIT two-terminal HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CEELRIT parameter container.
    :return: Configured CEELRIT RMS model template.
    """
    label: str = 'CEELRIT' if name is None else name
    selected: CeelritParameters = CeelritParameters() if parameters is None else parameters
    return build_cdc1t_template(vf=vf, name=label, parameters=selected)
