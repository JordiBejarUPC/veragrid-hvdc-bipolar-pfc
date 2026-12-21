"""RMS small-signal analysis of the settled grid-connected GFM-load demo.

The demonstration event sequence is replayed up to 8.0 s. At that instant the
RES converter operates in GFL mode, the grid-forming load remains active, and
the temporary parallel resistor has been disconnected. The synchronization
breaker is expected to have been closed long enough for the final grid-connected
operating point to settle. The complete RMS modal spectrum is then calculated
with the dense small-signal solver.
"""

from __future__ import annotations

import csv
import math
import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.colorbar import Colorbar
from matplotlib.collections import PathCollection
from matplotlib.figure import Figure
from matplotlib.image import AxesImage

import VeraGridEngine.api as gce
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_driver import (
    SmallSignalStabilityRmsDriver,
)
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_options import (
    RmsSmallSignalStabilityOptions,
)
from VeraGridEngine.Simulations.SmallSignalStabilityRms.small_signal_results import (
    SmallSignalStabilityRmsResults,
)
from VeraGridEngine.basic_structures import CxMat, CxVec, Mat, Vec
from trunk.GridsForLoads_dynamic.gfm_load_rms_demo.gfm_load_rms_demo import (
    DemoCase,
    build_case,
    build_power_flow_options,
    build_rms_options,
)


class RmsModalData:
    """Store consistently ordered RMS modal quantities for export and plots."""

    __slots__ = (
        "eigenvalues",
        "damping_ratios",
        "frequencies_hz",
        "participation_factors",
        "right_eigenvectors",
        "state_matrix",
        "state_labels",
    )

    def __init__(
            self,
            eigenvalues: CxVec,
            damping_ratios: Vec,
            frequencies_hz: Vec,
            participation_factors: Mat,
            right_eigenvectors: CxMat,
            state_matrix: Mat,
            state_labels: list[str],
    ) -> None:
        """Store modal arrays after applying a common mode order.

        :param eigenvalues: Complex RMS eigenvalues in inverse seconds.
        :param damping_ratios: Modal damping ratios.
        :param frequencies_hz: Oscillation frequencies in hertz.
        :param participation_factors: State-by-mode participation matrix.
        :param right_eigenvectors: State-by-mode right-eigenvector matrix.
        :param state_matrix: Linearized RMS state matrix.
        :param state_labels: Labels aligned with matrix rows.
        :return: None.
        """
        self.eigenvalues: CxVec = eigenvalues
        self.damping_ratios: Vec = damping_ratios
        self.frequencies_hz: Vec = frequencies_hz
        self.participation_factors: Mat = participation_factors
        self.right_eigenvectors: CxMat = right_eigenvectors
        self.state_matrix: Mat = state_matrix
        self.state_labels: list[str] = state_labels


def build_state_labels(results: SmallSignalStabilityRmsResults,
                       row_count: int) -> list[str]:
    """Build labels aligned with a small-signal result matrix.

    :param results: Completed RMS small-signal results.
    :param row_count: Required number of row labels.
    :return: State or state-plus-algebraic labels aligned with the rows.
    """
    state_labels: list[str] = list(np.asarray(results.stat_vars_array).astype(str))
    algebraic_labels: list[str] = list(np.asarray(results.algebraic_vars_array).astype(str))
    if len(state_labels) == row_count:
        labels: list[str] = state_labels
    else:
        combined_labels: list[str] = state_labels + algebraic_labels
        if len(combined_labels) == row_count:
            labels = combined_labels
        else:
            labels = list()
            row_index: int
            for row_index in range(row_count):
                labels.append("State " + str(row_index + 1))
    return labels


