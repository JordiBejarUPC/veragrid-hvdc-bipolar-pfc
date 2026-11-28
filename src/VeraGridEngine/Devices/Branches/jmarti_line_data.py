# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

from copy import deepcopy
from enum import Enum
from typing import Sequence

import numpy as np


class JMartiSampleSource(Enum):
    """Acquisition route of declared samples, not a certificate of their physics."""

    Unspecified = "Unspecified"
    OverheadGeometrySweep = "Overhead geometry sweep"
    NominalPhaseRlgc = "Nominal phase RLGC"
    SequenceRlgc = "Sequence RLGC"
    UndergroundSequenceRlgc = "Underground sequence RLGC"
    ImportedFrequencyMatrices = "Imported frequency matrices"


class JMartiRationalModeFit:
    """
    Scalar rational fit of one JMARTI modal target.

    The first JMARTI implementation fits each modal channel independently. The
    object stores the resulting pole-residue form together with explicit error
    metrics so later passivity and runtime stages can inspect the fit quality.
    """

    __slots__ = (
        '_mode_index',
        '_target_name',
        '_poles_s',
        '_residues',
        '_constant_term',
        '_proportional_term',
        '_fit_error_rms',
        '_max_relative_error',
        '_iterations_completed',
        '_converged',
        '_stable',
    )

    def __init__(self,
                 mode_index: int,
                 target_name: str,
                 poles_s: np.ndarray,
                 residues: np.ndarray,
                 constant_term: complex,
                 proportional_term: complex,
                 fit_error_rms: float,
                 max_relative_error: float,
                 iterations_completed: int,
                 converged: bool,
                 stable: bool) -> None:
        """
        Store one scalar rational fit.

        :param mode_index: Modal channel index.
        :param target_name: Modal target name.
        :param poles_s: Fitted continuous-time poles.
        :param residues: Fitted residues paired with ``poles_s``.
        :param constant_term: Constant term of the rational fit.
        :param proportional_term: Proportional ``s`` term of the rational fit.
        :param fit_error_rms: Global relative RMS fit error.
        :param max_relative_error: Maximum pointwise relative fit error.
        :param iterations_completed: Iterations of the selected offline fitting algorithm.
        :param converged: Whether that algorithm met its numerical stopping criterion.
        :param stable: Whether every fitted pole lies in the left half-plane.
        :return: None.
        """
        self._mode_index: int = int(mode_index)
        self._target_name: str = str(target_name)
        self._poles_s: np.ndarray = np.asarray(poles_s, dtype=np.complex128)
        self._residues: np.ndarray = np.asarray(residues, dtype=np.complex128)
        self._constant_term: complex = complex(constant_term)
        self._proportional_term: complex = complex(proportional_term)
        self._fit_error_rms: float = float(fit_error_rms)
        self._max_relative_error: float = float(max_relative_error)
        self._iterations_completed: int = int(iterations_completed)
        self._converged: bool = bool(converged)
        self._stable: bool = bool(stable)

    def get_mode_index(self) -> int:
        """
        Return the modal channel index.

        :return: Modal channel index.
        """
        return self._mode_index

    def get_target_name(self) -> str:
        """
        Return the modal target name.

        :return: Modal target name.
        """
        return self._target_name

    def get_poles_s(self) -> np.ndarray:
        """
        Return the fitted continuous-time poles.

        :return: Complex pole vector.
        """
        return self._poles_s

    def get_residues(self) -> np.ndarray:
        """
        Return the fitted residues.

        :return: Complex residue vector.
        """
        return self._residues

    def get_constant_term(self) -> complex:
        """
        Return the fitted constant term.

        :return: Complex constant term.
        """
        return self._constant_term

    def get_proportional_term(self) -> complex:
        """
        Return the fitted proportional term.

        :return: Complex proportional term.
        """
        return self._proportional_term

    def get_fit_error_rms(self) -> float:
        """
        Return the relative RMS fit error.

        :return: Relative RMS fit error.
        """
        return self._fit_error_rms

    def get_max_relative_error(self) -> float:
        """
        Return the maximum pointwise relative fit error.

        :return: Maximum relative fit error.
        """
        return self._max_relative_error

    def get_iterations_completed(self) -> int:
        """
        Return the iterations performed by the selected offline fitting algorithm.

        :return: Completed iteration count.
        """
        return self._iterations_completed

    def get_converged(self) -> bool:
        """
        Return whether the selected offline fitting algorithm converged.

        :return: Boolean convergence flag.
        """
        return self._converged

    def get_stable(self) -> bool:
        """
        Return whether every fitted pole is stable.

        :return: Boolean stability flag.
        """
        return self._stable


class JMartiModeDelayEstimate:
    """
    Delay estimate of one modal propagation channel.
    """

    __slots__ = (
        '_mode_index',
        '_tau_s',
        '_rms_phase_error_rad',
    )

    def __init__(self, mode_index: int, tau_s: float, rms_phase_error_rad: float) -> None:
        """
        Store one modal delay estimate.

        :param mode_index: Modal channel index.
        :param tau_s: Estimated pure delay in seconds.
        :param rms_phase_error_rad: RMS residual of the affine phase fit.
        :return: None.
        """
        self._mode_index: int = int(mode_index)
        self._tau_s: float = float(tau_s)
        self._rms_phase_error_rad: float = float(rms_phase_error_rad)

    def get_mode_index(self) -> int:
        """
        Return the modal channel index.

        :return: Modal channel index.
        """
        return self._mode_index

    def get_tau_s(self) -> float:
        """
        Return the estimated delay in seconds.

        :return: Delay in seconds.
        """
        return self._tau_s

    def get_rms_phase_error_rad(self) -> float:
        """
        Return the RMS residual of the affine phase fit.

        :return: RMS residual in radians.
        """
        return self._rms_phase_error_rad


class JMartiModePassivityReport:
    """
    Passivity-like and boundedness metrics for one scalar JMARTI mode.

    The first JMARTI implementation treats the modal channels independently. For
    that reason the physical admissibility checks are also scalar per mode:
    ``Re(Yc)`` must remain non-negative within tolerance and ``|Hres|`` must not
    exceed one beyond the configured slack.
    """

    __slots__ = (
        '_mode_index',
        '_target_name',
        '_minimum_real_part',
        '_maximum_gain',
        '_minimum_real_frequency_hz',
        '_maximum_gain_frequency_hz',
        '_passes_real_part_check',
        '_passes_gain_check',
    )

    def __init__(self,
                 mode_index: int,
                 target_name: str,
                 minimum_real_part: float,
                 maximum_gain: float,
                 minimum_real_frequency_hz: float,
                 maximum_gain_frequency_hz: float,
                 passes_real_part_check: bool,
                 passes_gain_check: bool) -> None:
        """
        Store one scalar passivity/boundedness report.

        :param mode_index: Modal channel index.
        :param target_name: Scalar target name.
        :param minimum_real_part: Minimum sampled real part.
        :param maximum_gain: Maximum sampled magnitude.
        :param minimum_real_frequency_hz: Frequency where the minimum real part occurs.
        :param maximum_gain_frequency_hz: Frequency where the maximum gain occurs.
        :param passes_real_part_check: Whether the real-part test passes.
        :param passes_gain_check: Whether the gain test passes.
        :return: None.
        """
        self._mode_index: int = int(mode_index)
        self._target_name: str = str(target_name)
        self._minimum_real_part: float = float(minimum_real_part)
        self._maximum_gain: float = float(maximum_gain)
        self._minimum_real_frequency_hz: float = float(minimum_real_frequency_hz)
        self._maximum_gain_frequency_hz: float = float(maximum_gain_frequency_hz)
        self._passes_real_part_check: bool = bool(passes_real_part_check)
        self._passes_gain_check: bool = bool(passes_gain_check)

    def get_mode_index(self) -> int:
        """
        Return the modal channel index.

        :return: Modal channel index.
        """
        return self._mode_index

    def get_target_name(self) -> str:
        """
        Return the scalar target name.

        :return: Scalar target name.
        """
        return self._target_name

    def get_minimum_real_part(self) -> float:
        """
        Return the minimum sampled real part.

        :return: Minimum sampled real part.
        """
        return self._minimum_real_part

    def get_maximum_gain(self) -> float:
        """
        Return the maximum sampled magnitude.

        :return: Maximum sampled magnitude.
        """
        return self._maximum_gain

    def get_minimum_real_frequency_hz(self) -> float:
        """
        Return the frequency where the minimum real part occurs.

        :return: Frequency in Hz.
        """
        return self._minimum_real_frequency_hz

    def get_maximum_gain_frequency_hz(self) -> float:
        """
        Return the frequency where the maximum magnitude occurs.

        :return: Frequency in Hz.
        """
        return self._maximum_gain_frequency_hz

    def get_passes_real_part_check(self) -> bool:
        """
        Return whether the real-part admissibility test passes.

        :return: Boolean state.
        """
        return self._passes_real_part_check

    def get_passes_gain_check(self) -> bool:
        """
        Return whether the gain admissibility test passes.

        :return: Boolean state.
        """
        return self._passes_gain_check


