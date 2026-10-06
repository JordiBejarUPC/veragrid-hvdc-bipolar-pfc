# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Compare one selected black-start benchmark case against its Simulink CSV.

The comparisons use absolute benchmark time and explicit signal/unit mappings.
Multi-gigabyte Simulink CSV files are read in bounded chunks. Case 1 preserves
every 10 microsecond sample; longer cases use 100 microsecond plot sampling.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure


def main() -> int:
    """Compare the single benchmark case selected below.

    Edit ``case_name`` to select one of the four benchmark result pairs. The
    comparison never scans or processes results belonging to another case.

    :return: Zero when the selected result pair is compared, otherwise one.
    """
    # ---------------------------------------------------------------------
    # CASE TO COMPARE: uncomment exactly one of the following assignments.
    # ---------------------------------------------------------------------
    case_name: str = "vsc_startup"
    # case_name: str = "vsc_gfml_startup"
    # case_name: str = "island_load_tests"
    # case_name: str = "full_black_start"

    # Keep every input and output below the benchmark folder, with a separate
    # destination for the selected case so previous comparisons are preserved.
    case_directory: Path = Path(__file__).resolve().parent
    comparison_root: Path = case_directory / "comparison_simulink"
    compared: bool = compare_case(case_directory, case_name, comparison_root)
    if compared:
        print("Successfully compared benchmark case: " + case_name)
        exit_code: int = 0
    else:
        print("The selected case could not be compared: " + case_name)
        exit_code = 1
    return exit_code


def get_case_stop_time(case_name: str) -> float:
    """Return the expected stop time for one case.

    :param case_name: Benchmark case name.
    :return: Expected stop time in seconds.
    """
    if case_name == "vsc_startup":
        stop_time: float = 2.0
    elif case_name == "vsc_gfml_startup":
        stop_time = 6.0
    elif case_name == "island_load_tests":
        stop_time = 12.5
    elif case_name == "full_black_start":
        stop_time = 23.0
    else:
        raise ValueError("Unknown benchmark case: " + case_name)
    return stop_time


def get_case_event_times(case_name: str) -> list[float]:
    """Return event and ramp-end markers relevant to one case.

    :param case_name: Benchmark case name.
    :return: Ordered event times in seconds.
    """
    event_times: list[float] = list([1.0e-5, 1.50001])
    if case_name == "vsc_startup":
        pass
    else:
        event_times.extend(list([1.75, 2.25, 3.75, 4.5]))
    if case_name == "island_load_tests" or case_name == "full_black_start":
        event_times.extend(list([6.0, 8.0, 9.5, 11.5]))
    else:
        pass
    if case_name == "full_black_start":
        event_times.extend(list([13.0, 17.0]))
    else:
        pass
    return event_times


def get_common_res_specs() -> list[tuple[str, str, str, str, str, float, float, float, bool]]:
    """Return terminal, power and frequency mappings shared by all cases.

    Tuple fields are VeraGrid column, Simulink column, display name, unit,
    plot group, VeraGrid scale, Simulink scale, explicit Simulink polarity and
    relative-angle comparison.

    :return: Shared RES comparison mappings.
    """
    power_base_va: float = 4.0e6
    return list([
        ("pcc_voltage_a [V]", "vabc_inv_1", "RES terminal voltage A", "V", "res_terminal_abc", 1.0, 1.0, 1.0, False),
        ("pcc_voltage_b [V]", "vabc_inv_2", "RES terminal voltage B", "V", "res_terminal_abc", 1.0, 1.0, 1.0, False),
        ("pcc_voltage_c [V]", "vabc_inv_3", "RES terminal voltage C", "V", "res_terminal_abc", 1.0, 1.0, 1.0, False),
        ("res_current_a [A]", "iabc_inv_1", "RES terminal current A", "A", "res_terminal_abc", 1.0, 1.0, 1.0, False),
        ("res_current_b [A]", "iabc_inv_2", "RES terminal current B", "A", "res_terminal_abc", 1.0, 1.0, 1.0, False),
        ("res_current_c [A]", "iabc_inv_3", "RES terminal current C", "A", "res_terminal_abc", 1.0, 1.0, 1.0, False),
        ("res_p [pu]", "P_inv", "RES active power", "W", "res_power_frequency", power_base_va, 1.0, 1.0, False),
        ("res_q [pu]", "Q_inv", "RES reactive power", "var", "res_power_frequency", power_base_va, 1.0, 1.0, False),
        ("res_frequency [Hz]", "wgen", "RES control frequency", "Hz", "res_power_frequency", 1.0, 1.0 / (2.0 * np.pi), 1.0, False),
    ])


