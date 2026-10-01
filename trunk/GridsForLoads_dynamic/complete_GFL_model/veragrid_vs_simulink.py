# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Compare the final operational cycle of the complete GFL model in both tools."""

from io import StringIO
from pathlib import Path
from typing import BinaryIO

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


class ComparisonSpec:
    """Describe one physically equivalent Simulink and VeraGrid CSV column.

    Both exporters use the same column name. The remaining metadata controls
    plot grouping, units and whether a sensor-orientation correction is valid.

    :param column_name: Column present in both CSV files.
    :param display_name: Human-readable signal name used in plots.
    :param unit: Physical unit written on the vertical axis.
    :param group_name: File stem of the plot containing this signal.
    :param allow_polarity_flip: Whether a reversed Simulink sensor is physically equivalent.
    :param compare_relative_angle: Whether to unwrap and remove the initial angular offset.
    """

    __slots__ = (
        "_column_name",
        "_display_name",
        "_unit",
        "_group_name",
        "_allow_polarity_flip",
        "_compare_relative_angle",
    )

    def __init__(
            self,
            column_name: str,
            display_name: str,
            unit: str,
            group_name: str,
            allow_polarity_flip: bool,
            compare_relative_angle: bool = False,
    ) -> None:
        """Initialize one comparison specification.

        :param column_name: Column present in both CSV files.
        :param display_name: Human-readable signal name used in plots.
        :param unit: Physical unit written on the vertical axis.
        :param group_name: File stem of the plot containing this signal.
        :param allow_polarity_flip: Whether a reversed sensor is equivalent.
        :param compare_relative_angle: Whether to compare angular displacement from the window start.
        :return: None.
        """
        self._column_name: str = column_name
        self._display_name: str = display_name
        self._unit: str = unit
        self._group_name: str = group_name
        self._allow_polarity_flip: bool = allow_polarity_flip
        self._compare_relative_angle: bool = compare_relative_angle

    def get_column_name(self) -> str:
        """Return the shared CSV column name.

        :return: CSV column name.
        """
        return self._column_name

    def get_display_name(self) -> str:
        """Return the human-readable signal name.

        :return: Signal name used in plots.
        """
        return self._display_name

    def get_unit(self) -> str:
        """Return the physical signal unit.

        :return: Unit label.
        """
        return self._unit

    def get_group_name(self) -> str:
        """Return the output plot group.

        :return: Plot file stem.
        """
        return self._group_name

    def allows_polarity_flip(self) -> bool:
        """Return whether sensor polarity may be reversed.

        :return: ``True`` when a sign correction is physically admissible.
        """
        return self._allow_polarity_flip

    def compares_relative_angle(self) -> bool:
        """Return whether the channel uses relative unwrapped angles.

        :return: ``True`` when arbitrary whole-cycle offsets must be removed.
        """
        return self._compare_relative_angle


