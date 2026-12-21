# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CDVAR7U1 dynamic reactive power controller RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template


def build_cdvar7u1_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the CDVAR7U1 dynamic reactive power controller RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured CDVAR7U1 RMS model template.
    """
    label: str = 'CDVAR7U1' if name is None else name
    return build_reecb_template(vf=vf, name=label)
