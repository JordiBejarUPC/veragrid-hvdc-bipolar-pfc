"""Statically typed Sienna VSCDCControlModes schema object."""

from __future__ import annotations
from VeraGridEngine.IO.sienna.devices.schema_object import SiennaSchemaModel

from enum import Enum
from typing import Any

from VeraGridEngine.IO.sienna.devices.common import get_required_value

class SiennaVSCDCControlModes(Enum):
    """Values declared by the Sienna VSCDCControlModes schema."""

    DC_POWER = 'DC_POWER'
    DC_VOLTAGE = 'DC_VOLTAGE'
    DC_VOLTAGE_DROOP = 'DC_VOLTAGE_DROOP'


def parse_sienna_vscdc_control_modes(data: str) -> SiennaVSCDCControlModes:
    """Parse one VSCDCControlModes enum value.

    :param data: Declared enum wire value.
    :return: Typed enum value.
    """
    return SiennaVSCDCControlModes(data)


def sienna_vscdc_control_modes_to_json(value: SiennaVSCDCControlModes) -> str:
    """Write one VSCDCControlModes enum value to its wire representation.

    :param value: Typed enum value.
    :return: Declared enum wire value.
    """
    return value.value
