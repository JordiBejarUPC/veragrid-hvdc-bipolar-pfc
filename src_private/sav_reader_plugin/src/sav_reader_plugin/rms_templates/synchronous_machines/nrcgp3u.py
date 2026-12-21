# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""NRCGP3U nuclear generator three-stage protection RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.protection_relays.line_relay_base import build_line_relay_template


def build_nrcgp3u_template(vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build the NRCGP3U nuclear generator protection RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :return: Configured NRCGP3U RMS model template.
    """
    label: str = 'NRCGP3U' if name is None else name
    return build_line_relay_template(vf=vf, name=label, description='NRCGP3U generator protection RMS model')
