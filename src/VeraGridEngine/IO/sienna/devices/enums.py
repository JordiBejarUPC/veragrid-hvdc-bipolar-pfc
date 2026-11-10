"""Enumerations used by the supported Sienna v0.4 document subset."""

from enum import Enum

from VeraGridEngine.IO.sienna.devices.format_version import SiennaFormatVersion


class SiennaSchemaVersion(Enum):
    """Supported SiennaSchemas document versions."""

    V0_4_0 = SiennaFormatVersion.V0_4_0.value


class SiennaUnitSystem(Enum):
    """Unit bases declared by Sienna component records."""

    NATURAL_UNITS = "NATURAL_UNITS"
    COMPONENT_BASE = "COMPONENT_BASE"


class SiennaImpedanceUnitBasis(Enum):
    """Unit bases used by Sienna line impedances."""

    NATURAL_UNITS = "NATURAL_UNITS"
    COMPONENT_BASE = "COMPONENT_BASE"
