# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Compare one selected black-start benchmark case against its Simulink CSV.

The comparisons use absolute benchmark time and explicit signal/unit mappings.
Multi-gigabyte Simulink CSV files are read in bounded chunks. Overview figures
use bounded plot sampling, while event and sinusoidal diagnostic windows retain
every 10 microsecond sample so timing and phase are never inferred from a
decimated waveform.
"""

from collections.abc import Iterator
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
    # case_name: str = "vsc_startup"
    # case_name: str = "vsc_gfml_startup"
    # case_name: str = "island_load_tests"
    case_name: str = "full_black_start"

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

    :param include_qd: Include Case-2 reactive-power and qd diagnostics.
    :return: GFM-load comparison mappings.
    """
    power_base_va: float = 4.0e6
    voltage_base_v: float = 33000.0 / np.sqrt(3.0)
    current_base_a: float = 4.0e6 / (3.0 * voltage_base_v)
    specifications: list[tuple[str, str, str, str, str, float, float, float, bool]] = list([
        ("gfm_p [pu]", "P_lag", "GFM-load active power", "W", "gfm_power_frequency", power_base_va, 1.0, -1.0, False),
    ])
    if include_qd:
        specifications.append(
            ("gfm_q [pu]", "Q_lag", "GFM-load reactive power", "var", "gfm_power_frequency", power_base_va, 1.0, -1.0, False),
        )
    else:
        pass
    specifications.append(
        ("gfm_frequency [Hz]", "f_lag", "GFM internal frequency", "Hz", "gfm_power_frequency", 1.0, 1.0, 1.0, False),
    )
    if include_qd:
        specifications.extend(list([
            ("gfm_i_q [pu peak]", "idq_lag_1", "GFM-load q-axis current", "A", "gfm_qd", current_base_a, 1.0, -1.0, False),
            ("gfm_i_d [pu peak]", "idq_lag_2", "GFM-load d-axis current", "A", "gfm_qd", current_base_a, 1.0, -1.0, False),
            ("gfm_v_q [pu peak]", "vqd_lag_1", "GFM-load q-axis voltage", "V", "gfm_qd", voltage_base_v, 1.0, 1.0, False),
            ("gfm_v_d [pu peak]", "vqd_lag_2", "GFM-load d-axis voltage", "V", "gfm_qd", voltage_base_v, 1.0, 1.0, False),
        ]))
    else:
        pass
    return specifications


def get_gfm_terminal_specs() -> list[tuple[str, str, str, str, str, float, float, float, bool]]:
    """Return the GFM-load terminal abc mappings used after S3 closes.

    :return: GFM-load voltage and injected-current comparison mappings.
    """
    return list([
        ("gfm_voltage_a [V]", "vabc_lag_1", "GFM-load terminal voltage A", "V", "gfm_terminal_abc", 1.0, 1.0, 1.0, False),
        ("gfm_voltage_b [V]", "vabc_lag_2", "GFM-load terminal voltage B", "V", "gfm_terminal_abc", 1.0, 1.0, 1.0, False),
        ("gfm_voltage_c [V]", "vabc_lag_3", "GFM-load terminal voltage C", "V", "gfm_terminal_abc", 1.0, 1.0, 1.0, False),
        ("gfm_current_a [A]", "iabc_lag_1", "GFM-load terminal current A", "A", "gfm_terminal_abc", 1.0, 1.0, -1.0, False),
        ("gfm_current_b [A]", "iabc_lag_2", "GFM-load terminal current B", "A", "gfm_terminal_abc", 1.0, 1.0, -1.0, False),
        ("gfm_current_c [A]", "iabc_lag_3", "GFM-load terminal current C", "A", "gfm_terminal_abc", 1.0, 1.0, -1.0, False),
    ])


def get_disturbance_load_specs() -> list[tuple[str, str, str, str, str, float, float, float, bool]]:
    """Return the resistive and rectifier load mappings from paper Figs. 7-8.

    VeraGrid terminal currents and powers use network-injection polarity while
    the Simulink load meters use positive consumption, so the latter are
    explicitly reversed for the numerical comparison.

    :return: Terminal abc and P/Q mappings for both disturbance loads.
    """
    power_base_va: float = 4.0e6
    return list([
        ("resistive_voltage_a [V]", "vabc_rload_1", "Resistive-load voltage A", "V", "resistive_terminal_abc", 1.0, 1.0, 1.0, False),
        ("resistive_voltage_b [V]", "vabc_rload_2", "Resistive-load voltage B", "V", "resistive_terminal_abc", 1.0, 1.0, 1.0, False),
        ("resistive_voltage_c [V]", "vabc_rload_3", "Resistive-load voltage C", "V", "resistive_terminal_abc", 1.0, 1.0, 1.0, False),
        ("resistive_current_a [A]", "iabc_rload_1", "Resistive-load current A", "A", "resistive_terminal_abc", 1.0, 1.0, -1.0, False),
        ("resistive_current_b [A]", "iabc_rload_2", "Resistive-load current B", "A", "resistive_terminal_abc", 1.0, 1.0, -1.0, False),
        ("resistive_current_c [A]", "iabc_rload_3", "Resistive-load current C", "A", "resistive_terminal_abc", 1.0, 1.0, -1.0, False),
        ("resistive_p [pu]", "P_rload", "Resistive-load active power", "W", "disturbance_load_power", power_base_va, 1.0, -1.0, False),
        ("resistive_q [pu]", "Q_rload", "Resistive-load reactive power", "var", "disturbance_load_power", power_base_va, 1.0, -1.0, False),
        ("rectifier_voltage_a [V]", "vabc_diload_1", "Rectifier voltage A", "V", "rectifier_terminal_abc", 1.0, 1.0, 1.0, False),
        ("rectifier_voltage_b [V]", "vabc_diload_2", "Rectifier voltage B", "V", "rectifier_terminal_abc", 1.0, 1.0, 1.0, False),
        ("rectifier_voltage_c [V]", "vabc_diload_3", "Rectifier voltage C", "V", "rectifier_terminal_abc", 1.0, 1.0, 1.0, False),
        ("rectifier_current_a [A]", "iabc_diload_1", "Rectifier current A", "A", "rectifier_terminal_abc", 1.0, 1.0, -1.0, False),
        ("rectifier_current_b [A]", "iabc_diload_2", "Rectifier current B", "A", "rectifier_terminal_abc", 1.0, 1.0, -1.0, False),
        ("rectifier_current_c [A]", "iabc_diload_3", "Rectifier current C", "A", "rectifier_terminal_abc", 1.0, 1.0, -1.0, False),
        ("rectifier_p [pu]", "P_diload", "Rectifier active power", "W", "disturbance_load_power", power_base_va, 1.0, -1.0, False),
        ("rectifier_q [pu]", "Q_diload", "Rectifier reactive power", "var", "disturbance_load_power", power_base_va, 1.0, -1.0, False),
    ])


