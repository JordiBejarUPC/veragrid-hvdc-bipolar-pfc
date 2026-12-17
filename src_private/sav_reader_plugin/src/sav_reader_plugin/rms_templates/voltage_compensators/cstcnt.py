# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CSTCNT STATCOM RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.voltage_compensators.cstatt import (
    CstattParameters,
    build_cstatt_template,
)


class CstcntParameters(CstattParameters):
    """Store all 14 constants from the CSTCNT parameter table."""

    __slots__ = ('stbase',)

    def __init__(
            self,
            t1: float = 0.0,
            t2: float = 0.0,
            t3: float = 0.02,
            t4: float = 0.02,
            droop: float = 0.03,
            vmax: float = 1.0,
            vmin: float = -1.0,
            icmax: float = 1.0,
            ilmax: float = 1.0,
            vcutout: float = 0.2,
            elimit: float = 0.8,
            xt: float = 0.1,
            acc: float = 0.5,
            stbase: float = 100.0,
    ) -> None:
        """Store CSTCNT regulator, current limit, and MVA base constants."""
        super().__init__(
            t1=t1, t2=t2, t3=t3, t4=t4, k=100.0, droop=droop, vmax=vmax,
            vmin=vmin, icmax=icmax, ilmax=ilmax, vcutout=vcutout,
            elimit=elimit, xt=xt, acc=acc,
        )
        self.stbase: float = stbase


def build_cstcnt_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: CstcntParameters | None = None,
        s_b: float = 100.0e6,
) -> RmsModelTemplate:
    """Build the CSTCNT STATCOM RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 14-constant CSTCNT parameter container.
    :param s_b: System apparent-power base in VA.
    :return: Configured CSTCNT RMS model template.
    """
    label: str = 'CSTCNT' if name is None else name
    selected: CstcntParameters = CstcntParameters() if parameters is None else parameters
    mbase_va: float = selected.stbase * 1.0e6 if selected.stbase > 0.0 else s_b
    return build_cstatt_template(vf=vf, name=label, parameters=selected, s_b=s_b, mbase=mbase_va)
