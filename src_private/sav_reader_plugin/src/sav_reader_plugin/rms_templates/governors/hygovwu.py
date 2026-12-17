# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""HYGOVWU hydro governor and turbine RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.gov_hydro4 import (
    GovHydro4Parameters,
    build_gov_hydro4_template,
)


class HygovwuParameters(GovHydro4Parameters):
    """Store HYGOVWU hydro governor and turbine parameters."""

    __slots__ = ()


def build_hygovwu_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: HygovwuParameters | None = None,
) -> RmsModelTemplate:
    """Build the HYGOVWU hydro governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional HYGOVWU parameter container.
    :return: Configured HYGOVWU RMS model template.
    """
    label: str = 'HYGOVWU' if name is None else name
    selected: HygovwuParameters = HygovwuParameters() if parameters is None else parameters
    return build_gov_hydro4_template(vfactory=vf, name=label, parameters=selected)
