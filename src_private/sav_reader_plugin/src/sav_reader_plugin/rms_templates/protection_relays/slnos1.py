# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SLNOS1 out-of-step blinder line relay RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.protection_relays.line_relay_base import (
    LineRelayParameters,
    build_line_relay_template,
)


def build_slnos1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: LineRelayParameters | None = None,
) -> RmsModelTemplate:
    """Build the SLNOS1 out-of-step blinder line relay RMS template."""
    label: str = 'SLNOS1' if name is None else name
    selected: LineRelayParameters = LineRelayParameters(threshold=1.5, t_meas=0.02, t_trip=0.05) if parameters is None else parameters
    return build_line_relay_template(vf, label, 'SLNOS1 out-of-step relay RMS model', selected)
