"""Render scientific figures from retained OpenIPSL real-code evidence."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Tuple, cast

import matplotlib
import numpy as np

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from trunk.manufacturer_native_validation.openipsl_real_code.run_openipsl_real_code import BenchmarkEvent


def load_benchmark_evidence(
        evidence_directory: Path,
) -> Tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
]:
    """Load retained event evidence after checking its declared identity.

    :param evidence_directory: Directory containing CSV and manifest files.
    :return: Scenario, time, applied voltage, applied frequency, active-power
        reference, imposed electrical power, measured active power, d-current
        reference, d-axis voltage, and controller-frequency arrays.
    """
    csv_path: Path = evidence_directory / "openipsl_gfm_gfl_events.csv"
    manifest_path: Path = evidence_directory / "openipsl_gfm_gfl_events.manifest.json"
    with manifest_path.open("r", encoding="utf-8") as manifest_stream:
        manifest_object: object = json.load(manifest_stream)
    if not isinstance(manifest_object, dict):
        raise RuntimeError("OpenIPSL evidence manifest must be an object")
    else:
        manifest: dict[str, object] = cast(dict[str, object], manifest_object)
    if manifest.get("status", None) != "PASS":
        raise RuntimeError("OpenIPSL evidence manifest is not PASS")
    else:
        pass
    if manifest.get("cross_tool_reference_status", None) != "UNKNOWN":
        raise RuntimeError("Unreferenced cross-tool agreement must remain UNKNOWN")
    else:
        pass
    artifacts_object: object | None = manifest.get("artifacts", None)
    if not isinstance(artifacts_object, dict):
        raise RuntimeError("OpenIPSL manifest lacks artifact identities")
    else:
        artifacts: dict[str, object] = cast(dict[str, object], artifacts_object)
    expected_csv_hash: object | None = artifacts.get(csv_path.name, None)
    actual_csv_hash: str = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    if expected_csv_hash != actual_csv_hash:
        raise RuntimeError("OpenIPSL CSV does not match its manifest")
    else:
        pass

    scenarios: list[str] = list()
    times: list[float] = list()
    applied_voltages: list[float] = list()
    applied_frequencies: list[float] = list()
    active_power_references: list[float] = list()
    electrical_power_inputs: list[float] = list()
    active_power_outputs: list[float] = list()
    d_current_references: list[float] = list()
    d_axis_voltages: list[float] = list()
    pll_frequencies: list[float] = list()
    with csv_path.open("r", encoding="utf-8", newline="") as csv_stream:
        reader: csv.DictReader = csv.DictReader(csv_stream)
        row: dict[str, str]
        for row in reader:
            scenarios.append(row["scenario"])
            times.append(float(row["time_s"]))
            applied_voltages.append(float(row["grid_voltage_magnitude_pu"]))
            applied_frequencies.append(float(row["grid_frequency_Hz"]))
            active_power_references.append(
                float(row["active_power_reference_MW"])
            )
            electrical_power_inputs.append(
                float(row["electrical_power_input_MW"])
            )
            active_power_outputs.append(float(row["Pout_MW"]))
            d_current_references.append(float(row["Idref_pu"]))
            d_axis_voltages.append(float(row["Vd_pu"]))
            pll_frequencies.append(float(row["Freq_pll_Hz"]))
    arrays: Tuple[np.ndarray, ...] = (
        np.asarray(scenarios, dtype=np.str_),
        np.asarray(times, dtype=np.float64),
        np.asarray(applied_voltages, dtype=np.float64),
        np.asarray(applied_frequencies, dtype=np.float64),
        np.asarray(active_power_references, dtype=np.float64),
        np.asarray(electrical_power_inputs, dtype=np.float64),
        np.asarray(active_power_outputs, dtype=np.float64),
        np.asarray(d_current_references, dtype=np.float64),
        np.asarray(d_axis_voltages, dtype=np.float64),
        np.asarray(pll_frequencies, dtype=np.float64),
    )
    common_size: int = arrays[0].size
    if common_size != 24004 or not all(
            array.size == common_size for array in arrays
    ):
        raise RuntimeError("OpenIPSL retained evidence has unexpected dimensions")
    else:
        pass
    numeric_arrays: Tuple[np.ndarray, ...] = arrays[1:]
    if not all(bool(np.all(np.isfinite(array))) for array in numeric_arrays):
        raise RuntimeError("OpenIPSL retained evidence contains non-finite values")
    else:
        pass

    expected_scenarios: Tuple[str, ...] = (
        BenchmarkEvent.ACTIVE_POWER_RAMP.value,
        BenchmarkEvent.FREQUENCY_STEP.value,
        BenchmarkEvent.THREE_PHASE_FAULT.value,
        BenchmarkEvent.VOLTAGE_SAG.value,
    )
    scenario_name: str
    for scenario_name in expected_scenarios:
        scenario_mask: np.ndarray = arrays[0] == scenario_name
        scenario_times: np.ndarray = arrays[1][scenario_mask]
        if scenario_times.size != 6001:
            raise RuntimeError("OpenIPSL scenario has an unexpected sample count")
        else:
            pass
        if not bool(np.all(np.diff(scenario_times) > 0.0)):
            raise RuntimeError("OpenIPSL scenario time is not strictly increasing")
        else:
            pass
        if not bool(np.allclose(
                np.diff(scenario_times),
                1.0e-5,
                rtol=0.0,
                atol=1.0e-14,
        )):
            raise RuntimeError("OpenIPSL scenario lattice differs from 10 microseconds")
        else:
            pass
    observed_scenarios: Tuple[str, ...] = tuple(sorted(set(scenarios)))
    if observed_scenarios != expected_scenarios:
        raise RuntimeError("OpenIPSL evidence contains an unexpected scenario")
    else:
        pass
    return arrays


def render_benchmark_figure(
        evidence_directory: Path,
        figure_directory: Path,
        style_path: Path,
        replace_existing: bool,
) -> Tuple[Path, Path]:
    """Render one aligned four-event controller-response figure.

    :param evidence_directory: Directory containing retained numerical evidence.
    :param figure_directory: Directory receiving PNG and SVG outputs.
    :param style_path: Repository-local scoped Matplotlib style.
    :param replace_existing: Whether existing figures may be replaced.
    :return: PNG path followed by SVG path.
    """
    (
        scenarios,
        times,
        applied_voltages,
        applied_frequencies,
        active_power_references,
        electrical_power_inputs,
        active_power_outputs,
        _d_current_references,
        d_axis_voltages,
        controller_frequencies,
    ) = load_benchmark_evidence(evidence_directory)
    figure_directory.mkdir(parents=True, exist_ok=True)
    png_path: Path = figure_directory / "openipsl_gfm_gfl_event_responses.png"
    svg_path: Path = figure_directory / "openipsl_gfm_gfl_event_responses.svg"
    figures_exist: bool = png_path.exists() or svg_path.exists()
    if figures_exist and not replace_existing:
        raise FileExistsError("Retained figures exist; pass --replace explicitly")
    else:
        pass

    sag_mask: np.ndarray = scenarios == BenchmarkEvent.VOLTAGE_SAG.value
    frequency_mask: np.ndarray = scenarios == BenchmarkEvent.FREQUENCY_STEP.value
    power_mask: np.ndarray = scenarios == BenchmarkEvent.ACTIVE_POWER_RAMP.value
    fault_mask: np.ndarray = scenarios == BenchmarkEvent.THREE_PHASE_FAULT.value
    with plt.style.context(str(style_path)):
        figure: Figure
        axes_array: np.ndarray
        figure, axes_array = plt.subplots(
            nrows=4,
            ncols=1,
            figsize=(7.2, 7.6),
            sharex=True,
            constrained_layout=True,
        )
        sag_axis: Axes = axes_array[0]
        frequency_axis: Axes = axes_array[1]
        power_axis: Axes = axes_array[2]
        fault_axis: Axes = axes_array[3]
        voltage_panels: Tuple[
            Tuple[Axes, np.ndarray, str, float], ...
        ] = (
            (
                sag_axis,
                sag_mask,
                "Balanced voltage sag: 1.0 to 0.8 pu",
                40.0,
            ),
            (
                fault_axis,
                fault_mask,
                "Three-phase fault surrogate: 1.0 to 0.1 pu",
                30.0,
            ),
        )
        voltage_axis: Axes
        voltage_mask: np.ndarray
        voltage_title: str
        recovery_millisecond: float
        for (
            voltage_axis,
            voltage_mask,
            voltage_title,
            recovery_millisecond,
        ) in voltage_panels:
            voltage_axis.plot(
                times[voltage_mask] * 1000.0,
                applied_voltages[voltage_mask],
                color="#555555",
                linewidth=1.2,
                linestyle="--",
                label="Applied voltage",
            )
            voltage_axis.plot(
                times[voltage_mask] * 1000.0,
                d_axis_voltages[voltage_mask],
                color="#0072B2",
                linewidth=1.4,
                label="Controller Vd",
            )
            voltage_axis.axvline(
                20.0,
                color="#222222",
                linewidth=0.8,
                linestyle=":",
            )
            voltage_axis.axvline(
                recovery_millisecond,
                color="#222222",
                linewidth=0.8,
                linestyle=":",
            )
            voltage_axis.set_title(voltage_title, loc="left")
            voltage_axis.set_ylabel("Voltage (pu)")
            voltage_axis.legend(frameon=False, loc="best")
        grid_frequency_line: Line2D = frequency_axis.plot(
            times[frequency_mask] * 1000.0,
            applied_frequencies[frequency_mask],
            color="#555555",
            linewidth=1.2,
            linestyle="--",
            label="External grid frequency",
        )[0]
        controller_frequency_line: Line2D = frequency_axis.plot(
            times[frequency_mask] * 1000.0,
            controller_frequencies[frequency_mask],
            color="#009E73",
            linewidth=1.4,
            label="Grid-forming output frequency",
        )[0]
        frequency_voltage_axis: Axes = frequency_axis.twinx()
        frequency_voltage_line: Line2D = frequency_voltage_axis.plot(
            times[frequency_mask] * 1000.0,
            d_axis_voltages[frequency_mask],
            color="#0072B2",
            linewidth=1.1,
            label="Controller voltage response",
        )[0]
        frequency_axis.axvline(
            20.0,
            color="#222222",
            linewidth=0.8,
            linestyle=":",
        )
        frequency_axis.set_title(
            "External grid-frequency step; grid-forming response",
            loc="left",
        )
        frequency_axis.set_ylabel("Frequency (Hz)")
        frequency_voltage_axis.set_ylabel("Controller voltage (pu)")
        frequency_legend_lines: list[Line2D] = [
            grid_frequency_line,
            controller_frequency_line,
            frequency_voltage_line,
        ]
        frequency_axis.legend(
            frequency_legend_lines,
            [line.get_label() for line in frequency_legend_lines],
            frameon=False,
            loc="best",
        )

        power_reference_line: Line2D = power_axis.plot(
            times[power_mask] * 1000.0,
            active_power_references[power_mask],
            color="#0072B2",
            linewidth=1.0,
            linestyle=":",
            label="Controller power reference",
        )[0]
        imposed_power_line: Line2D = power_axis.plot(
            times[power_mask] * 1000.0,
            electrical_power_inputs[power_mask],
            color="#555555",
            linewidth=1.2,
            linestyle="--",
            label="Imposed electrical power",
        )[0]
        measured_power_line: Line2D = power_axis.plot(
            times[power_mask] * 1000.0,
            active_power_outputs[power_mask],
            color="#D55E00",
            linewidth=1.4,
            label="Controller measured power",
        )[0]
        power_frequency_axis: Axes = power_axis.twinx()
        droop_frequency_line: Line2D = power_frequency_axis.plot(
            times[power_mask] * 1000.0,
            controller_frequencies[power_mask],
            color="#009E73",
            linewidth=1.2,
            label="Droop frequency response",
        )[0]
        power_axis.axvline(20.0, color="#222222", linewidth=0.8, linestyle=":")
        power_axis.axvline(40.0, color="#222222", linewidth=0.8, linestyle=":")
        power_axis.set_title(
            "Electrical-power ramp: 5 to 7 MW; droop response",
            loc="left",
        )
        power_axis.set_ylabel("Active power (MW)")
        power_frequency_axis.set_ylabel("Frequency (Hz)")
        power_legend_lines: list[Line2D] = [
            power_reference_line,
            imposed_power_line,
            measured_power_line,
            droop_frequency_line,
        ]
        power_axis.legend(
            power_legend_lines,
            [line.get_label() for line in power_legend_lines],
            frameon=False,
            loc="best",
        )


        fault_axis.set_xlabel("Time (ms)")
        axis: Axes
        for axis in axes_array:
            axis.grid(True, axis="y", color="#dddddd", linewidth=0.6)
        figure.savefig(png_path, dpi=300, facecolor="white")
        figure.savefig(svg_path, facecolor="white", metadata=dict(Date=None))
        plt.close(figure)

    manifest_path: Path = evidence_directory / "openipsl_gfm_gfl_events.manifest.json"
    with manifest_path.open("r", encoding="utf-8") as manifest_stream:
        manifest_object: object = json.load(manifest_stream)
    if not isinstance(manifest_object, dict):
        raise RuntimeError("OpenIPSL evidence manifest must remain an object")
    else:
        manifest: dict[str, object] = cast(dict[str, object], manifest_object)
    artifacts_object: object | None = manifest.get("artifacts", None)
    if not isinstance(artifacts_object, dict):
        raise RuntimeError("OpenIPSL manifest lacks artifact identities")
    else:
        artifacts: dict[str, object] = cast(dict[str, object], artifacts_object)
    artifacts[png_path.name] = hashlib.sha256(png_path.read_bytes()).hexdigest()
    artifacts[svg_path.name] = hashlib.sha256(svg_path.read_bytes()).hexdigest()
    with manifest_path.open("w", encoding="utf-8", newline="") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write(chr(10))
    return png_path, svg_path


def main() -> None:
    """Parse replacement authority and render retained benchmark figures.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser()
    parser.add_argument("--replace", action="store_true")
    arguments: argparse.Namespace = parser.parse_args()
    validation_root: Path = Path(__file__).resolve().parent
    render_benchmark_figure(
        evidence_directory=validation_root / "evidence",
        figure_directory=validation_root / "figures",
        style_path=validation_root / "sober-scientific.mplstyle",
        replace_existing=bool(arguments.replace),
    )


if __name__ == "__main__":
    main()