def build_modal_data(results: SmallSignalStabilityRmsResults) -> RmsModalData:
    """Order modal results from least stable to most stable.

    Complex-conjugate modes remain adjacent whenever their real parts are
    numerically equal. Applying the same order to all mode-dependent arrays
    keeps CSV columns, plot labels and participation factors consistent.

    :param results: Completed RMS small-signal results.
    :return: Ordered modal data ready for reporting.
    """
    eigenvalues_raw: CxVec = np.asarray(results.eigenvalues, dtype=np.complex128).reshape(-1)
    damping_raw: Vec = np.asarray(results.damping_ratios, dtype=np.float64).reshape(-1)
    frequencies_raw: Vec = np.asarray(results.conjugate_frequencies, dtype=np.float64).reshape(-1)
    participation_raw: Mat = np.asarray(results.participation_factors, dtype=np.float64)
    right_vectors_raw: CxMat = np.asarray(results.right_eigenvectors, dtype=np.complex128)

    # Real part is the primary key in descending order. Positive imaginary
    # members precede their negative conjugates for a stable visual convention.
    mode_order: np.ndarray = np.lexsort((-eigenvalues_raw.imag, -eigenvalues_raw.real))
    eigenvalues: CxVec = eigenvalues_raw[mode_order]
    damping_ratios: Vec = damping_raw[mode_order]
    frequencies_hz: Vec = frequencies_raw[mode_order]
    participation_factors: Mat = participation_raw[:, mode_order]
    right_eigenvectors: CxMat = right_vectors_raw[:, mode_order]
    state_matrix: Mat = np.asarray(results.state_matrix)
    state_labels: list[str] = build_state_labels(results, participation_factors.shape[0])
    return RmsModalData(
        eigenvalues=eigenvalues,
        damping_ratios=damping_ratios,
        frequencies_hz=frequencies_hz,
        participation_factors=participation_factors,
        right_eigenvectors=right_eigenvectors,
        state_matrix=state_matrix,
        state_labels=state_labels,
    )


def write_modes_csv(output_path: Path,
                    data: RmsModalData) -> None:
    """Write the complete ordered RMS modal spectrum.

    :param output_path: Destination CSV path.
    :param data: Ordered RMS modal data.
    :return: None.
    """
    with output_path.open(mode="w", newline="", encoding="utf-8") as output_file:
        writer: csv.writer = csv.writer(output_file)
        writer.writerow(list([
            "mode",
            "real_per_s",
            "imag_rad_per_s",
            "frequency_signed_hz",
            "damping_ratio",
            "reported_oscillation_frequency_hz",
        ]))
        mode_index: int
        for mode_index in range(data.eigenvalues.size):
            eigenvalue: complex = complex(data.eigenvalues[mode_index])
            writer.writerow(list([
                mode_index,
                eigenvalue.real,
                eigenvalue.imag,
                eigenvalue.imag / (2.0 * math.pi),
                float(data.damping_ratios[mode_index]),
                float(data.frequencies_hz[mode_index]),
            ]))


def write_real_matrix_csv(output_path: Path,
                          row_labels: list[str],
                          column_prefix: str,
                          values: Mat) -> None:
    """Write one labelled real matrix to CSV.

    :param output_path: Destination CSV path.
    :param row_labels: Labels aligned with matrix rows.
    :param column_prefix: Prefix used for numbered matrix columns.
    :param values: Real matrix to write.
    :return: None.
    """
    with output_path.open(mode="w", newline="", encoding="utf-8") as output_file:
        writer: csv.writer = csv.writer(output_file)
        header: list[str] = list(["state"])
        column_index: int
        for column_index in range(values.shape[1]):
            header.append(column_prefix + "_" + str(column_index))
        writer.writerow(header)
        row_index: int
        for row_index in range(values.shape[0]):
            row: list[str | float] = list([row_labels[row_index]])
            for column_index in range(values.shape[1]):
                row.append(float(values[row_index, column_index]))
            writer.writerow(row)


def format_complex(value: complex) -> str:
    """Format one complex matrix entry without losing modal precision.

    :param value: Complex matrix value.
    :return: Scientific-notation complex string suitable for CSV.
    """
    complex_value: complex = complex(value)
    return f"{complex_value.real:.12e}{complex_value.imag:+.12e}j"


def write_complex_matrix_csv(output_path: Path,
                             row_labels: list[str],
                             column_prefix: str,
                             values: CxMat) -> None:
    """Write one labelled complex matrix to CSV.

    :param output_path: Destination CSV path.
    :param row_labels: Labels aligned with matrix rows.
    :param column_prefix: Prefix used for numbered matrix columns.
    :param values: Complex matrix to write.
    :return: None.
    """
    with output_path.open(mode="w", newline="", encoding="utf-8") as output_file:
        writer: csv.writer = csv.writer(output_file)
        header: list[str] = list(["state"])
        column_index: int
        for column_index in range(values.shape[1]):
            header.append(column_prefix + "_" + str(column_index))
        writer.writerow(header)
        row_index: int
        for row_index in range(values.shape[0]):
            row: list[str] = list([row_labels[row_index]])
            for column_index in range(values.shape[1]):
                row.append(format_complex(complex(values[row_index, column_index])))
            writer.writerow(row)


