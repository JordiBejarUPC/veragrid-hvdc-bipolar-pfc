# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CHSVCT2 static var compensator RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.voltage_compensators.csvgn5 import (
    Csvgn5Parameters,
    build_csvgn5_template,
)


class Chsvct2Parameters(Csvgn5Parameters):
    """Store CHSVCT2 static var compensator parameters."""

    __slots__ = ()


def build_chsvct2_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Chsvct2Parameters | None = None,
        s_b: float = 100.0e6,
        mbase: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the CHSVCT2 static var compensator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional CHSVCT2 parameter container.
    :param s_b: System apparent-power base in VA.
    :param mbase: Device apparent-power base in VA.
    :return: Configured CHSVCT2 RMS model template.
    """
    label: str = 'CHSVCT2' if name is None else name
    selected: Chsvct2Parameters = Chsvct2Parameters() if parameters is None else parameters
    return build_csvgn5_template(vf=vf, name=label, parameters=selected, s_b=s_b, mbase=mbase)
