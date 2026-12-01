# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import Tuple
from VeraGridEngine.Devices.Parents.editable_device import GCProp
from VeraGridEngine.Devices.Parents.load_parent import LoadParent
from VeraGridEngine.enumerations import BuildStatus, DeviceType, PrpCat


class BoundaryEquivalent(LoadParent):
    """
    Boundary / Ward equivalent injection device (e.g. IIDM DanglingLine).

    Models a 1-port boundary equivalent at an existing bus without adding
    a fictitious calculation node:
    - ``P``, ``Q`` (MW, MVAr) inherited from ``LoadParent`` (boundary net load)
    - ``G``, ``B`` (MW, MVAr at V=1.0 p.u.) equivalent shunt admittance
    - ``r``, ``x`` (Ohm), ``g``, ``b`` (S), ``pairing_key`` preserved for
      lossless IIDM ``danglingLine`` roundtripping.
    """

    __slots__ = (
        "_G",
        "_B",
        "_r",
        "_x",
        "_g",
        "_b",
        "_pairing_key",
    )

    LOCAL_PROPERTY_DECLARATIONS: Tuple[GCProp, ...] = (
        GCProp(
            prop_name="G",
            units="MW",
            tpe=float,
            definition="Equivalent shunt conductance in MW at V=1.0 p.u.",
            cat=[PrpCat.PF],
        ),
        GCProp(
            prop_name="B",
            units="MVAr",
            tpe=float,
            definition="Equivalent shunt susceptance in MVAr at V=1.0 p.u.",
            cat=[PrpCat.PF],
        ),
        GCProp(
            prop_name="r",
            units="Ohm",
            tpe=float,
            definition="Boundary branch series resistance in Ohm",
            cat=[PrpCat.PF],
        ),
        GCProp(
            prop_name="x",
            units="Ohm",
            tpe=float,
            definition="Boundary branch series reactance in Ohm",
            cat=[PrpCat.PF],
        ),
        GCProp(
            prop_name="g",
            units="S",
            tpe=float,
            definition="Boundary branch shunt conductance in S",
            cat=[PrpCat.PF],
        ),
        GCProp(
            prop_name="b",
            units="S",
            tpe=float,
            definition="Boundary branch shunt susceptance in S",
            cat=[PrpCat.PF],
        ),
        GCProp(
            prop_name="pairing_key",
            units="",
            tpe=str,
            definition="Boundary pairing key (e.g. IIDM pairingKey)",
        ),
    )

    def __init__(
        self,
        name: str = "Boundary equivalent",
        idtag: str | None = None,
        code: str = "",
        active: bool = True,
        P: float = 0.0,
        Q: float = 0.0,
        G: float = 0.0,
        B: float = 0.0,
        r: float = 0.0,
        x: float = 0.0,
        g: float = 0.0,
        b: float = 0.0,
        pairing_key: str = "",
        mttf: float = 0.0,
        mttr: float = 0.0,
        capex: float = 0.0,
        opex: float = 0.0,
        build_status: BuildStatus = BuildStatus.Commissioned,
    ) -> None:
        """
        Initialize a BoundaryEquivalent device.

        :param name: Device name.
        :param idtag: UUID identifier.
        :param code: Secondary identifier code.
        :param active: Active status.
        :param P: Equivalent constant active power in MW (positive = load).
        :param Q: Equivalent constant reactive power in MVAr (positive = load).
        :param G: Equivalent shunt conductance in MW at V=1.0 p.u.
        :param B: Equivalent shunt susceptance in MVAr at V=1.0 p.u.
        :param r: Boundary branch series resistance in Ohm.
        :param x: Boundary branch series reactance in Ohm.
        :param g: Boundary branch shunt conductance in S.
        :param b: Boundary branch shunt susceptance in S.
        :param pairing_key: Boundary pairing key.
        :param mttf: Mean time to failure in hours.
        :param mttr: Mean time to recovery in hours.
        :param capex: Capital expenditure.
        :param opex: Operational expenditure.
        :param build_status: BuildStatus enum.
        """
        LoadParent.__init__(
            self,
            name=name,
            idtag=idtag,
            code=code,
            bus=None,
            active=active,
            P=P,
            P1=P / 3.0,
            P2=P / 3.0,
            P3=P / 3.0,
            Q=Q,
            Q1=Q / 3.0,
            Q2=Q / 3.0,
            Q3=Q / 3.0,
            Cost=0.0,
            mttf=mttf,
            mttr=mttr,
            capex=capex,
            opex=opex,
            build_status=build_status,
            device_type=DeviceType.BoundaryEquivalentDevice,
        )
        self._G: float = float(G)
        self._B: float = float(B)
        self._r: float = float(r)
        self._x: float = float(x)
        self._g: float = float(g)
        self._b: float = float(b)
        self._pairing_key: str = str(pairing_key)

    @property
    def G(self) -> float:
        """
        Get equivalent shunt conductance in MW at V=1.0 p.u.

        :return: float
        """
        return self._G

    @G.setter
    def G(self, val: float) -> None:
        """
        Set equivalent shunt conductance in MW at V=1.0 p.u.

        :param val: Conductance in MW.
        """
        self._G = float(val)

    @property
    def B(self) -> float:
        """
        Get equivalent shunt susceptance in MVAr at V=1.0 p.u.

        :return: float
        """
        return self._B

    @B.setter
    def B(self, val: float) -> None:
        """
        Set equivalent shunt susceptance in MVAr at V=1.0 p.u.

        :param val: Susceptance in MVAr.
        """
        self._B = float(val)

    @property
    def r(self) -> float:
        """
        Get boundary branch resistance in Ohm.

        :return: float
        """
        return self._r

    @r.setter
    def r(self, val: float) -> None:
        """
        Set boundary branch resistance in Ohm.

        :param val: Resistance in Ohm.
        """
        self._r = float(val)

    @property
    def x(self) -> float:
        """
        Get boundary branch reactance in Ohm.

        :return: float
        """
        return self._x

    @x.setter
    def x(self, val: float) -> None:
        """
        Set boundary branch reactance in Ohm.

        :param val: Reactance in Ohm.
        """
        self._x = float(val)

    @property
    def g(self) -> float:
        """
        Get boundary branch shunt conductance in S.

        :return: float
        """
        return self._g

    @g.setter
    def g(self, val: float) -> None:
        """
        Set boundary branch shunt conductance in S.

        :param val: Conductance in S.
        """
        self._g = float(val)

    @property
    def b(self) -> float:
        """
        Get boundary branch shunt susceptance in S.

        :return: float
        """
        return self._b

    @b.setter
    def b(self, val: float) -> None:
        """
        Set boundary branch shunt susceptance in S.

        :param val: Susceptance in S.
        """
        self._b = float(val)

    @property
    def pairing_key(self) -> str:
        """
        Get boundary pairing key.

        :return: str
        """
        return self._pairing_key

    @pairing_key.setter
    def pairing_key(self, val: str) -> None:
        """
        Set boundary pairing key.

        :param val: Pairing key string.
        """
        self._pairing_key = str(val)

    def get_Y_at(self, t: int | None, scn_idx: int) -> complex:
        """
        Get equivalent shunt admittance injection in MVA at V=1.0 p.u.

        :param t: Time index or None.
        :param scn_idx: Scenario index.
        :return: Complex admittance in MVA (G + jB).
        """
        _ = t
        _ = scn_idx
        return complex(self._G, self._B)
