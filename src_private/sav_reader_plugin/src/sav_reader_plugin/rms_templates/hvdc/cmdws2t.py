# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CMDWS2T 32-CON two-terminal LCC HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.hvdc.ceel2t import Ceel2tParameters, build_ceel2t_template


class Cmdws2tParameters(Ceel2tParameters):
    """Store CMDWS2T 32-CON two-terminal HVDC parameters."""

    __slots__ = ()


def build_cmdws2t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Cmdws2tParameters | None = None,
) -> RmsModelTemplate:
    """Build the CMDWS2T two-terminal HVDC RMS template."""
    label: str = 'CMDWS2T' if name is None else name
    selected: Cmdws2tParameters = Cmdws2tParameters() if parameters is None else parameters
    return build_ceel2t_template(vf=vf, name=label, parameters=selected)
