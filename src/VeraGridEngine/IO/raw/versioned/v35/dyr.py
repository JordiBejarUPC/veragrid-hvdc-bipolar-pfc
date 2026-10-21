# SPDX-License-Identifier: MPL-2.0
"""POM 35.2 section 16.1.1; ReleaseNotes 35.0 section 7.4 adds USRSWS2 and retains USRSWS. Model aliases are never rewritten."""
from VeraGridEngine.IO.raw.psse_auxiliary import PsseVersion
from VeraGridEngine.IO.raw.versioned.base.dyr import DynamicModelSchema
from VeraGridEngine.IO.raw.versioned.base.auxiliary import FeatureSupport
from VeraGridEngine.IO.raw.versioned.v34.dyr import RawDyrV34


class RawDyrV35(RawDyrV34):
    """PSS/E 35 DYR data; inherit only unchanged grammar."""

    __slots__ = ()

    def __init__(self, source: str = '<dyr>') -> None:
        """Select the documented PSS/E 35 grammar.

        :param source: Diagnostic source label.
        """
        super().__init__(source)
        self.version = PsseVersion.V35
        self.usr_sws2_support = FeatureSupport.YES
        # POM 35.2 section 16.1.1 includes renewable torque calling sequence 108.
        self.torque_model_support = FeatureSupport.YES

    def get_model_schema(self, model: str) -> DynamicModelSchema | None:
        """Select the direct deadband-governor layout documented in this release.

        The earlier supplied library exposes a distinct user-model wrapper.
        That header is not interpreted as this direct built-in assignment.

        :param model: Source model identifier, case insensitive.
        :return: Explicit release schema or an unchanged inherited layout.
        """
        if model.upper() == 'GGOV1D':
            base: DynamicModelSchema | None = super().get_model_schema('GGOV1')
            if base is None:
                return None
            else:
                return DynamicModelSchema('GGOV1D', base.parameters+('DBH', 'DBL'),
                    base.icon_names, base.character_icon_names, base.signed_icon_names)
        elif model.upper() == 'IEEEG1D':
            return DynamicModelSchema('IEEEG1D', ('K', 'T1', 'T2', 'T3', 'UO', 'UC', 'PMAX', 'PMIN',
                'T4', 'K1', 'K2', 'T5', 'K3', 'K4', 'T6', 'K5', 'K6', 'T7', 'K7', 'K8',
                'DBH', 'DBL', 'TRATE'), ('JBUS', 'JD'), ('JD',))
        elif model.upper() == 'IEEEG3D':
            return DynamicModelSchema('IEEEG3D', ('TG', 'TP', 'UO', 'UC', 'PMAX', 'PMIN',
                'SIGMA', 'DELTA', 'TR', 'TW', 'A11', 'A13', 'A21', 'A23', 'DBH', 'DBL', 'TRATE'))
        else:
            return super().get_model_schema(model)