def calculate_plot_limits(values: CxVec) -> tuple[float, float, float, float]:
    """Calculate readable s-domain limits including the stability boundary.

    :param values: Complex eigenvalues displayed in the plot.
    :return: Minimum real, maximum real, minimum imaginary and maximum imaginary limits.
    """
    real_values: Vec = values.real
    imaginary_values: Vec = values.imag
    real_span: float = float(np.ptp(real_values))
    imaginary_span: float = float(np.ptp(imaginary_values))
    real_margin: float = max(0.10 * real_span, 0.1)
    imaginary_margin: float = max(0.10 * imaginary_span, 0.1)
    x_min: float = float(np.min(real_values)) - real_margin
    x_max: float = max(float(np.max(real_values)) + real_margin, real_margin)
    y_min: float = float(np.min(imaginary_values)) - imaginary_margin
    y_max: float = float(np.max(imaginary_values)) + imaginary_margin
    return x_min, x_max, y_min, y_max


def draw_s_domain_axes(axes: Axes,
                       eigenvalues: CxVec,
                       title: str) -> None:
    """Draw one RMS s-domain plot in the VeraGrid benchmark style.

    :param axes: Matplotlib axes receiving the plot.
    :param eigenvalues: Complex eigenvalues displayed in inverse seconds.
    :param title: Figure-panel title.
    :return: None.
    """
    damping_boundary: float = 0.05
    damping_slope: float = math.sqrt(1.0 - damping_boundary ** 2) / damping_boundary
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    x_min, x_max, y_min, y_max = calculate_plot_limits(eigenvalues)
    damping_real_axis: Vec = np.linspace(min(x_min, -1.0e-6), 0.0, 500)
    damping_imag_axis: Vec = damping_slope * damping_real_axis

    # Follow the established trunk/dynamics/small_signal presentation: grey
    # damping rays, blue crosses, black stability axes and a light grid.
    axes.plot(
        damping_real_axis,
        damping_imag_axis,
        linestyle="--",
        linewidth=0.8,
        color="grey",
        label=r"$\zeta=5\%$",
    )
    axes.plot(
        damping_real_axis,
        -damping_imag_axis,
        linestyle="--",
        linewidth=0.8,
        color="grey",
    )
    points: PathCollection = axes.scatter(
        eigenvalues.real,
        eigenvalues.imag,
        marker="x",
        color="blue",
        linewidths=1.2,
        label="RMS eigenvalues",
    )
    points.set_zorder(3)
    unstable_mask: np.ndarray = eigenvalues.real > 1.0e-8
    if bool(np.any(unstable_mask)):
        axes.scatter(
            eigenvalues.real[unstable_mask],
            eigenvalues.imag[unstable_mask],
            marker="o",
            facecolors="none",
            edgecolors="red",
            linewidths=1.0,
            s=70.0,
            label="Unstable",
        )
    else:
        pass
    axes.axhline(0.0, linewidth=1.0, color="black")
    axes.axvline(0.0, linewidth=1.0, color="black")
    axes.set_xlim(x_min, x_max)
    axes.set_ylim(y_min, y_max)
    axes.set_xlabel(r"Real $\sigma$ [s$^{-1}$]")
    axes.set_ylabel(r"Imaginary $\omega$ [rad/s]")
    axes.set_title(title)
    axes.grid(visible=True, alpha=0.3)
    axes.legend(loc="best")


def plot_s_domain(output_path: Path,
                  data: RmsModalData) -> None:
    """Plot the complete RMS spectrum and an electromechanical zoom.

    :param output_path: Destination PNG path.
    :param data: Ordered RMS modal data.
    :return: None.
    """
    # The second panel prevents fast controller poles from visually collapsing
    # the low-frequency modes around the stability boundary.
    zoom_mask: np.ndarray = np.logical_and(
        data.eigenvalues.real >= -50.0,
        np.abs(data.eigenvalues.imag) <= 2.0 * math.pi * 10.0,
    )
    if int(np.count_nonzero(zoom_mask)) >= 2:
        zoom_values: CxVec = data.eigenvalues[zoom_mask]
    else:
        zoom_values = data.eigenvalues
    figure: Figure
    axes_array: np.ndarray
    figure, axes_array = plt.subplots(nrows=1, ncols=2, figsize=(16.0, 7.0))
    draw_s_domain_axes(
        axes=axes_array[0],
        eigenvalues=data.eigenvalues,
        title="Complete RMS small-signal spectrum",
    )
    draw_s_domain_axes(
        axes=axes_array[1],
        eigenvalues=zoom_values,
        title="Electromechanical and least-damped zoom",
    )
    figure.tight_layout()
    figure.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(figure)