def get_res_qd_specs() -> list[tuple[str, str, str, str, str, float, float, float, bool]]:
    """Return RES qd mappings available in Cases 1 and 2.

    :return: RES qd comparison mappings.
    """
    voltage_base_v: float = 33000.0 / np.sqrt(3.0)
    current_base_a: float = 4.0e6 / (3.0 * voltage_base_v)
    return list([
        ("res_v_q [pu peak]", "vqd_gen_1", "RES q-axis voltage", "V", "res_qd", voltage_base_v, 1.0, 1.0, False),
        ("res_v_d [pu peak]", "vqd_gen_2", "RES d-axis voltage", "V", "res_qd", voltage_base_v, 1.0, 1.0, False),
        ("res_i_q [pu peak]", "iqdgen_1", "RES q-axis current", "A", "res_qd", current_base_a, 1.0, -1.0, False),
        ("res_i_d [pu peak]", "iqdgen_2", "RES d-axis current", "A", "res_qd", current_base_a, 1.0, -1.0, False),
    ])


def get_gfm_specs(include_qd: bool) -> list[tuple[str, str, str, str, str, float, float, float, bool]]:
    """Return mappings for GFM-load channels saved by a case.

    :param include_qd: Include qd signals when present in the VeraGrid CSV.
    :return: GFM-load comparison mappings.
    """
    power_base_va: float = 4.0e6
    voltage_base_v: float = 33000.0 / np.sqrt(3.0)
    current_base_a: float = 4.0e6 / (3.0 * voltage_base_v)
    specifications: list[tuple[str, str, str, str, str, float, float, float, bool]] = list([
        ("gfm_p [pu]", "P_lag", "GFM-load active power", "W", "gfm_power_frequency", power_base_va, 1.0, 1.0, False),
        ("gfm_frequency [Hz]", "f_lag", "GFM internal frequency", "Hz", "gfm_power_frequency", 1.0, 1.0, 1.0, False),
    ])
    if include_qd:
        specifications.extend(list([
            ("gfm_i_q [pu peak]", "idq_lag_1", "GFM-load q-axis current", "A", "gfm_qd", current_base_a, 1.0, 1.0, False),
            ("gfm_i_d [pu peak]", "idq_lag_2", "GFM-load d-axis current", "A", "gfm_qd", current_base_a, 1.0, 1.0, False),
            ("gfm_v_q [pu peak]", "vqd_lag_1", "GFM-load q-axis voltage", "V", "gfm_qd", voltage_base_v, 1.0, 1.0, False),
            ("gfm_v_d [pu peak]", "vqd_lag_2", "GFM-load d-axis voltage", "V", "gfm_qd", voltage_base_v, 1.0, 1.0, False),
        ]))
    else:
        pass
    return specifications


