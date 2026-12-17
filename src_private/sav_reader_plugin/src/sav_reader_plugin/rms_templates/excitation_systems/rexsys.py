# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""REXSYS rotating-exciter regulator and field RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_rexs import (
    ExcREXSParameters,
    build_exc_r_e_x_s_template,
)


class RexsysParameters:
    """Store all 31 constants from the REXSYS parameter table."""

    __slots__ = (
        'tr', 'kvp', 'kvi', 'vimax', 'ta', 'tb1', 'tc1', 'tb2', 'tc2',
        'vrmax', 'vrmin', 'kf', 'tf', 'tf1', 'tf2', 'fbf', 'kip', 'kii',
        'tp', 'vfmax', 'vfmin', 'kh', 'ke', 'te', 'kc', 'kd', 'e1', 'se1',
        'e2', 'se2', 'f1imf',
    )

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
    ) -> None:
        """Store REXSYS voltage regulator, inner field-current loop, and rotating exciter constants."""
        self.tr: float = tr
        self.kvp: float = kvp
        self.kvi: float = kvi
        self.vimax: float = vimax
        self.ta: float = ta
        self.tb1: float = tb1
        self.tc1: float = tc1
        self.tb2: float = tb2
        self.tc2: float = tc2
        self.vrmax: float = vrmax
        self.vrmin: float = vrmin
        self.kf: float = kf
        self.tf: float = tf
        self.tf1: float = tf1
        self.tf2: float = tf2
        self.fbf: float = fbf
        self.kip: float = kip
        self.kii: float = kii
        self.tp: float = tp
        self.vfmax: float = vfmax
        self.vfmin: float = vfmin
        self.kh: float = kh
        self.ke: float = ke
        self.te: float = te
        self.kc: float = kc
        self.kd: float = kd
        self.e1: float = e1
        self.se1: float = se1
        self.e2: float = e2
        self.se2: float = se2
        self.f1imf: float = f1imf


def build_rexsys_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: RexsysParameters | None = None,
) -> RmsModelTemplate:
    """Build the REXSYS rotating-exciter RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 31-constant REXSYS parameter container.
    :return: Configured REXSYS RMS model template.
    """
    label: str = 'REXSYS' if name is None else name
    selected: RexsysParameters = RexsysParameters() if parameters is None else parameters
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
        vcmax=0.0,
        vfmax=selected.vfmax,
        vfmin=selected.vfmin,
        vimax=selected.vimax,
        vrmax=selected.vrmax,
        vrmin=selected.vrmin,
        xc=0.0,
    )
    return build_exc_r_e_x_s_template(vfactory=vf, name=label, parameters=mapped)