class JMartiPassivityReport:
    """
    Aggregate passivity-like report for a set of scalar JMARTI fits.
    """

    __slots__ = (
        '_frequency_hz',
        '_mode_reports',
    )

    def __init__(self, frequency_hz: np.ndarray, mode_reports: Sequence[JMartiModePassivityReport]) -> None:
        """
        Store one aggregate passivity report.

        :param frequency_hz: Dense frequency grid used for the checks.
        :param mode_reports: Per-mode admissibility reports.
        :return: None.
        """
        self._frequency_hz: np.ndarray = np.asarray(frequency_hz, dtype=np.float64)
        self._mode_reports: tuple[JMartiModePassivityReport, ...] = tuple(mode_reports)

    def get_frequency_hz(self) -> np.ndarray:
        """
        Return the dense frequency grid used for the checks.

        :return: Dense frequency grid in Hz.
        """
        return self._frequency_hz

    def get_mode_reports(self) -> tuple[JMartiModePassivityReport, ...]:
        """
        Return the per-mode reports.

        :return: Per-mode report tuple.
        """
        return self._mode_reports

    def get_all_checks_pass(self) -> bool:
        """
        Return whether every mode passes its admissibility checks.

        :return: Boolean global status.
        """
        report_index: int = 0

        while report_index < len(self._mode_reports):
            report: JMartiModePassivityReport = self._mode_reports[report_index]

            if report.get_passes_real_part_check() and report.get_passes_gain_check():
                pass
            else:
                return False

            report_index += 1

        return True


class JMartiFitBundle:
    """
    Aggregated offline JMARTI fitting product ready for runtime conversion.

    The fitting pipeline produces modal preprocessing, per-mode delay estimates,
    per-mode rational fits and optional passivity diagnostics. This object keeps
    those pieces together under one typed interface before the EMT runtime layer
    discretizes and consumes them.
    """

    __slots__ = (
        '_frequency_hz',
        '_line_length_m',
        '_phase_labels',
        '_modal_transform',
        '_modal_transform_inv',
        '_reference_frequency_hz',
        '_decoupling_error_z',
        '_decoupling_error_y',
        '_mode_delays',
        '_yc_fits',
        '_hres_fits',
        '_passivity_report',
        '_sample_source',
    )

    def __init__(self,
                 frequency_hz: np.ndarray,
                 line_length_m: float,
                 phase_labels: tuple[str, ...],
                 modal_transform: np.ndarray,
                 modal_transform_inv: np.ndarray,
                 reference_frequency_hz: float,
                 decoupling_error_z: np.ndarray,
                 decoupling_error_y: np.ndarray,
                 mode_delays: Sequence[JMartiModeDelayEstimate],
                 yc_fits: Sequence[JMartiRationalModeFit],
                 hres_fits: Sequence[JMartiRationalModeFit],
                 passivity_report: JMartiPassivityReport | None,
                 sample_source: JMartiSampleSource = JMartiSampleSource.Unspecified) -> None:
        """
        Store one complete offline JMARTI fitting bundle.

        :param frequency_hz: Frequency grid in Hz.
        :param line_length_m: Line length in meters.
        :param phase_labels: Ordered phase labels.
        :param modal_transform: Frozen modal transform.
        :param modal_transform_inv: Inverse frozen modal transform.
        :param reference_frequency_hz: Frequency used to freeze the modal basis.
        :param decoupling_error_z: Off-diagonal Z decoupling errors.
        :param decoupling_error_y: Off-diagonal Y decoupling errors.
        :param mode_delays: Modal delay estimates.
        :param yc_fits: Scalar rational fits of ``Yc`` per mode.
        :param hres_fits: Scalar rational fits of ``Hres`` per mode.
        :param passivity_report: Optional passivity report.
        :param sample_source: Declared acquisition route, without implied physical validation.
        :return: None.
        """
        self._frequency_hz: np.ndarray = np.asarray(frequency_hz, dtype=np.float64)
        self._line_length_m: float = float(line_length_m)
        self._phase_labels: tuple[str, ...] = phase_labels
        self._modal_transform: np.ndarray = np.asarray(modal_transform, dtype=np.complex128)
        self._modal_transform_inv: np.ndarray = np.asarray(modal_transform_inv, dtype=np.complex128)
        self._reference_frequency_hz: float = float(reference_frequency_hz)
        self._decoupling_error_z: np.ndarray = np.asarray(decoupling_error_z, dtype=np.float64)
        self._decoupling_error_y: np.ndarray = np.asarray(decoupling_error_y, dtype=np.float64)
        self._mode_delays: tuple[JMartiModeDelayEstimate, ...] = tuple(mode_delays)
        self._yc_fits: tuple[JMartiRationalModeFit, ...] = tuple(yc_fits)
        self._hres_fits: tuple[JMartiRationalModeFit, ...] = tuple(hres_fits)
        self._passivity_report: JMartiPassivityReport | None = passivity_report
        self._sample_source: JMartiSampleSource = sample_source

    def get_frequency_hz(self) -> np.ndarray:
        """
        Return the fitted frequency grid.

        :return: Frequency grid in Hz.
        """
        return self._frequency_hz

    def get_line_length_m(self) -> float:
        """
        Return the line length in meters.

        :return: Line length in meters.
        """
        return self._line_length_m

    def get_phase_labels(self) -> tuple[str, ...]:
        """
        Return the ordered phase labels.

        :return: Ordered phase-label tuple.
        """
        return self._phase_labels

    def get_modal_transform(self) -> np.ndarray:
        """
        Return the frozen modal transform.

        :return: Complex modal transform.
        """
        return self._modal_transform

    def get_modal_transform_inv(self) -> np.ndarray:
        """
        Return the inverse frozen modal transform.

        :return: Inverse modal transform.
        """
        return self._modal_transform_inv

    def get_reference_frequency_hz(self) -> float:
        """
        Return the frequency used to freeze the modal basis.

        :return: Reference frequency in Hz.
        """
        return self._reference_frequency_hz

    def get_decoupling_error_z(self) -> np.ndarray:
        """
        Return the off-diagonal Z decoupling errors.

        :return: Real-valued Z decoupling error vector.
        """
        return self._decoupling_error_z

    def get_decoupling_error_y(self) -> np.ndarray:
        """
        Return the off-diagonal Y decoupling errors.

        :return: Real-valued Y decoupling error vector.
        """
        return self._decoupling_error_y

    def get_mode_delays(self) -> tuple[JMartiModeDelayEstimate, ...]:
        """
        Return the modal delay estimates.

        :return: Per-mode delay tuple.
        """
        return self._mode_delays

    def get_yc_fits(self) -> tuple[JMartiRationalModeFit, ...]:
        """
        Return the scalar ``Yc`` fits.

        :return: Per-mode ``Yc`` fit tuple.
        """
        return self._yc_fits

    def get_hres_fits(self) -> tuple[JMartiRationalModeFit, ...]:
        """
        Return the scalar ``Hres`` fits.

        :return: Per-mode ``Hres`` fit tuple.
        """
        return self._hres_fits

    def get_passivity_report(self) -> JMartiPassivityReport | None:
        """
        Return the optional passivity report.

        :return: Passivity report or ``None``.
        """
        return self._passivity_report

    def get_mode_count(self) -> int:
        """
        Return the modal order of the fit bundle.

        :return: Number of modes.
        """
        return int(len(self._mode_delays))

    def get_sample_source(self) -> JMartiSampleSource:
        """Return the declared sample acquisition route, not a validation status.

        :return: Acquisition category retained from preprocessing or native input.
        """
        return self._sample_source