def get_case_specs(case_name: str) -> list[tuple[str, str, str, str, str, float, float, float, bool]]:
    """Return only equivalent channels actually saved by one case.

    :param case_name: Benchmark case name.
    :return: Explicit VeraGrid-to-Simulink mappings.
    """
    specifications: list[tuple[str, str, str, str, str, float, float, float, bool]] = list()
    specifications.extend(get_common_res_specs())
    if case_name == "vsc_startup":
        specifications.extend(get_res_qd_specs())
    elif case_name == "vsc_gfml_startup":
        specifications.extend(get_res_qd_specs())
        specifications.extend(get_gfm_specs(include_qd=True))
        specifications.extend(list([
            ("gfm_current_a [A]", "iabc_lag_1", "GFM-load terminal current A", "A", "gfm_terminal_abc", 1.0, 1.0, 1.0, False),
            ("gfm_current_b [A]", "iabc_lag_2", "GFM-load terminal current B", "A", "gfm_terminal_abc", 1.0, 1.0, 1.0, False),
            ("gfm_current_c [A]", "iabc_lag_3", "GFM-load terminal current C", "A", "gfm_terminal_abc", 1.0, 1.0, 1.0, False),
        ]))
    elif case_name == "island_load_tests":
        specifications.extend(get_gfm_specs(include_qd=False))
        specifications.extend(list([
            ("rectifier_current_a [A]", "iabc_diload_1", "Rectifier current A", "A", "rectifier_current", 1.0, 1.0, 1.0, False),
            ("rectifier_current_b [A]", "iabc_diload_2", "Rectifier current B", "A", "rectifier_current", 1.0, 1.0, 1.0, False),
            ("rectifier_current_c [A]", "iabc_diload_3", "Rectifier current C", "A", "rectifier_current", 1.0, 1.0, 1.0, False),
        ]))
    elif case_name == "full_black_start":
        specifications.extend(get_gfm_specs(include_qd=False))
        specifications.append(("grid_angle [rad]", "grid_angle", "External-grid angle", "rad", "grid_angle", 1.0, 1.0, 1.0, True))
    else:
        raise ValueError("Unknown benchmark case: " + case_name)
    return specifications


def append_unique(columns: list[str], column_name: str) -> None:
    """Append a name only when not already present.

    :param columns: Mutable column-name list.
    :param column_name: Candidate name.
    :return: None.
    """
    if column_name in columns:
        pass
    else:
        columns.append(column_name)


def get_required_columns(
        specifications: list[tuple[str, str, str, str, str, float, float, float, bool]],
        veragrid_source: bool,
) -> list[str]:
    """Return the minimal source-specific CSV columns.

    :param specifications: Case signal mappings.
    :param veragrid_source: Select VeraGrid names when true.
    :return: Time plus unique signal columns.
    """
    if veragrid_source:
        time_column: str = "time_s"
        tuple_index: int = 0
    else:
        time_column = "time"
        tuple_index = 1
    columns: list[str] = list([time_column])
    specification: tuple[str, str, str, str, str, float, float, float, bool]
    for specification in specifications:
        append_unique(columns, specification[tuple_index])
    return columns


def validate_schema(csv_path: Path, required_columns: list[str]) -> bool:
    """Validate CSV columns without loading numerical data.

    :param csv_path: Result CSV path.
    :param required_columns: Columns required for its case.
    :return: ``True`` when all columns exist once.
    """
    header: pd.DataFrame = pd.read_csv(csv_path, nrows=0)
    valid: bool = True
    if header.columns.duplicated().any():
        print("Duplicated columns in: " + str(csv_path))
        valid = False
    else:
        pass
    column_name: str
    for column_name in required_columns:
        if column_name in header.columns:
            pass
        else:
            print("Missing column '" + column_name + "' in: " + str(csv_path))
            valid = False
    return valid


def read_initial_time_step(csv_path: Path, time_column: str) -> float | None:
    """Read and validate the first two fixed-step intervals of a result CSV.

    The benchmark is discrete and both exporters include the initial sample.
    Inspecting three consecutive timestamps catches a wrong configured step
    before interpolation or plotting can hide the mismatch.

    :param csv_path: Simulink or VeraGrid result CSV path.
    :param time_column: Name of the CSV time column.
    :return: Fixed time step in seconds, or ``None`` when it cannot be verified.
    """
    time_frame: pd.DataFrame = pd.read_csv(csv_path, usecols=list([time_column]), nrows=3)
    time_values: np.ndarray = pd.to_numeric(
        time_frame[time_column], errors="coerce",
    ).to_numpy(dtype=float)
    if time_values.size == 3 and np.all(np.isfinite(time_values)):
        time_steps: np.ndarray = np.diff(time_values)
        if np.all(time_steps > 0.0) and np.allclose(
                time_steps, time_steps[0], rtol=0.0, atol=1.0e-14):
            return float(time_steps[0])
        else:
            print("The first result intervals are not one fixed time step: " + str(csv_path))
    else:
        print("Cannot read three finite timestamps from: " + str(csv_path))
    return None