class ComparisonResult:
    """Store one aligned signal pair and its numerical error metrics.

    :param specification: Metadata describing the compared variable.
    :param simulink_values: Aligned Simulink values after polarity mapping.
    :param veragrid_values: VeraGrid values interpolated to the common time.
    :param simulink_multiplier: Polarity multiplier applied to Simulink.
    :param mean_absolute_error: Mean absolute error in the physical unit.
    :param root_mean_square_error: Root mean square error in the physical unit.
    :param normalized_error: RMSE divided by the VeraGrid RMS value.
    :param maximum_absolute_error: Maximum absolute pointwise error.
    """

    __slots__ = (
        "_specification",
        "_simulink_values",
        "_veragrid_values",
        "_simulink_multiplier",
        "_mean_absolute_error",
        "_root_mean_square_error",
        "_normalized_error",
        "_maximum_absolute_error",
    )

    def __init__(
            self,
            specification: ComparisonSpec,
            simulink_values: np.ndarray,
            veragrid_values: np.ndarray,
            simulink_multiplier: float,
            mean_absolute_error: float,
            root_mean_square_error: float,
            normalized_error: float,
            maximum_absolute_error: float,
    ) -> None:
        """Initialize one aligned comparison result.

        :param specification: Metadata describing the compared variable.
        :param simulink_values: Aligned and polarity-mapped Simulink values.
        :param veragrid_values: Interpolated VeraGrid values.
        :param simulink_multiplier: Polarity multiplier applied to Simulink.
        :param mean_absolute_error: Mean absolute error.
        :param root_mean_square_error: Root mean square error.
        :param normalized_error: RMSE divided by VeraGrid RMS.
        :param maximum_absolute_error: Maximum absolute error.
        :return: None.
        """
        self._specification: ComparisonSpec = specification
        self._simulink_values: np.ndarray = simulink_values
        self._veragrid_values: np.ndarray = veragrid_values
        self._simulink_multiplier: float = simulink_multiplier
        self._mean_absolute_error: float = mean_absolute_error
        self._root_mean_square_error: float = root_mean_square_error
        self._normalized_error: float = normalized_error
        self._maximum_absolute_error: float = maximum_absolute_error

    def get_specification(self) -> ComparisonSpec:
        """Return the signal metadata.

        :return: Comparison specification.
        """
        return self._specification

    def get_simulink_values(self) -> np.ndarray:
        """Return aligned Simulink values.

        :return: Polarity-mapped Simulink series.
        """
        return self._simulink_values

    def get_veragrid_values(self) -> np.ndarray:
        """Return aligned VeraGrid values.

        :return: Interpolated VeraGrid series.
        """
        return self._veragrid_values

    def get_simulink_multiplier(self) -> float:
        """Return the applied Simulink polarity multiplier.

        :return: Either ``+1`` or ``-1``.
        """
        return self._simulink_multiplier

    def get_mean_absolute_error(self) -> float:
        """Return the mean absolute error.

        :return: Mean absolute error in the physical unit.
        """
        return self._mean_absolute_error

    def get_root_mean_square_error(self) -> float:
        """Return the root mean square error.

        :return: RMSE in the physical unit.
        """
        return self._root_mean_square_error

    def get_normalized_error(self) -> float:
        """Return the normalized RMSE.

        :return: RMSE divided by VeraGrid RMS.
        """
        return self._normalized_error

    def get_maximum_absolute_error(self) -> float:
        """Return the maximum absolute error.

        :return: Maximum pointwise error in the physical unit.
        """
        return self._maximum_absolute_error