class JMartiDiscretization(Enum):
    """Convention used by stored modal coefficients and direct terms."""

    ZeroOrderHold = "Zero-order hold"
    Trapezoidal = "Trapezoidal"


class JMartiModeRuntimeData:
    """
    Discrete-time runtime coefficients of one scalar JMARTI modal channel.

    The EMT runtime will later consume these coefficients directly instead of
    re-discretizing every pole on the fly. This keeps the time-stepping loop as
    lean as possible.
    """

    __slots__ = (
        '_mode_index',
        '_tau_s',
        '_delay_step_count',
        '_residual_delay_s',
        '_yc_poles_s',
        '_yc_residues',
        '_yc_constant_term',
        '_yc_proportional_term',
        '_hres_poles_s',
        '_hres_residues',
        '_hres_constant_term',
        '_hres_proportional_term',
        '_yc_alpha',
        '_yc_beta',
        '_hres_alpha',
        '_hres_beta',
    )

    def __init__(self,
                 mode_index: int,
                 tau_s: float,
                 delay_step_count: int,
                 residual_delay_s: float,
                 yc_poles_s: np.ndarray,
                 yc_residues: np.ndarray,
                 yc_constant_term: complex,
                 yc_proportional_term: complex,
                 hres_poles_s: np.ndarray,
                 hres_residues: np.ndarray,
                 hres_constant_term: complex,
                 hres_proportional_term: complex,
                 yc_alpha: np.ndarray,
                 yc_beta: np.ndarray,
                 hres_alpha: np.ndarray,
                 hres_beta: np.ndarray) -> None:
        """
        Store one discretized modal runtime record.

        :param mode_index: Modal channel index.
        :param tau_s: Estimated pure delay in seconds.
        :param delay_step_count: Integer delay in EMT steps.
        :param residual_delay_s: Remaining sub-step delay in seconds.
        :param yc_poles_s: Continuous-time poles of ``Yc``.
        :param yc_residues: Residues of ``Yc``.
        :param yc_constant_term: Constant term of ``Yc``.
        :param yc_proportional_term: Proportional term of ``Yc``.
        :param hres_poles_s: Continuous-time poles of ``Hres``.
        :param hres_residues: Residues of ``Hres``.
        :param hres_constant_term: Constant term of ``Hres``.
        :param hres_proportional_term: Proportional term of ``Hres``.
        :param yc_alpha: Trapezoidal discrete state-transition multipliers of ``Yc``.
        :param yc_beta: Trapezoidal discrete input gains of ``Yc``.
        :param hres_alpha: Trapezoidal discrete state-transition multipliers of ``Hres``.
        :param hres_beta: Trapezoidal discrete input gains of ``Hres``.
        :return: None.
        """
        self._mode_index: int = int(mode_index)
        self._tau_s: float = float(tau_s)
        self._delay_step_count: int = int(delay_step_count)
        self._residual_delay_s: float = float(residual_delay_s)
        self._yc_poles_s: np.ndarray = np.asarray(yc_poles_s, dtype=np.complex128)
        self._yc_residues: np.ndarray = np.asarray(yc_residues, dtype=np.complex128)
        self._yc_constant_term: complex = complex(yc_constant_term)
        self._yc_proportional_term: complex = complex(yc_proportional_term)
        self._hres_poles_s: np.ndarray = np.asarray(hres_poles_s, dtype=np.complex128)
        self._hres_residues: np.ndarray = np.asarray(hres_residues, dtype=np.complex128)
        self._hres_constant_term: complex = complex(hres_constant_term)
        self._hres_proportional_term: complex = complex(hres_proportional_term)
        self._yc_alpha: np.ndarray = np.asarray(yc_alpha, dtype=np.complex128)
        self._yc_beta: np.ndarray = np.asarray(yc_beta, dtype=np.complex128)
        self._hres_alpha: np.ndarray = np.asarray(hres_alpha, dtype=np.complex128)
        self._hres_beta: np.ndarray = np.asarray(hres_beta, dtype=np.complex128)

    def get_mode_index(self) -> int:
        """
        Return the modal channel index.

        :return: Modal channel index.
        """
        return self._mode_index

    def get_tau_s(self) -> float:
        """
        Return the pure delay in seconds.

        :return: Pure delay in seconds.
        """
        return self._tau_s

    def get_delay_step_count(self) -> int:
        """
        Return the integer delay in EMT steps.

        :return: Integer delay in EMT steps.
        """
        return self._delay_step_count

    def get_residual_delay_s(self) -> float:
        """
        Return the unresolved sub-step delay in seconds.

        :return: Residual delay in seconds.
        """
        return self._residual_delay_s

    def get_yc_poles_s(self) -> np.ndarray:
        """
        Return the continuous-time poles of ``Yc``.

        :return: Complex pole vector of ``Yc``.
        """
        return self._yc_poles_s

    def get_yc_residues(self) -> np.ndarray:
        """
        Return the residues of ``Yc``.

        :return: Complex residue vector of ``Yc``.
        """
        return self._yc_residues

    def get_yc_constant_term(self) -> complex:
        """
        Return the constant term of ``Yc``.

        :return: Complex constant term of ``Yc``.
        """
        return self._yc_constant_term

    def get_yc_proportional_term(self) -> complex:
        """
        Return the proportional term of ``Yc``.

        :return: Complex proportional term of ``Yc``.
        """
        return self._yc_proportional_term

    def get_hres_poles_s(self) -> np.ndarray:
        """
        Return the continuous-time poles of ``Hres``.

        :return: Complex pole vector of ``Hres``.
        """
        return self._hres_poles_s

    def get_hres_residues(self) -> np.ndarray:
        """
        Return the residues of ``Hres``.

        :return: Complex residue vector of ``Hres``.
        """
        return self._hres_residues

    def get_hres_constant_term(self) -> complex:
        """
        Return the constant term of ``Hres``.

        :return: Complex constant term of ``Hres``.
        """
        return self._hres_constant_term

    def get_hres_proportional_term(self) -> complex:
        """
        Return the proportional term of ``Hres``.

        :return: Complex proportional term of ``Hres``.
        """
        return self._hres_proportional_term

    def get_yc_alpha(self) -> np.ndarray:
        """
        Return the stored discrete state-transition multipliers of ``Yc``.

        :return: Complex transition multipliers.
        """
        return self._yc_alpha

    def get_yc_beta(self) -> np.ndarray:
        """
        Return the stored discrete input gains of ``Yc``.

        :return: Complex input gains.
        """
        return self._yc_beta

    def get_hres_alpha(self) -> np.ndarray:
        """
        Return the stored discrete state-transition multipliers of ``Hres``.

        :return: Complex transition multipliers.
        """
        return self._hres_alpha

    def get_hres_beta(self) -> np.ndarray:
        """
        Return the stored discrete input gains of ``Hres``.

        :return: Complex input gains.
        """
        return self._hres_beta


