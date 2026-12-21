# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""GAST2ADU gas-turbine governor RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.gast2a import (
    Gast2aParameters,
    build_gast2a_template,
)


class Gast2aduParameters(Gast2aParameters):
    """Store GAST2ADU gas-turbine governor parameters."""

    __slots__ = ()


def build_gast2adu_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Gast2aduParameters | None = None,
) -> RmsModelTemplate:
    """Build the GAST2ADU gas-turbine governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional GAST2ADU parameter container.
    :return: Configured GAST2ADU RMS model template.
    """
    label: str = 'GAST2ADU' if name is None else name
    selected: Gast2aduParameters = Gast2aduParameters() if parameters is None else parameters
    return build_gast2a_template(vf=vf, name=label, parameters=selected)
