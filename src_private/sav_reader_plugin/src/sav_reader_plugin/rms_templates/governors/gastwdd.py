# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""GASTWDD gas-turbine governor RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.gov_gast_wd import (
    GovGASTWDParameters,
    build_gov_g_a_s_t_w_d_template,
)


class GastwddParameters(GovGASTWDParameters):
    """Store GASTWDD gas-turbine governor parameters."""

    __slots__ = ()


def build_gastwdd_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: GastwddParameters | None = None,
) -> RmsModelTemplate:
    """Build the GASTWDD gas-turbine governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional GASTWDD parameter container.
    :return: Configured GASTWDD RMS model template.
    """
    label: str = 'GASTWDD' if name is None else name
    selected: GastwddParameters = GastwddParameters() if parameters is None else parameters
    return build_gov_g_a_s_t_w_d_template(vfactory=vf, name=label, parameters=selected)