def plot_damping_frequency(output_path: Path,
                           data: RmsModalData) -> None:
    """Plot damping ratio against oscillation frequency.

    :param output_path: Destination PNG path.
    :param data: Ordered RMS modal data.
    :return: None.
    """
    usable_mask: np.ndarray = np.logical_and(
        np.isfinite(data.damping_ratios),
        np.isfinite(data.frequencies_hz),
    )
    figure: Figure
    axes: Axes
    figure, axes = plt.subplots(figsize=(9.0, 6.5))
    if bool(np.any(usable_mask)):
        axes.scatter(
            data.frequencies_hz[usable_mask],
            100.0 * data.damping_ratios[usable_mask],
            marker="x",
            color="blue",
            linewidths=1.2,
            label="Oscillatory RMS modes",
        )
    else:
        pass
    axes.axhline(5.0, linestyle="--", linewidth=0.8, color="grey", label=r"$\zeta=5\%$")
    axes.axhline(0.0, linewidth=1.0, color="black")
    axes.set_xlabel("Oscillation frequency [Hz]")
    axes.set_ylabel("Damping ratio [%]")
    axes.set_title("RMS modal damping")
    axes.grid(visible=True, alpha=0.3)
    axes.legend(loc="best")
    figure.tight_layout()
    figure.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(figure)


def plot_participation_factors(output_path: Path,
                               data: RmsModalData) -> None:
    """Plot the complete state-to-mode participation matrix.

    :param output_path: Destination PNG path.
    :param data: Ordered RMS modal data.
    :return: None.
    """
    state_count: int = data.participation_factors.shape[0]
    mode_count: int = data.participation_factors.shape[1]
    figure_width: float = max(11.0, 0.38 * mode_count + 4.0)
    figure_height: float = max(7.0, 0.28 * state_count + 2.0)
    figure: Figure
    axes: Axes
    figure, axes = plt.subplots(figsize=(figure_width, figure_height))
    image: AxesImage = axes.imshow(
        data.participation_factors,
        aspect="auto",
        interpolation="nearest",
        cmap="viridis",
    )
    axes.set_xticks(np.arange(mode_count, dtype=int))
    mode_labels: list[str] = list()
    mode_index: int
    for mode_index in range(mode_count):
        mode_labels.append("Mode " + str(mode_index))
    axes.set_xticklabels(mode_labels, rotation=90)
    axes.set_yticks(np.arange(state_count, dtype=int))
    axes.set_yticklabels(data.state_labels)
    axes.set_xlabel("Modes ordered from least stable to most stable")
    axes.set_ylabel("States")
    axes.set_title("RMS participation factors")
    color_bar: Colorbar = figure.colorbar(image, ax=axes)
    color_bar.set_label("Participation factor")
    figure.tight_layout()
    figure.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(figure)


def write_results(output_folder: Path,
                  data: RmsModalData) -> None:
    """Write all numerical RMS small-signal results and plots.

    :param output_folder: Folder receiving CSV and PNG outputs.
    :param data: Ordered RMS modal data.
    :return: None.
    """
    output_folder.mkdir(parents=True, exist_ok=True)
    write_modes_csv(output_folder / "modes.csv", data)
    write_real_matrix_csv(
        output_path=output_folder / "participation_factors.csv",
        row_labels=data.state_labels,
        column_prefix="mode",
        values=data.participation_factors,
    )
    write_real_matrix_csv(
        output_path=output_folder / "state_matrix.csv",
        row_labels=build_matrix_row_labels(data.state_labels, data.state_matrix.shape[0]),
        column_prefix="column",
        values=np.asarray(data.state_matrix.real, dtype=np.float64),
    )
    write_complex_matrix_csv(
        output_path=output_folder / "right_eigenvectors.csv",
        row_labels=build_matrix_row_labels(data.state_labels, data.right_eigenvectors.shape[0]),
        column_prefix="mode",
        values=data.right_eigenvectors,
    )
    plot_s_domain(output_folder / "s_domain_eigenvalues.png", data)
    plot_damping_frequency(output_folder / "modal_damping_frequency.png", data)
    plot_participation_factors(output_folder / "participation_factors.png", data)