def get_grid_specs() -> list[tuple[str, str, str, str, str, float, float, float, bool]]:
    """Return external-grid mappings available only in the complete sequence.

    :return: Grid terminal abc, P/Q, PLL-angle and PLL-frequency mappings.
    """
    power_base_va: float = 4.0e6
    return list([
        ("grid_voltage_a [V]", "vabc_grid_1", "Grid terminal voltage A", "V", "grid_terminal_abc", 1.0, 1.0, 1.0, False),
        ("grid_voltage_b [V]", "vabc_grid_2", "Grid terminal voltage B", "V", "grid_terminal_abc", 1.0, 1.0, 1.0, False),
        ("grid_voltage_c [V]", "vabc_grid_3", "Grid terminal voltage C", "V", "grid_terminal_abc", 1.0, 1.0, 1.0, False),
        ("grid_current_a [A]", "iabc_grid_1", "Grid terminal current A", "A", "grid_terminal_abc", 1.0, 1.0, 1.0, False),
        ("grid_current_b [A]", "iabc_grid_2", "Grid terminal current B", "A", "grid_terminal_abc", 1.0, 1.0, 1.0, False),
        ("grid_current_c [A]", "iabc_grid_3", "Grid terminal current C", "A", "grid_terminal_abc", 1.0, 1.0, 1.0, False),
        ("grid_p [pu]", "P_grid", "External-grid active power", "W", "grid_power", power_base_va, 1.0, 1.0, False),
        ("grid_q [pu]", "Q_grid", "External-grid reactive power", "var", "grid_power", power_base_va, 1.0, 1.0, False),
        # Keep the absolute sampled angle. Subtracting each tool's first value
        # would conceal precisely the initialization offset this comparison is
        # intended to detect.
        ("grid_angle [rad]", "grid_angle", "External-grid PLL angle", "rad", "grid_angle", 1.0, 1.0, 1.0, False),
        ("grid_frequency [Hz]", "grid_w", "External-grid PLL frequency", "Hz", "grid_frequency", 1.0, 1.0 / (2.0 * np.pi), 1.0, False),
    ])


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
        specifications.extend(get_gfm_terminal_specs())
    elif case_name == "island_load_tests":
        specifications.extend(get_res_qd_specs())
        specifications.extend(get_gfm_specs(include_qd=True))
        specifications.extend(get_gfm_terminal_specs())
        specifications.extend(get_disturbance_load_specs())
    elif case_name == "full_black_start":
        specifications.extend(get_res_qd_specs())
        specifications.extend(get_gfm_specs(include_qd=True))
        specifications.extend(get_gfm_terminal_specs())
        specifications.extend(get_disturbance_load_specs())
        specifications.extend(get_grid_specs())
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


def add_case_auxiliary_columns(case_name: str, veragrid_columns: list[str]) -> None:
    """Add non-mapped VeraGrid channels required by paper-only diagnostics.

    Figure 10 has no matching Simulink CSV channel, while Figure 11 needs the
    GFM-to-grid phase difference and actual S0 latch. These columns are loaded
    only for the complete case and do not affect numerical comparison metrics.

    :param case_name: Benchmark case name.
    :param veragrid_columns: Mutable VeraGrid CSV-column list.
    :return: None.
    """
    if case_name == "full_black_start":
        append_unique(veragrid_columns, "transformer_lv_current_a [A]")
        append_unique(veragrid_columns, "transformer_lv_current_b [A]")
        append_unique(veragrid_columns, "transformer_lv_current_c [A]")
        append_unique(veragrid_columns, "phase_difference [rad]")
        append_unique(veragrid_columns, "s0_closed [boolean]")
    else:
        pass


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
    if csv_path.stat().st_size > 0:
        pass
    else:
        print("Result CSV is empty; export did not complete: " + str(csv_path))
        return None
    try:
        time_frame: pd.DataFrame = pd.read_csv(
            csv_path,
            usecols=list([time_column]),
            nrows=3,
        )
    except pd.errors.EmptyDataError:
        print("Result CSV became empty while it was being read: " + str(csv_path))
        return None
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
    if csv_path.stat().st_size > 0:
        pass
    else:
        print("Result CSV is empty; export did not complete: " + str(csv_path))
        return None
    try:
        chunk_reader: Iterator[pd.DataFrame] = pd.read_csv(
            csv_path,
            usecols=columns,
            chunksize=100000,
        )
    except pd.errors.EmptyDataError:
        print("Result CSV became empty while it was being read: " + str(csv_path))
        return None
    for chunk in chunk_reader:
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


