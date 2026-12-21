# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""REXSY1 rotating-exciter regulator with line-drop compensation RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_rexs import (
    ExcREXSParameters,
    build_exc_r_e_x_s_template,
)
from sav_reader_plugin.rms_templates.excitation_systems.rexsys import RexsysParameters


class Rexsy1Parameters(RexsysParameters):
    """Store all 33 constants from the REXSY1 parameter table."""

    __slots__ = ('xc', 'vcmax')

    def __init__(
            self,
            tr: float = 0.0,
            kvp: float = 1.0,
            kvi: float = 0.0,
            vimax: float = 0.2,
            ta: float = 0.0,
            tb1: float = 0.0,
            tc1: float = 0.0,
            tb2: float = 0.0,
            tc2: float = 0.0,
            vrmax: float = 5.0,
            vrmin: float = -5.0,
            kf: float = 0.0,
            tf: float = 0.0,
            tf1: float = 0.0,
            tf2: float = 0.0,
            fbf: float = 0.0,
            kip: float = 1.0,
            kii: float = 0.0,
            tp: float = 0.0,
            vfmax: float = 5.0,
            vfmin: float = -5.0,
            kh: float = 0.0,
            ke: float = 1.0,
            te: float = 0.5,
            kc: float = 0.1,
            kd: float = 0.1,
            e1: float = 3.0,
            se1: float = 0.1,
            e2: float = 4.0,
            se2: float = 0.3,
            f1imf: float = 0.0,
            xc: float = 0.0,
            vcmax: float = 0.0,
    ) -> None:
        """Store REXSY1 constants including current-compensation reactance and ceiling."""
        super().__init__(
            tr=tr, kvp=kvp, kvi=kvi, vimax=vimax, ta=ta, tb1=tb1, tc1=tc1, tb2=tb2,
            tc2=tc2, vrmax=vrmax, vrmin=vrmin, kf=kf, tf=tf, tf1=tf1, tf2=tf2,
            fbf=fbf, kip=kip, kii=kii, tp=tp, vfmax=vfmax, vfmin=vfmin, kh=kh,
            ke=ke, te=te, kc=kc, kd=kd, e1=e1, se1=se1, e2=e2, se2=se2, f1imf=f1imf,
        )
        self.xc: float = xc
        self.vcmax: float = vcmax


def build_rexsy1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Rexsy1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the REXSY1 rotating-exciter RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 33-constant REXSY1 parameter container.
    :return: Configured REXSY1 RMS model template.
    """
    label: str = 'REXSY1' if name is None else name
    selected: Rexsy1Parameters = Rexsy1Parameters() if parameters is None else parameters
    _ = selected.tr
    mapped: ExcREXSParameters = ExcREXSParameters(
        e1=selected.e1,
        e2=selected.e2,
        fbf_code=int(round(selected.fbf)),
        flimf=selected.f1imf,
        kc=selected.kc,
        kd=selected.kd,
        ke=selected.ke,
        kefd=0.0,
        kf=selected.kf,
        kh=selected.kh,
        kii=selected.kii,
        kip=selected.kip,
        ks=0.0,
        kvi=selected.kvi,
        kvp=selected.kvp,
        kvphz=0.0,
        nvphz=0.0,
        se1=selected.se1,
        se2=selected.se2,
        ta=selected.ta,
        tb1=selected.tb1,
        tb2=selected.tb2,
        tc1=selected.tc1,
        tc2=selected.tc2,
        te=selected.te,
        tf=selected.tf,
        tf1=selected.tf1,
        tf2=selected.tf2,
        tp=selected.tp,
        vcmax=selected.vcmax,
        vfmax=selected.vfmax,
        vfmin=selected.vfmin,
        vimax=selected.vimax,
        vrmax=selected.vrmax,
        vrmin=selected.vrmin,
        xc=selected.xc,
    )
    return build_exc_r_e_x_s_template(vfactory=vf, name=label, parameters=mapped)
