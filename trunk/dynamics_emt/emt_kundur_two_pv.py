# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Run the Kundur EMT case with generators 1 and 2 replaced by Level-1 PVs."""

from __future__ import annotations

import os
import runpy
from pathlib import Path


def main() -> None:
    """Select the two PV replacements and execute the shared Kundur case."""
    os.environ["VERAGRID_KUNDUR_PV_GENERATORS"] = "1,2"
    os.environ["VERAGRID_KUNDUR_THEVENIN_REMAINING"] = "1"
    os.environ["VERAGRID_KUNDUR_AGGREGATE_PARALLEL_LINES"] = "1"
    os.environ.setdefault("VERAGRID_KUNDUR_EMT_DENSE_THRESHOLD", "0")
    os.environ.setdefault("VERAGRID_KUNDUR_EMT_TOLERANCE", "1e-10")
    os.environ.setdefault("VERAGRID_KUNDUR_EMT_INTEGRATION_METHOD", "DaeBDF2")
    runpy.run_path(
        str(Path(__file__).with_name("emt_kundur.py")),
        run_name="__main__",
    )


if __name__ == "__main__":
    main()
