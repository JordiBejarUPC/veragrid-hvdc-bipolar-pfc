# SPDX-License-Identifier: MPL-2.0
"""POM 33.10 section 15.1.1 defines USRSWS without an equipment ID. Built-in schemas follow the generator model data sheets."""
from VeraGridEngine.IO.raw.psse_auxiliary import PsseVersion
from VeraGridEngine.IO.raw.versioned.base.auxiliary import FeatureSupport
from VeraGridEngine.IO.raw.versioned.base.dyr import (
    RawDyr, DynamicModelSchema, UserDynamicModelSchema, UserModelType)


class RawDyrV33(RawDyr):
    """PSS/E 33 DYR data; inherit only unchanged grammar."""

    __slots__ = ()

    def __init__(self, source: str = '<dyr>') -> None:
        """Select the documented PSS/E 33 grammar.

        :param source: Diagnostic source label.
        """
        super().__init__(source, PsseVersion.V33)
        self.usr_sws2_support = FeatureSupport.NO
        # POM 33.10 section 15.1.1 lists renewable IC codes 101 through 107.
        self.torque_model_support = FeatureSupport.NO

    def get_user_model_schema(self, name: str) -> UserDynamicModelSchema | None:
        """Select the explicitly reviewed 33.10 governor subroutine contracts.

        :param name: Exact source user-subroutine identifier, case insensitive.
        :return: Reviewed layout/allocation contract or None for unreviewed routines.
        """
        if name.upper() == 'GGOV1DU':
            base: DynamicModelSchema | None = self.get_model_schema('GGOV1')
            if base is None:
                return None
            else:
                layout: DynamicModelSchema = DynamicModelSchema('GGOV1DU', base.parameters+('DBH','DBL'),
                    base.icon_names, base.character_icon_names, base.signed_icon_names)
                return UserDynamicModelSchema(layout, UserModelType.GOVERNOR, 0, 10, 22)
        elif name.upper() == 'IEEEG1SDU':
            steam: DynamicModelSchema | None = self.get_model_schema('IEEEG1')
            if steam is None:
                return None
            else:
                return UserDynamicModelSchema(DynamicModelSchema('IEEEG1SDU',
                    steam.parameters+('DBH','DBL','TRATE')), UserModelType.GOVERNOR, 0, 6, 3)
        elif name.upper() == 'IEEEG3DU':
            hydro: DynamicModelSchema | None = self.get_model_schema('IEEEG3')
            if hydro is None:
                return None
            else:
                return UserDynamicModelSchema(DynamicModelSchema('IEEEG3DU',
                    hydro.parameters+('DBH','DBL','TRATE')), UserModelType.GOVERNOR, 0, 4, 2)
        else:
            return None