def get_full_resolution_windows(case_name: str) -> list[tuple[str, float, float, bool]]:
    """Return short windows that require every fixed-step sample.

    The Boolean field distinguishes sinusoidal phase windows from narrow event
    windows. Keeping both types in one collection lets each large CSV be read
    only once for all high-resolution diagnostics.

    :param case_name: Benchmark case name.
    :return: Label, start time, end time and phase-window flag.
    """
    windows: list[tuple[str, float, float, bool]] = list()
    if case_name == "vsc_gfml_startup":
        windows.extend(list([
            ("gfm_connection", 1.7498, 1.7510, False),
            ("power_ramp_start", 2.2498, 2.2510, False),
            ("power_ramp_end", 3.7498, 3.7510, False),
            ("mode_transition_start", 4.4998, 4.5010, False),
            ("after_gfm_connection", 1.7600, 1.8000, True),
            ("before_mode_transition", 4.4600, 4.5000, True),
            ("mode_transition_end", 4.9800, 5.0200, True),
            ("final_cycle", 5.9600, 6.0000, True),
        ]))
    elif case_name == "island_load_tests" or case_name == "full_black_start":
        # Preserve the validated startup diagnostics, then add exact breaker
        # edges and representative steady cycles for both disturbance loads.
        windows.extend(list([
            ("gfm_connection", 1.7498, 1.7510, False),
            ("power_ramp_start", 2.2498, 2.2510, False),
            ("power_ramp_end", 3.7498, 3.7510, False),
            ("mode_transition_start", 4.4998, 4.5010, False),
            ("after_gfm_connection", 1.7600, 1.8000, True),
            ("before_mode_transition", 4.4600, 4.5000, True),
            ("mode_transition_end", 4.9800, 5.0200, True),
            ("resistive_connection", 5.9998, 6.0010, False),
            ("resistive_steady_cycle", 6.9600, 7.0000, True),
            ("resistive_disconnection", 7.9998, 8.0110, False),
            ("rectifier_connection", 9.4998, 9.5010, False),
            ("rectifier_steady_cycle", 10.4600, 10.5000, True),
            ("rectifier_disconnection", 11.4998, 11.5110, False),
        ]))
        if case_name == "full_black_start":
            windows.extend(list([
                ("transformer_connection", 12.9998, 13.0010, False),
                ("transformer_first_cycles", 13.0000, 13.0600, True),
                ("synchronization_start", 16.9998, 17.0010, False),
                ("before_expected_grid_connection", 21.3400, 21.3800, True),
            ]))
        else:
            pass
        stop_time: float = get_case_stop_time(case_name)
        windows.append(("final_cycle", stop_time - 0.04, stop_time, True))
    else:
        stop_time = get_case_stop_time(case_name)
        windows.append(("final_cycle", stop_time - 0.04, stop_time, True))
    return windows


def read_windowed_csv(
        csv_path: Path,
        columns: list[str],
        time_column: str,
        windows: list[tuple[str, float, float, bool]],
) -> pd.DataFrame | None:
    """Read exact fixed-step rows belonging to any diagnostic window.

    :param csv_path: Simulink or VeraGrid CSV path.
    :param columns: Minimal columns required for the case.
    :param time_column: Source-specific time column.
    :param windows: Diagnostic time windows.
    :return: Numeric windowed data, or ``None`` when no valid rows exist.
    """
    windowed_chunks: list[pd.DataFrame] = list()
    chunk: pd.DataFrame
    if csv_path.stat().st_size > 0:
        pass
    else:
        print("Result CSV is empty; export did not complete: " + str(csv_path))
        return None
    try:
        chunk_reader: Iterator[pd.DataFrame] = pd.read_csv(
            csv_path,
            usecols=columns,
            chunksize=100000,
        )
    except pd.errors.EmptyDataError:
        print("Result CSV became empty while it was being read: " + str(csv_path))
        return None
    for chunk in chunk_reader:
        numeric_time: pd.Series = pd.to_numeric(chunk[time_column], errors="coerce")
        chunk_times: np.ndarray = numeric_time.to_numpy(dtype=float)
        selected_mask: np.ndarray = np.zeros(len(chunk.index), dtype=bool)
        window: tuple[str, float, float, bool]
        for window in windows:
            selected_mask = np.logical_or(
                selected_mask,
                np.logical_and(chunk_times >= window[1] - 1.0e-12,
                               chunk_times <= window[2] + 1.0e-12),
            )
        if np.any(selected_mask):
            selected: pd.DataFrame = chunk.loc[selected_mask, :].copy()
            column_name: str
            for column_name in columns:
                selected[column_name] = pd.to_numeric(selected[column_name], errors="coerce")
            valid_mask: np.ndarray = np.ones(len(selected.index), dtype=bool)
            for column_name in columns:
                valid_mask = np.logical_and(
                    valid_mask,
                    np.isfinite(selected[column_name].to_numpy(dtype=float)),
                )
            valid_selected: pd.DataFrame = selected.loc[valid_mask, :]
            if len(valid_selected.index) > 0:
                windowed_chunks.append(valid_selected)
            else:
                pass
        else:
            pass
    if len(windowed_chunks) > 0:
        windowed: pd.DataFrame = pd.concat(windowed_chunks, ignore_index=True)
    else:
        print("No rows found in the diagnostic windows of: " + str(csv_path))
        return None
    return windowed