def validate_discretization(simulink_path: Path, veragrid_path: Path,
                            solver_status_path: Path, expected_time_step: float) -> bool:
    """Require identical Tustin/trapezoidal discretization before comparison.

    Simulink's attached benchmark is configured as ``FixedStepDiscrete`` with
    a 10 microsecond step, powergui Tustin and trapezoidal control integrators.
    The VeraGrid runner records its integration method in ``solver_status``.
    Rejecting stale BDF2 or Backward-Euler results prevents phase and damping
    differences from being mistaken for model errors.

    :param simulink_path: Simulink benchmark CSV path.
    :param veragrid_path: VeraGrid benchmark CSV path.
    :param solver_status_path: VeraGrid solver-status text path.
    :param expected_time_step: Required fixed step in seconds.
    :return: ``True`` only when method and both exported steps match.
    """
    valid: bool = True
    expected_method: str = "integration_method=DAE_Trapezoidal"
    if solver_status_path.is_file():
        solver_status: str = solver_status_path.read_text(encoding="utf-8")
        if expected_method in solver_status:
            pass
        else:
            print("Refusing comparison because VeraGrid did not use DAE_Trapezoidal: "
                  + str(solver_status_path))
            valid = False
    else:
        print("Cannot verify the VeraGrid integration method; missing: " + str(solver_status_path))
        valid = False

    simulink_time_step: float | None = read_initial_time_step(simulink_path, "time")
    veragrid_time_step: float | None = read_initial_time_step(veragrid_path, "time_s")
    if simulink_time_step is not None and veragrid_time_step is not None:
        time_tolerance: float = 1.0e-14
        if (abs(simulink_time_step - expected_time_step) <= time_tolerance
                and abs(veragrid_time_step - expected_time_step) <= time_tolerance
                and abs(simulink_time_step - veragrid_time_step) <= time_tolerance):
            pass
        else:
            print("Refusing comparison with unequal fixed steps: Simulink="
                  + str(simulink_time_step) + " s, VeraGrid="
                  + str(veragrid_time_step) + " s, required="
                  + str(expected_time_step) + " s.")
            valid = False
    else:
        valid = False
    return valid


def read_sampled_csv(csv_path: Path, columns: list[str], time_column: str,
                     stop_time: float, sample_period: float) -> pd.DataFrame | None:
    """Read a large CSV by chunks and retain one row per time bin.

    :param csv_path: Simulink or VeraGrid CSV path.
    :param columns: Minimal columns required for the case.
    :param time_column: Source-specific time column.
    :param stop_time: Expected case stop time.
    :param sample_period: Retained time resolution.
    :return: Sampled numeric data, or ``None`` when invalid.
    """
    sampled_chunks: list[pd.DataFrame] = list()
    last_bin: int = -1
    chunk: pd.DataFrame
    for chunk in pd.read_csv(csv_path, usecols=columns, chunksize=100000):
        column_name: str
        for column_name in columns:
            chunk[column_name] = pd.to_numeric(chunk[column_name], errors="coerce")
        valid_mask: np.ndarray = np.ones(len(chunk.index), dtype=bool)
        for column_name in columns:
            valid_mask = np.logical_and(valid_mask, np.isfinite(chunk[column_name].to_numpy(dtype=float)))
        chunk_times: np.ndarray = chunk[time_column].to_numpy(dtype=float)
        valid_mask = np.logical_and(valid_mask, np.logical_and(chunk_times >= -1.0e-12, chunk_times <= stop_time + 1.0e-9))
        valid_chunk: pd.DataFrame = chunk.loc[valid_mask, :]
        if len(valid_chunk.index) > 0:
            times: np.ndarray = valid_chunk[time_column].to_numpy(dtype=float)
            bins: np.ndarray = np.floor(times / sample_period + 1.0e-9).astype(np.int64)
            keep: np.ndarray = np.ones(bins.size, dtype=bool)
            keep[0] = bool(bins[0] > last_bin)
            if bins.size > 1:
                keep[1:] = bins[1:] > bins[:-1]
            else:
                pass
            retained: pd.DataFrame = valid_chunk.iloc[keep, :]
            if len(retained.index) > 0:
                sampled_chunks.append(retained)
                last_bin = int(bins[keep][-1])
            else:
                pass
        else:
            pass
    if len(sampled_chunks) > 0:
        sampled: pd.DataFrame = pd.concat(sampled_chunks, ignore_index=True)
    else:
        print("No valid rows in: " + str(csv_path))
        return None
    times = sampled[time_column].to_numpy(dtype=float)
    if times.size >= 2 and np.all(np.diff(times) > 0.0):
        pass
    else:
        print("Time is not strictly increasing in: " + str(csv_path))
        return None
    if times[-1] >= stop_time - max(sample_period, 1.0e-6):
        pass
    else:
        print("Result does not reach " + str(stop_time) + " s: " + str(csv_path))
        return None
    return sampled


