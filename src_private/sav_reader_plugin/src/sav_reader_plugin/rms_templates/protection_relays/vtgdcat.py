# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""VTGDCAT voltage-tripped generator disconnection relay RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.protection_relays.vtgtpat import build_vtgtpat_template


def build_vtgdcat_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the VTGDCAT voltage disconnection relay RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured VTGDCAT RMS model template.
    """
    label: str = 'VTGDCAT' if name is None else name
    return build_vtgtpat_template(vf=vf, name=label)
