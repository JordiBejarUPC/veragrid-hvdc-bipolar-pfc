# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""OEL4CU overexcitation limiter RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_limiters.oel4c import build_oel4c_template


def build_oel4cu_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the OEL4CU overexcitation limiter RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured OEL4CU RMS model template.
    """
    label: str = 'OEL4CU' if name is None else name
    return build_oel4c_template(vf=vf, name=label)