def get_comparison_specs() -> list[ComparisonSpec]:
    """Return the complete mapping obtained from the Simulink ``To Workspace`` blocks.

    Vector-valued Simulink timeseries use the suffixes generated by
    ``save_to_csv.mlx``. The ``iqd`` signals are ordered q then d in the source
    model even though the GFM workspace variable is named ``idq_lag``.

    :return: Ordered comparison specifications for all meaningful exported channels.
    """
    specifications: list[ComparisonSpec] = list([
        ComparisonSpec("vabc_inv_1", "RES terminal voltage A", "V", "01_res_terminal_abc", False),
        ComparisonSpec("vabc_inv_2", "RES terminal voltage B", "V", "01_res_terminal_abc", False),
        ComparisonSpec("vabc_inv_3", "RES terminal voltage C", "V", "01_res_terminal_abc", False),
        ComparisonSpec("iabc_inv_1", "RES terminal current A", "A", "01_res_terminal_abc", True),
        ComparisonSpec("iabc_inv_2", "RES terminal current B", "A", "01_res_terminal_abc", True),
        ComparisonSpec("iabc_inv_3", "RES terminal current C", "A", "01_res_terminal_abc", True),
        ComparisonSpec("wgen", "RES control angular frequency", "rad/s", "02_res_control_and_power", False),
        ComparisonSpec("iqdgen_1", "RES q-axis current", "A", "02_res_control_and_power", True),
        ComparisonSpec("iqdgen_2", "RES d-axis current", "A", "02_res_control_and_power", True),
        ComparisonSpec("vqd_gen_1", "RES q-axis voltage", "V", "02_res_control_and_power", False),
        ComparisonSpec("vqd_gen_2", "RES d-axis voltage", "V", "02_res_control_and_power", False),
        ComparisonSpec("P_inv", "RES active power", "W", "02_res_control_and_power", True),
        ComparisonSpec("Q_inv", "RES reactive power", "var", "02_res_control_and_power", True),
        ComparisonSpec("vabc_lag_1", "GFM-load terminal voltage A", "V", "03_gfm_terminal_abc", False),
        ComparisonSpec("vabc_lag_2", "GFM-load terminal voltage B", "V", "03_gfm_terminal_abc", False),
        ComparisonSpec("vabc_lag_3", "GFM-load terminal voltage C", "V", "03_gfm_terminal_abc", False),
        ComparisonSpec("iabc_lag_1", "GFM-load terminal current A", "A", "03_gfm_terminal_abc", True),
        ComparisonSpec("iabc_lag_2", "GFM-load terminal current B", "A", "03_gfm_terminal_abc", True),
        ComparisonSpec("iabc_lag_3", "GFM-load terminal current C", "A", "03_gfm_terminal_abc", True),
        ComparisonSpec("P_lag", "GFM-load active power", "W", "04_gfm_control_and_power", True),
        ComparisonSpec("Q_lag", "GFM-load reactive power", "var", "04_gfm_control_and_power", True),
        ComparisonSpec("f_lag", "GFM internal frequency", "Hz", "04_gfm_control_and_power", False),
        ComparisonSpec("w_lag", "GFM internal angular frequency", "rad/s", "04_gfm_control_and_power", False),
        ComparisonSpec("idq_lag_1", "GFM q-axis current", "A", "04_gfm_control_and_power", True),
        ComparisonSpec("idq_lag_2", "GFM d-axis current", "A", "04_gfm_control_and_power", True),
        ComparisonSpec("vqd_lag_1", "GFM q-axis voltage", "V", "04_gfm_control_and_power", False),
        ComparisonSpec("vqd_lag_2", "GFM d-axis voltage", "V", "04_gfm_control_and_power", False),
        ComparisonSpec("lag_w", "GFM terminal PLL angular frequency", "rad/s", "04_gfm_control_and_power", False),
        ComparisonSpec("vabc_grid_1", "Grid-side voltage A", "V", "05_grid_terminal_abc", False),
        ComparisonSpec("vabc_grid_2", "Grid-side voltage B", "V", "05_grid_terminal_abc", False),
        ComparisonSpec("vabc_grid_3", "Grid-side voltage C", "V", "05_grid_terminal_abc", False),
        ComparisonSpec("iabc_grid_1", "Grid-side current A", "A", "05_grid_terminal_abc", True),
        ComparisonSpec("iabc_grid_2", "Grid-side current B", "A", "05_grid_terminal_abc", True),
        ComparisonSpec("iabc_grid_3", "Grid-side current C", "A", "05_grid_terminal_abc", True),
        ComparisonSpec("P_grid", "Grid active power", "W", "06_grid_power_and_angle", True),
        ComparisonSpec("Q_grid", "Grid reactive power", "var", "06_grid_power_and_angle", True),
        ComparisonSpec("grid_angle", "Grid electrical angle", "rad", "06_grid_power_and_angle", False, True),
        ComparisonSpec("grid_w", "Grid angular frequency", "rad/s", "06_grid_power_and_angle", False),
        ComparisonSpec("vabc_diload_1", "Rectifier terminal voltage A", "V", "07_rectifier_terminal_abc", False),
        ComparisonSpec("vabc_diload_2", "Rectifier terminal voltage B", "V", "07_rectifier_terminal_abc", False),
        ComparisonSpec("vabc_diload_3", "Rectifier terminal voltage C", "V", "07_rectifier_terminal_abc", False),
        ComparisonSpec("iabc_diload_1", "Rectifier terminal current A", "A", "07_rectifier_terminal_abc", True),
        ComparisonSpec("iabc_diload_2", "Rectifier terminal current B", "A", "07_rectifier_terminal_abc", True),
        ComparisonSpec("iabc_diload_3", "Rectifier terminal current C", "A", "07_rectifier_terminal_abc", True),
        ComparisonSpec("P_diload", "Rectifier active power", "W", "08_rectifier_power", True),
        ComparisonSpec("Q_diload", "Rectifier reactive power", "var", "08_rectifier_power", True),
        ComparisonSpec("vabc_rload_1", "Resistive-load terminal voltage A", "V", "09_resistive_terminal_abc", False),
        ComparisonSpec("vabc_rload_2", "Resistive-load terminal voltage B", "V", "09_resistive_terminal_abc", False),
        ComparisonSpec("vabc_rload_3", "Resistive-load terminal voltage C", "V", "09_resistive_terminal_abc", False),
        ComparisonSpec("iabc_rload_1", "Resistive-load terminal current A", "A", "09_resistive_terminal_abc", True),
        ComparisonSpec("iabc_rload_2", "Resistive-load terminal current B", "A", "09_resistive_terminal_abc", True),
        ComparisonSpec("iabc_rload_3", "Resistive-load terminal current C", "A", "09_resistive_terminal_abc", True),
        ComparisonSpec("P_rload", "Resistive-load active power", "W", "10_resistive_power", True),
        ComparisonSpec("Q_rload", "Resistive-load reactive power", "var", "10_resistive_power", True),
    ])
    return specifications


