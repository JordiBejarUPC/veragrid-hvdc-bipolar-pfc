"""Capture retained evidence from the pinned OpenIPSL real-code controller."""

from __future__ import annotations

import argparse
import csv
from enum import Enum
import hashlib
import json
import math
from pathlib import Path
import subprocess
from typing import Tuple

from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Dynamic.manufacturer_native_model import (
    ManufacturerNativeBinarySource,
    ManufacturerNativeBinaryVariant,
)
from VeraGridEngine.enumerations import (
    IeeeCigreDllPlatform,
    NativeModelInterface,
)
from VeraGridEngine.IO.manufacturer_native.inspection import (
    _mode_for_qualification,
    _qualification_overrides,
    inspect_manufacturer_native,
)
from VeraGridEngine.IO.manufacturer_native.runtime_host import (
    ManufacturerNativeWorkerHost,
    prepare_manufacturer_native_worker_host,
)
from VeraGridEngine.IO.native_runtime import NativeWorkerLimits


class BenchmarkEvent(Enum):
    """Supported deterministic events in the retained benchmark."""

    ACTIVE_POWER_RAMP = "active_power_ramp"
    FREQUENCY_STEP = "frequency_step"
    THREE_PHASE_FAULT = "three_phase_fault"
    VOLTAGE_SAG = "voltage_sag"


class OpenIpslBenchmarkCase:
    """Immutable-shape inputs for one retained OpenIPSL benchmark run."""

    __slots__ = (
        "upstream_root",
        "upstream_source",
        "derivative_source",
        "binary_path",
        "output_root",
        "replace_existing",
    )

    def __init__(
            self,
            upstream_root: Path,
            upstream_source: Path,
            derivative_source: Path,
            binary_path: Path,
            output_root: Path,
            replace_existing: bool,
    ) -> None:
        """Create one explicit benchmark description.

        :param upstream_root: Pinned OpenIPSL Git checkout.
        :param upstream_source: Original ``GFM_GFL_IBR.c`` file.
        :param derivative_source: Source with the exact compatibility patch.
        :param binary_path: Windows x64 DLL compiled from the derivative.
        :param output_root: Internal evidence-package directory.
        :param replace_existing: Whether retained evidence may be replaced.
        :return: None.
        """
        self.upstream_root: Path = upstream_root
        self.upstream_source: Path = upstream_source
        self.derivative_source: Path = derivative_source
        self.binary_path: Path = binary_path
        self.output_root: Path = output_root
        self.replace_existing: bool = replace_existing


def sha256_file(path: Path) -> str:
    """Calculate the SHA-256 identity of one file without loading it at once.

    :param path: File whose exact bytes must be identified.
    :return: Lower-case hexadecimal SHA-256 digest.
    """
    digest: hashlib._Hash = hashlib.sha256()
    with path.open("rb") as stream:
        chunk: bytes = stream.read(1024 * 1024)
        while len(chunk) > 0:
            digest.update(chunk)
            chunk = stream.read(1024 * 1024)
    return digest.hexdigest()


def verify_upstream_identity(upstream_root: Path, upstream_source: Path) -> None:
    """Require the reviewed OpenIPSL commit and source bytes.

    :param upstream_root: Git checkout expected at the pinned revision.
    :param upstream_source: Public controller source inside that checkout.
    :return: None.
    """
    expected_commit: str = "3c15968f248b155a2fb4e9a47727980816967aa4"
    expected_source_sha256: str = (
        "39ed9abb87004d983856bf844e20cab75a5506c14b4f7ec5a0c293804080ee61"
    )
    completed: subprocess.CompletedProcess[str] = subprocess.run(
        ("git", "-C", str(upstream_root), "rev-parse", "HEAD"),
        check=False,
        capture_output=True,
        text=True,
        shell=False,
    )
    observed_commit: str = completed.stdout.strip()
    if completed.returncode != 0 or observed_commit != expected_commit:
        raise RuntimeError("OpenIPSL checkout does not match the pinned commit")
    else:
        pass
    observed_source_sha256: str = sha256_file(upstream_source)
    if observed_source_sha256 != expected_source_sha256:
        raise RuntimeError("OpenIPSL GFM/GFL source does not match the pinned bytes")
    else:
        pass


