# SPDX-License-Identifier: MPL-2.0
"""POM 35.2 section 16.1.1; ReleaseNotes 35.0 section 7.4 adds USRSWS2 and retains USRSWS. Model aliases are never rewritten."""
from VeraGridEngine.IO.raw.psse_auxiliary import PsseVersion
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