def read_final_csv_window(csv_path: Path, window_duration_s: float) -> pd.DataFrame | None:
    """Read only the final result window from a potentially multi-gigabyte CSV.

    The Simulink export contains roughly three million rows for the 30-second
    run. Reading its last 16 MiB provides several complete 50 Hz cycles at the
    configured 10 microsecond sample time while keeping memory usage bounded.

    :param csv_path: Result CSV produced by Simulink or VeraGrid.
    :param window_duration_s: Required duration at the end of the file.
    :return: Final CSV window including every column, or ``None`` when invalid.
    """
    maximum_tail_bytes: int = 16 * 1024 * 1024
    file_size_bytes: int = csv_path.stat().st_size
    input_file: BinaryIO = csv_path.open("rb")
    try:
        header_bytes: bytes = input_file.readline()
        header_end_position: int = input_file.tell()
        tail_start_position: int = max(
            header_end_position,
            file_size_bytes - maximum_tail_bytes,
        )
        input_file.seek(tail_start_position)
        tail_bytes: bytes = input_file.read()
    finally:
        input_file.close()

    header_text: str = header_bytes.decode("utf-8-sig").rstrip("\r\n")
    tail_text: str = tail_bytes.decode("utf-8")
    if tail_start_position > header_end_position:
        # The first bytes normally start in the middle of one numeric record.
        # Discard that partial record before giving the text to the CSV parser.
        first_newline_index: int = tail_text.find("\n")
        if first_newline_index >= 0:
            tail_text = tail_text[first_newline_index + 1:]
        else:
            print("Unable to locate a complete CSV row near the end of: " + str(csv_path))
            return None
    else:
        pass

    csv_text: str = header_text + "\n" + tail_text
    final_frame: pd.DataFrame = pd.read_csv(StringIO(csv_text))
    if "time" in final_frame.columns:
        pass
    else:
        print("Missing time column in: " + str(csv_path))
        return None

    time_values: np.ndarray = pd.to_numeric(
        final_frame["time"], errors="coerce",
    ).to_numpy(dtype=float)
    if time_values.size >= 2 and np.all(np.isfinite(time_values)):
        pass
    else:
        print("Invalid time values in the final CSV window: " + str(csv_path))
        return None

    available_duration_s: float = float(time_values[-1] - time_values[0])
    if available_duration_s + 1.0e-12 >= window_duration_s:
        pass
    else:
        print(
            "The bounded final CSV read does not contain "
            + str(window_duration_s)
            + " seconds: "
            + str(csv_path)
        )
        return None

    # Retain exactly the requested final interval so later validation and plots
    # operate on a small, predictable number of samples.
    window_start_s: float = float(time_values[-1] - window_duration_s)
    window_mask: np.ndarray = time_values >= window_start_s - 1.0e-12
    window_frame: pd.DataFrame = final_frame.loc[window_mask, :].reset_index(drop=True)
    return window_frame


