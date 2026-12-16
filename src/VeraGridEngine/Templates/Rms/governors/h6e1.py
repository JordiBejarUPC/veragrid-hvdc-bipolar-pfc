# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""H6E1 PID hydro governor with elastic water column RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.hyg3 import (
    Hyg3Parameters,
    build_hyg3_template,
)


class H6e1Parameters(Hyg3Parameters):
    """Store H6E1 PID hydro governor parameters."""

    __slots__ = ()


def build_h6e1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: H6e1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the H6E1 PID hydro governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional H6E1 parameter container.
    :return: Configured H6E1 RMS model template.
    """
    label: str = 'H6E1' if name is None else name
    selected: H6e1Parameters = H6e1Parameters() if parameters is None else parameters
    return build_hyg3_template(vf=vf, name=label, parameters=selected)
