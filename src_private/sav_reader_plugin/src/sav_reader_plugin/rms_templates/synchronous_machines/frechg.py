# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""FRECHG dual-frequency synchronous-machine template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.synchronous_machines.genrou_exc_gov_rms_template import (
    GenrouSaturationMode, get_genrou_rms_template,
)
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var


def build_frechg_template(
        vf: VarFactory,
        name: str | None = None,
        fb2: float = 60.0,
) -> RmsModelTemplate:
    """Build the FRECHG dual-frequency synchronous-machine template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique instance label.
    :param fb2: Secondary base frequency in Hz.
    :return: Configured six-state synchronous-machine template.
    """
    label: str = 'FRECHG' if name is None else name
    template: RmsModelTemplate = get_genrou_rms_template(vf, label, GenrouSaturationMode.QUADRATIC)
    fb2_var: Var = vf.add_var('FB2_' + label)
    template.block.event_dict[fb2_var] = Const(fb2)
    template.comment = 'FRECHG dual-frequency synchronous machine'
    return template
