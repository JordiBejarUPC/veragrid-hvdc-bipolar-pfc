# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""UEL2 underexcitation limiter RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_limiters.uel2c import (
    Uel2cParameters,
    build_uel2c_template,
)


class Uel2Parameters(Uel2cParameters):
    """Store UEL2 underexcitation limiter parameters."""

    __slots__ = ()


def build_uel2_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Uel2Parameters | None = None,
) -> RmsModelTemplate:
    """Build the UEL2 underexcitation limiter RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional UEL2 parameter container.
    :return: Configured UEL2 RMS model template.
    """
    label: str = 'UEL2' if name is None else name
    selected: Uel2Parameters = Uel2Parameters() if parameters is None else parameters
    return build_uel2c_template(vf=vf, name=label, parameters=selected)
