# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Import the DFIG RMS v5, initialize it with ``RmsInitializationMethod.ConsistentNewton`` and simulate.

Run this file with the repository root and ``src`` configured as Python source
roots, as ``run_dfig_rms.py``. Nothing is changed in memory after the import.
"""
from __future__ import annotations

from pathlib import Path

from VeraGridEngine.enumerations import RmsInitializationMethod
from trunk.dynamics.dgs_DFIG_T4_results.run_dfig_rms_engine_initialization import run_with_initialization


def main(output_directory: Path | None = None) -> None:
    """
    Run the DFIG with the ConsistentNewton initialization.

    :param output_directory: Artifact destination, or None for the local result folder.
    :return: None.
    """
    output: Path = (Path(__file__).resolve().parent / 'DFIG_RMS_v5_consistent_newton'
                    if output_directory is None else output_directory.resolve())
    run_with_initialization(RmsInitializationMethod.ConsistentNewton, output)


if __name__ == '__main__':
    main()
