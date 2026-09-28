"""Render professional figures from retained native-event evidence."""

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


def load_event_evidence(
        evidence_directory: Path,
) -> Tuple[
    dict[str, np.ndarray],
    dict[str, np.ndarray],
    dict[str, np.ndarray],
    dict[str, np.ndarray],
    dict[str, float],
    dict[str, float],
]:
    """Load retained trajectories and validate their manifest relationship.

    :param evidence_directory: Directory containing CSV and JSON evidence.
    :return: Times, references, terminal voltages, oracle voltages, event times,
        and response time constants keyed by contract name.
    """
    csv_path: Path = evidence_directory / "event_trajectories.csv"
    manifest_path: Path = evidence_directory / "manifest.json"
    with manifest_path.open("r", encoding="utf-8") as manifest_stream:
        manifest_object: object = json.load(manifest_stream)
    if not isinstance(manifest_object, dict):
        raise RuntimeError("Evidence manifest root must be an object")
    else:
        manifest: dict[str, object] = cast(dict[str, object], manifest_object)
    if manifest.get("status", None) != "PASS":
        raise RuntimeError("Evidence manifest is not a completed PASS result")
    else:
        pass
    artifacts_object: object | None = manifest.get("artifacts", None)
    if not isinstance(artifacts_object, dict):
        raise RuntimeError("Evidence manifest does not declare artifact hashes")
    else:
        artifacts: dict[str, object] = cast(dict[str, object], artifacts_object)
    expected_csv_hash: object | None = artifacts.get("event_trajectories.csv", None)
    actual_csv_hash: str = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    if expected_csv_hash != actual_csv_hash:
        raise RuntimeError("Retained CSV does not match its manifest hash")
    else:
        pass

    contract_order: Tuple[str, ...] = (
        "IEEE/CIGRE 1.1",
        "IEEE/CIGRE 1.0",
        "IEC ESE",
    )
    time_values: dict[str, list[float]] = {
        contract: list() for contract in contract_order
    }
    reference_values: dict[str, list[float]] = {
        contract: list() for contract in contract_order
    }
    terminal_voltage_values: dict[str, list[float]] = {
        contract: list() for contract in contract_order
    }
    oracle_values: dict[str, list[float]] = {
        contract: list() for contract in contract_order
    }
    event_times: dict[str, float] = dict()
    response_time_constants: dict[str, float] = dict()
    with csv_path.open("r", encoding="utf-8", newline="") as csv_stream:
        reader: csv.DictReader = csv.DictReader(csv_stream)
        row: dict[str, str]
        for row in reader:
            contract_value: str | None = row.get("contract", None)
            if contract_value not in time_values:
                raise RuntimeError("CSV contains an undeclared native contract")
            else:
                contract: str = cast(str, contract_value)
            time_values[contract].append(float(row["time_s"]))
            reference_values[contract].append(float(row["voltage_reference_pu"]))
            terminal_voltage_values[contract].append(float(row["terminal_voltage_pu"]))
            oracle_values[contract].append(float(row["oracle_voltage_pu"]))
            event_time: float = float(row["event_time_s"])
            previous_event_time: float | None = event_times.get(contract, None)
            if previous_event_time is None or np.isclose(previous_event_time, event_time):
                event_times[contract] = event_time
            else:
                raise RuntimeError("CSV contains inconsistent event times")
            response_time_constant: float = float(row["response_time_constant_s"])
            previous_time_constant: float | None = response_time_constants.get(
                contract,
                None,
            )
            if previous_time_constant is None or np.isclose(
                    previous_time_constant,
                    response_time_constant,
            ):
                response_time_constants[contract] = response_time_constant
            else:
                raise RuntimeError("CSV contains inconsistent response time constants")

    times: dict[str, np.ndarray] = dict()
    references: dict[str, np.ndarray] = dict()
    terminal_voltages: dict[str, np.ndarray] = dict()
    oracle_voltages: dict[str, np.ndarray] = dict()
    contract: str
    for contract in contract_order:
        times[contract] = np.asarray(time_values[contract], dtype=np.float64)
        references[contract] = np.asarray(
            reference_values[contract],
            dtype=np.float64,
        )
        terminal_voltages[contract] = np.asarray(
            terminal_voltage_values[contract],
            dtype=np.float64,
        )
        oracle_voltages[contract] = np.asarray(
            oracle_values[contract],
            dtype=np.float64,
        )
        equal_sizes: bool = (
            times[contract].size == references[contract].size
            and times[contract].size == terminal_voltages[contract].size
            and times[contract].size == oracle_voltages[contract].size
        )
        if times[contract].size < 2 or not equal_sizes:
            raise RuntimeError("Evidence series is empty or dimensionally inconsistent")
        else:
            pass
        finite_values: bool = (
            np.all(np.isfinite(times[contract]))
            and np.all(np.isfinite(references[contract]))
            and np.all(np.isfinite(terminal_voltages[contract]))
            and np.all(np.isfinite(oracle_voltages[contract]))
        )
        if not finite_values:
            raise RuntimeError("Evidence series contains non-finite values")
        else:
            pass
    return (
        times,
        references,
        terminal_voltages,
        oracle_voltages,
        event_times,
        response_time_constants,
    )


