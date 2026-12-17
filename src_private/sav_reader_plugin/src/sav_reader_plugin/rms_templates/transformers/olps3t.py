# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""OLPS3T three-winding phase-shifting transformer RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.transformers.olps1t import (
    Olps1tParameters,
    build_olps1t_template,
)


def build_olps3t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Olps1tParameters | None = None,
) -> RmsModelTemplate:
    """Build the OLPS3T three-winding phase-shifting transformer RMS template."""
    label: str = 'OLPS3T' if name is None else name
    return build_olps1t_template(vf=vf, name=label, parameters=parameters)
