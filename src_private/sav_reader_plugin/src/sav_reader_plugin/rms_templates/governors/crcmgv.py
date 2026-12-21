# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CRCMGV cross-compound steam turbine-governor RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.gov_steam_cc import (
    GovSteamCCParameters,
    build_gov_steam_c_c_template,
)


class CrcmgvParameters(GovSteamCCParameters):
    """Store CRCMGV cross-compound steam turbine-governor parameters."""

    __slots__ = ()


def build_crcmgv_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: CrcmgvParameters | None = None,
) -> RmsModelTemplate:
    """Build the CRCMGV cross-compound steam governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CRCMGV parameter container.
    :return: Configured CRCMGV RMS model template.
    """
    label: str = 'CRCMGV' if name is None else name
    selected: CrcmgvParameters = CrcmgvParameters() if parameters is None else parameters
    return build_gov_steam_c_c_template(vfactory=vf, name=label, parameters=selected)
