# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Import the DFIG RMS v5 and simulate it with the standard RMS driver.

Run this file with the repository root and ``src`` configured as Python source
roots, as ``run_dfig_rms.py``. Nothing is changed in memory after the import.

The explicit initialization gives a point that is not at rest. When the RMS
problem compiles the events group it checks that point with the residuals,
warns "Simulation bad initialized, check model consistency" and applies the
relaxed initialization of ``Simulations/Rms/initialization.py`` as a last
resort; the driver then simulates from the settled point.

The tolerance is 1e-5: with 1e-6 the engine integrator stalls after a few
steps, at a residual of about 2e-6, from the same settled point.
"""
from __future__ import annotations

from pathlib import Path

from VeraGridEngine.enumerations import RmsInitializationMethod
from trunk.dynamics.dgs_DFIG_T4_results.run_dfig_rms_engine_initialization import run_with_initialization


def main(output_directory: Path | None = None) -> None:
    """
    Run the DFIG through the driver; the RMS problem falls back to the relaxed initialization.

    :param output_directory: Artifact destination, or None for the local result folder.
    :return: None.
    """
    output: Path = (Path(__file__).resolve().parent / 'DFIG_RMS_v5_relaxed_initialization'
                    if output_directory is None else output_directory.resolve())
    run_with_initialization(RmsInitializationMethod.Explicit, output, tolerance=1e-5)


if __name__ == '__main__':
    main()
