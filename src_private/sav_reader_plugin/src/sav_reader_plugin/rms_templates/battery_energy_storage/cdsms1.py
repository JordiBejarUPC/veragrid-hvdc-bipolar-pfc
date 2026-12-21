# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""CDSMS1 superconducting magnetic energy storage RMS template."""
from __future__ import annotations

import math

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from sav_reader_plugin.rms_templates.battery_energy_storage.cbest import (
    CbestParameters, build_cbest_template,
)
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var


class Cdsms1Parameters:
    """Store all 30 constants from the CDSMS1 parameter table."""

    __slots__ = (
        'srated', 'vdc', 'iinit', 'imin', 'tdis', 'ton', 'toff',
        'v1', 'v2', 'v3', 'v4', 'kavr', 't1', 't2', 't3', 't4', 'avr_droop',
        'paux_thresh', 'tovld', 'tback', 'kol', 'tboost_beg', 'boost_dur',
        'step_vref', 'kov', 'vqmax', 'vqmin', 'iacmax', 'pmax', 'pmin',
    )

    def __init__(
            self,
            srated: float = 100.0,
            vdc: float = 1.0,
            iinit: float = 0.8,
            imin: float = 0.1,
            tdis: float = 10.0,
            ton: float = 0.02,
            toff: float = 0.02,
            v1: float = 0.9,
            v2: float = 0.95,
            v3: float = 1.05,
            v4: float = 1.1,
            kavr: float = 10.0,
            t1: float = 0.02,
            t2: float = 0.1,
            t3: float = 0.1,
            t4: float = 0.02,
            avr_droop: float = 0.05,
            paux_thresh: float = 0.0,
            tovld: float = 1.0,
            tback: float = 1.0,
            kol: float = 1.0,
            tboost_beg: float = 0.0,
            boost_dur: float = 0.0,
            step_vref: float = 0.0,
            kov: float = 1.0,
            vqmax: float = 1.0,
            vqmin: float = -1.0,
            iacmax: float = 1.2,
            pmax: float = 1.0,
            pmin: float = -1.0,
    ) -> None:
        """Store CDSMS1 coil, boost, overload, and AVR constants.

        :param srated: Rated MVA.
        :param vdc: Rated DC voltage in pu.
        :param iinit: Initial DC current in pu.
        :param imin: Minimum DC current in pu.
        :param tdis: Discharge time constant in seconds.
        :param ton: Turn-on delay in seconds.
        :param toff: Turn-off delay in seconds.
        :param v1: Low voltage threshold 1 in pu.
        :param v2: Low voltage threshold 2 in pu.
        :param v3: High voltage threshold 1 in pu.
        :param v4: High voltage threshold 2 in pu.
        :param kavr: AVR gain.
        :param t1: AVR first lead time constant in seconds.
        :param t2: AVR first lag time constant in seconds.
        :param t3: AVR second lead time constant in seconds.
        :param t4: AVR second lag time constant in seconds.
        :param avr_droop: Reactive current droop in pu.
        :param paux_thresh: Auxiliary power deadband threshold.
        :param tovld: Overload time constant in seconds.
        :param tback: Recovery time constant in seconds.
        :param kol: Overload gain.
        :param tboost_beg: Boost start time in seconds.
        :param boost_dur: Boost duration in seconds.
        :param step_vref: Voltage reference step.
        :param kov: Overvoltage gain.
        :param vqmax: Reactive voltage upper limit in pu.
        :param vqmin: Reactive voltage lower limit in pu.
        :param iacmax: Maximum AC current in pu.
        :param pmax: Maximum active power in pu.
        :param pmin: Minimum active power in pu.
        """
        self.srated: float = srated
        self.vdc: float = vdc
        self.iinit: float = iinit
        self.imin: float = imin
        self.tdis: float = tdis
        self.ton: float = ton
        self.toff: float = toff
        self.v1: float = v1
        self.v2: float = v2
        self.v3: float = v3
        self.v4: float = v4
        self.kavr: float = kavr
        self.t1: float = t1
        self.t2: float = t2
        self.t3: float = t3
        self.t4: float = t4
        self.avr_droop: float = avr_droop
        self.paux_thresh: float = paux_thresh
        self.tovld: float = tovld
        self.tback: float = tback
        self.kol: float = kol
        self.tboost_beg: float = tboost_beg
        self.boost_dur: float = boost_dur
        self.step_vref: float = step_vref
        self.kov: float = kov
        self.vqmax: float = vqmax
        self.vqmin: float = vqmin
        self.iacmax: float = iacmax
        self.pmax: float = pmax
        self.pmin: float = pmin


def build_cdsms1_template(
        vf: VarFactory,
        name: str | None = None,
        parameters: Cdsms1Parameters | None = None,
) -> RmsModelTemplate:
    """Build the CDSMS1 SMES RMS template.

    :param vf: Shared symbolic variable factory.
    :param name: Optional unique model label.
    :param parameters: Optional 30-constant CDSMS1 parameter container.
    :return: Configured CDSMS1 RMS model template.
    """
    label: str = 'CDSMS1' if name is None else name
    selected: Cdsms1Parameters = Cdsms1Parameters() if parameters is None else parameters
    if not math.isfinite(selected.pmax) or selected.pmax <= 0.0:
        raise ValueError('CDSMS1 requires positive finite PMAX')
    elif selected.vqmin >= selected.vqmax:
        raise ValueError('CDSMS1 requires VQMIN < VQMAX')
    else:
        pass
    cbest_params: CbestParameters = CbestParameters(
        pmax=selected.pmax,
        outeff=1.0,
        inpeff=1.0,
        iacmax=selected.iacmax,
        kavr=selected.kavr,
        t1=selected.t1,
        t2=selected.t2,
        t3=selected.t3,
        t4=selected.t4,
        vmax=selected.vqmax,
        vmin=selected.vqmin,
        droop=selected.avr_droop,
    )
    template: RmsModelTemplate = build_cbest_template(vf=vf, name=label, parameters=cbest_params)
    srated_v: Var = vf.add_var('SRATED_' + label)
    template.block.event_dict[srated_v] = Const(selected.srated)
    template.comment = 'CDSMS1 superconducting magnetic energy storage model'
    return template