def estimate_integer_sample_lag(
        simulink_values: np.ndarray,
        veragrid_values: np.ndarray,
        maximum_lag_samples: int,
) -> tuple[int, float]:
    """Find the integer lag that minimizes waveform RMSE.

    A positive result means that the VeraGrid waveform occurs later than the
    Simulink waveform. This is a diagnostic only; the main comparison remains
    on absolute benchmark time and is never shifted automatically.

    :param simulink_values: Simulink samples on the common time vector.
    :param veragrid_values: VeraGrid samples on the common time vector.
    :param maximum_lag_samples: Symmetric integer search limit.
    :return: Best VeraGrid lag in samples and its shifted RMSE.
    """
    best_lag: int = 0
    best_rmse: float = np.inf
    lag_samples: int
    for lag_samples in range(-maximum_lag_samples, maximum_lag_samples + 1):
        if lag_samples > 0:
            simulink_overlap: np.ndarray = simulink_values[:-lag_samples]
            veragrid_overlap: np.ndarray = veragrid_values[lag_samples:]
        elif lag_samples < 0:
            advance_samples: int = -lag_samples
            simulink_overlap = simulink_values[advance_samples:]
            veragrid_overlap = veragrid_values[:-advance_samples]
        else:
            simulink_overlap = simulink_values
            veragrid_overlap = veragrid_values
        if simulink_overlap.size >= 3:
            error: np.ndarray = simulink_overlap - veragrid_overlap
            lag_rmse: float = float(np.sqrt(np.mean(error * error)))
            if lag_rmse < best_rmse:
                best_rmse = lag_rmse
                best_lag = lag_samples
            else:
                pass
        else:
            pass
    return best_lag, best_rmse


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
            axis.plot(
                common_time,
                comparison[5],
                color="#0072B2",
                linewidth=1.2,
                label="VeraGrid",
            )
            if comparison[6] < 0.0:
                simulink_label: str = "Simulink (sensor polarity reversed)"
            else:
                simulink_label = "Simulink"
            axis.plot(
                common_time,
                comparison[4],
                color="#D55E00",
                linewidth=1.0,
                linestyle="--",
                label=simulink_label,
            )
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


def get_comparison_result(
        results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]],
        simulink_column: str,
) -> tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]:
    """Return one aligned comparison result by its Simulink source column.

    :param results: Aligned comparison tuples for one benchmark case.
    :param simulink_column: Exact Simulink CSV column to find.
    :return: Matching aligned comparison tuple.
    """
    result: tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]
    for result in results:
        if result[0] == simulink_column:
            return result
        else:
            pass
    raise KeyError("Comparison result is unavailable for Simulink column: " + simulink_column)


def plot_paper_signal(
        axis: Axes,
        common_time: np.ndarray,
        time_mask: np.ndarray,
        results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]],
        simulink_column: str,
        scale: float,
        paper_sign: float,
        line_style: str,
        label: str,
) -> None:
    """Plot one VeraGrid/Simulink pair using the paper's display convention.

    The general comparison keeps network-injection signs. Some paper curves use
    positive load consumption or the raw qd sensor direction, so ``paper_sign``
    restores that presentation without changing comparison metrics.

    :param axis: Matplotlib axis receiving the two aligned curves.
    :param common_time: Shared absolute benchmark time.
    :param time_mask: Samples belonging to the requested paper window.
    :param results: Aligned comparison tuples.
    :param simulink_column: Simulink source column identifying the signal.
    :param scale: Display scaling applied after physical-unit conversion.
    :param paper_sign: Sign used only for the paper-style presentation.
    :param line_style: Shared line style identifying the physical signal.
    :param label: Physical signal label.
    :return: None.
    """
    result: tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]
    result = get_comparison_result(results, simulink_column)
    axis.plot(
        common_time[time_mask],
        paper_sign * result[5][time_mask] * scale,
        color="#0072B2",
        linewidth=1.15,
        linestyle=line_style,
        label="VeraGrid " + label,
    )
    axis.plot(
        common_time[time_mask],
        paper_sign * result[4][time_mask] * scale,
        color="#D55E00",
        linewidth=0.95,
        linestyle=line_style,
        label="Simulink " + label,
    )


