# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""GENDCO six-state round-rotor synchronous-machine template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.synchronous_machines.genrou_exc_gov_rms_template import (
    GenrouSaturationMode, get_genrou_rms_template,
)


def build_gendco_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the GENDCO six-state round-rotor synchronous-machine template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique instance label.
    :return: Configured six-state synchronous-machine template.
    """
    label: str = 'GENDCO' if name is None else name
    template: RmsModelTemplate = get_genrou_rms_template(vf, label, GenrouSaturationMode.QUADRATIC)
    template.comment = 'GENDCO six-state round-rotor synchronous machine'
    return template