def build_matrix_row_labels(base_labels: list[str],
                            row_count: int) -> list[str]:
    """Return existing labels or a dimensionally safe numerical fallback.

    :param base_labels: Preferred state labels.
    :param row_count: Matrix row count requiring labels.
    :return: Labels matching the requested row count.
    """
    if len(base_labels) == row_count:
        labels: list[str] = list(base_labels)
    else:
        labels = list()
        row_index: int
        for row_index in range(row_count):
            labels.append("Row " + str(row_index))
    return labels


def print_summary(data: RmsModalData,
                  assessment_time: float) -> None:
    """Print a concise stability summary and the least-stable modes.

    :param data: Ordered RMS modal data.
    :param assessment_time: Linearization time in seconds.
    :return: None.
    """
    unstable_count: int = int(np.count_nonzero(data.eigenvalues.real > 1.0e-8))
    neutral_count: int = int(np.count_nonzero(np.abs(data.eigenvalues.real) <= 1.0e-8))
    print("RMS small-signal assessment time: " + str(assessment_time) + " s")
    print("Calculated modes: " + str(data.eigenvalues.size))
    print("Unstable modes (sigma > 1e-8 1/s): " + str(unstable_count))
    print("Numerically neutral modes: " + str(neutral_count))
    reported_count: int = min(12, data.eigenvalues.size)
    mode_index: int
    for mode_index in range(reported_count):
        eigenvalue: complex = complex(data.eigenvalues[mode_index])
        print(
            "Mode " + str(mode_index)
            + ": lambda=" + str(eigenvalue)
            + ", f_signed=" + str(eigenvalue.imag / (2.0 * math.pi)) + " Hz"
            + ", damping=" + str(float(data.damping_ratios[mode_index]))
        )


def run_rms_small_signal() -> RmsModalData | None:
    """Replay the RMS sequence and linearize the final operating point.

    :return: Complete ordered modal data, or ``None`` if power flow fails.
    """
    assessment_time: float = 8.0
    case: DemoCase = build_case()
    power_flow_results: PowerFlowResults = gce.power_flow(
        case.grid,
        build_power_flow_options(),
    )
    power_flow_converged: bool = bool(np.all(np.asarray(power_flow_results.converged)))
    if power_flow_converged:
        # k=0 selects VeraGrid's dense path and therefore returns every RMS
        # mode instead of a sparse subset near one spectral target.
        small_signal_options: RmsSmallSignalStabilityOptions = RmsSmallSignalStabilityOptions(
            k=0,
            ss_assessment_time=assessment_time,
            verbose=1,
        )
        driver: SmallSignalStabilityRmsDriver = SmallSignalStabilityRmsDriver(
            grid=case.grid,
            rms_options=build_rms_options(),
            sss_options=small_signal_options,
            pf_results=power_flow_results,
        )

        # The generic driver creates an empty placeholder event group. Attach
        # the demonstration group explicitly so the 8 s operating point
        # includes the RES handover, disturbance and grid synchronization.
        driver.problem.set_events_group(case.events_group)
        driver.run()
        if driver.results.eigenvalues.size > 0:
            modal_data: RmsModalData = build_modal_data(driver.results)
            return modal_data
        else:
            print("The RMS small-signal driver returned no eigenvalues.")
            driver.logger.print(title="RMS small-signal diagnostics")
            return None
    else:
        print("The initialization power flow did not converge.")
        return None


def main() -> int:
    """Run the final-point RMS small-signal study and export its results.

    :return: Zero when modal results and plots were written successfully.
    """
    start_time: float = time.perf_counter()
    modal_data: RmsModalData | None = run_rms_small_signal()
    if modal_data is not None:
        output_folder: Path = Path(__file__).resolve().parent / "results" / "small_signal_rms"
        write_results(output_folder=output_folder, data=modal_data)
        print_summary(data=modal_data, assessment_time=8.0)
        print("Saved RMS small-signal results in: " + str(output_folder))
        print("Elapsed time: " + f"{time.perf_counter() - start_time:.3f}" + " s")
        return_code: int = 0
    else:
        print("No RMS small-signal result files were written.")
        return_code = 1
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
else:
    pass
