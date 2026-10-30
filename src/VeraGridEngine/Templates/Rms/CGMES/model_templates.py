# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Individual standalone template entries for CGMES Dynamics models."""

from typing import Dict

from VeraGridEngine.Templates.Rms.CGMES.models import (
    CGMES_INDIVIDUAL_TEMPLATE_BUILDERS,
)

CGMES_STANDALONE_TEMPLATE_BUILDERS: Dict[str, object] = dict(CGMES_INDIVIDUAL_TEMPLATE_BUILDERS)
