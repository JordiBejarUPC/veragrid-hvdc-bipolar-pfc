# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""PLNTBU1 renewable plant-level controller RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.repca import build_repca_template


def build_plntbu1_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the PLNTBU1 renewable plant-level controller RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured PLNTBU1 RMS model template.
    """
    label: str = 'PLNTBU1' if name is None else name
    return build_repca_template(vf=vf, name=label)
