# SPDX-License-Identifier: MPL-2.0
"""Retain legacy DYR framing and USRSWS. ReleaseNotes 35.0 section 7.4 establishes that USRSWS2 is a version-35 addition."""
from VeraGridEngine.IO.raw.psse_auxiliary import PsseVersion
from VeraGridEngine.IO.raw.versioned.base.auxiliary import FeatureSupport
from VeraGridEngine.IO.raw.versioned.v33.dyr import RawDyrV33
from VeraGridEngine.IO.raw.versioned.base.dyr import UserDynamicModelSchema


class RawDyrV34(RawDyrV33):
    """PSS/E 34 DYR data; inherit only unchanged grammar."""

    __slots__ = ()

    def __init__(self, source: str = '<dyr>') -> None:
        """Select the documented PSS/E 34 grammar.

        :param source: Diagnostic source label.
        """
        super().__init__(source)
        self.version = PsseVersion.V34
        # The available 34.1 manual does not specify DYR IC=108.
        self.torque_model_support = FeatureSupport.UNVERIFIED

    def get_user_model_schema(self, name: str) -> UserDynamicModelSchema | None:
        """Keep legacy wrapper contracts unreviewed without a release-specific sheet.

        Profiles 35/36 inherit this restriction and review direct built-ins
        separately. Header grammar compatibility does not establish that a user
        subroutine is supplied with the same allocations in another release.

        :param name: Source subroutine identifier.
        :return: None; retain generic user payload without an activated schema.
        """
        return None
