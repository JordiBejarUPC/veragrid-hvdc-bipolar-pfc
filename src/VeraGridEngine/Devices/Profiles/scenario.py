# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import Tuple

from VeraGridEngine.Devices.Parents.editable_device import EditableDevice, GCProp
from VeraGridEngine.enumerations import DeviceType, PrpCat


class StochasticScenario(EditableDevice):
    """
    Metadata for one circuit stochastic trajectory.
    """

    __slots__ = ("_probability",)

    LOCAL_PROPERTY_DECLARATIONS: Tuple[GCProp, ...] = (
        GCProp(prop_name="probability", units="p.u.", tpe=float,
               definition="Probability assigned to this stochastic trajectory.", cat=[PrpCat.TP]),
    )

    def __init__(self, name: str = "Scenario", probability: float = 1.0, idtag: str | None = None) -> None:
        """
        Build scenario metadata.

        :param name: Human-readable scenario name.
        :param probability: Non-negative scenario probability.
        :param idtag: Stable identifier or ``None`` for a generated value.
        :return: ``None``.
        """
        EditableDevice.__init__(self, name=name, code="", idtag=idtag, device_type=DeviceType.ScenarioDevice)
        self.probability = probability

    @property
    def probability(self) -> float:
        """
        Get the scenario probability.

        :return: Scenario probability.
        """
        return self._probability

    @probability.setter
    def probability(self, value: float) -> None:
        """
        Set the scenario probability.

        :param value: Non-negative probability.
        :return: ``None``.
        """
        if value < 0.0:
            raise ValueError("Scenario probability must be non-negative")
        self._probability = float(value)
