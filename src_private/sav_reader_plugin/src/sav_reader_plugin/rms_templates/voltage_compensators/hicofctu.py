# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""HICOFCTU controllable FACTS compensator RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.voltage_compensators.cstatt import (
    CstattParameters,
    build_cstatt_template,
)


class HicofctuParameters(CstattParameters):
    """Store HICOFCTU controllable FACTS compensator parameters."""

    __slots__ = ()


def build_hicofctu_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: HicofctuParameters | None = None,
        s_b: float = 100.0e6,
        mbase: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the HICOFCTU controllable FACTS compensator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional HICOFCTU parameter container.
    :param s_b: System apparent-power base in VA.
    :param mbase: Device apparent-power base in VA.
    :return: Configured HICOFCTU RMS model template.
    """
    label: str = 'HICOFCTU' if name is None else name
    selected: HicofctuParameters = HicofctuParameters() if parameters is None else parameters
    return build_cstatt_template(vf=vf, name=label, parameters=selected, s_b=s_b, mbase=mbase)
