# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""EXTL external load modulation family RMS templates (AL, AR, BL, OW, ZN)."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.load_characteristics.load_ext_input import (
    build_load_ext_input_template,
)


def build_extl_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build an EXTL external load modulation RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label (e.g. ``EXTLBL``).
    :return: Configured EXTL RMS model template.
    """
    label: str = 'EXTLBL' if name is None else name
    return build_load_ext_input_template(vf=vf, name=label)
