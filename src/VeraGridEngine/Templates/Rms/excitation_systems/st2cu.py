# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""ST2CU compound-source static excitation RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_st2a import (
    ExcST2AParameters,
    build_exc_s_t2_a_template,
)


class St2cuParameters(ExcST2AParameters):
    """Store ST2CU compound-source static excitation parameters."""

    __slots__ = ()


def build_st2cu_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: St2cuParameters | None = None,
) -> RmsModelTemplate:
    """Build the ST2CU compound-source static excitation RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional ST2CU parameter container.
    :return: Configured ST2CU RMS model template.
    """
    label: str = 'ST2CU' if name is None else name
    selected: St2cuParameters = St2cuParameters() if parameters is None else parameters
    return build_exc_s_t2_a_template(vfactory=vf, name=label, parameters=selected)
