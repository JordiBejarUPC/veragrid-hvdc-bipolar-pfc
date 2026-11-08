"""Statically typed Sienna FuelUnit schema object."""

from __future__ import annotations
from VeraGridEngine.IO.sienna.devices.schema_object import SiennaSchemaModel

from enum import Enum
from typing import Any

from VeraGridEngine.IO.sienna.devices.common import get_required_value

class SiennaFuelUnit(Enum):
    """Values declared by the Sienna FuelUnit schema."""

    MMBTU = 'MMBTU'
    GJ = 'GJ'


def parse_sienna_fuel_unit(data: str) -> SiennaFuelUnit:
    """Parse one FuelUnit enum value.

    :param data: Declared enum wire value.
    :return: Typed enum value.
    """
    return SiennaFuelUnit(data)


def sienna_fuel_unit_to_json(value: SiennaFuelUnit) -> str:
    """Write one FuelUnit enum value to its wire representation.

    :param value: Typed enum value.
    :return: Declared enum wire value.
    """
    return value.value
