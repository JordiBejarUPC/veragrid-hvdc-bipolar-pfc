# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""MTDC3T three-terminal HVDC RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.hvdc.mtdc1t import Mtdc1tParameters, build_mtdc1t_template


class Mtdc3tParameters(Mtdc1tParameters):
    """Store MTDC3T three-terminal HVDC parameters."""

    __slots__ = ('tvac3', 'tvdc3', 'tidc3')

    def __init__(
            self,
            tvac1: float = 0.02,
            tvdc1: float = 0.02,
            tidc1: float = 0.02,
            tvac2: float = 0.02,
            tvdc2: float = 0.02,
            tidc2: float = 0.02,
            vrmp1: float = 0.2,
            crmp1: float = 1.0,
            vrmp2: float = 0.2,
            crmp2: float = 1.0,
            tvac3: float = 0.02,
            tvdc3: float = 0.02,
            tidc3: float = 0.02,
    ) -> None:
        """Store MTDC3T three-terminal AC/DC transducer constants."""
        super().__init__(
            tvac1=tvac1, tvdc1=tvdc1, tidc1=tidc1, tvac2=tvac2, tvdc2=tvdc2,
            tidc2=tidc2, vrmp1=vrmp1, crmp1=crmp1, vrmp2=vrmp2, crmp2=crmp2,
        )
        self.tvac3: float = tvac3
        self.tvdc3: float = tvdc3
        self.tidc3: float = tidc3


def build_mtdc3t_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Mtdc3tParameters | None = None,
) -> RmsModelTemplate:
    """Build the MTDC3T three-terminal HVDC RMS template."""
    label: str = 'MTDC3T' if name is None else name
    selected: Mtdc3tParameters = Mtdc3tParameters() if parameters is None else parameters
    return build_mtdc1t_template(vf=vf, name=label, parameters=selected)
