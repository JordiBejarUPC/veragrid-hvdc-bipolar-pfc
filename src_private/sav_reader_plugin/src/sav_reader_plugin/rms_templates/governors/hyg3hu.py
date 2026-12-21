# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""HYG3HU PID hydro governor RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.governors.hyg3 import (
    Hyg3Parameters,
    build_hyg3_template,
)


class Hyg3huParameters(Hyg3Parameters):
    """Store HYG3HU PID hydro governor parameters."""

    __slots__ = ()


def build_hyg3hu_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Hyg3huParameters | None = None,
) -> RmsModelTemplate:
    """Build the HYG3HU PID hydro governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional HYG3HU parameter container.
    :return: Configured HYG3HU RMS model template.
    """
    label: str = 'HYG3HU' if name is None else name
    selected: Hyg3huParameters = Hyg3huParameters() if parameters is None else parameters
    return build_hyg3_template(vf=vf, name=label, parameters=selected)
