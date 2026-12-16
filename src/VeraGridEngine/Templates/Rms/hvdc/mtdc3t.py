# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""MTDC3T multi-terminal HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.hvdc.mtdc1t import Mtdc1tParameters, build_mtdc1t_template


class Mtdc3tParameters(Mtdc1tParameters):
    """Store MTDC3T multi-terminal HVDC parameters."""

    __slots__ = ()


def build_mtdc3t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Mtdc3tParameters | None = None,
) -> RmsModelTemplate:
    """Build the MTDC3T multi-terminal HVDC RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional MTDC3T parameter container.
    :return: Configured MTDC3T RMS model template.
    """
    label: str = 'MTDC3T' if name is None else name
    selected: Mtdc3tParameters = Mtdc3tParameters() if parameters is None else parameters
    return build_mtdc1t_template(vf=vf, name=label, parameters=selected)
