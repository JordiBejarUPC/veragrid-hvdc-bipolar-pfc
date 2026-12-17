# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""PVGU1 photovoltaic generator converter RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.wind_generation.wt4g2 import (
    Wt4g2Parameters,
    build_wt4g2_template,
)


class Pvgu1Parameters(Wt4g2Parameters):
    """Store PVGU1 photovoltaic converter parameters."""

    __slots__ = ()


def build_pvgu1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Pvgu1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the PVGU1 photovoltaic generator converter RMS template."""
    label: str = 'PVGU1' if name is None else name
    selected: Pvgu1Parameters = Pvgu1Parameters() if parameters is None else parameters
    return build_wt4g2_template(vf=vf, name=label, parameters=selected)