class JMartiRuntimeData:
    """
    Runtime-ready discrete JMARTI data built from one offline fit bundle.
    """

    __slots__ = (
        '_time_step_s',
        '_line_length_m',
        '_phase_labels',
        '_modal_transform',
        '_modal_transform_inv',
        '_reference_frequency_hz',
        '_mode_data',
        '_discretization',
    )

    def __init__(self,
                 time_step_s: float,
                 line_length_m: float,
                 phase_labels: tuple[str, ...],
                 modal_transform: np.ndarray,
                 modal_transform_inv: np.ndarray,
                 reference_frequency_hz: float,
                 mode_data: tuple[JMartiModeRuntimeData, ...],
                 discretization: JMartiDiscretization = JMartiDiscretization.ZeroOrderHold) -> None:
        """
        Store one runtime-ready JMARTI dataset.

        :param time_step_s: EMT time step in seconds.
        :param line_length_m: Line length in meters.
        :param phase_labels: Ordered phase labels.
        :param modal_transform: Frozen modal transform.
        :param modal_transform_inv: Inverse frozen modal transform.
        :param reference_frequency_hz: Frequency used to freeze the modal basis.
        :param mode_data: Discrete modal runtime data.
        :param discretization: Stored coefficient convention; legacy records use ZOH.
        :return: None.
        """
        self._time_step_s: float = float(time_step_s)
        self._line_length_m: float = float(line_length_m)
        self._phase_labels: tuple[str, ...] = phase_labels
        self._modal_transform: np.ndarray = np.asarray(modal_transform, dtype=np.complex128)
        self._modal_transform_inv: np.ndarray = np.asarray(modal_transform_inv, dtype=np.complex128)
        self._reference_frequency_hz: float = float(reference_frequency_hz)
        self._mode_data: tuple[JMartiModeRuntimeData, ...] = mode_data
        self._discretization: JMartiDiscretization = discretization

    def get_discretization(self) -> JMartiDiscretization:
        """Return the stored coefficient convention.

        :return: Discretization used for the modal coefficients and direct terms.
        """
        return self._discretization

    def get_time_step_s(self) -> float:
        """
        Return the EMT time step in seconds.

        :return: EMT time step in seconds.
        """
        return self._time_step_s

    def get_mode_data(self) -> tuple[JMartiModeRuntimeData, ...]:
        """
        Return the discrete modal runtime records.

        :return: Modal runtime tuple.
        """
        return self._mode_data

    def get_modal_transform(self) -> np.ndarray:
        """
        Return Tv, the map from modal to phase voltages.

        :return: Complex modal transform.
        """
        return self._modal_transform

    def get_modal_transform_inv(self) -> np.ndarray:
        """
        Return Tv^-1; its transpose maps modal currents to phase currents.

        :return: Inverse modal transform.
        """
        return self._modal_transform_inv

    def get_line_length_m(self) -> float:
        """
        Return the line length in meters.

        :return: Line length in meters.
        """
        return self._line_length_m

    def get_phase_labels(self) -> tuple[str, ...]:
        """
        Return the ordered phase labels.

        :return: Ordered phase-label tuple.
        """
        return self._phase_labels

    def get_reference_frequency_hz(self) -> float:
        """
        Return the modal-reference frequency.

        :return: Reference frequency in Hz.
        """
        return self._reference_frequency_hz

    def get_mode_count(self) -> int:
        """
        Return the number of modes.

        :return: Number of modes.
        """
        return int(len(self._mode_data))


class JMartiLineData:
    """Own the continuous fit and explicitly selected runtime coefficients of one line."""

    __slots__ = ('_fit_bundle', '_runtime_override')

    def __init__(self) -> None:
        """Initialize both independent declaration slots to ``None``."""
        self._fit_bundle: JMartiFitBundle | None = None
        self._runtime_override: JMartiRuntimeData | None = None

    @property
    def fit_bundle(self) -> JMartiFitBundle | None:
        """Return the installed continuous JMARTI fit, if present."""
        return self._fit_bundle

    @fit_bundle.setter
    def fit_bundle(self, value: JMartiFitBundle | None) -> None:
        """Install or clear the continuous fit without changing the override.

        :param value: Existing canonical fit bundle or ``None`` to clear it.
        """
        if value is None or isinstance(value, JMartiFitBundle):
            self._fit_bundle = value
        else:
            raise ValueError("JMARTI fit_bundle must be a JMartiFitBundle or None")

    @property
    def runtime_override(self) -> JMartiRuntimeData | None:
        """Return the explicitly installed coefficients, not a solver's derived state."""
        return self._runtime_override

    @runtime_override.setter
    def runtime_override(self, value: JMartiRuntimeData | None) -> None:
        """Install or clear the explicit coefficients without changing the continuous fit.

        :param value: Existing canonical runtime data or ``None`` to clear it.
        """
        if value is None or isinstance(value, JMartiRuntimeData):
            self._runtime_override = value
        else:
            raise ValueError("JMARTI runtime_override must be a JMartiRuntimeData or None")

    def copy(self) -> JMartiLineData:
        """Return an independent owner, including all nested records and NumPy buffers."""
        return deepcopy(self)

    def __eq__(self, other: object) -> bool:
        """Compare declarations, not allocation identity, for circuit comparison and diffs.

        :param other: Candidate owner to compare.
        :return: Whether both owners declare the same data.
        """
        if self is other:
            return True
        elif isinstance(other, JMartiLineData):
            # The declarative comparison also gives an explicit equality to nonfinite diagnostics.
            return self.to_dict() == other.to_dict()
        else:
            return False

    def to_dict(self) -> dict[str, object]:
        """Return a version-2 declaration with explicit source and no solver state."""
        return dict(
            version=2,
            fit_bundle=None if self._fit_bundle is None else _encode_jmarti_fit_bundle(self._fit_bundle),
            runtime_override=(None if self._runtime_override is None
                              else _encode_jmarti_runtime_data(self._runtime_override)),
        )

    def parse(self, data: object) -> None:
        """Replace both slots only after decoding and structurally validating the whole declaration.

        :param data: Version-1 or version-2 declaration with explicitly nullable data slots.
        :raises ValueError: If the declaration is malformed or uses an unsupported version.
        """
        record: dict[str, object] = _require_jmarti_record(
            data, ('version', 'fit_bundle', 'runtime_override'), 'JMARTI line data',
        )
        version: object = record['version']
        if not isinstance(version, int) or isinstance(version, bool) or version not in (1, 2):
            raise ValueError("JMARTI line data version must be the integer 1 or 2")
        else:
            pass

        # Decode into local canonical records; a failure in either slot leaves both as installed.
        fit_payload: object = record['fit_bundle']
        runtime_payload: object = record['runtime_override']
        fit_bundle: JMartiFitBundle | None = (
            None if fit_payload is None else _decode_jmarti_fit_bundle(fit_payload, version=version)
        )
        runtime_override: JMartiRuntimeData | None = (
            None if runtime_payload is None else _decode_jmarti_runtime_data(runtime_payload)
        )
        self.fit_bundle = fit_bundle
        self.runtime_override = runtime_override


def _require_jmarti_record(data: object, fields: tuple[str, ...], label: str) -> dict[str, object]:
    """Check the complete field set before indexing a versioned record.

    :param data: Untrusted native snapshot value.
    :param fields: Required fields, including the ones whose value may be null.
    :param label: Record name for errors.
    :return: Checked record; its field values still require individual validation.
    """
    if isinstance(data, dict) and data.keys() == set(fields):
        return data
    else:
        raise ValueError(f"{label} requires {', '.join(fields[:-1])} and {fields[-1]}")


def _encode_jmarti_float(value: float) -> float | str:
    """Store a real number without emitting a bare JSON NaN or Infinity.

    :param value: Declared real component or diagnostic.
    :return: Finite JSON number, or one of the three nonfinite tokens.
    """
    if np.isfinite(value):
        return float(value)
    elif np.isnan(value):
        return 'nan'
    else:
        return '+inf' if value > 0.0 else '-inf'


def _decode_jmarti_float(value: object, label: str) -> float:
    """Read a real number without coercing booleans, numeric strings or untagged nonfinites.

    :param value: Raw real component or diagnostic.
    :param label: Field path for errors.
    :return: Declared float, including a nonfinite value only when explicitly tokenized.
    """
    if isinstance(value, str):
        if value == 'nan':
            return float('nan')
        elif value == '+inf':
            return float('inf')
        elif value == '-inf':
            return -float('inf')
        else:
            raise ValueError(f"{label} must be a number or one of nan, +inf, -inf")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            number: float = float(value)
        except OverflowError as error:
            raise ValueError(f"{label} must be a finite number or an explicit nonfinite token") from error
        if np.isfinite(number):
            return number
        else:
            raise ValueError(f"{label} must be a finite number or an explicit nonfinite token")
    else:
        raise ValueError(f"{label} must be a number or one of nan, +inf, -inf")


def _encode_jmarti_real_vector(values: np.ndarray) -> list[float | str]:
    """Encode the ordered real values of a vector, including explicit nonfinite tokens.

    :param values: Real vector or one component of a complex array.
    :return: JSON-compatible list in the original order.
    """
    if values.ndim == 1:
        return [_encode_jmarti_float(value) for value in values]
    else:
        raise ValueError("JMARTI real data must be a vector")


def _decode_jmarti_real_vector(data: object, label: str) -> np.ndarray:
    """Read a JSON list of real values into its final numerical representation.

    :param data: Raw vector declaration.
    :param label: Field path for errors.
    :return: Float64 vector with its declared length.
    """
    if isinstance(data, list):
        values: np.ndarray = np.empty(len(data), dtype=np.float64)
        index: int
        value: object
        for index, value in enumerate(data):
            values[index] = _decode_jmarti_float(value, f"{label}[{index}]")
        return values
    else:
        raise ValueError(f"{label} must be a list of numbers")


