# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""AC8BBU2 bounded PID brushless excitation RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.ac8b import (
    PidBrushlessExciterParameters,
    build_ac8b_template,
)


class Ac8bbu2Parameters(PidBrushlessExciterParameters):
    """Store AC8BBU2 bounded PID brushless excitation parameters."""

    __slots__ = ()


def build_ac8bbu2_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Ac8bbu2Parameters | None = None,
) -> RmsModelTemplate:
    """Build the AC8BBU2 bounded PID brushless excitation RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional AC8BBU2 parameter container.
    :return: Configured AC8BBU2 RMS model template.
    """
    label: str = 'AC8BBU2' if name is None else name
    selected: Ac8bbu2Parameters = Ac8bbu2Parameters() if parameters is None else parameters
    return build_ac8b_template(vf=vf, name=label, parameters=selected)
