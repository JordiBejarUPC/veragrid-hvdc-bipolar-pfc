# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""OLPS3T three-winding phase-shifting transformer RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.transformers.phase_shifting_transformer import (
    build_phase_shifting_transformer_template,
)


def build_olps3t_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the OLPS3T three-winding phase-shifting transformer RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured OLPS3T RMS model template.
    """
    label: str = 'OLPS3T' if name is None else name
    return build_phase_shifting_transformer_template(vf=vf, name=label)