def _encode_jmarti_complex_scalar(value: complex) -> dict[str, object]:
    """Encode a rational scalar term as two independent number fields.

    :param value: Complex constant or proportional coefficient.
    :return: Declaration with real and imaginary components.
    """
    return dict(real=_encode_jmarti_float(value.real), imag=_encode_jmarti_float(value.imag))


def _decode_jmarti_complex_scalar(data: object, label: str) -> complex:
    """Decode a rational scalar term without combining components arithmetically.

    :param data: Raw complex scalar declaration.
    :param label: Field path for errors.
    :return: Complex value with the exact declared components.
    """
    record: dict[str, object] = _require_jmarti_record(data, ('real', 'imag'), label)
    return complex(_decode_jmarti_float(record['real'], f'{label}.real'),
                   _decode_jmarti_float(record['imag'], f'{label}.imag'))


def _encode_jmarti_complex_array(values: np.ndarray, shape: tuple[int, ...], label: str) -> dict[str, object]:
    """Check the field's declared shape before encoding separate complex components.

    :param values: Modal matrix or coefficient vector.
    :param shape: Exact expected shape, including the rank required by this field.
    :param label: Field path for diagnostics.
    :return: Two independently encoded real and imaginary components.
    """
    if values.shape != shape:
        raise ValueError(f"{label} must have shape {shape}, got {values.shape}")
    elif values.ndim == 1:
        return dict(real=_encode_jmarti_real_vector(values.real), imag=_encode_jmarti_real_vector(values.imag))
    elif values.ndim == 2:
        return dict(real=[_encode_jmarti_real_vector(row) for row in values.real],
                    imag=[_encode_jmarti_real_vector(row) for row in values.imag])
    else:
        raise ValueError("JMARTI complex data must be a vector or matrix")


def _decode_jmarti_complex_array(data: object, ndim: int, label: str) -> np.ndarray:
    """Read equally shaped components and assemble the final complex vector or matrix.

    :param data: Raw complex array declaration.
    :param ndim: Declared rank of the field (one for a vector, two for a modal matrix).
    :param label: Field path for errors.
    :return: Complex128 array, preserving each component even when the other is nonfinite.
    """
    record: dict[str, object] = _require_jmarti_record(data, ('real', 'imag'), label)
    real: object = record['real']
    imag: object = record['imag']
    if not isinstance(real, list) or not isinstance(imag, list):
        raise ValueError(f"{label}: real and imag must be lists")
    elif len(real) != len(imag):
        raise ValueError(f"{label}: real and imag shapes must match")
    else:
        pass

    values: np.ndarray
    if ndim == 1:
        values = np.empty(len(real), dtype=np.complex128)
        values.real = _decode_jmarti_real_vector(real, f'{label}.real')
        values.imag = _decode_jmarti_real_vector(imag, f'{label}.imag')
    else:
        # Validate rectangularity before allocating: a ragged payload must not
        # reserve a dense rows-by-columns buffer based only on its first row.
        first_row: object = real[0] if real else list()
        if not isinstance(first_row, list):
            raise ValueError(f"{label}: real and imag must be matrices")
        else:
            column_count: int = len(first_row)
        real_row: object
        imag_row: object
        for real_row, imag_row in zip(real, imag):
            if not isinstance(real_row, list) or not isinstance(imag_row, list):
                raise ValueError(f"{label}: real and imag must be matrices")
            elif len(real_row) != len(imag_row):
                raise ValueError(f"{label}: real and imag shapes must match")
            elif len(real_row) != column_count:
                raise ValueError(f"{label}: matrix rows must have the same length")
            else:
                pass

        values = np.empty((len(real), column_count), dtype=np.complex128)
        index: int
        for index in range(len(real)):
            values.real[index, :] = _decode_jmarti_real_vector(real[index], f'{label}.real[{index}]')
            values.imag[index, :] = _decode_jmarti_real_vector(imag[index], f'{label}.imag[{index}]')
    return values


def _encode_jmarti_rational_mode_fit(fit: JMartiRationalModeFit) -> dict[str, object]:
    """Serialize all continuous pole-residue terms and fitting diagnostics of one mode.

    :param fit: Canonical rational mode fit.
    :return: Version-1 rational mode declaration.
    """
    poles: np.ndarray = fit.get_poles_s()
    shape: tuple[int, ...] = (poles.size,)
    return dict(
        mode_index=fit.get_mode_index(), target_name=fit.get_target_name(),
        poles_s=_encode_jmarti_complex_array(poles, shape, 'JMARTI rational fit.poles_s'),
        residues=_encode_jmarti_complex_array(fit.get_residues(), shape, 'JMARTI rational fit.residues'),
        constant_term=_encode_jmarti_complex_scalar(fit.get_constant_term()),
        proportional_term=_encode_jmarti_complex_scalar(fit.get_proportional_term()),
        fit_error_rms=_encode_jmarti_float(fit.get_fit_error_rms()),
        max_relative_error=_encode_jmarti_float(fit.get_max_relative_error()),
        iterations_completed=fit.get_iterations_completed(), converged=fit.get_converged(), stable=fit.get_stable(),
    )


def _decode_jmarti_rational_mode_fit(data: object, label: str) -> JMartiRationalModeFit:
    """Restore one rational mode and its stored diagnostics without fitting or stability checks.

    :param data: Raw scalar-fit declaration.
    :param label: Field path for errors.
    :return: Canonical fit with aligned pole and residue vectors.
    """
    record: dict[str, object] = _require_jmarti_record(
        data, ('mode_index', 'target_name', 'poles_s', 'residues', 'constant_term', 'proportional_term',
               'fit_error_rms', 'max_relative_error', 'iterations_completed', 'converged', 'stable'), label,
    )
    index: object = record['mode_index']
    target: object = record['target_name']
    iterations: object = record['iterations_completed']
    converged: object = record['converged']
    stable: object = record['stable']
    if not isinstance(index, int) or isinstance(index, bool):
        raise ValueError(f"{label}.mode_index must be an integer")
    elif not isinstance(target, str):
        raise ValueError(f"{label}.target_name must be a string")
    elif not isinstance(iterations, int) or isinstance(iterations, bool):
        raise ValueError(f"{label}.iterations_completed must be an integer")
    elif not isinstance(converged, bool) or not isinstance(stable, bool):
        raise ValueError(f"{label}: converged and stable must be booleans")
    else:
        pass
    poles: np.ndarray = _decode_jmarti_complex_array(record['poles_s'], 1, f'{label}.poles_s')
    residues: np.ndarray = _decode_jmarti_complex_array(record['residues'], 1, f'{label}.residues')
    if poles.shape != residues.shape:
        raise ValueError(f"{label}: poles_s and residues shapes must match")
    else:
        return JMartiRationalModeFit(
            mode_index=index, target_name=target, poles_s=poles, residues=residues,
            constant_term=_decode_jmarti_complex_scalar(record['constant_term'], f'{label}.constant_term'),
            proportional_term=_decode_jmarti_complex_scalar(record['proportional_term'], f'{label}.proportional_term'),
            fit_error_rms=_decode_jmarti_float(record['fit_error_rms'], f'{label}.fit_error_rms'),
            max_relative_error=_decode_jmarti_float(record['max_relative_error'], f'{label}.max_relative_error'),
            iterations_completed=iterations, converged=converged, stable=stable,
        )


def _encode_jmarti_mode_delay_estimate(delay: JMartiModeDelayEstimate) -> dict[str, object]:
    """Serialize the declared pure delay and phase residual of a single mode.

    :param delay: Canonical modal delay estimate.
    :return: Version-1 delay declaration.
    """
    return dict(mode_index=delay.get_mode_index(), tau_s=_encode_jmarti_float(delay.get_tau_s()),
                rms_phase_error_rad=_encode_jmarti_float(delay.get_rms_phase_error_rad()))


def _decode_jmarti_mode_delay_estimate(data: object, label: str) -> JMartiModeDelayEstimate:
    """Read a modal delay estimate without recalculating it from propagation samples.

    :param data: Raw delay declaration.
    :param label: Field path for errors.
    :return: Canonical delay record.
    """
    record: dict[str, object] = _require_jmarti_record(data, ('mode_index', 'tau_s', 'rms_phase_error_rad'), label)
    index: object = record['mode_index']
    if not isinstance(index, int) or isinstance(index, bool):
        raise ValueError(f"{label}.mode_index must be an integer")
    else:
        return JMartiModeDelayEstimate(
            mode_index=index,
            tau_s=_decode_jmarti_float(record['tau_s'], f'{label}.tau_s'),
            rms_phase_error_rad=_decode_jmarti_float(record['rms_phase_error_rad'], f'{label}.rms_phase_error_rad'),
        )


