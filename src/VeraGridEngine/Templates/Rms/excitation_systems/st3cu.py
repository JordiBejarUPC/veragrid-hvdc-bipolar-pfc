# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""ST3CU compound-source static excitation RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_st3a import (
    ExcST3AParameters,
    build_exc_s_t3_a_template,
)


class St3cuParameters(ExcST3AParameters):
    """Store ST3CU compound-source static excitation parameters."""

    __slots__ = ()


def build_st3cu_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: St3cuParameters | None = None,
) -> RmsModelTemplate:
    """Build the ST3CU compound-source static excitation RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional ST3CU parameter container.
    :return: Configured ST3CU RMS model template.
    """
    label: str = 'ST3CU' if name is None else name
    selected: St3cuParameters = St3cuParameters() if parameters is None else parameters
    return build_exc_s_t3_a_template(vfactory=vf, name=label, parameters=selected)
