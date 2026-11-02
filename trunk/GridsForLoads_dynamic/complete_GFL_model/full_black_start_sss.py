# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Floquet EMT Small-Signal analysis of the settled black-start island.

The selected operating point ends at 5.98 s. At this instant the GFM load
forms the island, the RES converter has completed its GFM-to-GFL transition,
and the remaining load, transformer and external-grid breakers are open. The
last 20 ms before the assessment instant form the periodic orbit used by the
Floquet analysis.
"""

import csv
import math
from collections.abc import Iterator
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import scipy.linalg as la
import scipy.sparse.linalg as spla
from matplotlib.axes import Axes
from matplotlib.colorbar import Colorbar
from matplotlib.collections import PathCollection
from matplotlib.figure import Figure
from matplotlib.image import AxesImage

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.emt_events_group import EmtEventsGroup
from VeraGridEngine.Devices.Parents.editable_device import EditableDevice
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.EMT.solvers.solver_AD import JitAdSolver, SparseADJacobian
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Simulations.SmallSignalStabilityEmt.emt_floquet_operator import EmtFloquetOperator
from VeraGridEngine.Simulations.SmallSignalStabilityEmt.small_signal_stability_emt_driver import (
    SmallSignalStabilityEmtDriver,
)
from VeraGridEngine.Simulations.SmallSignalStabilityEmt.small_signal_stability_emt_options import (
    SmallSignalStabilityEmtOptions,
)
from VeraGridEngine.Simulations.SmallSignalStabilityEmt.small_signal_stability_emt_results import (
    SmallSignalStabilityEmtResults,
)
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.diagnostic import NewtonDiagnosticsConfig
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var
from VeraGridEngine.basic_structures import CxMat, CxVec, Mat, Vec
from VeraGridEngine.enumerations import (
    DynamicIntegrationMethod,
    EmtInitializationMethod,
    EmtSolverTypes,
    SmallSignalEmtBuildTypes,
)
from trunk.GridsForLoads_dynamic.complete_GFL_model.full_black_start import (
    build_event_group,
    build_network,
    run_initialization_power_flow,
)


def write_mode_results(output_path: Path,
                       results: SmallSignalStabilityEmtResults) -> None:
    """Write the calculated Floquet modes to a CSV file.

    :param output_path: Destination CSV path.
    :param results: Completed EMT Floquet results.
    :return: None.
    """
    # Store both discrete multipliers and continuous Floquet exponents so the
    # unit-circle and s-domain stability interpretations remain reproducible.
    with output_path.open(mode="w", newline="", encoding="utf-8") as output_file:
        writer: csv.writer = csv.writer(output_file)
        writer.writerow(list([
            "mode",
            "multiplier_real",
            "multiplier_imag",
            "multiplier_magnitude",
            "exponent_real_per_s",
            "exponent_imag_rad_per_s",
            "frequency_hz",
            "damping_ratio",
        ]))
        mode_index: int
        for mode_index in range(results.multipliers.size):
            multiplier: complex = complex(results.multipliers[mode_index])
            exponent: complex = complex(results.eigenvalues[mode_index])
            writer.writerow(list([
                mode_index,
                multiplier.real,
                multiplier.imag,
                abs(multiplier),
                exponent.real,
                exponent.imag,
                float(results.conjugate_frequencies[mode_index]),
                float(results.damping_ratios[mode_index]),
            ]))


def write_participation_results(output_path: Path,
                                results: SmallSignalStabilityEmtResults) -> None:
    """Write state participation factors for every retained Floquet mode.

    :param output_path: Destination CSV path.
    :param results: Completed EMT Floquet results.
    :return: None.
    """
    # Keep the complete state-to-mode matrix because weakly participating
    # controller states can still identify the physical origin of a mode.
    with output_path.open(mode="w", newline="", encoding="utf-8") as output_file:
        writer: csv.writer = csv.writer(output_file)
        header: list[str] = list(["state"])
        mode_index: int
        for mode_index in range(results.multipliers.size):
            header.append("mode_" + str(mode_index))
        writer.writerow(header)

        state_index: int
        for state_index in range(len(results.stat_vars)):
            row: list[str | float] = list([str(results.stat_vars[state_index])])
            for mode_index in range(results.multipliers.size):
                row.append(float(results.participation_factors[state_index, mode_index]))
            writer.writerow(row)


def plot_floquet_multipliers(output_path: Path,
                             multipliers: CxVec) -> None:
    """Plot the Floquet multipliers globally and around the critical point.

    :param output_path: Destination PNG path.
    :param multipliers: Retained complex Floquet multipliers.
    :return: None.
    """
    # Express the radial displacement in parts per million because the
    # black-start modes lie too close to the unit circle for raw magnitudes to
    # show their relative numerical position.
    radial_displacement_ppm: Vec = (np.abs(multipliers) - 1.0) * 1.0e6
    circle_angle: Vec = np.linspace(0.0, 2.0 * np.pi, 721)
    figure: Figure
    axes_array: np.ndarray
    figure, axes_array = plt.subplots(nrows=1, ncols=2, figsize=(14.0, 6.0))
    global_axes: Axes = axes_array[0]
    zoom_axes: Axes = axes_array[1]

    # The global view provides the standard Floquet unit-circle test.
    global_axes.plot(
        np.cos(circle_angle),
        np.sin(circle_angle),
        color="black",
        linestyle="--",
        linewidth=1.0,
        label="Unit circle",
    )
    global_scatter: PathCollection = global_axes.scatter(
        multipliers.real,
        multipliers.imag,
        c=radial_displacement_ppm,
        cmap="coolwarm",
        edgecolors="black",
        s=65.0,
        zorder=3,
    )
    global_axes.axhline(0.0, color="0.75", linewidth=0.8)
    global_axes.axvline(0.0, color="0.75", linewidth=0.8)
    global_axes.set_xlim(-1.1, 1.1)
    global_axes.set_ylim(-1.1, 1.1)
    global_axes.set_aspect("equal", adjustable="box")
    global_axes.set_xlabel(r"$\mathrm{Re}\{\mu\}$")
    global_axes.set_ylabel(r"$\mathrm{Im}\{\mu\}$")
    global_axes.set_title("Z-domain: unit-circle test")
    global_axes.grid(visible=True, alpha=0.25)
    global_axes.legend(loc="lower left")

    # A critical-point zoom separates modes that are indistinguishable in the
    # global unit-circle representation.
    zoom_axes.scatter(
        multipliers.real,
        multipliers.imag,
        c=radial_displacement_ppm,
        cmap="coolwarm",
        edgecolors="black",
        s=65.0,
        zorder=3,
    )
    zoom_axes.axvline(1.0, color="black", linestyle="--", linewidth=1.0)
    zoom_axes.axhline(0.0, color="0.75", linewidth=0.8)
    real_span: float = float(np.ptp(multipliers.real))
    imag_span: float = float(np.ptp(multipliers.imag))
    real_padding: float = max(0.25 * real_span, 5.0e-9)
    imag_padding: float = max(0.25 * imag_span, 5.0e-9)
    zoom_axes.set_xlim(
        float(np.min(multipliers.real)) - real_padding,
        float(np.max(multipliers.real)) + real_padding,
    )
    zoom_axes.set_ylim(
        float(np.min(multipliers.imag)) - imag_padding,
        float(np.max(multipliers.imag)) + imag_padding,
    )
    zoom_axes.set_xlabel(r"$\mathrm{Re}\{\mu\}$")
    zoom_axes.set_ylabel(r"$\mathrm{Im}\{\mu\}$")
    zoom_axes.set_title(r"Critical-point zoom around $\mu=1$")
    zoom_axes.grid(visible=True, alpha=0.25)
    mode_index: int
    for mode_index in range(multipliers.size):
        horizontal_offset: float
        if mode_index % 2 == 0:
            horizontal_offset = 7.0
        else:
            horizontal_offset = -18.0
        vertical_offset: float = 5.0 * (mode_index - 0.5 * (multipliers.size - 1))
        zoom_axes.annotate(
            str(mode_index),
            (multipliers.real[mode_index], multipliers.imag[mode_index]),
            xytext=(horizontal_offset, vertical_offset),
            textcoords="offset points",
            fontsize=8,
        )

    # One colour scale applies to both views and reports the signed distance
    # from the stability boundary in a readable numerical unit.
    color_bar: Colorbar = figure.colorbar(global_scatter, ax=axes_array, shrink=0.82)
    color_bar.set_label(r"$(|\mu|-1)\times 10^6$ [ppm]")
    figure.suptitle("Floquet multipliers")
    figure.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(figure)


def calculate_s_domain_plot_limits(exponents: CxVec) -> tuple[float, float, float, float]:
    """Calculate scale-aware limits for one Floquet s-domain view.

    Unlike a fixed minimum margin, the scale-aware padding preserves modes at
    micro- and nano-scale distances from the origin when a dedicated zoom is
    requested.

    :param exponents: Floquet exponents displayed in inverse seconds.
    :return: Minimum real, maximum real, minimum imaginary and maximum imaginary limits.
    """
    real_values: Vec = exponents.real
    imaginary_values: Vec = exponents.imag
    real_span: float = float(np.ptp(real_values))
    imaginary_span: float = float(np.ptp(imaginary_values))
    real_scale: float = max(float(np.max(np.abs(real_values))), 1.0e-15)
    imaginary_scale: float = max(float(np.max(np.abs(imaginary_values))), 1.0e-15)
    common_scale: float = max(real_scale, imaginary_scale)
    real_margin: float = max(0.10 * real_span, 0.05 * real_scale, 1.0e-6 * common_scale)
    imaginary_margin: float = max(
        0.10 * imaginary_span,
        0.05 * imaginary_scale,
        1.0e-6 * common_scale,
    )
    x_min: float = float(np.min(real_values)) - real_margin
    x_max: float = max(float(np.max(real_values)) + real_margin, real_margin)
    y_min: float = float(np.min(imaginary_values)) - imaginary_margin
    y_max: float = float(np.max(imaginary_values)) + imaginary_margin
    return x_min, x_max, y_min, y_max


def annotate_floquet_modes(axes: Axes,
                            exponents: CxVec,
                            mode_indices: np.ndarray) -> None:
    """Annotate a compact Floquet subset using staggered mode labels.

    :param axes: Matplotlib axes receiving the labels.
    :param exponents: Floquet exponents aligned with ``mode_indices``.
    :param mode_indices: Original mode indices from the exported modal table.
    :return: None.
    """
    local_index: int
    for local_index in range(exponents.size):
        offset_group: int = local_index // 4
        offset_position: int = local_index % 4
        horizontal_offset: float
        vertical_offset: float
        if offset_position == 0:
            horizontal_offset = 8.0
            vertical_offset = 8.0 + 8.0 * offset_group
        elif offset_position == 1:
            horizontal_offset = -18.0
            vertical_offset = 8.0 + 8.0 * offset_group
        elif offset_position == 2:
            horizontal_offset = 8.0
            vertical_offset = -12.0 - 8.0 * offset_group
        else:
            horizontal_offset = -18.0
            vertical_offset = -12.0 - 8.0 * offset_group
        axes.annotate(
            str(int(mode_indices[local_index])),
            (exponents.real[local_index], exponents.imag[local_index]),
            xytext=(horizontal_offset, vertical_offset),
            textcoords="offset points",
            fontsize=8,
        )


def draw_floquet_s_domain_axes(axes: Axes,
                                exponents: CxVec,
                                mode_indices: np.ndarray,
                                title: str,
                                annotate_modes: bool) -> None:
    """Draw one Floquet s-domain view in the RMS demonstration style.

    :param axes: Matplotlib axes receiving the plot.
    :param exponents: Floquet exponents displayed in inverse seconds.
    :param mode_indices: Original mode indices aligned with ``exponents``.
    :param title: Figure title.
    :param annotate_modes: Whether to show the original mode index beside each point.
    :return: None.
    """
    damping_boundary: float = 0.05
    damping_slope: float = math.sqrt(1.0 - damping_boundary * damping_boundary) / damping_boundary
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    x_min, x_max, y_min, y_max = calculate_s_domain_plot_limits(exponents)
    damping_real_axis: Vec = np.linspace(min(x_min, -1.0e-15), 0.0, 500)
    damping_imag_axis: Vec = damping_slope * damping_real_axis

    # Match the RMS small-signal figures: damping rays, blue crosses, black
    # stability axes and a red outline only for positive-real exponents.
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
        exponents.real,
        exponents.imag,
        marker="x",
        color="blue",
        linewidths=1.2,
        label="Floquet exponents",
    )
    points.set_zorder(3)
    unstable_mask: np.ndarray = exponents.real > 1.0e-8
    if bool(np.any(unstable_mask)):
        axes.scatter(
            exponents.real[unstable_mask],
            exponents.imag[unstable_mask],
            marker="o",
            facecolors="none",
            edgecolors="red",
            linewidths=1.0,
            s=70.0,
            label=r"$\sigma>10^{-8}$ s$^{-1}$",
        )
    else:
        pass
    if annotate_modes:
        annotate_floquet_modes(
            axes=axes,
            exponents=exponents,
            mode_indices=mode_indices,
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


def plot_floquet_s_domain(output_path: Path,
                          exponents: CxVec,
                          mode_indices: np.ndarray,
                          title: str,
                          annotate_modes: bool) -> None:
    """Write one independently reusable Floquet s-domain figure.

    :param output_path: Destination PNG path.
    :param exponents: Floquet exponents displayed in inverse seconds.
    :param mode_indices: Original mode indices aligned with ``exponents``.
    :param title: Figure title.
    :param annotate_modes: Whether to annotate the original mode indices.
    :return: None.
    """
    figure: Figure
    axes: Axes
    figure, axes = plt.subplots(figsize=(9.0, 7.0))
    draw_floquet_s_domain_axes(
        axes=axes,
        exponents=exponents,
        mode_indices=mode_indices,
        title=title,
        annotate_modes=annotate_modes,
    )
    figure.tight_layout()
    figure.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(figure)


def plot_near_zero_mode_components(output_path: Path,
                                   exponents: CxVec,
                                   mode_indices: np.ndarray) -> None:
    """Resolve near-zero exponent components by mode on symmetric-log axes.

    The s-domain zoom retains the geometric modal position, while this plot
    separates modes that occupy effectively the same pixel but differ by
    several orders of magnitude.

    :param output_path: Destination PNG path.
    :param exponents: Near-zero Floquet exponents in inverse seconds.
    :param mode_indices: Original mode indices aligned with ``exponents``.
    :return: None.
    """
    figure: Figure
    axes_array: np.ndarray
    figure, axes_array = plt.subplots(nrows=2, ncols=1, figsize=(10.0, 8.0), sharex=True)
    real_axes: Axes = axes_array[0]
    imaginary_axes: Axes = axes_array[1]

    real_axes.scatter(mode_indices, exponents.real, marker="x", color="blue", linewidths=1.2)
    real_axes.axhline(0.0, linewidth=1.0, color="black")
    real_axes.set_yscale("symlog", linthresh=1.0e-13)
    real_axes.set_ylabel(r"Real $\sigma$ [s$^{-1}$]")
    real_axes.set_title("Near-zero Floquet exponent components")
    real_axes.grid(visible=True, alpha=0.3)

    imaginary_axes.scatter(mode_indices, exponents.imag, marker="x", color="blue", linewidths=1.2)
    imaginary_axes.axhline(0.0, linewidth=1.0, color="black")
    imaginary_axes.set_yscale("symlog", linthresh=1.0e-13)
    imaginary_axes.set_xlabel("Mode index")
    imaginary_axes.set_ylabel(r"Imaginary $\omega$ [rad/s]")
    imaginary_axes.set_xticks(mode_indices)
    imaginary_axes.grid(visible=True, alpha=0.3)
    figure.tight_layout()
    figure.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(figure)


def plot_modal_stability_margins(output_path: Path,
                                 multipliers: CxVec,
                                 exponents: CxVec) -> None:
    """Plot discrete and continuous modal stability margins by mode.

    :param output_path: Destination PNG path.
    :param multipliers: Retained complex Floquet multipliers.
    :param exponents: Continuous Floquet exponents in inverse seconds.
    :return: None.
    """
    mode_indices: np.ndarray = np.arange(multipliers.size, dtype=int)
    radial_displacement_ppm: Vec = (np.abs(multipliers) - 1.0) * 1.0e6
    bar_colours: np.ndarray = np.where(radial_displacement_ppm > 0.0, "#c44e52", "#55a868")
    figure: Figure
    axes_array: np.ndarray
    figure, axes_array = plt.subplots(nrows=2, ncols=1, figsize=(11.0, 8.0), sharex=True)
    multiplier_axes: Axes = axes_array[0]
    exponent_axes: Axes = axes_array[1]

    # The upper panel resolves the multiplier margin in ppm; positive values
    # lie outside the ideal unit circle and negative values lie inside it.
    multiplier_axes.bar(mode_indices, radial_displacement_ppm, color=bar_colours, edgecolor="black")
    multiplier_axes.axhline(0.0, color="black", linewidth=1.0)
    multiplier_axes.set_ylabel(r"$(|\mu|-1)\times 10^6$ [ppm]")
    multiplier_axes.set_title("Discrete Floquet stability margin")
    multiplier_axes.grid(visible=True, axis="y", alpha=0.25)

    # The lower panel gives the equivalent s-domain growth or decay rate.
    exponent_axes.bar(mode_indices, exponents.real, color=bar_colours, edgecolor="black")
    exponent_axes.axhline(0.0, color="black", linewidth=1.0)
    exponent_axes.set_xlabel("Mode index")
    exponent_axes.set_ylabel(r"$\sigma$ [s$^{-1}$]")
    exponent_axes.set_title("Continuous growth/decay rate")
    exponent_axes.set_xticks(mode_indices)
    exponent_axes.grid(visible=True, axis="y", alpha=0.25)
    figure.tight_layout()
    figure.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(figure)


def plot_participation_heatmap(output_path: Path,
                               state_names: list[str],
                               participation_factors: Mat,
                               maximum_states: int = 20,
                               participation_threshold: float = 1.0e-4) -> None:
    """Plot the most relevant state participation factors as a heatmap.

    :param output_path: Destination PNG path.
    :param state_names: State names ordered as the participation matrix rows.
    :param participation_factors: Normalized state-by-mode participation matrix.
    :param maximum_states: Maximum number of dominant states displayed.
    :param participation_threshold: Minimum peak participation shown for a state.
    :return: None.
    """
    state_count: int = participation_factors.shape[0]
    state_scores: Vec = np.max(participation_factors, axis=1)
    relevant_indices: np.ndarray = np.flatnonzero(state_scores >= participation_threshold)
    if relevant_indices.size > 0:
        pass
    else:
        relevant_indices = np.arange(state_count, dtype=int)
    displayed_state_count: int = min(maximum_states, relevant_indices.size)
    relevant_order: np.ndarray = np.argsort(-state_scores[relevant_indices], kind="stable")
    selected_indices: np.ndarray = relevant_indices[relevant_order[:displayed_state_count]]
    selected_factors: Mat = participation_factors[selected_indices, :]
    selected_names: list[str] = list()
    selected_index: int
    for selected_index in selected_indices:
        selected_names.append(state_names[int(selected_index)])

    # Restricting the heatmap to globally dominant states avoids burying the
    # controller signature under rows that are negligible in every mode.
    figure_height: float = max(7.0, 0.36 * displayed_state_count + 2.5)
    figure: Figure
    axes: Axes
    figure, axes = plt.subplots(figsize=(13.0, figure_height))
    image: AxesImage = axes.imshow(selected_factors, aspect="auto", interpolation="nearest", cmap="viridis")
    axes.set_xticks(np.arange(participation_factors.shape[1], dtype=int))
    axes.set_xticklabels(["Mode " + str(index) for index in range(participation_factors.shape[1])])
    axes.set_yticks(np.arange(displayed_state_count, dtype=int))
    axes.set_yticklabels(selected_names)
    axes.set_xlabel("Floquet mode")
    axes.set_ylabel("State")
    axes.set_title("Dominant normalized participation factors")
    color_bar: Colorbar = figure.colorbar(image, ax=axes)
    color_bar.set_label("Normalized participation")
    figure.tight_layout()
    figure.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(figure)


def plot_dominant_participation_by_mode(output_path: Path,
                                        state_names: list[str],
                                        participation_factors: Mat,
                                        states_per_mode: int = 5) -> None:
    """Plot the dominant participating states separately for each mode.

    :param output_path: Destination PNG path.
    :param state_names: State names ordered as the participation matrix rows.
    :param participation_factors: Normalized state-by-mode participation matrix.
    :param states_per_mode: Number of dominant states shown for each mode.
    :return: None.
    """
    mode_count: int = participation_factors.shape[1]
    column_count: int = min(4, max(1, mode_count))
    row_count: int = int(np.ceil(mode_count / column_count))
    figure: Figure
    axes_array: np.ndarray
    figure, axes_array = plt.subplots(
        nrows=row_count,
        ncols=column_count,
        figsize=(4.7 * column_count, 3.7 * row_count),
        squeeze=False,
    )
    flat_axes: np.ndarray = axes_array.ravel()
    panel_index: int
    for panel_index in range(flat_axes.size):
        axes: Axes = flat_axes[panel_index]
        if panel_index < mode_count:
            displayed_count: int = min(states_per_mode, participation_factors.shape[0])
            dominant_indices: np.ndarray = np.argsort(
                participation_factors[:, panel_index],
                kind="stable",
            )[-displayed_count:]
            dominant_values: Vec = participation_factors[dominant_indices, panel_index]
            dominant_names: list[str] = list()
            dominant_index: int
            for dominant_index in dominant_indices:
                dominant_names.append(state_names[int(dominant_index)])
            axes.barh(np.arange(displayed_count), dominant_values, color="#4c72b0")
            axes.set_yticks(np.arange(displayed_count))
            axes.set_yticklabels(dominant_names, fontsize=8)
            axes.set_xlim(0.0, max(1.0, float(np.max(dominant_values)) * 1.05))
            axes.set_title("Mode " + str(panel_index))
            axes.set_xlabel("Participation")
            axes.grid(visible=True, axis="x", alpha=0.25)
        else:
            axes.axis("off")
    figure.suptitle("Dominant states by Floquet mode", fontsize=15)
    figure.tight_layout()
    figure.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(figure)


def write_result_plots(output_folder: Path,
                       multipliers: CxVec,
                       exponents: CxVec,
                       state_names: list[str],
                       participation_factors: Mat) -> None:
    """Write the complete set of Floquet diagnostic plots.

    :param output_folder: Folder receiving the PNG files.
    :param multipliers: Retained complex Floquet multipliers.
    :param exponents: Continuous Floquet exponents in inverse seconds.
    :param state_names: State names ordered as the participation matrix rows.
    :param participation_factors: Normalized state-by-mode participation matrix.
    :return: None.
    """
    # Keep each diagnostic separate so reports can use the plots independently
    # without cropping a large dashboard image.
    mode_indices: np.ndarray = np.arange(exponents.size, dtype=int)
    slow_mode_mask: np.ndarray = np.logical_and(
        exponents.real >= -50.0,
        np.abs(exponents.imag) <= 2.0 * math.pi * 10.0,
    )
    near_zero_mask: np.ndarray = np.logical_and(
        np.abs(exponents.real) <= 1.0e-4,
        np.abs(exponents.imag) <= 1.0e-4,
    )
    if bool(np.any(slow_mode_mask)):
        slow_exponents: CxVec = exponents[slow_mode_mask]
        slow_mode_indices: np.ndarray = mode_indices[slow_mode_mask]
    else:
        slow_exponents = exponents
        slow_mode_indices = mode_indices
    if bool(np.any(near_zero_mask)):
        near_zero_exponents: CxVec = exponents[near_zero_mask]
        near_zero_mode_indices: np.ndarray = mode_indices[near_zero_mask]
    else:
        near_zero_exponents = exponents
        near_zero_mode_indices = mode_indices

    plot_floquet_multipliers(output_folder / "floquet_multipliers_z_domain.png", multipliers)
    plot_floquet_s_domain(
        output_path=output_folder / "floquet_exponents_s_domain.png",
        exponents=exponents,
        mode_indices=mode_indices,
        title="Complete EMT Floquet spectrum",
        annotate_modes=False,
    )
    plot_floquet_s_domain(
        output_path=output_folder / "floquet_exponents_s_domain_slow_modes.png",
        exponents=slow_exponents,
        mode_indices=slow_mode_indices,
        title="Low-frequency and least-damped Floquet modes",
        annotate_modes=False,
    )
    plot_floquet_s_domain(
        output_path=output_folder / "floquet_exponents_s_domain_near_zero.png",
        exponents=near_zero_exponents,
        mode_indices=near_zero_mode_indices,
        title="Near-zero Floquet modes",
        annotate_modes=True,
    )
    plot_near_zero_mode_components(
        output_path=output_folder / "floquet_exponents_near_zero_components.png",
        exponents=near_zero_exponents,
        mode_indices=near_zero_mode_indices,
    )
    plot_modal_stability_margins(output_folder / "modal_stability_margins.png", multipliers, exponents)
    plot_participation_heatmap(
        output_folder / "participation_factors_heatmap.png",
        state_names,
        participation_factors,
    )
    plot_dominant_participation_by_mode(
        output_folder / "dominant_participation_by_mode.png",
        state_names,
        participation_factors,
    )


def read_cached_mode_results(input_path: Path) -> tuple[CxVec, CxVec]:
    """Read multipliers and exponents from an exported modal CSV file.

    :param input_path: Existing ``floquet_modes.csv`` path.
    :return: Complex multipliers and continuous Floquet exponents.
    """
    with input_path.open(mode="r", newline="", encoding="utf-8") as input_file:
        reader: Iterator[list[str]] = csv.reader(input_file)
        header: list[str] | None = next(reader, None)
        rows: list[list[str]] = list(reader)
    if header is not None:
        pass
    else:
        return np.empty(0, dtype=np.complex128), np.empty(0, dtype=np.complex128)
    multipliers: CxVec = np.empty(len(rows), dtype=np.complex128)
    exponents: CxVec = np.empty(len(rows), dtype=np.complex128)
    row_index: int
    for row_index in range(len(rows)):
        multipliers[row_index] = complex(float(rows[row_index][1]), float(rows[row_index][2]))
        exponents[row_index] = complex(float(rows[row_index][4]), float(rows[row_index][5]))
    return multipliers, exponents


def read_cached_participation_results(input_path: Path) -> tuple[list[str], Mat]:
    """Read state participation factors from an exported CSV file.

    :param input_path: Existing ``participation_factors.csv`` path.
    :return: State names and normalized state-by-mode participation matrix.
    """
    with input_path.open(mode="r", newline="", encoding="utf-8") as input_file:
        reader: Iterator[list[str]] = csv.reader(input_file)
        header: list[str] | None = next(reader, None)
        rows: list[list[str]] = list(reader)
    if header is not None:
        mode_count: int = max(0, len(header) - 1)
    else:
        return list(), np.empty((0, 0), dtype=np.float64)
    state_names: list[str] = list()
    participation_factors: Mat = np.empty((len(rows), mode_count), dtype=np.float64)
    state_index: int
    mode_index: int
    for state_index in range(len(rows)):
        state_names.append(rows[state_index][0])
        for mode_index in range(mode_count):
            participation_factors[state_index, mode_index] = float(rows[state_index][mode_index + 1])
    return state_names, participation_factors


def write_cached_result_plots(output_folder: Path) -> bool:
    """Generate diagnostic PNG files from previously exported CSV results.

    This post-processing entry point avoids repeating the expensive EMT orbit
    capture when only the visual presentation needs to be regenerated.

    :param output_folder: Folder containing the two exported result CSV files.
    :return: ``True`` when the cached data is complete and plots were written.
    """
    mode_path: Path = output_folder / "floquet_modes.csv"
    participation_path: Path = output_folder / "participation_factors.csv"
    inputs_available: bool = mode_path.is_file() and participation_path.is_file()
    if inputs_available:
        multipliers: CxVec
        exponents: CxVec
        state_names: list[str]
        participation_factors: Mat
        multipliers, exponents = read_cached_mode_results(mode_path)
        state_names, participation_factors = read_cached_participation_results(participation_path)
        consistent_data: bool = (
            multipliers.size > 0
            and exponents.size == multipliers.size
            and participation_factors.shape[0] == len(state_names)
            and participation_factors.shape[1] == multipliers.size
        )
        if consistent_data:
            write_result_plots(
                output_folder=output_folder,
                multipliers=multipliers,
                exponents=exponents,
                state_names=state_names,
                participation_factors=participation_factors,
            )
            return True
        else:
            print("Cached Floquet CSV files contain inconsistent dimensions.")
            return False
    else:
        print("Cached Floquet CSV files were not found in: " + str(output_folder))
        return False


def print_mode_summary(results: SmallSignalStabilityEmtResults) -> None:
    """Print a compact unit-circle stability summary to the terminal.

    :param results: Completed EMT Floquet results.
    :return: None.
    """
    multiplier_magnitudes: np.ndarray = np.abs(results.multipliers)
    spectral_radius: float = float(np.max(multiplier_magnitudes))
    print("Floquet spectral radius: " + str(spectral_radius))
    print(results.report_stability())

    mode_index: int
    for mode_index in range(results.multipliers.size):
        multiplier: complex = complex(results.multipliers[mode_index])
        exponent: complex = complex(results.eigenvalues[mode_index])
        print(
            "Mode " + str(mode_index)
            + ": mu=" + str(multiplier)
            + ", |mu|=" + str(abs(multiplier))
            + ", lambda=" + str(exponent)
            + ", f=" + str(float(results.conjugate_frequencies[mode_index])) + " Hz"
            + ", damping=" + str(float(results.damping_ratios[mode_index]))
        )


def run_arnoldi_with_jit_ad_capture(
        driver: SmallSignalStabilityEmtDriver,
        physical_period: float,
) -> SmallSignalStabilityEmtResults | None:
    """Capture the orbit with JIT-AD and apply VeraGrid's Floquet operator.

    The standard EMT Small-Signal driver currently forces
    ``StructuralVectorizedSolver``. That backend does not complete the
    black-start event sequence, while this benchmark's validated time-domain
    implementation uses ``JitAdSolver``. This function changes only the orbit
    capture backend and retains VeraGrid's monodromy operator, Arnoldi search
    and result container.

    :param driver: Configured EMT Small-Signal driver and problem container.
    :param physical_period: Physical repeat period in seconds.
    :return: Completed Floquet results, or ``None`` when capture fails.
    """
    problem: EmtProblemDae = driver.problem
    time_step: float = driver.emt_options.time_step
    assessment_time: float = driver.sss_options.ss_assessment_time
    steps_per_period: int = int(round(physical_period / time_step))
    required_period_samples: int = steps_per_period + 1

    # Match the accepted black-start solver configuration, including the
    # minimum-norm fallback required by disconnected, nearly singular islands.
    diagnostics: NewtonDiagnosticsConfig = NewtonDiagnosticsConfig(
        compute_dense_cond=False,
        enable_fallback=driver.emt_options.newton_enable_fallback,
        enable_index1_check=False,
        enable_backtracking=False,
    )
    solver: JitAdSolver = JitAdSolver(
        problem=problem,
        t0=0.0,
        t_end=assessment_time,
        h=time_step,
        method=driver.emt_options.integration_method,
        pred_method=DynamicIntegrationMethod.OdeEuler,
        dense_threshold=100,
        verbose=True,
        newton_max_iter=driver.emt_options.init_newton_max_iter,
        newton_diag_config=diagnostics,
        newton_tolerance=driver.emt_options.tolerance,
    )
    time_values: Vec
    state_values: Mat
    derivative_values: Mat
    well_initialized: bool
    converged: bool
    time_values, state_values, derivative_values, well_initialized, converged = solver.simulate(
        boundary_updater=problem,
    )
    expected_samples: int = int(np.ceil(assessment_time / time_step)) + 1
    complete_capture: bool = (
        well_initialized
        and converged
        and time_values.size == expected_samples
        and state_values.shape[0] == expected_samples
        and state_values.shape[0] >= required_period_samples
        and bool(np.all(np.isfinite(time_values)))
        and bool(np.all(np.isfinite(state_values)))
    )
    print("JIT-AD well initialized: " + str(well_initialized))
    print("JIT-AD converged: " + str(converged))
    print("Captured samples: " + str(time_values.size) + " / " + str(expected_samples))
    if complete_capture:
        pass
    else:
        print("JIT-AD did not produce a complete finite settling trajectory.")
        return None

    # Retain both endpoints of the period. The monodromy operator builds one
    # transition per adjacent sample pair, so 2001 samples give 2000 steps.
    period_trajectory: Mat = state_values[-required_period_samples:, :]
    period_times: Vec = time_values[-required_period_samples:]
    represented_period: float = float(period_times[-1] - period_times[0])
    print("Represented Floquet period: " + str(represented_period) + " s")
    print("Monodromy transitions: " + str(period_trajectory.shape[0] - 1))

    jacobian_evaluator: SparseADJacobian | None = solver.jit_jacobian_ad.get(
        driver.emt_options.integration_method,
        None,
    )
    if jacobian_evaluator is not None:
        pass
    else:
        print("JIT-AD did not expose the Jacobian evaluator required by Floquet.")
        return None

    parameter_values: list[Const] = problem.get_parameters_values()
    static_parameters: Vec = np.empty(len(parameter_values), dtype=np.float64)
    parameter_index: int
    for parameter_index in range(len(parameter_values)):
        static_parameters[parameter_index] = float(parameter_values[parameter_index].value)
    event_parameter_count: int = problem.get_variable_parameter_number()
    state_count: int = problem.get_states_number()
    monodromy_operator: EmtFloquetOperator = EmtFloquetOperator(
        problem=problem,
        trajectory=period_trajectory,
        h=time_step,
        n_states=state_count,
        method=driver.emt_options.integration_method,
        jac_evaluator=jacobian_evaluator,
        static_params=static_parameters,
        n_event_params=event_parameter_count,
        t_trajectory=period_times,
    )

    # Follow the standard driver's dominant-magnitude Arnoldi selection. The
    # complete model has enough states to use ARPACK instead of dense assembly.
    search_mode_count: int = min(driver.sss_options.k * 2, state_count - 2)
    multipliers_search: CxVec
    right_vectors_search: CxMat
    multipliers_search, right_vectors_search = spla.eigs(
        monodromy_operator,
        k=search_mode_count,
        which="LM",
        tol=1.0e-8,
    )
    sort_indices: np.ndarray = np.argsort(
        -np.abs(multipliers_search),
        kind="stable",
    )[:driver.sss_options.k]
    multipliers: CxVec = multipliers_search[sort_indices]
    right_vectors: CxMat = right_vectors_search[:, sort_indices]
    left_vectors: CxMat = la.pinv(right_vectors).conj().T
    return SmallSignalStabilityEmtResults(
        multipliers=multipliers,
        right_vecs=right_vectors,
        left_vecs=left_vectors,
        period=physical_period,
        stat_vars=problem.get_state_vars(),
    )


def run_full_black_start_small_signal() -> SmallSignalStabilityEmtResults | None:
    """Run EMT Floquet analysis at the settled 5.98 s island operating point.

    The full black-start event sequence is replayed from zero. The active event
    group is explicitly attached to the problem created inside the Small-Signal
    driver because the driver does not select a grid event group automatically.

    :return: Completed Floquet results, or ``None`` when the capture fails.
    """
    # Use the exact EMT discretization and nonlinear tolerance of the validated
    # time-domain black-start case. The 20 ms orbit contains 2000 exact steps.
    time_step: float = 1.0e-5
    assessment_time: float = 5.98
    physical_period: float = 0.02
    requested_modes: int = 45

    # Reuse the production case builders so the Small-Signal study cannot drift
    # from the network, controller configuration or event timing under study.
    grid: gce.MultiCircuit
    devices: list[EditableDevice]
    models: list[Block]
    source_angle: Var
    black_start_switches: list[gce.Switch]
    grid, devices, models, source_angle, black_start_switches = build_network()
    power_flow_results: PowerFlowResults = run_initialization_power_flow(
        grid=grid,
        open_switches=black_start_switches,
    )
    event_group: EmtEventsGroup = build_event_group(
        grid=grid,
        devices=devices,
        models=models,
    )

    # The Floquet driver uses ss_assessment_time as its actual simulation
    # horizon. simulation_time is kept identical to document the intended run.
    emt_options: EmtOptions = EmtOptions(
        time_step=time_step,
        simulation_time=assessment_time,
        tolerance=1.0e-7,
        solver_type=EmtSolverTypes.StructuralCompiled,
        initialization_method=EmtInitializationMethod.Auto,
        init_newton_tol=1.0e-11,
        integration_method=DynamicIntegrationMethod.DaeTrapezoidal,
        newton_enable_fallback=True,
        verbose=1,
    )
    small_signal_options: SmallSignalStabilityEmtOptions = SmallSignalStabilityEmtOptions(
        k=requested_modes,
        target_period=physical_period,
        target_frequency_hz=None,
        ss_assessment_time=assessment_time,
        build_type=SmallSignalEmtBuildTypes.Arnoldi,
        verbose=1,
    )
    driver: SmallSignalStabilityEmtDriver = SmallSignalStabilityEmtDriver(
        grid=grid,
        pf_results=power_flow_results,
        emt_options=emt_options,
        sss_options=small_signal_options,
    )

    # Activating EG_04 is essential: without it, the driver would settle the
    # de-energized t=0 model instead of replaying the black-start sequence.
    driver.problem.set_events_group(event_group)
    print("Floquet states: " + str(driver.problem.get_states_number()))
    print("Floquet algebraic variables: " + str(driver.problem.get_algebraic_var_number()))
    print("Assessment time: " + str(assessment_time) + " s")
    print("Captured period: " + str(physical_period) + " s")
    print("Steps per period: " + str(int(round(physical_period / time_step))))
    results: SmallSignalStabilityEmtResults | None = run_arnoldi_with_jit_ad_capture(
        driver=driver,
        physical_period=physical_period,
    )
    if results is not None:
        return results
    else:
        print("The EMT limit-cycle capture failed; no Floquet results are available.")
        driver.logger.print(title="EMT Floquet driver diagnostics")
        return None


def main() -> None:
    """Run the selected study and persist its modal results.

    :return: None.
    """
    results: SmallSignalStabilityEmtResults | None = run_full_black_start_small_signal()
    if results is not None:
        # Place Small-Signal outputs beside the existing benchmark results while
        # keeping them separate from the large time-domain result arrays.
        output_folder: Path = Path(__file__).resolve().parent / "results" / "full_black_start_sss"
        output_folder.mkdir(parents=True, exist_ok=True)
        write_mode_results(output_folder / "floquet_modes.csv", results)
        write_participation_results(output_folder / "participation_factors.csv", results)
        state_names: list[str] = list()
        state_index: int
        for state_index in range(len(results.stat_vars)):
            state_names.append(str(results.stat_vars[state_index]))
        write_result_plots(
            output_folder=output_folder,
            multipliers=results.multipliers,
            exponents=results.eigenvalues,
            state_names=state_names,
            participation_factors=results.participation_factors,
        )
        print_mode_summary(results)
        print("Saved Floquet results in: " + str(output_folder))
    else:
        print("No output files were written because the Floquet analysis did not complete.")


if __name__ == "__main__":
    main()
else:
    pass