def _encode_jmarti_mode_passivity_report(report: JMartiModePassivityReport) -> dict[str, object]:
    """Serialize the saved diagnostic values and decision flags of one target and mode.

    :param report: Canonical diagnostic entry.
    :return: Version-1 scalar report declaration.
    """
    return dict(
        mode_index=report.get_mode_index(), target_name=report.get_target_name(),
        minimum_real_part=_encode_jmarti_float(report.get_minimum_real_part()),
        maximum_gain=_encode_jmarti_float(report.get_maximum_gain()),
        minimum_real_frequency_hz=_encode_jmarti_float(report.get_minimum_real_frequency_hz()),
        maximum_gain_frequency_hz=_encode_jmarti_float(report.get_maximum_gain_frequency_hz()),
        passes_real_part_check=report.get_passes_real_part_check(), passes_gain_check=report.get_passes_gain_check(),
    )


def _decode_jmarti_mode_passivity_report(data: object, label: str) -> JMartiModePassivityReport:
    """Read one diagnostic entry without enforcing passivity or changing its verdict.

    :param data: Raw scalar report declaration.
    :param label: Field path for errors.
    :return: Canonical scalar passivity report.
    """
    record: dict[str, object] = _require_jmarti_record(
        data, ('mode_index', 'target_name', 'minimum_real_part', 'maximum_gain', 'minimum_real_frequency_hz',
               'maximum_gain_frequency_hz', 'passes_real_part_check', 'passes_gain_check'), label,
    )
    index: object = record['mode_index']
    target: object = record['target_name']
    real_check: object = record['passes_real_part_check']
    gain_check: object = record['passes_gain_check']
    if not isinstance(index, int) or isinstance(index, bool):
        raise ValueError(f"{label}.mode_index must be an integer")
    elif not isinstance(target, str):
        raise ValueError(f"{label}.target_name must be a string")
    elif not isinstance(real_check, bool) or not isinstance(gain_check, bool):
        raise ValueError(f"{label}: passes_real_part_check and passes_gain_check must be booleans")
    else:
        return JMartiModePassivityReport(
            mode_index=index, target_name=target,
            minimum_real_part=_decode_jmarti_float(record['minimum_real_part'], f'{label}.minimum_real_part'),
            maximum_gain=_decode_jmarti_float(record['maximum_gain'], f'{label}.maximum_gain'),
            minimum_real_frequency_hz=_decode_jmarti_float(
                record['minimum_real_frequency_hz'], f'{label}.minimum_real_frequency_hz',
            ),
            maximum_gain_frequency_hz=_decode_jmarti_float(
                record['maximum_gain_frequency_hz'], f'{label}.maximum_gain_frequency_hz',
            ),
            passes_real_part_check=real_check, passes_gain_check=gain_check,
        )


def _encode_jmarti_passivity_report(report: JMartiPassivityReport, mode_count: int) -> dict[str, object]:
    """Serialize the report grid and ordered target-mode entries without deduplicating modes.

    :param report: Canonical aggregate passivity report.
    :param mode_count: Number of modes in the enclosing fit.
    :return: Version-1 report declaration.
    """
    entries: tuple[JMartiModePassivityReport, ...] = report.get_mode_reports()
    if any(not isinstance(entry, JMartiModePassivityReport) for entry in entries):
        raise ValueError("JMARTI passivity_report requires modal passivity report records")
    elif any(not 0 <= entry.get_mode_index() < mode_count for entry in entries):
        raise ValueError("JMARTI passivity_report: report mode index is outside the fit's modal order")
    else:
        return dict(frequency_hz=_encode_jmarti_real_vector(report.get_frequency_hz()),
                    mode_reports=[_encode_jmarti_mode_passivity_report(entry) for entry in entries])


def _decode_jmarti_passivity_report(data: object, mode_count: int, label: str) -> JMartiPassivityReport:
    """Read a passivity report while preserving ordered entries for both targets.

    :param data: Raw report declaration.
    :param mode_count: Number of modes in the enclosing fit.
    :param label: Field path for errors.
    :return: Canonical aggregate passivity report.
    """
    record: dict[str, object] = _require_jmarti_record(data, ('frequency_hz', 'mode_reports'), label)
    entries: object = record['mode_reports']
    if not isinstance(entries, list):
        raise ValueError(f"{label}.mode_reports must be a list")
    else:
        reports: tuple[JMartiModePassivityReport, ...] = tuple(
            _decode_jmarti_mode_passivity_report(entry, f'{label}.mode_reports[{index}]')
            for index, entry in enumerate(entries)
        )
    if any(not 0 <= report.get_mode_index() < mode_count for report in reports):
        raise ValueError(f"{label}: report mode index is outside the fit's modal order")
    else:
        return JMartiPassivityReport(
            frequency_hz=_decode_jmarti_real_vector(record['frequency_hz'], f'{label}.frequency_hz'),
            mode_reports=reports,
        )


def _encode_jmarti_fit_bundle(fit: JMartiFitBundle) -> dict[str, object]:
    """Serialize the canonical continuous model and diagnostics without source samples.

    :param fit: Installed fit bundle.
    :return: Version-2 fit declaration including its acquisition category.
    """
    phases: tuple[str, ...] = fit.get_phase_labels()
    delays: tuple[JMartiModeDelayEstimate, ...] = fit.get_mode_delays()
    yc_fits: tuple[JMartiRationalModeFit, ...] = fit.get_yc_fits()
    hres_fits: tuple[JMartiRationalModeFit, ...] = fit.get_hres_fits()
    report: JMartiPassivityReport | None = fit.get_passivity_report()
    sample_source: JMartiSampleSource = fit.get_sample_source()
    if not isinstance(sample_source, JMartiSampleSource):
        raise ValueError("JMARTI fit_bundle.sample_source must be a JMartiSampleSource")
    elif not isinstance(phases, (tuple, list)) or not phases or not all(isinstance(phase, str) for phase in phases):
        raise ValueError("JMARTI fit_bundle.phase_labels must be a nonempty sequence of strings")
    elif not (len(delays) == len(yc_fits) == len(hres_fits) == len(phases)):
        raise ValueError("JMARTI fit bundle requires exactly one delay, Yc fit and Hres fit per mode")
    elif report is not None and not isinstance(report, JMartiPassivityReport):
        raise ValueError("JMARTI fit_bundle.passivity_report must be a passivity report or None")
    else:
        pass

    # The fit records and frozen maps must follow the same phase order as on read.
    mode_count: int = len(phases)
    index: int
    for index in range(mode_count):
        if not (isinstance(delays[index], JMartiModeDelayEstimate)
                and isinstance(yc_fits[index], JMartiRationalModeFit)
                and isinstance(hres_fits[index], JMartiRationalModeFit)):
            raise ValueError("JMARTI fit_bundle requires typed delay and rational fit records")
        elif not (delays[index].get_mode_index() == yc_fits[index].get_mode_index()
                  == hres_fits[index].get_mode_index() == index):
            raise ValueError("JMARTI fit_bundle: delay and fit records must follow their modal indices")
        else:
            pass

    frequency: np.ndarray = fit.get_frequency_hz()
    error_z: np.ndarray = fit.get_decoupling_error_z()
    error_y: np.ndarray = fit.get_decoupling_error_y()
    map_shape: tuple[int, int] = (mode_count, mode_count)
    if not (frequency.shape == error_z.shape == error_y.shape == (frequency.size,)):
        raise ValueError("JMARTI fit_bundle: decoupling error vectors must match the fit frequency grid")
    else:
        return dict(
            frequency_hz=_encode_jmarti_real_vector(frequency),
            line_length_m=_encode_jmarti_float(fit.get_line_length_m()), phase_labels=list(phases),
            modal_transform=_encode_jmarti_complex_array(
                fit.get_modal_transform(), map_shape, 'JMARTI fit_bundle.modal_transform',
            ),
            modal_transform_inv=_encode_jmarti_complex_array(
                fit.get_modal_transform_inv(), map_shape, 'JMARTI fit_bundle.modal_transform_inv',
            ),
            reference_frequency_hz=_encode_jmarti_float(fit.get_reference_frequency_hz()),
            decoupling_error_z=_encode_jmarti_real_vector(error_z),
            decoupling_error_y=_encode_jmarti_real_vector(error_y),
            mode_delays=[_encode_jmarti_mode_delay_estimate(delay) for delay in delays],
            yc_fits=[_encode_jmarti_rational_mode_fit(mode) for mode in yc_fits],
            hres_fits=[_encode_jmarti_rational_mode_fit(mode) for mode in hres_fits],
            passivity_report=None if report is None else _encode_jmarti_passivity_report(report, mode_count),
            sample_source=sample_source.value,
        )


