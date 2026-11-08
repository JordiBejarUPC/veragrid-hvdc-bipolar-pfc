"""Statically typed Sienna LCCControlMode schema object."""

from __future__ import annotations
from VeraGridEngine.IO.sienna.devices.schema_object import SiennaSchemaModel

from enum import Enum
from typing import Any

from VeraGridEngine.IO.sienna.devices.common import get_required_value

class SiennaLCCControlMode(Enum):
    """Values declared by the Sienna LCCControlMode schema."""

    BLOCKED = 'BLOCKED'
    POWER = 'POWER'
    CURRENT = 'CURRENT'


def parse_sienna_lcc_control_mode(data: str) -> SiennaLCCControlMode:
    """Parse one LCCControlMode enum value.

    :param data: Declared enum wire value.
    :return: Typed enum value.
    """
    return SiennaLCCControlMode(data)


def sienna_lcc_control_mode_to_json(value: SiennaLCCControlMode) -> str:
    """Write one LCCControlMode enum value to its wire representation.

    :param value: Typed enum value.
    :return: Declared enum wire value.
    """
    return value.value
