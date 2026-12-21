# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""WT12A1U_B active-stall wind turbine aerodynamic RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.wt12a1u_b_active_stall import (
    build_wt12a1u_b_active_stall_template,
)


def build_wt12a1u_b_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the WT12A1U_B active-stall wind turbine RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured WT12A1U_B RMS model template.
    """
    label: str = 'WT12A1U_B' if name is None else name
    return build_wt12a1u_b_active_stall_template(vf=vf, name=label)