def plot_paper_operating_window(
        case_name: str,
        figure_number: int,
        title: str,
        start_time: float,
        end_time: float,
        load_active_power_column: str | None,
        load_reactive_power_column: str | None,
        load_label: str,
        common_time: np.ndarray,
        results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]],
        output_folder: Path,
) -> None:
    """Reproduce the six-panel operating plots used in paper Figs. 6-9.

    :param case_name: Benchmark case name.
    :param figure_number: Original paper figure number.
    :param title: Physical test title.
    :param start_time: Window start in seconds.
    :param end_time: Window end in seconds.
    :param load_active_power_column: Optional added-load active-power column.
    :param load_reactive_power_column: Optional added-load reactive-power column.
    :param load_label: Added-load legend label.
    :param common_time: Shared absolute benchmark time.
    :param results: Aligned comparison tuples.
    :param output_folder: Case-specific comparison folder.
    :return: None.
    """
    time_mask: np.ndarray = np.logical_and(common_time >= start_time, common_time <= end_time)
    if np.any(time_mask):
        pass
    else:
        raise ValueError("No samples are available for paper figure " + str(figure_number))

    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(3, 2, figsize=(15.0, 11.0), sharex=True)

    # Active power and frequency form the first row of every paper result plot.
    plot_paper_signal(axes[0, 0], common_time, time_mask, results, "P_inv", 1.0e-6, 1.0, "-", "RES")
    plot_paper_signal(axes[0, 0], common_time, time_mask, results, "P_lag", 1.0e-6, -1.0, ":", "GFM-L")
    if load_active_power_column is not None:
        plot_paper_signal(
            axes[0, 0], common_time, time_mask, results,
            load_active_power_column, 1.0e-6, -1.0, "-.", load_label,
        )
    else:
        pass
    plot_paper_signal(axes[0, 1], common_time, time_mask, results, "wgen", 1.0, 1.0, "-", "RES")
    plot_paper_signal(axes[0, 1], common_time, time_mask, results, "f_lag", 1.0, 1.0, ":", "GFM-L")

    # Reactive power and rotating-frame voltages reproduce the second row.
    plot_paper_signal(axes[1, 0], common_time, time_mask, results, "Q_inv", 1.0e-6, 1.0, "-", "RES")
    plot_paper_signal(axes[1, 0], common_time, time_mask, results, "Q_lag", 1.0e-6, -1.0, ":", "GFM-L")
    if load_reactive_power_column is not None:
        plot_paper_signal(
            axes[1, 0], common_time, time_mask, results,
            load_reactive_power_column, 1.0e-6, -1.0, "-.", load_label,
        )
    else:
        pass
    plot_paper_signal(axes[1, 1], common_time, time_mask, results, "vqd_gen_1", 1.0e-3, 1.0, "-", "q RES")
    plot_paper_signal(axes[1, 1], common_time, time_mask, results, "vqd_lag_1", 1.0e-3, 1.0, "--", "q GFM-L")
    plot_paper_signal(axes[1, 1], common_time, time_mask, results, "vqd_gen_2", 1.0e-3, 1.0, "-.", "d RES")
    plot_paper_signal(axes[1, 1], common_time, time_mask, results, "vqd_lag_2", 1.0e-3, 1.0, ":", "d GFM-L")

    # q- and d-axis current panels complete the layout used by the paper.
    plot_paper_signal(axes[2, 0], common_time, time_mask, results, "iqdgen_1", 1.0, -1.0, "-", "q RES")
    plot_paper_signal(axes[2, 0], common_time, time_mask, results, "idq_lag_1", 1.0, -1.0, "--", "q GFM-L")
    plot_paper_signal(axes[2, 1], common_time, time_mask, results, "iqdgen_2", 1.0, -1.0, "-.", "d RES")
    plot_paper_signal(axes[2, 1], common_time, time_mask, results, "idq_lag_2", 1.0, -1.0, ":", "d GFM-L")

    axes[0, 0].set_ylabel("P [MW]")
    axes[0, 1].set_ylabel("f [Hz]")
    axes[1, 0].set_ylabel("Q [MVAr]")
    axes[1, 1].set_ylabel("vqd [kV]")
    axes[2, 0].set_ylabel("iq [A]")
    axes[2, 1].set_ylabel("id [A]")
    if figure_number == 6:
        # The large PLL initialization excursion only lasts at the beginning
        # of the test and otherwise hides the frequency changes caused by the
        # startup sequence. Scale Fig. 6 from the post-initialization samples.
        frequency_zoom_mask: np.ndarray = np.logical_and(time_mask, common_time >= 0.25)
        res_frequency_result: tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]
        gfm_frequency_result: tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]
        res_frequency_result = get_comparison_result(results, "wgen")
        gfm_frequency_result = get_comparison_result(results, "f_lag")
        frequency_zoom_values: np.ndarray = np.concatenate((
            res_frequency_result[4][frequency_zoom_mask],
            res_frequency_result[5][frequency_zoom_mask],
            gfm_frequency_result[4][frequency_zoom_mask],
            gfm_frequency_result[5][frequency_zoom_mask],
        ))
        finite_frequency_values: np.ndarray = frequency_zoom_values[
            np.isfinite(frequency_zoom_values)
        ]
        if finite_frequency_values.size > 0:
            frequency_minimum: float = float(np.min(finite_frequency_values))
            frequency_maximum: float = float(np.max(finite_frequency_values))
            frequency_margin: float = max(0.02, 0.05 * (frequency_maximum - frequency_minimum))
            axes[0, 1].set_ylim(
                frequency_minimum - frequency_margin,
                frequency_maximum + frequency_margin,
            )
        else:
            pass
        axes[0, 1].set_title("Frequency detail (post-initialization zoom)")
    else:
        pass
    axis: Axes
    event_time: float
    row_index: int
    column_index: int
    for row_index in range(3):
        for column_index in range(2):
            axis = axes[row_index, column_index]
            for event_time in get_case_event_times(case_name):
                if start_time <= event_time <= end_time:
                    axis.axvline(event_time, color="black", linewidth=0.5, alpha=0.3)
                else:
                    pass
            axis.grid(True, alpha=0.3)
            axis.legend(loc="best", fontsize=7, ncol=2)
            axis.set_xlim(start_time, end_time)
            if row_index == 2:
                axis.set_xlabel("Benchmark time [s]")
            else:
                pass
    figure.suptitle(
        "Paper Fig. " + str(figure_number) + " - " + title
        + " - Simulink vs VeraGrid - " + case_name,
    )
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.97))
    figure.savefig(
        output_folder / ("paper_figure_" + str(figure_number).zfill(2) + "_" + title.lower().replace(" ", "_") + ".png"),
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(figure)


def plot_paper_transformer_inrush(veragrid: pd.DataFrame, output_folder: Path) -> None:
    """Create paper Fig. 10 from the available transformer LV currents.

    The supplied Simulink CSV does not contain the transformer low-voltage-side
    current used by Fig. 10; ``iabc_grid`` is measured on the 110 kV grid side
    beyond open breaker S0. The figure therefore shows the three exact VeraGrid
    transformer LV currents without presenting a false cross-terminal overlay.

    :param veragrid: Sampled complete-case VeraGrid results.
    :param output_folder: Case-specific comparison folder.
    :return: None.
    """
    time_values: np.ndarray = veragrid["time_s"].to_numpy(dtype=float)
    time_mask: np.ndarray = np.logical_and(time_values >= 12.8, time_values <= 16.0)
    figure: Figure
    axis: Axes
    figure, axis = plt.subplots(figsize=(13.0, 5.5))
    phase_name: str
    phase_color: str
    for phase_name, phase_color in list([("a", "red"), ("b", "blue"), ("c", "gold")]):
        current_column: str = "transformer_lv_current_" + phase_name + " [A]"
        axis.plot(
            time_values[time_mask],
            veragrid[current_column].to_numpy(dtype=float)[time_mask],
            color=phase_color,
            linewidth=1.0,
            label="VeraGrid phase " + phase_name.upper(),
        )
    axis.axvline(13.0, color="black", linewidth=0.8, linestyle="--", label="S1 closes")
    axis.set_xlabel("Benchmark time [s]")
    axis.set_ylabel("Transformer LV current [A]")
    axis.set_title("Paper Fig. 10 - transformer inrush currents - VeraGrid")
    axis.grid(True, alpha=0.3)
    axis.legend(loc="best")
    figure.tight_layout()
    figure.savefig(output_folder / "paper_figure_10_transformer_inrush.png", dpi=180, bbox_inches="tight")
    plt.close(figure)


def integrate_angle_from_frequency(time_values: np.ndarray, frequency_hz: np.ndarray) -> np.ndarray:
    """Reconstruct Simulink's sampled trapezoidal angle from frequency.

    :param time_values: Monotonic sample times in seconds.
    :param frequency_hz: Electrical frequency samples in hertz.
    :return: Relative electrical angle in radians, starting half a sample ahead.
    """
    angle_rad: np.ndarray = np.zeros_like(time_values)
    if time_values.size >= 2:
        time_steps: np.ndarray = np.diff(time_values)
        mean_frequency_hz: np.ndarray = 0.5 * (frequency_hz[:-1] + frequency_hz[1:])
        # Simulink's automatic initialization of a trapezoidal Discrete-Time
        # Integrator reports its first output after half of the first fixed
        # step. Subsequent samples use the ordinary trapezoidal accumulation.
        angle_rad[0] = np.pi * frequency_hz[0] * time_steps[0]
        angle_rad[1:] = angle_rad[0] + np.cumsum(
            2.0 * np.pi * mean_frequency_hz * time_steps
        )
    else:
        pass
    return angle_rad


def plot_paper_grid_synchronization(
        common_time: np.ndarray,
        results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]],
        simulink: pd.DataFrame,
        veragrid: pd.DataFrame,
        output_folder: Path,
) -> None:
    """Create paper Fig. 11 with phase difference and GFM-L frequency.

    Simulink exports the grid PLL angle and GFM-L frequency but not the GFM-L
    angle. Its relative angle is therefore reconstructed by trapezoidal
    integration on the same fixed-step samples used for the plotted frequency.

    :param common_time: Shared comparison time.
    :param results: Aligned comparison tuples.
    :param simulink: Sampled Simulink results.
    :param veragrid: Sampled VeraGrid results.
    :param output_folder: Case-specific comparison folder.
    :return: None.
    """
    simulink_time: np.ndarray = simulink["time"].to_numpy(dtype=float)
    simulink_grid_angle: np.ndarray = np.unwrap(simulink["grid_angle"].to_numpy(dtype=float))
    simulink_gfm_frequency: np.ndarray = simulink["f_lag"].to_numpy(dtype=float)
    simulink_gfm_angle: np.ndarray = integrate_angle_from_frequency(simulink_time, simulink_gfm_frequency)
    simulink_angle_difference: np.ndarray = np.angle(np.exp(
        1j * (simulink_grid_angle - simulink_gfm_angle)
    ))
    simulink_angle_common: np.ndarray = np.interp(common_time, simulink_time, simulink_angle_difference)

    veragrid_time: np.ndarray = veragrid["time_s"].to_numpy(dtype=float)
    veragrid_angle_difference: np.ndarray = np.interp(
        common_time,
        veragrid_time,
        veragrid["phase_difference [rad]"].to_numpy(dtype=float),
    )
    frequency_result: tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]
    frequency_result = get_comparison_result(results, "f_lag")
    time_mask: np.ndarray = common_time >= 16.5

    figure: Figure
    angle_axis: Axes
    frequency_axis: Axes
    figure, angle_axis = plt.subplots(figsize=(13.0, 6.0))
    frequency_axis = angle_axis.twinx()
    angle_axis.plot(
        common_time[time_mask],
        np.rad2deg(veragrid_angle_difference[time_mask]),
        color="#0072B2",
        linewidth=1.3,
        label="VeraGrid phase difference",
    )
    angle_axis.plot(
        common_time[time_mask],
        np.rad2deg(simulink_angle_common[time_mask]),
        color="#D55E00",
        linewidth=1.0,
        linestyle="--",
        label="Simulink phase difference (reconstructed)",
    )
    frequency_axis.plot(
        common_time[time_mask],
        frequency_result[5][time_mask],
        color="#009E73",
        linewidth=1.3,
        label="VeraGrid GFM-L frequency",
    )
    frequency_axis.plot(
        common_time[time_mask],
        frequency_result[4][time_mask],
        color="#CC79A7",
        linewidth=1.0,
        linestyle="--",
        label="Simulink GFM-L frequency",
    )

    breaker_status: np.ndarray = veragrid["s0_closed [boolean]"].to_numpy(dtype=float)
    closed_indices: np.ndarray = np.flatnonzero(breaker_status >= 0.5)
    if closed_indices.size > 0:
        close_time: float = float(veragrid_time[int(closed_indices[0])])
        angle_axis.axvline(close_time, color="black", linewidth=0.8, linestyle="--", label="VeraGrid S0 closes")
        angle_axis.axvspan(17.0, close_time, color="tab:blue", alpha=0.06)
        angle_axis.axvspan(close_time, float(common_time[-1]), color="tab:purple", alpha=0.06)
    else:
        close_time = float(common_time[-1])
        angle_axis.axvspan(17.0, close_time, color="tab:blue", alpha=0.06)
    angle_axis.axvspan(16.5, 17.0, color="tab:green", alpha=0.06)
    angle_axis.axvline(17.0, color="black", linewidth=0.7, alpha=0.5)
    angle_axis.set_xlim(16.5, float(common_time[-1]))
    angle_axis.set_xlabel("Benchmark time [s]")
    angle_axis.set_ylabel("Grid - GFM-L phase difference [deg]", color="tab:blue")
    frequency_axis.set_ylabel("GFM-L frequency [Hz]", color="tab:orange")
    angle_axis.grid(True, alpha=0.3)
    angle_axis.legend(loc="upper left", fontsize=8)
    frequency_axis.legend(loc="upper right", fontsize=8)
    figure.suptitle("Paper Fig. 11 - grid synchronization - Simulink vs VeraGrid")
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.96))
    figure.savefig(output_folder / "paper_figure_11_grid_synchronization.png", dpi=180, bbox_inches="tight")
    plt.close(figure)