def _decode_jmarti_fit_bundle(data: object, version: int) -> JMartiFitBundle:
    """Restore a continuous fit directly from a structurally valid declaration.

    :param data: Raw fit declaration.
    :param version: Validated enclosing format version, selecting the exact field set.
    :return: Canonical fit with original records and explicit or legacy-unspecified source.
    """
    label: str = 'JMARTI fit_bundle'
    fields: tuple[str, ...] = (
        'frequency_hz', 'line_length_m', 'phase_labels', 'modal_transform', 'modal_transform_inv',
        'reference_frequency_hz', 'decoupling_error_z', 'decoupling_error_y', 'mode_delays',
        'yc_fits', 'hres_fits', 'passivity_report',
    )
    if version == 2:
        fields += ('sample_source',)
    else:
        pass
    record: dict[str, object] = _require_jmarti_record(data, fields, label)
    sample_source: JMartiSampleSource = JMartiSampleSource.Unspecified
    if version == 2:
        source_token: object = record['sample_source']
        if isinstance(source_token, str):
            try:
                sample_source = JMartiSampleSource(source_token)
            except ValueError as exc:
                raise ValueError("JMARTI fit_bundle.sample_source is not supported") from exc
        else:
            raise ValueError("JMARTI fit_bundle.sample_source must be a supported string")
    else:
        # Legacy fits carry no evidence of how their physical samples were obtained.
        pass
    phases: object = record['phase_labels']
    delay_entries: object = record['mode_delays']
    yc_entries: object = record['yc_fits']
    hres_entries: object = record['hres_fits']
    if not isinstance(phases, list) or not phases or not all(isinstance(phase, str) for phase in phases):
        raise ValueError(f"{label}.phase_labels must be a nonempty list of strings")
    elif not isinstance(delay_entries, list) or not isinstance(yc_entries, list) or not isinstance(hres_entries, list):
        raise ValueError(f"{label}: mode_delays, yc_fits and hres_fits must be lists")
    else:
        pass
    mode_count: int = len(phases)
    if not (len(delay_entries) == len(yc_entries) == len(hres_entries) == mode_count):
        raise ValueError("JMARTI fit bundle requires exactly one delay, Yc fit and Hres fit per mode")
    else:
        pass

    # The frozen maps follow the declared phase order; diagnostics follow the fit grid.
    transform: np.ndarray = _decode_jmarti_complex_array(record['modal_transform'], 2, f'{label}.modal_transform')
    inverse: np.ndarray = _decode_jmarti_complex_array(record['modal_transform_inv'], 2, f'{label}.modal_transform_inv')
    frequency: np.ndarray = _decode_jmarti_real_vector(record['frequency_hz'], f'{label}.frequency_hz')
    error_z: np.ndarray = _decode_jmarti_real_vector(record['decoupling_error_z'], f'{label}.decoupling_error_z')
    error_y: np.ndarray = _decode_jmarti_real_vector(record['decoupling_error_y'], f'{label}.decoupling_error_y')
    if not (transform.shape == inverse.shape == (mode_count, mode_count)):
        raise ValueError(f"{label}: modal maps must be square with one row and column per phase")
    elif not (frequency.shape == error_z.shape == error_y.shape):
        raise ValueError(f"{label}: decoupling error vectors must match the fit frequency grid")
    else:
        pass

    delays: tuple[JMartiModeDelayEstimate, ...] = tuple(
        _decode_jmarti_mode_delay_estimate(entry, f'{label}.mode_delays[{index}]')
        for index, entry in enumerate(delay_entries)
    )
    yc_fits: tuple[JMartiRationalModeFit, ...] = tuple(
        _decode_jmarti_rational_mode_fit(entry, f'{label}.yc_fits[{index}]') for index, entry in enumerate(yc_entries)
    )
    hres_fits: tuple[JMartiRationalModeFit, ...] = tuple(
        _decode_jmarti_rational_mode_fit(entry, f'{label}.hres_fits[{index}]') for index, entry in enumerate(hres_entries)
    )
    index: int
    for index in range(mode_count):
        if not (delays[index].get_mode_index() == yc_fits[index].get_mode_index()
                == hres_fits[index].get_mode_index() == index):
            raise ValueError(f"{label}: delay and fit records must follow their modal indices")
        else:
            pass

    report_data: object = record['passivity_report']
    return JMartiFitBundle(
        frequency_hz=frequency, line_length_m=_decode_jmarti_float(record['line_length_m'], f'{label}.line_length_m'),
        phase_labels=tuple(phases), modal_transform=transform, modal_transform_inv=inverse,
        reference_frequency_hz=_decode_jmarti_float(record['reference_frequency_hz'], f'{label}.reference_frequency_hz'),
        decoupling_error_z=error_z, decoupling_error_y=error_y, mode_delays=delays, yc_fits=yc_fits, hres_fits=hres_fits,
        passivity_report=(None if report_data is None
                          else _decode_jmarti_passivity_report(report_data, mode_count, f'{label}.passivity_report')),
        sample_source=sample_source,
    )


def _encode_jmarti_mode_runtime_data(mode: JMartiModeRuntimeData) -> dict[str, object]:
    """Serialize the delay split and both declared discrete filters with their continuous terms.

    :param mode: Installed modal coefficients, not history or solver state.
    :return: Version-1 runtime mode declaration.
    """
    # Each filter declares one residue and pair of discrete coefficients per pole.
    yc_poles: np.ndarray = mode.get_yc_poles_s()
    hres_poles: np.ndarray = mode.get_hres_poles_s()
    yc_shape: tuple[int, ...] = (yc_poles.size,)
    hres_shape: tuple[int, ...] = (hres_poles.size,)
    label: str = f'JMARTI runtime_override.mode_data[{mode.get_mode_index()}]'
    return dict(
        mode_index=mode.get_mode_index(), tau_s=_encode_jmarti_float(mode.get_tau_s()),
        delay_step_count=mode.get_delay_step_count(), residual_delay_s=_encode_jmarti_float(mode.get_residual_delay_s()),
        yc_poles_s=_encode_jmarti_complex_array(yc_poles, yc_shape, f'{label}.yc_poles_s'),
        yc_residues=_encode_jmarti_complex_array(mode.get_yc_residues(), yc_shape, f'{label}.yc_residues'),
        yc_constant_term=_encode_jmarti_complex_scalar(mode.get_yc_constant_term()),
        yc_proportional_term=_encode_jmarti_complex_scalar(mode.get_yc_proportional_term()),
        hres_poles_s=_encode_jmarti_complex_array(hres_poles, hres_shape, f'{label}.hres_poles_s'),
        hres_residues=_encode_jmarti_complex_array(mode.get_hres_residues(), hres_shape, f'{label}.hres_residues'),
        hres_constant_term=_encode_jmarti_complex_scalar(mode.get_hres_constant_term()),
        hres_proportional_term=_encode_jmarti_complex_scalar(mode.get_hres_proportional_term()),
        yc_alpha=_encode_jmarti_complex_array(mode.get_yc_alpha(), yc_shape, f'{label}.yc_alpha'),
        yc_beta=_encode_jmarti_complex_array(mode.get_yc_beta(), yc_shape, f'{label}.yc_beta'),
        hres_alpha=_encode_jmarti_complex_array(mode.get_hres_alpha(), hres_shape, f'{label}.hres_alpha'),
        hres_beta=_encode_jmarti_complex_array(mode.get_hres_beta(), hres_shape, f'{label}.hres_beta'),
    )