def validate_columns(
        frame: pd.DataFrame,
        specifications: list[ComparisonSpec],
        source_name: str,
) -> bool:
    """Check that a CSV has one unique finite numeric column for every mapped signal.

    :param frame: Loaded CSV table.
    :param specifications: Required variable mapping.
    :param source_name: Source label used in diagnostics.
    :return: ``True`` when the complete schema and all values are valid.
    """
    valid: bool = True
    if frame.columns.duplicated().any():
        print("Duplicated CSV columns in " + source_name)
        valid = False
    else:
        pass

    required_columns: list[str] = ["time"] * (len(specifications) + 1)
    required_columns[0] = "time"
    specification_index: int
    for specification_index in range(len(specifications)):
        required_columns[specification_index + 1] = specifications[specification_index].get_column_name()

    column_name: str
    for column_name in required_columns:
        if column_name in frame.columns:
            numeric_values: np.ndarray = pd.to_numeric(
                frame[column_name], errors="coerce",
            ).to_numpy(dtype=float)
            if np.all(np.isfinite(numeric_values)):
                pass
            else:
                print("Non-finite or non-numeric values in " + source_name + ": " + column_name)
                valid = False
        else:
            print("Missing column in " + source_name + ": " + column_name)
            valid = False
    return valid


def validate_time(time_values: np.ndarray, source_name: str, window_duration_s: float) -> bool:
    """Validate time ordering and the duration required for final-cycle alignment.

    :param time_values: Numeric CSV time vector.
    :param source_name: Source label used in diagnostics.
    :param window_duration_s: Required final comparison duration.
    :return: ``True`` when time is strictly increasing and long enough.
    """
    valid: bool = True
    if time_values.size >= 2:
        pass
    else:
        print("Fewer than two time samples in " + source_name)
        valid = False

    if valid and np.all(np.diff(time_values) > 0.0):
        pass
    else:
        if valid:
            print("Time must be strictly increasing in " + source_name)
            valid = False
        else:
            pass

    if valid and time_values[-1] - time_values[0] + 1.0e-12 >= window_duration_s:
        pass
    else:
        if valid:
            print(source_name + " does not contain the requested final comparison window.")
            valid = False
        else:
            pass
    return valid


def choose_simulink_multiplier(
        simulink_values: np.ndarray,
        veragrid_values: np.ndarray,
        allow_polarity_flip: bool,
) -> float:
    """Choose a transparent sensor-polarity mapping when the channel permits it.

    Only ``+1`` and ``-1`` are considered, so this step cannot hide magnitude,
    timing or waveform errors. The selected multiplier is recorded in the CSV
    summary and in every affected plot legend.

    :param simulink_values: Raw aligned Simulink values.
    :param veragrid_values: Aligned VeraGrid values.
    :param allow_polarity_flip: Whether sensor orientation may be reversed.
    :return: Simulink multiplier, either ``+1`` or ``-1``.
    """
    if allow_polarity_flip:
        same_error: float = float(np.sqrt(np.mean((simulink_values - veragrid_values) ** 2)))
        reversed_error: float = float(np.sqrt(np.mean((-simulink_values - veragrid_values) ** 2)))
        if same_error <= reversed_error:
            return 1.0
        else:
            return -1.0
    else:
        return 1.0


