# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SGT8HM1 industrial gas turbine governor RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.sgt2e1 import (
    Sgt2e1Parameters,
    build_sgt2e1_template,
)


class Sgt8hm1Parameters(Sgt2e1Parameters):
    """Store SGT8HM1 gas turbine governor parameters."""

    __slots__ = ()


def build_sgt8hm1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Sgt8hm1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the SGT8HM1 gas turbine governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional SGT8HM1 parameter container.
    :return: Configured SGT8HM1 RMS model template.
    """
    label: str = 'SGT8HM1' if name is None else name
    selected: Sgt8hm1Parameters = Sgt8hm1Parameters() if parameters is None else parameters
    return build_sgt2e1_template(vf=vf, name=label, parameters=selected)
