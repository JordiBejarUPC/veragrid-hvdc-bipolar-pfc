# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""VPERHZU1 volts-per-hertz protection relay RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.protection_relays.line_relay_base import (
    LineRelayParameters,
    build_line_relay_template,
)


def build_vperhzu1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: LineRelayParameters | None = None,
) -> RmsModelTemplate:
    """Build the VPERHZU1 volts-per-hertz protection relay RMS template."""
    label: str = 'VPERHZU1' if name is None else name
    return build_line_relay_template(vf, label, 'VPERHZU1 volts-per-hertz relay RMS model', parameters)