def render_event_figure(
        evidence_directory: Path,
        figure_directory: Path,
        style_path: Path,
        replace_existing: bool,
) -> Tuple[Path, Path]:
    """Render aligned native-contract event responses as PNG and SVG.

    :param evidence_directory: Directory containing retained evidence.
    :param figure_directory: Output directory for review figures.
    :param style_path: Repository-local Matplotlib style.
    :param replace_existing: Explicit authorization to replace figures.
    :return: PNG path followed by SVG path.
    """
    (
        times,
        references,
        terminal_voltages,
        oracle_voltages,
        event_times,
        response_time_constants,
    ) = load_event_evidence(evidence_directory)
    contract_order: Tuple[str, ...] = (
        "IEEE/CIGRE 1.1",
        "IEEE/CIGRE 1.0",
        "IEC ESE",
    )
    colors: Tuple[str, ...] = ("#2C6E9B", "#C05A2A", "#4F7D55")
    figure_directory.mkdir(parents=True, exist_ok=True)
    png_path: Path = figure_directory / "manufacturer_native_event_trajectories.png"
    svg_path: Path = figure_directory / "manufacturer_native_event_trajectories.svg"
    existing_figure: bool = png_path.exists() or svg_path.exists()
    if existing_figure and not replace_existing:
        raise FileExistsError(
            "Rendered evidence exists; pass --replace to regenerate it explicitly"
        )
    else:
        pass

    with plt.style.context(str(style_path)):
        figure: Figure
        axes_array: np.ndarray
        figure, axes_array = plt.subplots(
            nrows=3,
            ncols=1,
            sharex=False,
            figsize=(8.0, 7.2),
            constrained_layout=True,
        )
        panel_index: int
        contract: str
        for panel_index, contract in enumerate(contract_order):
            axis: Axes = axes_array[panel_index]
            event_time_s: float = event_times[contract]
            time_constant_s: float = response_time_constants[contract]
            maximum_time_s: float = float(times[contract][-1])
            if maximum_time_s >= 1.0e-3:
                time_scale: float = 1.0e3
                time_unit: str = "ms"
            else:
                time_scale = 1.0e6
                time_unit = "µs"
            physical_time: np.ndarray = times[contract] * time_scale
            event_time: float = event_time_s * time_scale
            time_constant: float = time_constant_s * time_scale
            axis.step(
                physical_time,
                references[contract],
                where="post",
                color="#666666",
                linestyle="--",
                linewidth=1.2,
                label="DLL voltage reference",
                zorder=2,
            )
            axis.plot(
                physical_time,
                terminal_voltages[contract],
                color=colors[panel_index],
                linewidth=2.0,
                marker="o",
                markersize=2.8,
                markevery=4,
                label="EMT terminal voltage",
                zorder=4,
            )
            axis.plot(
                physical_time,
                oracle_voltages[contract],
                color="#111111",
                linestyle=":",
                linewidth=1.2,
                label="Independent BE oracle",
                zorder=5,
            )
            axis.axvline(
                event_time,
                color="#4A4A4A",
                linestyle="--",
                linewidth=1.0,
                zorder=2,
            )
            axis.annotate(
                "Reference event, t = "
                + format(event_time, ".3g")
                + " "
                + time_unit,
                xy=(event_time, 0.94),
                xycoords=("data", "axes fraction"),
                xytext=(5.0, 0.0),
                textcoords="offset points",
                ha="left",
                va="top",
                color="#4A4A4A",
                fontsize=8,
            )
            axis.set_title(
                contract
                + "  |  first order, τ = "
                + format(time_constant, ".3g")
                + " "
                + time_unit,
                loc="left",
                fontweight="bold",
            )
            axis.set_ylabel("Terminal voltage magnitude (pu)")
            axis.set_xlabel("Time (" + time_unit + ")")
            axis.set_ylim(0.94, 1.06)
            axis.margins(x=0.03)
            if panel_index == 0:
                axis.legend(loc="lower right", frameon=True, fontsize=8)
            else:
                pass

        figure.suptitle(
            "Manufacturer-native first-order terminal-voltage response",
            fontsize=13,
            fontweight="bold",
        )
        figure.savefig(png_path, dpi=300, bbox_inches="tight", facecolor="white")
        figure.savefig(svg_path, bbox_inches="tight", facecolor="white")
        plt.close(figure)
    return png_path, svg_path


if __name__ == "__main__":
    parser: argparse.ArgumentParser = argparse.ArgumentParser()
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Explicitly replace existing PNG/SVG evidence.",
    )
    arguments: argparse.Namespace = parser.parse_args()
    validation_root: Path = Path(__file__).resolve().parent
    render_event_figure(
        evidence_directory=validation_root / "evidence",
        figure_directory=validation_root / "figures",
        style_path=validation_root / "sober-scientific.mplstyle",
        replace_existing=bool(arguments.replace),
    )
