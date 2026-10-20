# SPDX-License-Identifier: MPL-2.0
"""POM 33.10 section 15.1.1 defines USRSWS without an equipment ID. Built-in schemas follow the generator model data sheets."""
from VeraGridEngine.IO.raw.psse_auxiliary import PsseVersion
from VeraGridEngine.IO.raw.versioned.base.auxiliary import FeatureSupport
from VeraGridEngine.IO.raw.versioned.base.dyr import RawDyr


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
