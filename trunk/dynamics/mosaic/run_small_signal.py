# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Run RMS small-signal analysis on the adjacent Mosaic base scenario.

From the repository root: .venv/bin/python trunk/dynamics/mosaic/run_small_signal.py
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))

import VeraGridEngine.api as gce
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver, PowerFlowOptions
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_driver import SmallSignalStabilityRmsDriver
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_options import RmsSmallSignalStabilityOptions
from VeraGridEngine.IO.file_open import FileOpenOptions
from VeraGridEngine.enumerations import (
    DynamicSimulationMode,
    FileType,
)


GRID_PATH = Path(__file__).with_name("GB Reduced Model_2026_07_09 (1).dgs")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modes", type=int, default=20, help="Number of sparse modes (default: 20; 0 means all modes)")
    parser.add_argument("--load-p-scale", type=float, default=1.0,
                        help="Diagnostic multiplier for active load P; Q stays unchanged (default: 1.0)")
    args = parser.parse_args()
    if args.modes < 0:
        parser.error("--modes must be nonnegative")
    if not 0.0 < args.load_p_scale <= 1.0:
        parser.error("--load-p-scale must be in (0, 1]")

    print(f"Loading {GRID_PATH}", flush=True)
    grid = gce.open_file(
        str(GRID_PATH),
        options=FileOpenOptions(
            file_type=FileType.DGS,
            crash_on_errors=False,
            dgs_use_vsc_for_injections=False,
            dgs_use_dynamic_information=True,
            dgs_dynamic_simulation_mode=DynamicSimulationMode.RMS,
        ),
    )
    print(f"Grid: {len(grid.buses)} buses, {len(grid.generators)} generators, "
          f"{len(grid.static_generators)} static generators, {len(grid.vsc_devices)} VSCs", flush=True)
    dynamic_devices = [
        device
        for collection in (
            grid.generators,
            grid.static_generators,
            grid.vsc_devices,
            grid.controllable_shunts,
        )
        for device in collection
        if not device.rms_model.empty()
    ]
    dynamic_state_count = sum(
        len(block.state_vars)
        for device in dynamic_devices
        for block in device.rms_model.get_all_blocks()
    )
    print(
        f"RMS assignments: {len(dynamic_devices)} devices, "
        f"{dynamic_state_count} differential states",
        flush=True,
    )
    if args.load_p_scale != 1.0:
        active_loads = [load for load in grid.loads if load.active]
        for load in active_loads:
            load.P *= args.load_p_scale
        print(f"Diagnostic case: multiplied P of {len(active_loads)} active loads by "
              f"{args.load_p_scale:g}; Q unchanged", flush=True)

    # Match the power-flow settings stored in this scenario's gui_config.json.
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
        failed = [
            (index, report.error(), report.iterations())
            for index, report in enumerate(power_flow.results.convergence_reports)
            if not report.converged()
        ]
        print(f"Power flow failed in {len(failed)} islands; worst reports:", flush=True)
        for index, error, iterations in sorted(failed, key=lambda row: row[1], reverse=True)[:10]:
            print(f"  island {index}: error={error:.6g} p.u., iterations={iterations}", flush=True)
            report = power_flow.results.convergence_reports[index]
            for method, converged, method_error, method_iterations in zip(
                    report.methods_, report.converged_, report.error_, report.iterations_):
                print(f"    {method}: converged={converged}, error={method_error:.6g} p.u., "
                      f"iterations={method_iterations}", flush=True)
        raise RuntimeError("Power flow did not converge; small-signal analysis needs a valid operating point")
    print("Power flow converged; building RMS small-signal problem", flush=True)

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

    print(f"Computed {eigenvalues.size} modes (real [1/s], imaginary [rad/s]):")
    for index, value in enumerate(eigenvalues, start=1):
        print(f"{index:4d}  {value.real:+.8g}  {value.imag:+.8g}")
    growth_tolerance = 1.0e-8
    unstable = np.count_nonzero(
        np.isfinite(eigenvalues.real)
        & (eigenvalues.real > growth_tolerance)
    )
    print(
        f"Modes with real part above {growth_tolerance:g} 1/s: {unstable}"
    )


if __name__ == "__main__":
    main()