def compare_signals(
        simulink: pd.DataFrame,
        veragrid: pd.DataFrame,
        specifications: list[tuple[str, str, str, str, str, float, float, float, bool]],
) -> tuple[np.ndarray, list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]]]:
    """Align one case in absolute time and calculate error metrics.

    :param simulink: Sampled Simulink frame.
    :param veragrid: Sampled VeraGrid frame.
    :param specifications: Explicit channel mappings.
    :return: Common time and comparison-result tuples.
    """
    simulink_time: np.ndarray = simulink["time"].to_numpy(dtype=float)
    veragrid_time: np.ndarray = veragrid["time_s"].to_numpy(dtype=float)
    start_time: float = max(float(simulink_time[0]), float(veragrid_time[0]))
    end_time: float = min(float(simulink_time[-1]), float(veragrid_time[-1]))
    mask: np.ndarray = np.logical_and(simulink_time >= start_time, simulink_time <= end_time)
    common_time: np.ndarray = simulink_time[mask]
    results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]] = list()
    specification: tuple[str, str, str, str, str, float, float, float, bool]
    for specification in specifications:
        simulink_values: np.ndarray = simulink.loc[mask, specification[1]].to_numpy(dtype=float) * specification[6]
        veragrid_raw: np.ndarray = veragrid[specification[0]].to_numpy(dtype=float) * specification[5]
        veragrid_values: np.ndarray = np.interp(common_time, veragrid_time, veragrid_raw)
        if specification[8]:
            simulink_unwrapped: np.ndarray = np.unwrap(simulink_values)
            veragrid_unwrapped: np.ndarray = np.unwrap(veragrid_values)
            simulink_values = simulink_unwrapped - simulink_unwrapped[0]
            veragrid_values = veragrid_unwrapped - veragrid_unwrapped[0]
        else:
            pass
        # Sensor directions are part of the benchmark interface and must never
        # be inferred from the numerical fit. A fixed mapping keeps genuine
        # sign errors visible instead of silently minimizing them.
        polarity: float = specification[7]
        simulink_values = polarity * simulink_values
        error: np.ndarray = simulink_values - veragrid_values
        mae: float = float(np.mean(np.abs(error)))
        rmse: float = float(np.sqrt(np.mean(error * error)))
        maximum_error: float = float(np.max(np.abs(error)))
        results.append((specification[1], specification[2], specification[3], specification[4],
                        simulink_values, veragrid_values, polarity, mae, rmse, maximum_error))
    return common_time, results


