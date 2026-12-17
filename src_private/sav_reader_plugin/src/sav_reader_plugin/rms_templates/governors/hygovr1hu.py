# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""HYGOVR1HU fourth-order lead-lag hydro governor RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.hygovr1 import (
    Hygovr1Parameters,
    build_hygovr1_template,
)


class Hygovr1huParameters(Hygovr1Parameters):
    """Store HYGOVR1HU hydro governor parameters."""

    __slots__ = ()


def build_hygovr1hu_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Hygovr1huParameters | None = None,
) -> RmsModelTemplate:
    """Build the HYGOVR1HU hydro governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional HYGOVR1HU parameter container.
    :return: Configured HYGOVR1HU RMS model template.
    """
    label: str = 'HYGOVR1HU' if name is None else name
    selected: Hygovr1huParameters = Hygovr1huParameters() if parameters is None else parameters
    return build_hygovr1_template(vf=vf, name=label, parameters=selected)
