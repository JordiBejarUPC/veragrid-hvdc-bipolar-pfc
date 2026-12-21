# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""PSS5CU power-and-speed power system stabilizer RMS template."""
from __future__ import annotations

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.power_system_stabilizers.pss5 import build_pss5_template


def build_pss5cu_template(
        vf: VarFactory,
        name: str | None = None,
        kpe: float = 0.3,
        kf: float = 5.0,
        isfreq: bool = True,
        kpss: float = 1.0,
        ctw2: bool = True,
        tw1: float = 3.5,
        tw2: float = 0.0,
        tl1: float = 0.0,
        tl2: float = 0.0,
        tl3: float = 0.0,
        tl4: float = 0.0,
        vsmn: float = -0.1,
        vsmx: float = 0.1,
        tpe: float = 0.05,
        pmm: float = 0.25,
        deadband: float = 0.0,
        vadat: bool = True,
) -> RmsModelTemplate:
    """Build the PSS5CU power-and-speed stabilizer RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param kpe: Electrical-power input gain.
    :param kf: Selected frequency or speed input gain.
    :param isfreq: Select shaft speed when true.
    :param kpss: Common stabilizer gain.
    :param ctw2: Enable second power washout branch.
    :param tw1: First power washout time constant in seconds.
    :param tw2: Second power washout time constant in seconds.
    :param tl1: First lead time constant in seconds.
    :param tl2: First lag time constant in seconds.
    :param tl3: Second lead time constant in seconds.
    :param tl4: Second lag time constant in seconds.
    :param vsmn: Lower output limit in per unit.
    :param vsmx: Upper output limit in per unit.
    :param tpe: Power transducer time constant in seconds.
    :param pmm: Minimum power threshold in per unit.
    :param deadband: Output deadband in per unit.
    :param vadat: Voltage-dependent limit flag.
    :return: Configured PSS5CU RMS model template.
    """
    label: str = 'PSS5CU' if name is None else name
    return build_pss5_template(
        vfactory=vf,
        name=label,
        kpe=kpe,
        kf=kf,
        isfreq=isfreq,
        kpss=kpss,
        ctw2=ctw2,
        tw1=tw1,
        tw2=tw2,
        tl1=tl1,
        tl2=tl2,
        tl3=tl3,
        tl4=tl4,
        vsmn=vsmn,
        vsmx=vsmx,
        tpe=tpe,
        pmm=pmm,
        deadband=deadband,
        vadat=vadat,
    )