def _decode_jmarti_mode_runtime_data(data: object, label: str) -> JMartiModeRuntimeData:
    """Read an explicit coefficient record without retiming or recomputing any term.

    :param data: Raw modal runtime declaration.
    :param label: Field path for errors.
    :return: Canonical runtime mode with aligned vectors within each filter.
    """
    record: dict[str, object] = _require_jmarti_record(
        data, ('mode_index', 'tau_s', 'delay_step_count', 'residual_delay_s', 'yc_poles_s', 'yc_residues',
               'yc_constant_term', 'yc_proportional_term', 'hres_poles_s', 'hres_residues', 'hres_constant_term',
               'hres_proportional_term', 'yc_alpha', 'yc_beta', 'hres_alpha', 'hres_beta'), label,
    )
    index: object = record['mode_index']
    delay_steps: object = record['delay_step_count']
    if not isinstance(index, int) or isinstance(index, bool):
        raise ValueError(f"{label}.mode_index must be an integer")
    elif not isinstance(delay_steps, int) or isinstance(delay_steps, bool):
        raise ValueError(f"{label}.delay_step_count must be an integer")
    else:
        pass

    yc_poles: np.ndarray = _decode_jmarti_complex_array(record['yc_poles_s'], 1, f'{label}.yc_poles_s')
    yc_residues: np.ndarray = _decode_jmarti_complex_array(record['yc_residues'], 1, f'{label}.yc_residues')
    yc_alpha: np.ndarray = _decode_jmarti_complex_array(record['yc_alpha'], 1, f'{label}.yc_alpha')
    yc_beta: np.ndarray = _decode_jmarti_complex_array(record['yc_beta'], 1, f'{label}.yc_beta')
    hres_poles: np.ndarray = _decode_jmarti_complex_array(record['hres_poles_s'], 1, f'{label}.hres_poles_s')
    hres_residues: np.ndarray = _decode_jmarti_complex_array(record['hres_residues'], 1, f'{label}.hres_residues')
    hres_alpha: np.ndarray = _decode_jmarti_complex_array(record['hres_alpha'], 1, f'{label}.hres_alpha')
    hres_beta: np.ndarray = _decode_jmarti_complex_array(record['hres_beta'], 1, f'{label}.hres_beta')
    if not (yc_poles.shape == yc_residues.shape == yc_alpha.shape == yc_beta.shape):
        raise ValueError(f"{label}: Yc pole, residue, alpha and beta shapes must match")
    elif not (hres_poles.shape == hres_residues.shape == hres_alpha.shape == hres_beta.shape):
        raise ValueError(f"{label}: Hres pole, residue, alpha and beta shapes must match")
    else:
        return JMartiModeRuntimeData(
            mode_index=index, tau_s=_decode_jmarti_float(record['tau_s'], f'{label}.tau_s'), delay_step_count=delay_steps,
            residual_delay_s=_decode_jmarti_float(record['residual_delay_s'], f'{label}.residual_delay_s'),
            yc_poles_s=yc_poles, yc_residues=yc_residues,
            yc_constant_term=_decode_jmarti_complex_scalar(record['yc_constant_term'], f'{label}.yc_constant_term'),
            yc_proportional_term=_decode_jmarti_complex_scalar(
                record['yc_proportional_term'], f'{label}.yc_proportional_term',
            ),
            hres_poles_s=hres_poles, hres_residues=hres_residues,
            hres_constant_term=_decode_jmarti_complex_scalar(record['hres_constant_term'], f'{label}.hres_constant_term'),
            hres_proportional_term=_decode_jmarti_complex_scalar(
                record['hres_proportional_term'], f'{label}.hres_proportional_term',
            ),
            yc_alpha=yc_alpha, yc_beta=yc_beta, hres_alpha=hres_alpha, hres_beta=hres_beta,
        )


def _encode_jmarti_runtime_data(data: JMartiRuntimeData) -> dict[str, object]:
    """Serialize the explicit override and its stored discretization convention.

    :param data: Canonical line-level runtime coefficients.
    :return: Version-1 runtime declaration.
    """
    phases: tuple[str, ...] = data.get_phase_labels()
    modes: tuple[JMartiModeRuntimeData, ...] = data.get_mode_data()
    discretization: JMartiDiscretization = data.get_discretization()
    if not isinstance(phases, (tuple, list)) or not phases or not all(isinstance(phase, str) for phase in phases):
        raise ValueError("JMARTI runtime_override.phase_labels must be a nonempty sequence of strings")
    elif not isinstance(modes, (tuple, list)) or len(modes) != len(phases):
        raise ValueError("JMARTI runtime override requires exactly one runtime record per mode")
    elif any(not isinstance(mode, JMartiModeRuntimeData) for mode in modes):
        raise ValueError("JMARTI runtime_override requires typed runtime mode records")
    elif any(mode.get_mode_index() != index for index, mode in enumerate(modes)):
        raise ValueError("JMARTI runtime_override: runtime records must follow their modal indices")
    elif not isinstance(discretization, JMartiDiscretization):
        raise ValueError("JMARTI runtime_override.discretization must name a supported convention")
    else:
        map_shape: tuple[int, int] = (len(phases), len(phases))
        return dict(
            time_step_s=_encode_jmarti_float(data.get_time_step_s()),
            line_length_m=_encode_jmarti_float(data.get_line_length_m()), phase_labels=list(phases),
            modal_transform=_encode_jmarti_complex_array(
                data.get_modal_transform(), map_shape, 'JMARTI runtime_override.modal_transform',
            ),
            modal_transform_inv=_encode_jmarti_complex_array(
                data.get_modal_transform_inv(), map_shape, 'JMARTI runtime_override.modal_transform_inv',
            ),
            reference_frequency_hz=_encode_jmarti_float(data.get_reference_frequency_hz()),
            mode_data=[_encode_jmarti_mode_runtime_data(mode) for mode in modes], discretization=discretization.value,
        )


def _decode_jmarti_runtime_data(data: object) -> JMartiRuntimeData:
    """Restore the runtime override as declared, independently of whether a fit is installed.

    :param data: Raw runtime declaration.
    :return: Canonical runtime data with one coefficient record per mode.
    """
    label: str = 'JMARTI runtime_override'
    record: dict[str, object] = _require_jmarti_record(
        data, ('time_step_s', 'line_length_m', 'phase_labels', 'modal_transform', 'modal_transform_inv',
               'reference_frequency_hz', 'mode_data', 'discretization'), label,
    )
    phases: object = record['phase_labels']
    entries: object = record['mode_data']
    convention: object = record['discretization']
    if not isinstance(phases, list) or not phases or not all(isinstance(phase, str) for phase in phases):
        raise ValueError(f"{label}.phase_labels must be a nonempty list of strings")
    elif not isinstance(entries, list):
        raise ValueError(f"{label}.mode_data must be a list")
    elif not isinstance(convention, str):
        raise ValueError(f"{label}.discretization must name a supported convention")
    else:
        pass
    mode_count: int = len(phases)
    if len(entries) != mode_count:
        raise ValueError("JMARTI runtime override requires exactly one runtime record per mode")
    else:
        pass
    try:
        discretization: JMartiDiscretization = JMartiDiscretization(convention)
    except ValueError as error:
        raise ValueError(f"{label}.discretization must name a supported convention") from error

    transform: np.ndarray = _decode_jmarti_complex_array(record['modal_transform'], 2, f'{label}.modal_transform')
    inverse: np.ndarray = _decode_jmarti_complex_array(record['modal_transform_inv'], 2, f'{label}.modal_transform_inv')
    if not (transform.shape == inverse.shape == (mode_count, mode_count)):
        raise ValueError(f"{label}: modal maps must be square with one row and column per phase")
    else:
        pass
    modes: tuple[JMartiModeRuntimeData, ...] = tuple(
        _decode_jmarti_mode_runtime_data(entry, f'{label}.mode_data[{index}]') for index, entry in enumerate(entries)
    )
    if any(mode.get_mode_index() != index for index, mode in enumerate(modes)):
        raise ValueError(f"{label}: runtime records must follow their modal indices")
    else:
        return JMartiRuntimeData(
            time_step_s=_decode_jmarti_float(record['time_step_s'], f'{label}.time_step_s'),
            line_length_m=_decode_jmarti_float(record['line_length_m'], f'{label}.line_length_m'),
            phase_labels=tuple(phases), modal_transform=transform, modal_transform_inv=inverse,
            reference_frequency_hz=_decode_jmarti_float(
                record['reference_frequency_hz'], f'{label}.reference_frequency_hz',
            ),
            mode_data=modes, discretization=discretization,
        )