def plot_comparison(case_name: str, common_time: np.ndarray,
                    results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]],
                    output_folder: Path) -> None:
    """Write one overlay figure per physical signal group.

    :param case_name: Benchmark case name.
    :param common_time: Absolute comparison time.
    :param results: Aligned comparison tuples.
    :param output_folder: Case-specific output folder.
    :return: None.
    """
    output_folder.mkdir(parents=True, exist_ok=True)
    groups: list[str] = list()
    result: tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]
    for result in results:
        append_unique(groups, result[3])
    event_times: list[float] = get_case_event_times(case_name)
    group_name: str
    for group_name in groups:
        group_results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]] = list()
        for result in results:
            if result[3] == group_name:
                group_results.append(result)
            else:
                pass
        signal_count: int = len(group_results)
        figure: Figure
        axes: np.ndarray
        figure, axes = plt.subplots(signal_count, 1, figsize=(14.0, max(3.0 * signal_count, 5.0)), squeeze=False, sharex=True)
        signal_index: int
        for signal_index in range(signal_count):
            comparison: tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float] = group_results[signal_index]
            axis: Axes = axes[signal_index, 0]
            axis.plot(common_time, comparison[5], linewidth=1.2, label="VeraGrid")
            if comparison[6] < 0.0:
                simulink_label: str = "Simulink (sensor polarity reversed)"
            else:
                simulink_label = "Simulink"
            axis.plot(common_time, comparison[4], linewidth=1.0, linestyle="--", label=simulink_label)
            event_time: float
            for event_time in event_times:
                axis.axvline(event_time, color="black", linewidth=0.5, alpha=0.35)
            axis.set_ylabel(comparison[1] + " [" + comparison[2] + "]")
            axis.grid(True, alpha=0.3)
            axis.legend(loc="best")
        axes[signal_count - 1, 0].set_xlabel("Benchmark time [s]")
        figure.suptitle("Simulink vs VeraGrid - " + case_name + " - " + group_name.replace("_", " "))
        figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.98))
        figure.savefig(output_folder / (group_name + ".png"), dpi=160, bbox_inches="tight")
        plt.close(figure)