def verify_compatibility_patch(
        upstream_source: Path,
        derivative_source: Path,
) -> None:
    """Require that the derivative contains exactly three semantic changes.

    :param upstream_source: Reviewed upstream source.
    :param derivative_source: Candidate compatibility derivative.
    :return: None.
    """
    upstream_text: str = upstream_source.read_text(encoding="utf-8-sig")
    expected_text: str = upstream_text
    sample_line: str = (
        "    .FixedStepBaseSampleTime = 0.00001,"
        "                                 // Time Step sampling time (sec)"
    )
    sample_replacement: str = (
        sample_line
        + "\n    .EMT_RMS_Mode = 1,"
        + "                                                  // EMT-only execution mode"
    )
    if expected_text.count(sample_line) != 1:
        raise RuntimeError("Pinned source lacks the unique EMT-mode insertion point")
    else:
        expected_text = expected_text.replace(sample_line, sample_replacement)

    check_marker: str = (
        "// ----------------------------------------------------------------\n"
        "__declspec(dllexport) int32_T __cdecl Model_CheckParameters"
    )
    compatibility_exports: str = (
        "// ----------------------------------------------------------------\n"
        "__declspec(dllexport) int32_T __cdecl Model_FirstCall("
        "IEEE_Cigre_DLLInterface_Instance* instance) {\n"
        "    /* No model-specific allocation or setup is required before initialization. */\n"
        "    if (instance == NULL) {\n"
        "        return IEEE_Cigre_DLLInterface_Return_Error;\n"
        "    }\n"
        "    else {\n"
        "        return IEEE_Cigre_DLLInterface_Return_OK;\n"
        "    }\n"
        "};\n\n"
        "// ----------------------------------------------------------------\n"
        "__declspec(dllexport) int32_T __cdecl Model_Iterate("
        "IEEE_Cigre_DLLInterface_Instance* instance) {\n"
        "    /* This EMT-only model has no RMS iterative update. */\n"
        "    if (instance == NULL) {\n"
        "        return IEEE_Cigre_DLLInterface_Return_Error;\n"
        "    }\n"
        "    else {\n"
        "        return IEEE_Cigre_DLLInterface_Return_OK;\n"
        "    }\n"
        "};\n\n"
        + check_marker
    )
    if expected_text.count(check_marker) != 1:
        raise RuntimeError("Pinned source lacks the unique lifecycle insertion point")
    else:
        expected_text = expected_text.replace(check_marker, compatibility_exports)
    derivative_text: str = derivative_source.read_text(encoding="utf-8-sig")
    if derivative_text != expected_text:
        raise RuntimeError("Compatibility derivative contains an unauthorized change")
    else:
        pass


