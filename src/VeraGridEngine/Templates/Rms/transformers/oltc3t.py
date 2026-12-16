# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""OLTC3T three-winding on-load tap-changing transformer RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.transformers.ultc import build_ultc_template


def build_oltc3t_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the OLTC3T three-winding tap-changing transformer RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured OLTC3T RMS model template.
    """
    label: str = 'OLTC3T' if name is None else name
    return build_ultc_template(vf=vf, name=label)
