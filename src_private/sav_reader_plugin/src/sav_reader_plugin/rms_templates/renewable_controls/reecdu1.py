# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""REECDU1 renewable energy electrical controller RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reeccu1 import build_reeccu1_template


def build_reecdu1_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the REECDU1 renewable electrical controller RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured REECDU1 RMS model template.
    """
    label: str = 'REECDU1' if name is None else name
    return build_reeccu1_template(vf=vf, name=label)