def run_benchmark(case: OpenIpslBenchmarkCase) -> None:
    """Qualify the binary and retain four deterministic event trajectories.

    :param case: Explicit source, binary, output, and replacement configuration.
    :return: None.
    """
    verify_upstream_identity(case.upstream_root, case.upstream_source)
    verify_compatibility_patch(case.upstream_source, case.derivative_source)
    evidence_directory: Path = case.output_root / "evidence"
    evidence_directory.mkdir(parents=True, exist_ok=True)
    csv_path: Path = evidence_directory / "openipsl_gfm_gfl_events.csv"
    manifest_path: Path = evidence_directory / "openipsl_gfm_gfl_events.manifest.json"
    evidence_exists: bool = csv_path.exists() or manifest_path.exists()
    if evidence_exists and not case.replace_existing:
        raise FileExistsError("Retained evidence exists; pass --replace explicitly")
    else:
        pass

    inspection = inspect_manufacturer_native(
        source_path=case.binary_path,
        platform=IeeeCigreDllPlatform.WINDOWS_X64,
        native_interface=NativeModelInterface.IEEE_CIGRE_V1_1,
        vendor_declares_no_late_loading=True,
        vendor_declares_instance_isolation=True,
    )
    if inspection.model_info.model_name != "GFM-GFL-IBR-PWM-Model":
        raise RuntimeError("Qualified binary exposes an unexpected model")
    else:
        pass
    if inspection.model_info.fixed_step_base_sample_time != 1.0e-5:
        raise RuntimeError("Qualified binary exposes an unexpected sample period")
    else:
        pass
    if inspection.model_info.num_double_states != 36:
        raise RuntimeError("Qualified binary exposes an unexpected state count")
    else:
        pass

    source: ManufacturerNativeBinarySource = ManufacturerNativeBinarySource(
        platform=IeeeCigreDllPlatform.WINDOWS_X64,
        file_path=str(case.binary_path),
    )
    variant: ManufacturerNativeBinaryVariant = ManufacturerNativeBinaryVariant(
        platform=IeeeCigreDllPlatform.WINDOWS_X64,
        extension=".dll",
        content_sha256=inspection.binary_sha256,
        byte_size=inspection.binary_size,
        zip_member=(
            "native_models/manufacturer/by_sha256/"
            + inspection.binary_sha256
            + ".dll"
        ),
        verification_status=inspection.verification_status,
    )
    host: ManufacturerNativeWorkerHost = prepare_manufacturer_native_worker_host(
        source=source,
        variant=variant,
        canonical_model_info=inspection.canonical_model_info,
        limits=NativeWorkerLimits(),
        logger=Logger(),
    )
    events: Tuple[BenchmarkEvent, ...] = (
        BenchmarkEvent.ACTIVE_POWER_RAMP,
        BenchmarkEvent.FREQUENCY_STEP,
        BenchmarkEvent.THREE_PHASE_FAULT,
        BenchmarkEvent.VOLTAGE_SAG,
    )
    sample_time: float = inspection.model_info.fixed_step_base_sample_time
    warmup_time: float = 0.020
    stop_time: float = 0.060
    voltage_peak: float = math.sqrt(2.0 / 3.0) * 6.5
    current_peak: float = math.sqrt(2.0) * 5.0 / (math.sqrt(3.0) * 6.5)
    initial_phase: float = 0.0
    initial_inputs: Tuple[float, ...] = (
        voltage_peak * math.cos(initial_phase),
        voltage_peak * math.cos(initial_phase - 2.0 * math.pi / 3.0),
        voltage_peak * math.cos(initial_phase + 2.0 * math.pi / 3.0),
        current_peak * math.cos(initial_phase),
        current_peak * math.cos(initial_phase - 2.0 * math.pi / 3.0),
        current_peak * math.cos(initial_phase + 2.0 * math.pi / 3.0),
        current_peak * math.cos(initial_phase),
        current_peak * math.cos(initial_phase - 2.0 * math.pi / 3.0),
        current_peak * math.cos(initial_phase + 2.0 * math.pi / 3.0),
        5.0,
        0.0,
        1.0,
    )
    instance_identifiers: Tuple[str, ...] = tuple(
        identifier
        for event in events
        for identifier in (event.value + "-a", event.value + "-b")
    )
    rows: list[Tuple[str | float | int, ...]] = list()
    maximum_replay_difference: float = 0.0
    try:
        initialized = host.initialize_instances(tuple(
            (
                identifier,
                _mode_for_qualification(inspection.model_info),
                initial_inputs,
                _qualification_overrides(inspection.model_info, alternate=False),
            )
            for identifier in instance_identifiers
        ))
        scenario_index: int
        for scenario_index in range(len(events)):
            initial_a: Tuple[int | float, ...] = initialized[2 * scenario_index][1]
            initial_b: Tuple[int | float, ...] = initialized[2 * scenario_index + 1][1]
            initial_difference: float = max(
                abs(float(first) - float(second))
                for first, second in zip(initial_a, initial_b)
            )
            maximum_replay_difference = max(
                maximum_replay_difference,
                initial_difference,
            )

        # Advance all controller states to operating conditions before retention.
        warmup_step_count: int = int(round(warmup_time / sample_time))
        retained_step_count: int = int(round(stop_time / sample_time))
        simulation_step_count: int = warmup_step_count + retained_step_count
        placeholder_inputs: Tuple[float, ...] = (
            0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
            0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
        )
        simulation_step_index: int
        for simulation_step_index in range(1, simulation_step_count + 1):
            simulation_time: float = simulation_step_index * sample_time
            event_time: float = simulation_time - warmup_time
            sampled_event_inputs: list[
                Tuple[float, float, float, float, Tuple[float, ...]]
            ] = [
                (0.0, 0.0, 0.0, 0.0, placeholder_inputs)
                for scenario_index in range(len(events))
            ]
            for scenario_index in range(len(events)):
                event: BenchmarkEvent = events[scenario_index]
                voltage_magnitude: float = 1.0
                grid_frequency: float = 60.0
                active_power_reference: float = 5.0
                electrical_power_input: float = 5.0
                if event == BenchmarkEvent.VOLTAGE_SAG:
                    if 0.020 <= event_time < 0.040:
                        voltage_magnitude = 0.8
                    else:
                        voltage_magnitude = 1.0
                elif event == BenchmarkEvent.FREQUENCY_STEP:
                    if event_time < 0.020:
                        grid_frequency = 60.0
                    else:
                        grid_frequency = 59.0
                elif event == BenchmarkEvent.ACTIVE_POWER_RAMP:
                    if event_time < 0.020:
                        electrical_power_input = 5.0
                    elif event_time < 0.040:
                        electrical_power_input = (
                            5.0 + 100.0 * (event_time - 0.020)
                        )
                    else:
                        electrical_power_input = 7.0
                elif event == BenchmarkEvent.THREE_PHASE_FAULT:
                    if 0.020 <= event_time < 0.030:
                        voltage_magnitude = 0.1
                    else:
                        voltage_magnitude = 1.0
                else:
                    raise RuntimeError("Unsupported benchmark event")

                # Keep electrical phase continuous across warmup and events.
                if event == BenchmarkEvent.FREQUENCY_STEP and event_time >= 0.020:
                    event_start_time: float = (
                        simulation_time - (event_time - 0.020)
                    )
                    phase_angle: float = 2.0 * math.pi * (
                        60.0 * event_start_time
                        + 59.0 * (event_time - 0.020)
                    )
                else:
                    phase_angle = 2.0 * math.pi * 60.0 * simulation_time
                voltage_a: float = (
                    voltage_magnitude * voltage_peak * math.cos(phase_angle)
                )
                voltage_b: float = voltage_magnitude * voltage_peak * math.cos(
                    phase_angle - 2.0 * math.pi / 3.0
                )
                voltage_c: float = voltage_magnitude * voltage_peak * math.cos(
                    phase_angle + 2.0 * math.pi / 3.0
                )
                current_scale: float = electrical_power_input / 5.0
                current_a: float = (
                    current_scale * current_peak * math.cos(phase_angle)
                )
                current_b: float = current_scale * current_peak * math.cos(
                    phase_angle - 2.0 * math.pi / 3.0
                )
                current_c: float = current_scale * current_peak * math.cos(
                    phase_angle + 2.0 * math.pi / 3.0
                )
                sample_inputs: Tuple[float, ...] = (
                    voltage_a,
                    voltage_b,
                    voltage_c,
                    current_a,
                    current_b,
                    current_c,
                    current_a,
                    current_b,
                    current_c,
                    active_power_reference,
                    0.0,
                    1.0,
                )
                sampled_event_inputs[scenario_index] = (
                    voltage_magnitude,
                    grid_frequency,
                    active_power_reference,
                    electrical_power_input,
                    sample_inputs,
                )

            sampled = host.sample_batch(
                sample_time=simulation_time,
                samples=tuple(
                    (
                        instance_identifiers[instance_index],
                        sampled_event_inputs[instance_index // 2][4],
                    )
                    for instance_index in range(len(instance_identifiers))
                ),
            )
            for scenario_index in range(len(events)):
                output_a: Tuple[int | float, ...] = sampled[2 * scenario_index][1]
                output_b: Tuple[int | float, ...] = sampled[2 * scenario_index + 1][1]
                replay_difference: float = max(
                    abs(float(first) - float(second))
                    for first, second in zip(output_a, output_b)
                )
                maximum_replay_difference = max(
                    maximum_replay_difference,
                    replay_difference,
                )
                if event_time >= 0.0:
                    excitation = sampled_event_inputs[scenario_index]
                    rows.append((
                        events[scenario_index].value,
                        event_time,
                        excitation[0],
                        excitation[1],
                        excitation[2],
                        excitation[3],
                        *output_a,
                    ))
                else:
                    pass
    finally:
        host.close()

    if maximum_replay_difference != 0.0:
        raise RuntimeError("Two isolated replay instances produced different outputs")
    else:
        pass
    row: Tuple[str | float | int, ...]
    for row in rows:
        if not all(math.isfinite(float(value)) for value in row[1:]):
            raise RuntimeError("OpenIPSL trajectory contains a non-finite value")
        else:
            pass

    expected_scenario_count: int = int(round(stop_time / sample_time)) + 1
    event: BenchmarkEvent
    for event in events:
        scenario_rows: Tuple[Tuple[str | float | int, ...], ...] = tuple(
            row for row in rows if row[0] == event.value
        )
        if len(scenario_rows) != expected_scenario_count:
            raise RuntimeError("OpenIPSL scenario has an unexpected sample count")
        else:
            pass
        post_event_rows: Tuple[Tuple[str | float | int, ...], ...] = tuple(
            row for row in scenario_rows if float(row[1]) >= 0.020
        )
        if event == BenchmarkEvent.VOLTAGE_SAG:
            applied_values: Tuple[float, ...] = tuple(
                float(row[2]) for row in scenario_rows
            )
            response_values: Tuple[float, ...] = tuple(
                float(row[13]) for row in post_event_rows
            )
            minimum_applied_span: float = 0.15
            minimum_response_span: float = 0.15
        elif event == BenchmarkEvent.FREQUENCY_STEP:
            applied_values = tuple(float(row[3]) for row in scenario_rows)
            response_values = tuple(float(row[13]) for row in post_event_rows)
            minimum_applied_span = 0.90
            minimum_response_span = 0.02
        elif event == BenchmarkEvent.ACTIVE_POWER_RAMP:
            applied_values = tuple(float(row[5]) for row in scenario_rows)
            response_values = tuple(float(row[15]) for row in post_event_rows)
            minimum_applied_span = 1.90
            minimum_response_span = 0.20
        elif event == BenchmarkEvent.THREE_PHASE_FAULT:
            applied_values = tuple(float(row[2]) for row in scenario_rows)
            response_values = tuple(float(row[13]) for row in post_event_rows)
            minimum_applied_span = 0.80
            minimum_response_span = 0.70
        else:
            raise RuntimeError("Unsupported benchmark event")
        observed_applied_span: float = max(applied_values) - min(applied_values)
        observed_response_span: float = max(response_values) - min(response_values)
        print(
            event.value
            + ": applied_span="
            + format(observed_applied_span, ".9g")
            + ", response_span="
            + format(observed_response_span, ".9g")
        )
        if observed_applied_span <= minimum_applied_span:
            raise RuntimeError(event.value + " excitation was not applied")
        else:
            pass
        if observed_response_span <= minimum_response_span:
            raise RuntimeError(event.value + " response is not dynamically observable")
        else:
            pass

    headings: Tuple[str, ...] = (
        "scenario",
        "time_s",
        "grid_voltage_magnitude_pu",
        "grid_frequency_Hz",
        "active_power_reference_MW",
        "electrical_power_input_MW",
        "Ea_kV",
        "Eb_kV",
        "Ec_kV",
        "Idref_pu",
        "Id_pu",
        "Iqref_pu",
        "Iq_pu",
        "Vd_pu",
        "Vq_pu",
        "Freq_pll_Hz",
        "Pout_MW",
        "Qout_Mvar",
    )
    with csv_path.open("w", encoding="utf-8", newline="") as csv_stream:
        writer: csv.writer = csv.writer(csv_stream, lineterminator="\n")
        writer.writerow(headings)
        writer.writerows(rows)
    manifest: dict[str, object] = {
        "schema_version": 1,
        "status": "PASS",
        "scope": "pinned OpenIPSL PR 362 GFM/GFL controller on Windows x64",
        "upstream_commit": "3c15968f248b155a2fb4e9a47727980816967aa4",
        "upstream_source_sha256": sha256_file(case.upstream_source),
        "derivative_source_sha256": sha256_file(case.derivative_source),
        "derivative_binary_sha256": sha256_file(case.binary_path),
        "verification_status": inspection.verification_status.value,
        "native_interface": "IEEE/CIGRE 1.1",
        "sample_time_s": sample_time,
        "unretained_preconditioning_time_s": warmup_time,
        "sample_count_per_scenario": expected_scenario_count,
        "total_sample_count": len(rows),
        "scenarios": {
            BenchmarkEvent.VOLTAGE_SAG.value: {
                "kind": "balanced_three_phase_voltage_sag",
                "start_s": 0.020,
                "end_s": 0.040,
                "before_pu": 1.0,
                "during_pu": 0.8,
                "after_pu": 1.0,
            },
            BenchmarkEvent.FREQUENCY_STEP.value: {
                "kind": "balanced_source_frequency_step",
                "start_s": 0.020,
                "before_Hz": 60.0,
                "after_Hz": 59.0,
            },
            BenchmarkEvent.ACTIVE_POWER_RAMP.value: {
                "kind": "measured_active_power_ramp",
                "start_s": 0.020,
                "end_s": 0.040,
                "reference_MW": 5.0,
                "before_MW": 5.0,
                "after_MW": 7.0,
            },
            BenchmarkEvent.THREE_PHASE_FAULT.value: {
                "kind": "balanced_three_phase_voltage_fault",
                "start_s": 0.020,
                "end_s": 0.030,
                "before_pu": 1.0,
                "during_pu": 0.1,
                "after_pu": 1.0,
            },
        },
        "maximum_exact_replay_difference": maximum_replay_difference,
        "cross_tool_reference_status": "UNKNOWN",
        "artifacts": {
            csv_path.name: sha256_file(csv_path),
        },
    }
    with manifest_path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write("\n")

def main() -> None:
    """Parse explicit paths and execute the retained benchmark.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser()
    parser.add_argument("--upstream-root", required=True, type=Path)
    parser.add_argument("--upstream-source", required=True, type=Path)
    parser.add_argument("--derivative-source", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--replace", action="store_true")
    arguments: argparse.Namespace = parser.parse_args()
    run_benchmark(OpenIpslBenchmarkCase(
        upstream_root=arguments.upstream_root.resolve(),
        upstream_source=arguments.upstream_source.resolve(),
        derivative_source=arguments.derivative_source.resolve(),
        binary_path=arguments.binary.resolve(),
        output_root=Path(__file__).resolve().parent,
        replace_existing=bool(arguments.replace),
    ))


if __name__ == "__main__":
    main()
