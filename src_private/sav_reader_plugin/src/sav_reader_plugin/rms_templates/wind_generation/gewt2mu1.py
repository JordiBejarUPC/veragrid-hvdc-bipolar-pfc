# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""GEWT2MU1 two-mass wind turbine drive-train RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.wtdta1_drive_train import (
    build_wtdta1_drive_train_template,
)


def build_gewt2mu1_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the GEWT2MU1 two-mass wind drive-train RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured GEWT2MU1 RMS model template.
    """
    label: str = 'GEWT2MU1' if name is None else name
    return build_wtdta1_drive_train_template(vf=vf, name=label)