def write_reports(case_name: str,
                  specifications: list[tuple[str, str, str, str, str, float, float, float, bool]],
                  results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]],
                  common_time: np.ndarray, simulink_path: Path,
                  veragrid_path: Path, output_folder: Path) -> None:
    """Write full-transient and final-cycle metrics plus the exact mapping.

    :param case_name: Benchmark case name.
    :param specifications: Explicit source mappings.
    :param results: Numerical comparison tuples.
    :param common_time: Absolute aligned time vector.
    :param simulink_path: Compared Simulink path.
    :param veragrid_path: Compared VeraGrid path.
    :param output_folder: Case-specific report folder.
    :return: None.
    """
    # A 50 Hz final cycle isolates the settled operating-point agreement from
    # the deliberately different startup transients and switching events.
    final_cycle_start: float = float(common_time[-1]) - 0.02
    final_cycle_mask: np.ndarray = common_time >= final_cycle_start
    rows: list[tuple[str, str, str, str, float, float, float, float, float, float, float]] = list()
    result: tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]
    for result in results:
        final_cycle_error: np.ndarray = result[4][final_cycle_mask] - result[5][final_cycle_mask]
        final_cycle_mae: float = float(np.mean(np.abs(final_cycle_error)))
        final_cycle_rmse: float = float(np.sqrt(np.mean(final_cycle_error * final_cycle_error)))
        final_cycle_maximum_error: float = float(np.max(np.abs(final_cycle_error)))
        rows.append((
            case_name,
            result[0],
            result[1],
            result[2],
            result[6],
            result[7],
            result[8],
            result[9],
            final_cycle_mae,
            final_cycle_rmse,
            final_cycle_maximum_error,
        ))
    summary: pd.DataFrame = pd.DataFrame(rows, columns=list([
        "case", "simulink_column", "signal", "unit", "simulink_polarity",
        "full_mae", "full_rmse", "full_max_abs_error",
        "final_cycle_mae", "final_cycle_rmse", "final_cycle_max_abs_error",
    ]))
    summary.to_csv(output_folder / "comparison_summary.csv", index=False)
    lines: list[str] = list([
        "Case: " + case_name,
        "Simulink: " + str(simulink_path),
        "VeraGrid: " + str(veragrid_path),
        "Time alignment: absolute benchmark time; no automatic shift",
        "Steady-state metrics: final 20 ms fundamental cycle",
        "",
        "Mapped channels:",
    ])
    specification: tuple[str, str, str, str, str, float, float, float, bool]
    for specification in specifications:
        lines.append(specification[0] + " <-> " + specification[1]
                     + " | unit=" + specification[3]
                     + " | VG scale=" + str(specification[5])
                     + " | Simulink scale=" + str(specification[6])
                     + " | Simulink polarity=" + str(specification[7]))
    (output_folder / "mapping_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def compare_case(case_directory: Path, case_name: str, comparison_root: Path) -> bool:
    """Validate, load and compare one benchmark case.

    :param case_directory: Directory containing exports and scripts.
    :param case_name: Benchmark case name.
    :param comparison_root: Root comparison output folder.
    :return: ``True`` when the case was compared successfully.
    """
    simulink_path: Path = case_directory / ("GridForLoads_BlackStart_" + case_name + ".csv")
    veragrid_path: Path = case_directory / "results" / case_name / "csv" / "signals.csv"
    solver_status_path: Path = case_directory / "results" / case_name / "solver_status.txt"

    # Every case runner overwrites its CSV, including when a Newton threshold
    # is missed, so the current diagnostic trajectory remains
    # inspectable.  Warn about that status but still build the overlays needed
    # to locate the failing interval and signal.
    if solver_status_path.is_file():
        solver_status: str = solver_status_path.read_text(encoding="utf-8")
        if "well_initialized=True" in solver_status and "converged=True" in solver_status:
            pass
        else:
            print("WARNING: diagnostic VeraGrid trajectory did not meet every Newton threshold: "
                  + str(solver_status_path))
    else:
        pass

    if simulink_path.is_file() and veragrid_path.is_file():
        pass
    else:
        if simulink_path.is_file():
            pass
        else:
            print("Missing Simulink result for " + case_name + ": " + str(simulink_path))
        if veragrid_path.is_file():
            pass
        else:
            print("VeraGrid result not generated yet for " + case_name + ": " + str(veragrid_path))
        return False
    expected_time_step: float = 1.0e-5
    if validate_discretization(
            simulink_path, veragrid_path, solver_status_path, expected_time_step):
        pass
    else:
        return False
    specifications: list[tuple[str, str, str, str, str, float, float, float, bool]] = get_case_specs(case_name)
    simulink_columns: list[str] = get_required_columns(specifications, False)
    veragrid_columns: list[str] = get_required_columns(specifications, True)
    if validate_schema(simulink_path, simulink_columns) and validate_schema(veragrid_path, veragrid_columns):
        pass
    else:
        return False
    stop_time: float = get_case_stop_time(case_name)
    # Preserve every 10 us sample in Case 1 so the Tustin sample-to-sample
    # component is visible instead of being aliased by 100 us plot decimation.
    if case_name == "vsc_startup":
        sample_period: float = expected_time_step
    else:
        sample_period = 1.0e-4
    simulink_optional: pd.DataFrame | None = read_sampled_csv(simulink_path, simulink_columns, "time", stop_time, sample_period)
    veragrid_optional: pd.DataFrame | None = read_sampled_csv(veragrid_path, veragrid_columns, "time_s", stop_time, sample_period)
    if simulink_optional is not None and veragrid_optional is not None:
        simulink: pd.DataFrame = simulink_optional
        veragrid: pd.DataFrame = veragrid_optional
    else:
        return False
    common_time: np.ndarray
    results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]]
    common_time, results = compare_signals(simulink, veragrid, specifications)
    output_folder: Path = comparison_root / case_name
    plot_comparison(case_name, common_time, results, output_folder)
    write_reports(
        case_name,
        specifications,
        results,
        common_time,
        simulink_path,
        veragrid_path,
        output_folder,
    )
    print("Compared case " + case_name + ": " + str(output_folder))
    return True


if __name__ == "__main__":
    raise SystemExit(main())
else:
    pass
