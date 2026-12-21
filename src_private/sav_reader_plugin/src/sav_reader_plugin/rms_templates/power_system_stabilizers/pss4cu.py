# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""PSS4CU dual-input multi-band power system stabilizer RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.power_system_stabilizers.pss4b import (
    Pss4bParameters,
    build_pss4b_template,
)


class Pss4cuParameters(Pss4bParameters):
    """Store PSS4CU dual-input multi-band stabilizer parameters."""

    __slots__ = ()


def build_pss4cu_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Pss4cuParameters | None = None,
) -> RmsModelTemplate:
    """Build the PSS4CU dual-input multi-band stabilizer RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional PSS4CU parameter container.
    :return: Configured PSS4CU RMS model template.
    """
    label: str = 'PSS4CU' if name is None else name
    return build_pss4b_template(vf=vf, name=label, parameters=parameters)
