# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""PVEU1 photovoltaic electrical controller RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.wind_generation.wt4e2 import (
    Wt4e2Parameters,
    build_wt4e2_template,
)


class Pveu1Parameters(Wt4e2Parameters):
    """Store PVEU1 photovoltaic electrical controller parameters."""

    __slots__ = ()


def build_pveu1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Pveu1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the PVEU1 photovoltaic electrical controller RMS template."""
    label: str = 'PVEU1' if name is None else name
    selected: Pveu1Parameters = Pveu1Parameters() if parameters is None else parameters
    return build_wt4e2_template(vf=vf, name=label, parameters=selected)
