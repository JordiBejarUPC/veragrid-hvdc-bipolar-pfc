# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""ACMTBLU1 single-phase induction motor air-conditioner load RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.load_characteristics.load_composite import (
    build_load_composite_template,
)


def build_acmtblu1_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the ACMTBLU1 single-phase air-conditioner motor load RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured ACMTBLU1 RMS model template.
    """
    label: str = 'ACMTBLU1' if name is None else name
    return build_load_composite_template(vfactory=vf, name=label)
