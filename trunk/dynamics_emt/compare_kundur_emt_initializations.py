# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Compare every EMT initialization method on ``emt_kundur.py``.

The Kundur model is run in a fresh Python process for each method so compiled
solver state and module-level model objects cannot leak between experiments.
The simulation is intentionally short: its purpose is to verify initialization
and the first few EMT steps, not to reproduce the full Kundur trajectory.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np


METHODS = ("Explicit", "ConsistentNewton", "PseudoTransient", "Auto")
SCRIPT = Path(__file__).with_name("emt_kundur.py")


@dataclass
class RunResult:
    """Machine-readable outcome of one initialization experiment."""

    requested: str
    used: str | None = None
    status: str | None = None
    initial_residual_inf: float | None = None
    final_residual_inf: float | None = None
    newton_iterations: int | None = None
    well_initialized: bool | None = None
    converged: bool | None = None
    return_code: int | None = None
    log_file: str | None = None
    error: str | None = None
    snapshot_file: str | None = None

    @property
    def passed(self) -> bool:
        """True only when initialization and the short simulation both pass."""
        return (
            self.return_code == 0
            and self.status == "RESOLVED"
            and self.well_initialized is True
            and self.converged is True
        )


def _match(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text, flags=re.MULTILINE)
    return match.group(1).strip() if match else None


def _parse_bool(value: str | None) -> bool | None:
    if value is None:
        return None
    return value == "True"


def _parse_result(method: str, output: str, return_code: int, log_file: Path) -> RunResult:
    """Extract the stable, human-readable diagnostics emitted by the base script."""
    initial_residual = _match(output, r"^\s*initial residual inf:\s*([^\s]+)")
    final_residual = _match(output, r"^\s*final residual inf:\s*([^\s]+)")
    iterations = _match(output, r"^\s*Newton iterations:\s*(\d+)")
    status = _match(output, r"^\s*status:\s*(?:EmtInitializationStatus\.)?(\w+)")
    result = RunResult(
        requested=method,
        used=_match(output, r"^\s*used:\s*(.+)$"),
        status=status,
        initial_residual_inf=float(initial_residual) if initial_residual else None,
        final_residual_inf=float(final_residual) if final_residual else None,
        newton_iterations=int(iterations) if iterations else None,
        well_initialized=_parse_bool(_match(output, r"^\s*well_initialized:\s*(True|False)")),
        converged=_parse_bool(_match(output, r"^\s*converged:\s*(True|False)")),
        return_code=return_code,
        log_file=str(log_file.resolve()),
    )
    if return_code != 0:
        lines = [line.strip() for line in output.splitlines() if line.strip()]
        result.error = lines[-1] if lines else "Process exited without output"
    return result


def run_method(method: str, simulation_time: float, log_dir: Path) -> RunResult:
    """Run one method with the same model, timestep, tolerance, and solver."""
    log_file = log_dir / f"kundur_initialization_{method}.log"
    snapshot_file = log_dir / f"kundur_initialization_{method}.npz"
    environment = os.environ.copy()
    environment.update({
        "VERAGRID_KUNDUR_EMT_INITIALIZATION_METHOD": method,
        "VERAGRID_KUNDUR_EMT_SIMULATION_TIME": str(simulation_time),
        "VERAGRID_KUNDUR_EMT_PLOTS": "0",
        "VERAGRID_KUNDUR_EMT_SHOW_PLOTS": "0",
        "VERAGRID_KUNDUR_EMT_VERBOSE": "0",
        "VERAGRID_KUNDUR_EMT_INITIAL_SNAPSHOT": str(snapshot_file.resolve()),
        # Keep the experiment self-contained and usable in read-only-home CI.
        "VERAGRID_EMT_INIT_CACHE_DIR": str((log_dir / "initialization_cache").resolve()),
    })
    completed = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=SCRIPT.parents[2],
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    log_file.write_text(completed.stdout, encoding="utf-8")
    result = _parse_result(method, completed.stdout, completed.returncode, log_file)
    if snapshot_file.exists():
        result.snapshot_file = str(snapshot_file.resolve())
    return result


def _number(value: float | None) -> str:
    return "-" if value is None else f"{value:.3e}"


def print_summary(results: list[RunResult]) -> None:
    """Print a fixed-width comparison suitable for terminal use and CI logs."""
    print("\nKundur EMT initialization comparison")
    print(
        f"{'requested':<18} {'used':<20} {'status':<12} "
        f"{'residual(initial -> final)':<30} {'solver':<11} verdict"
    )
    print("-" * 112)
    for result in results:
        residuals = f"{_number(result.initial_residual_inf)} -> {_number(result.final_residual_inf)}"
        solver = f"{result.well_initialized}/{result.converged}"
        print(
            f"{result.requested:<18} {(result.used or '-'):<20} {(result.status or '-'):<12} "
            f"{residuals:<30} {solver:<11} {'PASS' if result.passed else 'FAIL'}"
        )
        if result.error:
            print(f"  error: {result.error}")
            print(f"  log:   {result.log_file}")


def print_initial_point_comparison(results: list[RunResult]) -> None:
    """Compare every saved initial vector without rounding away small corrections."""
    available = [result for result in results if result.snapshot_file is not None]
    print("\nExact initial-point comparison")
    print(f"{'pair':<39} {'vector':<15} {'max |difference|':>18} {'changed entries':>17}")
    print("-" * 94)
    for left_index, left in enumerate(available):
        with np.load(left.snapshot_file) as left_data:
            left_vectors = {key: left_data[key].copy() for key in left_data.files}
        for right in available[left_index + 1:]:
            with np.load(right.snapshot_file) as right_data:
                for vector_name, left_vector in left_vectors.items():
                    right_vector = right_data[vector_name]
                    difference = np.abs(left_vector - right_vector)
                    max_difference = float(np.max(difference)) if difference.size else 0.0
                    changed = int(np.count_nonzero(difference))
                    pair = f"{left.requested} vs {right.requested}"
                    print(
                        f"{pair:<39} {vector_name:<15} "
                        f"{max_difference:18.12e} {changed:17d}"
                    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--simulation-time",
        type=float,
        default=5e-5,
        help="Short post-initialization simulation duration in seconds (default: 5e-5).",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=Path(__file__).with_name("kundur_initialization_logs"),
        help="Directory for complete per-method logs and summary.json.",
    )
    args = parser.parse_args()
    if args.simulation_time <= 0.0:
        parser.error("--simulation-time must be positive")

    args.log_dir.mkdir(parents=True, exist_ok=True)
    results = [run_method(method, args.simulation_time, args.log_dir) for method in METHODS]
    print_summary(results)
    print_initial_point_comparison(results)

    summary_file = args.log_dir / "summary.json"
    summary_file.write_text(
        json.dumps([{**asdict(result), "passed": result.passed} for result in results], indent=2),
        encoding="utf-8",
    )
    print(f"\nJSON summary: {summary_file.resolve()}")
    return 0 if all(result.passed for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
