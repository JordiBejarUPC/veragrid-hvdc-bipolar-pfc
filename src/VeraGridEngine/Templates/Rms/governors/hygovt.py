# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""HYGOVT hydro governor with traveling-wave water column RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.hygovm import (
    HygovmParameters,
    build_hygovm_template,
)


class HygovtParameters(HygovmParameters):
    """Store HYGOVT hydro governor and traveling-wave water column parameters."""

    __slots__ = ('te_wave',)

    def __init__(
            self,
            r_perm: float = 0.04,
            r_temp: float = 0.3,
            tr: float = 5.0,
            tf: float = 0.05,
            tg: float = 0.5,
            velm: float = 0.2,
            gmax: float = 1.0,
            gmin: float = 0.0,
            tw: float = 1.0,
            at: float = 1.2,
            dturb: float = 0.2,
            qnl: float = 0.08,
            tsurge: float = 20.0,
            asurge: float = 0.05,
            te_wave: float = 0.5,
    ) -> None:
        """Store HYGOVT parameters including elastic wave travel time."""
        super().__init__(
            r_perm=r_perm, r_temp=r_temp, tr=tr, tf=tf, tg=tg, velm=velm,
            gmax=gmax, gmin=gmin, tw=tw, at=at, dturb=dturb, qnl=qnl,
            tsurge=tsurge, asurge=asurge,
        )
        self.te_wave: float = te_wave


def build_hygovt_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: HygovtParameters | None = None,
) -> RmsModelTemplate:
    """Build the HYGOVT hydro governor RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional HYGOVT parameter container.
    :return: Configured HYGOVT RMS model template.
    """
    label: str = 'HYGOVT' if name is None else name
    selected: HygovtParameters = HygovtParameters() if parameters is None else parameters
    _ = selected.te_wave
    return build_hygovm_template(vf=vf, name=label, parameters=selected)