def build_comparison_results(
        simulink_frame: pd.DataFrame,
        veragrid_frame: pd.DataFrame,
        specifications: list[ComparisonSpec],
        window_duration_s: float,
) -> tuple[np.ndarray, list[ComparisonResult]]:
    """Align the final operating cycle and calculate every signal error metric.

    The Simulink model contains the complete black-start sequence, while the
    VeraGrid case starts directly from the final operating point. Their last
    20 ms windows therefore represent the same 50 Hz electrical cycle.

    :param simulink_frame: Complete Simulink CSV table.
    :param veragrid_frame: Complete VeraGrid CSV table.
    :param specifications: Validated signal mapping.
    :param window_duration_s: Final duration compared from each result set.
    :return: Common elapsed time and one result per mapped signal.
    """
    simulink_time: np.ndarray = simulink_frame["time"].to_numpy(dtype=float)
    veragrid_time: np.ndarray = veragrid_frame["time"].to_numpy(dtype=float)
    simulink_window_start_s: float = float(simulink_time[-1] - window_duration_s)
    veragrid_window_start_s: float = float(veragrid_time[-1] - window_duration_s)
    simulink_mask: np.ndarray = simulink_time >= simulink_window_start_s - 1.0e-12
    veragrid_mask: np.ndarray = veragrid_time >= veragrid_window_start_s - 1.0e-12
    common_time_s: np.ndarray = simulink_time[simulink_mask] - simulink_window_start_s
    veragrid_elapsed_s: np.ndarray = veragrid_time[veragrid_mask] - veragrid_window_start_s
    results: list[ComparisonResult] = list()
    specification: ComparisonSpec

    # Interpolation is limited to the final cycle selected above; no transient
    # from the Simulink black-start sequence is mixed into the operational case.
    for specification in specifications:
        column_name: str = specification.get_column_name()
        simulink_raw: np.ndarray = simulink_frame.loc[
            simulink_mask, column_name,
        ].to_numpy(dtype=float)
        veragrid_raw: np.ndarray = veragrid_frame.loc[
            veragrid_mask, column_name,
        ].to_numpy(dtype=float)
        veragrid_values: np.ndarray = np.interp(
            common_time_s,
            veragrid_elapsed_s,
            veragrid_raw,
        )
        if specification.compares_relative_angle():
            # Absolute PLL angles may differ by an arbitrary integer number of
            # cycles because the two final windows start at different times.
            simulink_unwrapped: np.ndarray = np.unwrap(simulink_raw)
            veragrid_unwrapped: np.ndarray = np.unwrap(veragrid_values)
            simulink_raw = simulink_unwrapped - simulink_unwrapped[0]
            veragrid_values = veragrid_unwrapped - veragrid_unwrapped[0]
        else:
            pass
        simulink_multiplier: float = choose_simulink_multiplier(
            simulink_values=simulink_raw,
            veragrid_values=veragrid_values,
            allow_polarity_flip=specification.allows_polarity_flip(),
        )
        simulink_values: np.ndarray = simulink_multiplier * simulink_raw
        error_values: np.ndarray = simulink_values - veragrid_values
        mean_absolute_error: float = float(np.mean(np.abs(error_values)))
        root_mean_square_error: float = float(np.sqrt(np.mean(error_values ** 2)))
        veragrid_rms: float = float(np.sqrt(np.mean(veragrid_values ** 2)))
        if veragrid_rms > 1.0e-15:
            normalized_error: float = root_mean_square_error / veragrid_rms
        else:
            normalized_error = float("nan")
        maximum_absolute_error: float = float(np.max(np.abs(error_values)))
        results.append(ComparisonResult(
            specification=specification,
            simulink_values=simulink_values,
            veragrid_values=veragrid_values,
            simulink_multiplier=simulink_multiplier,
            mean_absolute_error=mean_absolute_error,
            root_mean_square_error=root_mean_square_error,
            normalized_error=normalized_error,
            maximum_absolute_error=maximum_absolute_error,
        ))
    return common_time_s, results


