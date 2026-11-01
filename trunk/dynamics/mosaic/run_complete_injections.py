# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Analyze Mosaic with one internal converter/DC model per wind injection.

From the repository root:
    .venv/bin/python trunk/dynamics/mosaic/run_complete_injections.py --modes 6
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))

from VeraGridEngine.IO.file_open import FileOpen, FileOpenOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver, PowerFlowOptions
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_driver import SmallSignalStabilityRmsDriver
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_options import RmsSmallSignalStabilityOptions
from VeraGridEngine.enumerations import DynamicSimulationMode, FileType


GRID_PATH = Path(__file__).with_name("GB Reduced Model_2026_07_09 (1).dgs")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modes", type=int, default=6, help="Number of sparse modes (0 means all)")
    args = parser.parse_args()
    if args.modes < 0:
        parser.error("--modes must be nonnegative")

    opener = FileOpen(
        str(GRID_PATH),
        options=FileOpenOptions(
            file_type=FileType.DGS,
            crash_on_errors=False,
            dgs_use_complete_models_for_injections=True,
            dgs_use_dynamic_information=True,
            dgs_dynamic_simulation_mode=DynamicSimulationMode.RMS,
        ),
    )
    print(f"Loading {GRID_PATH}", flush=True)
    grid = opener.open()
    complete = [
        device for device in (*grid.generators, *grid.static_generators)
        if device.rms_template is not None
        and device.rms_template.name.endswith("complete injection RMS model")
    ]
    print(
        f"Grid: {len(grid.buses)} buses, {len(grid.vsc_devices)} VSCs, "
        f"{len(complete)} complete injection RMS models",
        flush=True,
    )

    power_flow = PowerFlowDriver(grid, PowerFlowOptions(
        tolerance=1e-4,
        max_iter=40,
        ignore_single_node_islands=True,
        control_taps_modules=False,
        control_taps_phase=False,
        control_remote_voltage=False,
        orthogonalize_controls=False,
        apply_temperature_correction=False,
        controls_start_tolerance=1e-2,
    ))
    power_flow.run()
    if not power_flow.results.converged:
        for index, report in enumerate(power_flow.results.convergence_reports):
            if not report.converged():
                print(f"Island {index}: error={report.error():.6g} p.u.", flush=True)
        raise RuntimeError("Power flow did not converge")
    print("Power flow converged", flush=True)

    driver = SmallSignalStabilityRmsDriver(
        grid=grid,
        rms_options=RmsOptions(),
        sss_options=RmsSmallSignalStabilityOptions(k=args.modes, ss_assessment_time=0.0),
        pf_results=power_flow.results,
    )
    driver.run()
    eigenvalues = np.asarray(driver.results.eigenvalues, dtype=complex)
    if eigenvalues.size == 0:
        raise RuntimeError("Small-signal driver returned no eigenvalues")
    for index, value in enumerate(eigenvalues, start=1):
        print(f"{index:4d}  {value.real:+.8g}  {value.imag:+.8g}")
    print(f"Modes with magnitude <= 1e-10 1/s: {np.count_nonzero(np.abs(eigenvalues) <= 1e-10)}")


if __name__ == "__main__":
    main()
