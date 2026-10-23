# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Run the Kundur EMT example from a converged unbalanced three-phase PF.

The two loads use grounded-star EMT models and deliberately different phase
shares. Generators use three-phase Thevenin sources so their phase currents
and derivatives can match the unbalanced PF operating point. The shared
Kundur script solves balanced and three-phase PF, then initializes EMT from
the three-phase result.
Environment settings accepted by ``emt_kundur.py`` remain available.
"""

import os
import runpy
from pathlib import Path


if __name__ == "__main__":
    os.environ["VERAGRID_KUNDUR_EMT_UNBALANCED"] = "1"
    os.environ.setdefault("VERAGRID_KUNDUR_THEVENIN_REMAINING", "1")
    os.environ.setdefault("VERAGRID_KUNDUR_EMT_SIMULATION_TIME", "0.001")
    runpy.run_path(str(Path(__file__).with_name("emt_kundur.py")), run_name="__main__")