def plot_comparison_groups(
        common_time_s: np.ndarray,
        results: list[ComparisonResult],
        output_directory: Path,
) -> None:
    """Create one readable multi-panel comparison figure per physical group.

    :param common_time_s: Elapsed time within the aligned final cycle.
    :param results: All aligned signal pairs.
    :param output_directory: Destination folder for PNG files.
    :return: None.
    """
    group_names: tuple[str, ...] = (
        "01_res_terminal_abc",
        "02_res_control_and_power",
        "03_gfm_terminal_abc",
        "04_gfm_control_and_power",
        "05_grid_terminal_abc",
        "06_grid_power_and_angle",
        "07_rectifier_terminal_abc",
        "08_rectifier_power",
        "09_resistive_terminal_abc",
        "10_resistive_power",
    )
    output_directory.mkdir(parents=True, exist_ok=True)
    group_name: str
    for group_name in group_names:
        group_results: list[ComparisonResult] = list()
        result: ComparisonResult
        for result in results:
            if result.get_specification().get_group_name() == group_name:
                group_results.append(result)
            else:
                pass

        signal_count: int = len(group_results)
        figure: plt.Figure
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
            comparison: ComparisonResult = group_results[signal_index]
            specification: ComparisonSpec = comparison.get_specification()
            axis: plt.Axes = axes[signal_index, 0]
            axis.plot(
                common_time_s,
                comparison.get_veragrid_values(),
                color="#1f77b4",
                linewidth=1.4,
                label="VeraGrid",
            )
            simulink_label: str
            if comparison.get_simulink_multiplier() < 0.0:
                simulink_label = "Simulink (sensor sign reversed)"
            else:
                simulink_label = "Simulink"
            axis.plot(
                common_time_s,
                comparison.get_simulink_values(),
                color="#d62728",
                linewidth=1.0,
                linestyle="--",
                label=simulink_label,
            )
            axis.set_ylabel(specification.get_display_name() + " [" + specification.get_unit() + "]")
            axis.grid(True, alpha=0.3)
            if signal_index == 0:
                axis.legend(loc="best")
            else:
                pass
        axes[signal_count - 1, 0].set_xlabel("Elapsed time in aligned final cycle [s]")
        figure.suptitle("Simulink vs VeraGrid - " + group_name.replace("_", " ").title())
        figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.975))
        figure.savefig(output_directory / (group_name + ".png"), dpi=170, bbox_inches="tight")
        plt.close(figure)


def write_summary(results: list[ComparisonResult], output_path: Path) -> None:
    """Write numerical error metrics and all applied polarity mappings.

    :param results: All aligned comparison results.
    :param output_path: Destination CSV path.
    :return: None.
    """
    rows: list[tuple[str, str, str, str, bool, float, float, float, float, float]] = list()
    result: ComparisonResult
    for result in results:
        specification: ComparisonSpec = result.get_specification()
        rows.append((
            specification.get_group_name(),
            specification.get_column_name(),
            specification.get_display_name(),
            specification.get_unit(),
            specification.compares_relative_angle(),
            result.get_simulink_multiplier(),
            result.get_mean_absolute_error(),
            result.get_root_mean_square_error(),
            result.get_normalized_error(),
            result.get_maximum_absolute_error(),
        ))
    columns: tuple[str, ...] = (
        "plot_group",
        "column",
        "signal",
        "unit",
        "initial_angle_offset_removed",
        "simulink_multiplier_to_veragrid",
        "mae",
        "rmse",
        "normalized_rmse",
        "max_abs_error",
    )
    summary_frame: pd.DataFrame = pd.DataFrame(rows, columns=columns)
    summary_frame.to_csv(output_path, index=False)


def write_column_report(
        simulink_frame: pd.DataFrame,
        veragrid_frame: pd.DataFrame,
        specifications: list[ComparisonSpec],
        output_path: Path,
) -> None:
    """Record CSV columns that are not part of the physical comparison mapping.

    :param simulink_frame: Loaded Simulink CSV table.
    :param veragrid_frame: Loaded VeraGrid CSV table.
    :param specifications: Complete required mapping.
    :param output_path: Destination text file.
    :return: None.
    """
    expected_columns: set[str] = set()
    expected_columns.add("time")
    specification: ComparisonSpec
    for specification in specifications:
        expected_columns.add(specification.get_column_name())
    simulink_extra: list[str] = list()
    veragrid_extra: list[str] = list()
    column_name: str
    for column_name in simulink_frame.columns:
        if column_name in expected_columns:
            pass
        else:
            simulink_extra.append(column_name)
    for column_name in veragrid_frame.columns:
        if column_name in expected_columns:
            pass
        else:
            veragrid_extra.append(column_name)
    report_lines: list[str] = list([
        "Unmapped Simulink columns:",
        ", ".join(simulink_extra) if len(simulink_extra) > 0 else "None",
        "",
        "Unmapped VeraGrid columns:",
        ", ".join(veragrid_extra) if len(veragrid_extra) > 0 else "None",
        "",
    ])
    output_path.write_text("\n".join(report_lines), encoding="utf-8")


