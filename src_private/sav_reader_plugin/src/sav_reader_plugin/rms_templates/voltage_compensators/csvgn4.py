# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CSVGN4 remote-bus static shunt compensator RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.voltage_compensators.csvgn3 import (
    Csvgn3Parameters, build_csvgn3_template,
)


def build_csvgn4_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Csvgn3Parameters | None = None,
        s_b: float = 100.0e6,
        q_0: float = 0.0,
        v_0: float = 1.0,
        angle_0: float = 0.0,
        mbase: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the CSVGN4 remote-bus static shunt compensator RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional instance name, defaulting to ``CSVGN4``.
    :param parameters: Optional 11-constant CSVGN4 parameter container.
    :param s_b: System apparent-power base in VA.
    :param q_0: Initial reactive power output in var.
    :param v_0: Initial terminal voltage magnitude in per unit.
    :param angle_0: Initial terminal voltage angle in radians.
    :param mbase: Device power range in VA.
    :return: Configured CSVGN4 RMS model template.
    """
    label: str = 'CSVGN4' if name is None else name
    template: RmsModelTemplate = build_csvgn3_template(
        vf=vf,
        name=label,
        parameters=parameters,
        s_b=s_b,
        q_0=q_0,
        v_0=v_0,
        angle_0=angle_0,
        mbase=mbase,
    )
    template.comment = 'CSVGN4 remote-bus static shunt compensator'
    return template