def plot_paper_figures(
        case_name: str,
        common_time: np.ndarray,
        results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]],
        simulink: pd.DataFrame,
        veragrid: pd.DataFrame,
        output_folder: Path,
) -> None:
    """Generate every simulation-result figure from the paper for Cases 3-4.

    :param case_name: Benchmark case name.
    :param common_time: Shared absolute benchmark time.
    :param results: Aligned comparison tuples.
    :param simulink: Sampled Simulink results.
    :param veragrid: Sampled VeraGrid results.
    :param output_folder: Case-specific comparison folder.
    :return: None.
    """
    if case_name == "island_load_tests" or case_name == "full_black_start":
        plot_paper_operating_window(
            case_name, 6, "startup coordination", 0.0, 6.0,
            None, None, "", common_time, results, output_folder,
        )
        plot_paper_operating_window(
            case_name, 7, "resistive load", 5.5, 9.0,
            "P_rload", "Q_rload", "R load", common_time, results, output_folder,
        )
        plot_paper_operating_window(
            case_name, 8, "diode rectifier load", 9.0, 12.5,
            "P_diload", "Q_diload", "rectifier", common_time, results, output_folder,
        )
    else:
        pass

    if case_name == "full_black_start":
        plot_paper_operating_window(
            case_name, 9, "transformer connection", 12.5, 16.0,
            None, None, "", common_time, results, output_folder,
        )
        plot_paper_transformer_inrush(veragrid, output_folder)
        plot_paper_grid_synchronization(common_time, results, simulink, veragrid, output_folder)
    else:
        pass


