# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SLYPN1 multi-zone line protection relay RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.protection_relays.distr1 import (
    Distr1Parameters,
    build_distr1_template,
)


def build_slypn1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Distr1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the SLYPN1 multi-zone line protection relay RMS template."""
    label: str = 'SLYPN1' if name is None else name
    return build_distr1_template(vf=vf, name=label, parameters=parameters)
