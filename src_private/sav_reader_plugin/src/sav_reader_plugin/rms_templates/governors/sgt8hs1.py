# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SGT8HS1 single-shaft industrial gas turbine governor RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.governors.sgt8hm1 import (
    Sgt8hm1Parameters,
    build_sgt8hm1_template,
)


class Sgt8hs1Parameters(Sgt8hm1Parameters):
    """Store SGT8HS1 single-shaft gas turbine governor parameters."""

    __slots__ = ()


def build_sgt8hs1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Sgt8hs1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the SGT8HS1 gas turbine governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional SGT8HS1 parameter container.
    :return: Configured SGT8HS1 RMS model template.
    """
    label: str = 'SGT8HS1' if name is None else name
    selected: Sgt8hs1Parameters = Sgt8hs1Parameters() if parameters is None else parameters
    return build_sgt8hm1_template(vf=vf, name=label, parameters=selected)
