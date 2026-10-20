# SPDX-License-Identifier: MPL-2.0
"""Retain legacy DYR framing and USRSWS. ReleaseNotes 35.0 section 7.4 establishes that USRSWS2 is a version-35 addition."""
from VeraGridEngine.IO.raw.psse_auxiliary import PsseVersion
from VeraGridEngine.IO.raw.versioned.base.auxiliary import FeatureSupport
from VeraGridEngine.IO.raw.versioned.v33.dyr import RawDyrV33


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
