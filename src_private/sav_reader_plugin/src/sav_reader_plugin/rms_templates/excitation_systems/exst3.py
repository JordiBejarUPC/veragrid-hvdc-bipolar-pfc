# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""EXST3 compound-source static excitation RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_st3a import (
    ExcST3AParameters,
    build_exc_s_t3_a_template,
)


class Exst3Parameters:
    """Store all 18 constants from the EXST3 parameter table."""

    __slots__ = (
        'tr', 'vimax', 'vimin', 'kj', 'tc', 'tb', 'ka', 'ta', 'vrmax',
        'vrmin', 'kg', 'kp', 'ki', 'efdmax', 'kc', 'xl', 'vgmax', 'vm',
    )

    def __init__(
            self,
            tr: float = 0.0,
            vimax: float = 0.2,
            vimin: float = -0.2,
            kj: float = 200.0,
            tc: float = 1.0,
            tb: float = 6.67,
            ka: float = 7.04,
            ta: float = 1.0,
            vrmax: float = 1.0,
            vrmin: float = 0.0,
            kg: float = 1.0,
            kp: float = 4.37,
            ki: float = 4.83,
            efdmax: float = 6.9,
            kc: float = 1.1,
            xl: float = 0.09,
            vgmax: float = 6.53,
            vm: float = 8.63,
    ) -> None:
        """Store EXST3 transducer, regulator, compound supply, and limit constants.

        :param tr: Voltage transducer lag time constant in seconds.
        :param vimax: Upper error limit in per unit.
        :param vimin: Lower error limit in per unit.
        :param kj: Outer voltage regulator gain.
        :param tc: Lead time constant in seconds.
        :param tb: Lag time constant in seconds.
        :param ka: Inner regulator gain.
        :param ta: Inner regulator lag time constant in seconds.
        :param vrmax: Upper inner regulator limit in per unit.
        :param vrmin: Lower inner regulator limit in per unit.
        :param kg: Inner feedback gain.
        :param kp: Potential compound gain.
        :param ki: Current compound gain.
        :param efdmax: Maximum field voltage in per unit.
        :param kc: Rectifier commutation reactance factor.
        :param xl: Potential source reactance in per unit.
        :param vgmax: Inner feedback ceiling in per unit.
        :param vm: Maximum bridge voltage in per unit.
        """
        self.tr: float = tr
        self.vimax: float = vimax
        self.vimin: float = vimin
        self.kj: float = kj
        self.tc: float = tc
        self.tb: float = tb
        self.ka: float = ka
        self.ta: float = ta
        self.vrmax: float = vrmax
        self.vrmin: float = vrmin
        self.kg: float = kg
        self.kp: float = kp
        self.ki: float = ki
        self.efdmax: float = efdmax
        self.kc: float = kc
        self.xl: float = xl
        self.vgmax: float = vgmax
        self.vm: float = vm


def build_exst3_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Exst3Parameters | None = None,
) -> RmsModelTemplate:
    """Build the EXST3 compound-source static excitation RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 18-constant EXST3 parameter container.
    :return: Configured EXST3 RMS model template.
    """
    label: str = 'EXST3' if name is None else name
    selected: Exst3Parameters = Exst3Parameters() if parameters is None else parameters
    _ = selected.tr
    mapped: ExcST3AParameters = ExcST3AParameters(
        vimax=selected.vimax,
        vimin=selected.vimin,
        kj=selected.kj,
        tb=selected.tb,
        tc=selected.tc,
        efdmax=selected.efdmax,
        km=selected.ka,
        tm=selected.ta,
        vrmax=selected.vrmax,
        vrmin=selected.vrmin,
        kg=selected.kg,
        kp=selected.kp,
        thetap=0.0,
        ki=selected.ki,
        kc=selected.kc,
        xl=selected.xl,
        vbmax=selected.vm,
        vgmax=selected.vgmax,
        ks=0.0,
        ks1=0.0,
    )
    return build_exc_s_t3_a_template(vfactory=vf, name=label, parameters=mapped)
