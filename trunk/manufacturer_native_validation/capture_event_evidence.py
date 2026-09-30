"""Capture retained EMT event evidence for manufacturer-native contracts."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Tuple

import numpy as np

from VeraGridEngine.enumerations import NativeModelInterface
from tests.MANUFACTURER_NATIVE.test_emt_event_end_to_end import (
    NativeEventValidationResult,
    run_native_contract_event_case,
)


def capture_event_evidence(output_root: Path, replace_existing: bool) -> None:
    """Execute qualified cases and retain plot-ready numerical evidence.

    :param output_root: Internal validation directory receiving evidence.
    :param replace_existing: Explicit authorization to replace retained files.
    :return: None.
    """
    cases: Tuple[
        Tuple[str, str, NativeModelInterface, Tuple[str, ...]], ...
    ] = (
        (
            "IEEE/CIGRE 1.1",
            "linux_x64_v11",
            NativeModelInterface.IEEE_CIGRE_V1_1,
            ("QUALIFIED", "CONTROL_RESPONSE"),
        ),
        (
            "IEEE/CIGRE 1.0",
            "windows_x64_v10",
            NativeModelInterface.IEEE_CIGRE_V1_0,
            ("CONTROL_RESPONSE",),
        ),
        (
            "IEC ESE",
            "windows_x64_iec_ese",
            NativeModelInterface.IEC_ESE,
            ("CONTROL_RESPONSE",),
        ),
    )
    evidence_directory: Path = output_root / "evidence"
    evidence_directory.mkdir(parents=True, exist_ok=True)
    csv_path: Path = evidence_directory / "event_trajectories.csv"
    manifest_path: Path = evidence_directory / "manifest.json"
    existing_evidence: bool = csv_path.exists() or manifest_path.exists()
    if existing_evidence and not replace_existing:
        raise FileExistsError(
            "Retained evidence exists; pass --replace to regenerate it explicitly"
        )
    else:
        pass
    summaries: dict[str, dict[str, object]] = dict()

    with TemporaryDirectory(prefix="veragrid-native-event-") as temporary_name:
        temporary_root: Path = Path(temporary_name)
        with csv_path.open("w", encoding="utf-8", newline="") as csv_stream:
            writer: csv.writer = csv.writer(csv_stream)
            writer.writerow((
                "contract",
                "time_s",
                "event_time_s",
                "response_time_constant_s",
                "voltage_reference_pu",
                "terminal_voltage_pu",
                "oracle_voltage_pu",
            ))

            case_index: int
            case: Tuple[str, str, NativeModelInterface, Tuple[str, ...]]
            for case_index, case in enumerate(cases):
                contract: str
                fixture_directory: str
                native_interface: NativeModelInterface
                defines: Tuple[str, ...]
                contract, fixture_directory, native_interface, defines = case
                case_root: Path = temporary_root / str(case_index)
                case_root.mkdir(parents=True, exist_ok=False)

                qualification: NativeEventValidationResult = run_native_contract_event_case(
                    tmp_path=case_root,
                    fixture_directory=fixture_directory,
                    native_interface=native_interface,
                    defines=defines,
                    solver_step_ratio=2.0,
                    response_time_constant_ratio=0.0,
                    initial_state=0.95,
                    simulation_duration_ratio=2.0,
                )
                if not qualification.well_initialized or not qualification.converged:
                    raise RuntimeError("Qualification run did not initialize and converge")
                else:
                    pass
                if not np.all(np.isfinite(qualification.states)) or not np.all(np.isfinite(qualification.derivatives)):
                    raise RuntimeError("Qualification run produced non-finite values")
                else:
                    pass
                if not np.isclose(qualification.states[-1, 0], 1.05):
                    raise RuntimeError("Qualification final state differs from the fixture")
                else:
                    pass
                if qualification.aligned_substeps != 1.0:
                    raise RuntimeError("Qualification did not force one aligned substep")
                else:
                    pass
                trajectory: NativeEventValidationResult = run_native_contract_event_case(
                    tmp_path=case_root,
                    fixture_directory=fixture_directory,
                    native_interface=native_interface,
                    defines=defines,
                    solver_step_ratio=0.25,
                    response_time_constant_ratio=4.0,
                    initial_state=0.95,
                    simulation_duration_ratio=12.0,
                )
                if not trajectory.well_initialized or not trajectory.converged:
                    raise RuntimeError("Evidence trajectory did not initialize and converge")
                else:
                    pass
                if not np.all(np.isfinite(trajectory.states)) or not np.all(np.isfinite(trajectory.derivatives)):
                    raise RuntimeError("Evidence trajectory produced non-finite values")
                else:
                    pass
                if trajectory.response_time_constant <= 0.0:
                    raise RuntimeError("Evidence trajectory lacks a positive time constant")
                else:
                    pass

                voltage_reference: np.ndarray = np.where(
                    trajectory.times <= trajectory.event_time,
                    0.95,
                    1.05,
                )
                oracle_voltage: np.ndarray = np.full(
                    trajectory.times.size,
                    0.95,
                    dtype=np.float64,
                )
                oracle_index: int
                for oracle_index in range(1, trajectory.times.size):
                    time_step: float = float(
                        trajectory.times[oracle_index]
                        - trajectory.times[oracle_index - 1]
                    )
                    step_ratio: float = (
                        time_step / trajectory.response_time_constant
                    )
                    oracle_voltage[oracle_index] = (
                        oracle_voltage[oracle_index - 1]
                        + step_ratio * voltage_reference[oracle_index]
                    ) / (1.0 + step_ratio)
                maximum_error: float = float(np.max(np.abs(
                    trajectory.states[:, 0] - oracle_voltage
                )))
                if maximum_error > 1.0e-10:
                    raise RuntimeError(
                        "Terminal-voltage trajectory differs from the independent oracle"
                    )
                else:
                    pass
                if not np.all(np.diff(trajectory.states[:, 0]) >= -1.0e-12):
                    raise RuntimeError("Terminal-voltage response is not monotonic")
                else:
                    pass
                if float(trajectory.states[-1, 0]) <= 1.04:
                    raise RuntimeError("Terminal-voltage response did not approach its reference")
                else:
                    pass

                sample_index: int
                for sample_index in range(trajectory.times.size):
                    time_value: float = float(trajectory.times[sample_index])
                    writer.writerow((
                        contract,
                        format(time_value, ".17g"),
                        format(trajectory.event_time, ".17g"),
                        format(trajectory.response_time_constant, ".17g"),
                        format(float(voltage_reference[sample_index]), ".17g"),
                        format(float(trajectory.states[sample_index, 0]), ".17g"),
                        format(float(oracle_voltage[sample_index]), ".17g"),
                    ))

                summaries[contract] = {
                    "native_interface": str(native_interface.value),
                    "fixture_directory": fixture_directory,
                    "sample_time_s": trajectory.sample_time,
                    "event_time_s": trajectory.event_time,
                    "response_time_constant_s": trajectory.response_time_constant,
                    "reference_before_event_pu": 0.95,
                    "reference_after_event_pu": 1.05,
                    "terminal_voltage_final_pu": float(trajectory.states[-1, 0]),
                    "maximum_oracle_error_pu": maximum_error,
                    "qualification_aligned_substeps": qualification.aligned_substeps,
                    "point_count": int(trajectory.times.size),
                    "status": "PASS",
                }

    test_path: Path = Path(__file__).resolve().parents[2] / "src" / "tests" / "MANUFACTURER_NATIVE" / "test_emt_event_end_to_end.py"
    fixture_root: Path = test_path.parent / "fixtures"
    source_hashes: dict[str, str] = dict()
    contract_name: str
    fixture_name: str
    interface: NativeModelInterface
    definitions: Tuple[str, ...]
    for contract_name, fixture_name, interface, definitions in cases:
        unused_values: Tuple[NativeModelInterface, Tuple[str, ...]] = (
            interface,
            definitions,
        )
        if len(unused_values) == 0:
            raise RuntimeError("Unreachable case provenance guard")
        else:
            fixture_path: Path = fixture_root / fixture_name / "fixture.c"
            source_hashes[fixture_name + "/fixture.c"] = hashlib.sha256(
                fixture_path.read_bytes()
            ).hexdigest()

    manifest: dict[str, object] = {
        "schema_version": 1,
        "status": "PASS",
        "scope": "manufacturer-native isolated runtime to first-order EMT terminal-voltage response",
        "contracts": summaries,
        "artifacts": {
            "event_trajectories.csv": hashlib.sha256(
                csv_path.read_bytes()
            ).hexdigest(),
            "test_emt_event_end_to_end.py": hashlib.sha256(
                test_path.read_bytes()
            ).hexdigest(),
        },
        "fixture_source_sha256": source_hashes,
    }
    with manifest_path.open("w", encoding="utf-8", newline="\n") as manifest_stream:
        json.dump(manifest, manifest_stream, indent=2, sort_keys=True)
        manifest_stream.write("\n")


if __name__ == "__main__":
    parser: argparse.ArgumentParser = argparse.ArgumentParser()
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Explicitly replace existing retained CSV/JSON evidence.",
    )
    arguments: argparse.Namespace = parser.parse_args()
    capture_event_evidence(
        Path(__file__).resolve().parent,
        replace_existing=bool(arguments.replace),
    )
