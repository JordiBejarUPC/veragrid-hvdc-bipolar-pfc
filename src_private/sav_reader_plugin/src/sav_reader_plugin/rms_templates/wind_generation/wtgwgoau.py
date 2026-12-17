# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""WTGWGOAU grid-forming wind turbine converter RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.wind_generation.wt4bcurrentsource import (
    build_wt4bcurrentsource_template,
)


def build_wtgwgoau_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the WTGWGOAU grid-forming wind converter RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured WTGWGOAU RMS model template.
    """
    label: str = 'WTGWGOAU' if name is None else name
    return build_wt4bcurrentsource_template(vf=vf, name=label)