def main() -> int:
    """Load, validate and compare the two complete-GFL CSV result sets.

    The Simulink filename matches ``save_to_csv.mlx``. Copy that CSV beside
    this script after running the MATLAB model. VeraGrid writes its CSV into
    ``results_operational_emt`` when ``complete_GFL_model_script.py`` is run.

    :return: Process exit code, zero when every comparison artifact is written.
    """
    case_directory: Path = Path(__file__).resolve().parent
    simulink_path: Path = case_directory / "GridForLoads_BlackStart.csv"
    veragrid_path: Path = (
        case_directory / "results_operational_emt" / "veragrid_complete_GFL_results.csv"
    )
    output_directory: Path = case_directory / "comparison_simulink"
    final_cycle_duration_s: float = 0.020

    if simulink_path.is_file() and veragrid_path.is_file():
        pass
    else:
        if simulink_path.is_file():
            pass
        else:
            print("Missing Simulink CSV: " + str(simulink_path))
        if veragrid_path.is_file():
            pass
        else:
            print("Missing VeraGrid CSV: " + str(veragrid_path))
        return 1

    simulink_frame_optional: pd.DataFrame | None = read_final_csv_window(
        csv_path=simulink_path,
        window_duration_s=final_cycle_duration_s,
    )
    veragrid_frame_optional: pd.DataFrame | None = read_final_csv_window(
        csv_path=veragrid_path,
        window_duration_s=final_cycle_duration_s,
    )
    if simulink_frame_optional is not None and veragrid_frame_optional is not None:
        simulink_frame: pd.DataFrame = simulink_frame_optional
        veragrid_frame: pd.DataFrame = veragrid_frame_optional
    else:
        return 1
    specifications: list[ComparisonSpec] = get_comparison_specs()
    valid_simulink: bool = validate_columns(
        frame=simulink_frame,
        specifications=specifications,
        source_name=simulink_path.name,
    )
    valid_veragrid: bool = validate_columns(
        frame=veragrid_frame,
        specifications=specifications,
        source_name=veragrid_path.name,
    )
    if valid_simulink and valid_veragrid:
        pass
    else:
        return 1

    # The supplied Simulink model currently routes both LAGFM workspace tags
    # from the active-power output. Keep the channel in the comparison so the
    # exported schema remains complete, but make the invalid Q trace explicit.
    simulink_p_lag: np.ndarray = simulink_frame["P_lag"].to_numpy(dtype=float)
    simulink_q_lag: np.ndarray = simulink_frame["Q_lag"].to_numpy(dtype=float)
    if np.array_equal(simulink_p_lag, simulink_q_lag):
        print(
            "Warning: Simulink Q_lag is identical to P_lag because both tags "
            "are connected to the active-power output in the supplied SLX."
        )
    else:
        pass

    simulink_time: np.ndarray = simulink_frame["time"].to_numpy(dtype=float)
    veragrid_time: np.ndarray = veragrid_frame["time"].to_numpy(dtype=float)
    valid_simulink_time: bool = validate_time(
        time_values=simulink_time,
        source_name=simulink_path.name,
        window_duration_s=final_cycle_duration_s,
    )
    valid_veragrid_time: bool = validate_time(
        time_values=veragrid_time,
        source_name=veragrid_path.name,
        window_duration_s=final_cycle_duration_s,
    )
    if valid_simulink_time and valid_veragrid_time:
        pass
    else:
        return 1

    common_time_s: np.ndarray
    results: list[ComparisonResult]
    common_time_s, results = build_comparison_results(
        simulink_frame=simulink_frame,
        veragrid_frame=veragrid_frame,
        specifications=specifications,
        window_duration_s=final_cycle_duration_s,
    )
    plot_comparison_groups(
        common_time_s=common_time_s,
        results=results,
        output_directory=output_directory,
    )
    write_summary(results=results, output_path=output_directory / "comparison_summary.csv")
    write_column_report(
        simulink_frame=simulink_frame,
        veragrid_frame=veragrid_frame,
        specifications=specifications,
        output_path=output_directory / "unmapped_columns.txt",
    )
    print("Comparison plots and summaries written to: " + str(output_directory))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
else:
    pass
