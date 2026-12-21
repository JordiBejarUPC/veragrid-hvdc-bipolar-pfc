# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""WT1G1 Type-1 induction wind generator RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.induction_machines.cimw import build_cimw_template


def build_wt1g1_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the WT1G1 Type-1 induction wind generator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured WT1G1 RMS model template.
    """
    label: str = 'WT1G1' if name is None else name
    return build_cimw_template(vf=vf, name=label)