def plot_diagnostic_group(
        case_name: str,
        window_label: str,
        common_time: np.ndarray,
        group_results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]],
        output_folder: Path,
) -> None:
    """Write one full-resolution overlay for a signal group and short window.

    :param case_name: Benchmark case name.
    :param window_label: Filesystem-safe diagnostic-window label.
    :param common_time: Exact fixed-step comparison time.
    :param group_results: Aligned signals belonging to one plot group.
    :param output_folder: Case-specific output folder.
    :return: None.
    """
    signal_count: int = len(group_results)
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(
        signal_count,
        1,
        figsize=(14.0, max(3.0 * signal_count, 5.0)),
        squeeze=False,
        sharex=True,
    )
    signal_index: int
    for signal_index in range(signal_count):
        comparison: tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]
        comparison = group_results[signal_index]
        axis: Axes = axes[signal_index, 0]
        axis.plot(
            common_time,
            comparison[5],
            color="#0072B2",
            linewidth=1.3,
            label="VeraGrid",
        )
        if comparison[6] < 0.0:
            simulink_label: str = "Simulink (sensor polarity reversed)"
        else:
            simulink_label = "Simulink"
        axis.plot(
            common_time,
            comparison[4],
            color="#D55E00",
            linewidth=1.1,
            linestyle="--",
            label=simulink_label,
        )
        axis.set_ylabel(comparison[1] + " [" + comparison[2] + "]")
        axis.grid(True, alpha=0.3)
        axis.legend(loc="best")
    axes[signal_count - 1, 0].set_xlabel("Benchmark time [s]")
    group_name: str = group_results[0][3]
    figure.suptitle(
        "Simulink vs VeraGrid - " + case_name + " - "
        + group_name.replace("_", " ") + " - " + window_label.replace("_", " ")
        + " (10 us samples)"
    )
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.98))
    figure.savefig(
        output_folder / ("full_resolution_" + window_label + "_" + group_name + ".png"),
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(figure)


def write_full_resolution_diagnostics(
        case_name: str,
        simulink: pd.DataFrame,
        veragrid: pd.DataFrame,
        specifications: list[tuple[str, str, str, str, str, float, float, float, bool]],
        windows: list[tuple[str, float, float, bool]],
        output_folder: Path,
) -> None:
    """Plot exact-sample windows and report integer timing/phase offsets.

    Event-window lag is calculated from first differences so ramp timing is
    separated from amplitude error. Sinusoidal-window lag is calculated from
    the waveform itself and also expressed as electrical degrees at 50 Hz.

    :param case_name: Benchmark case name.
    :param simulink: Exact Simulink rows retained in diagnostic windows.
    :param veragrid: Exact VeraGrid rows retained in diagnostic windows.
    :param specifications: Explicit channel mappings.
    :param windows: Full-resolution diagnostic windows.
    :param output_folder: Case-specific output folder.
    :return: None.
    """
    output_folder.mkdir(parents=True, exist_ok=True)
    report_rows: list[tuple[str, str, str, str, int, float, float, float, float]] = list()
    window: tuple[str, float, float, bool]
    for window in windows:
        simulink_mask: np.ndarray = np.logical_and(
            simulink["time"].to_numpy(dtype=float) >= window[1] - 1.0e-12,
            simulink["time"].to_numpy(dtype=float) <= window[2] + 1.0e-12,
        )
        veragrid_mask: np.ndarray = np.logical_and(
            veragrid["time_s"].to_numpy(dtype=float) >= window[1] - 1.0e-12,
            veragrid["time_s"].to_numpy(dtype=float) <= window[2] + 1.0e-12,
        )
        simulink_window: pd.DataFrame = simulink.loc[simulink_mask, :]
        veragrid_window: pd.DataFrame = veragrid.loc[veragrid_mask, :]
        if len(simulink_window.index) >= 3 and len(veragrid_window.index) >= 3:
            common_time: np.ndarray
            results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]]
            common_time, results = compare_signals(simulink_window, veragrid_window, specifications)
            if common_time.size >= 3:
                sample_time: float = float(np.median(np.diff(common_time)))
            else:
                sample_time = 1.0e-5
            if window[3]:
                diagnostic_kind: str = "sinusoidal_phase"
                target_groups: list[str] = list(["res_terminal_abc", "gfm_terminal_abc"])
                maximum_lag_samples: int = 1000
                if window[0] == "resistive_steady_cycle":
                    target_groups.append("resistive_terminal_abc")
                elif window[0] == "rectifier_steady_cycle":
                    target_groups.append("rectifier_terminal_abc")
                elif window[0] == "before_expected_grid_connection" or window[0] == "final_cycle":
                    if case_name == "full_black_start":
                        target_groups.append("grid_terminal_abc")
                    else:
                        pass
                else:
                    pass
            else:
                diagnostic_kind = "event_slope"
                target_groups = list(["res_power_frequency", "gfm_power_frequency"])
                maximum_lag_samples = 20
                if window[0] == "gfm_connection":
                    # Show the exact voltage available on both sides of S3
                    # together with the abc currents that reveal any inrush.
                    target_groups.extend(list(["res_terminal_abc", "gfm_terminal_abc"]))
                elif window[0] == "resistive_connection" or window[0] == "resistive_disconnection":
                    target_groups.extend(list(["disturbance_load_power", "resistive_terminal_abc"]))
                elif window[0] == "rectifier_connection" or window[0] == "rectifier_disconnection":
                    target_groups.extend(list(["disturbance_load_power", "rectifier_terminal_abc"]))
                elif window[0] == "synchronization_start":
                    target_groups.extend(list(["grid_power", "grid_angle", "grid_frequency"]))
                else:
                    pass
            group_name: str
            for group_name in target_groups:
                group_results: list[tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]] = list()
                result: tuple[str, str, str, str, np.ndarray, np.ndarray, float, float, float, float]
                for result in results:
                    if result[3] == group_name:
                        group_results.append(result)
                    else:
                        pass
                if len(group_results) > 0:
                    plot_diagnostic_group(
                        case_name,
                        window[0],
                        common_time,
                        group_results,
                        output_folder,
                    )
                else:
                    pass
                for result in group_results:
                    if window[3]:
                        simulink_analysis: np.ndarray = result[4]
                        veragrid_analysis: np.ndarray = result[5]
                    else:
                        simulink_analysis = np.diff(result[4])
                        veragrid_analysis = np.diff(result[5])
                    best_lag: int
                    shifted_rmse: float
                    best_lag, shifted_rmse = estimate_integer_sample_lag(
                        simulink_analysis,
                        veragrid_analysis,
                        maximum_lag_samples,
                    )
                    lag_microseconds: float = best_lag * sample_time * 1.0e6
                    if window[3]:
                        phase_degrees: float = best_lag * sample_time * 50.0 * 360.0
                    else:
                        phase_degrees = np.nan
                    report_rows.append((
                        diagnostic_kind,
                        window[0],
                        result[0],
                        result[1],
                        best_lag,
                        lag_microseconds,
                        phase_degrees,
                        result[8],
                        shifted_rmse,
                    ))
        else:
            print("Insufficient full-resolution rows for window: " + window[0])
    report: pd.DataFrame = pd.DataFrame(report_rows, columns=list([
        "diagnostic_kind",
        "window",
        "simulink_column",
        "signal",
        "veragrid_lag_samples",
        "veragrid_lag_microseconds",
        "phase_shift_degrees_at_50_hz",
        "unshifted_waveform_rmse",
        "best_shifted_analysis_rmse",
    ]))
    report.to_csv(output_folder / "sample_alignment_summary.csv", index=False)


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
        if ("well_initialized=True" in solver_status
                and "converged=True" in solver_status
                and "results_saved=True" in solver_status):
            pass
        else:
            print("WARNING: VeraGrid simulation or result export is incomplete: "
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
    if simulink_path.stat().st_size > 0 and veragrid_path.stat().st_size > 0:
        pass
    else:
        if simulink_path.stat().st_size == 0:
            print("Simulink result CSV is empty: " + str(simulink_path))
        else:
            pass
        if veragrid_path.stat().st_size == 0:
            print(
                "VeraGrid result CSV is empty because result export did not complete: "
                + str(veragrid_path)
            )
        else:
            pass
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
    add_case_auxiliary_columns(case_name, veragrid_columns)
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
    plot_paper_figures(
        case_name,
        common_time,
        results,
        simulink,
        veragrid,
        output_folder,
    )
    write_reports(
        case_name,
        specifications,
        results,
        common_time,
        simulink_path,
        veragrid_path,
        output_folder,
    )
    # Read the short diagnostic windows a second time without decimation. This
    # keeps the overview lightweight while preserving exact 10 us event and
    # sinusoidal timing in the dedicated plots and alignment report.
    diagnostic_windows: list[tuple[str, float, float, bool]] = get_full_resolution_windows(case_name)
    simulink_windowed_optional: pd.DataFrame | None = read_windowed_csv(
        simulink_path,
        simulink_columns,
        "time",
        diagnostic_windows,
    )
    veragrid_windowed_optional: pd.DataFrame | None = read_windowed_csv(
        veragrid_path,
        veragrid_columns,
        "time_s",
        diagnostic_windows,
    )
    if simulink_windowed_optional is not None and veragrid_windowed_optional is not None:
        write_full_resolution_diagnostics(
            case_name,
            simulink_windowed_optional,
            veragrid_windowed_optional,
            specifications,
            diagnostic_windows,
            output_folder,
        )
    else:
        print("Full-resolution diagnostic windows could not be generated for: " + case_name)
    print("Compared case " + case_name + ": " + str(output_folder))
    return True


if __name__ == "__main__":
    raise SystemExit(main())
else:
    pass
