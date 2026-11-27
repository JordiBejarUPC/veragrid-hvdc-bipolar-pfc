# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

from typing import Sequence

import numpy as np
from scipy.optimize import nnls

from VeraGridEngine.Devices.Branches.jmarti_line_data import (
    JMartiModePassivityReport,
    JMartiPassivityReport,
    JMartiRationalModeFit,
)
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_fit_options import JMartiFitOptions
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_vector_fit import evaluate_jmarti_rational_mode_fit
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_vector_fit import build_jmarti_real_pole_basis
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_vector_fit import build_jmarti_complex_frequency_points


def find_jmarti_unit_gain_crossings_hz(fit: JMartiRationalModeFit, gain: float = 1.0) -> np.ndarray:
    """
    Find every frequency where a proper scalar fit reaches ``|H(jw)| = gain``.

    The real state-space realization (A, B, C, D) of the stored poles and
    residues defines the bounded-real Hamiltonian matrix

    ``M = [[A + B D C / R, B B^T / R], [-C^T C / R, -A^T - C^T D B^T / R]]``

    with ``R = 1 - D^2`` after scaling C and D by ``1/gain``. Its purely
    imaginary eigenvalues ``j w`` are exactly the unit-gain crossings, so the
    check covers all frequencies, including those outside the fitted band
    (Grivet-Talocia; Gustavsen and Semlyen).

    :param fit: Proper scalar fit with real poles and exact conjugate pairs.
    :param gain: Positive gain level whose crossings are requested.
    :return: Sorted positive crossing frequencies in Hz, empty if none.
    :raises ValueError: If the fit is improper or its feedthrough reaches ``gain``.
    """
    direct: float = float(np.real(fit.get_constant_term())) / gain
    if fit.get_proportional_term() == 0.0 and abs(direct) < 1.0:
        pass
    else:
        raise ValueError("JMARTI passivity enforcement requires a proper fit with |D| < 1")
    poles: np.ndarray = fit.get_poles_s()
    if poles.size == 0:
        return np.empty(0, dtype=np.float64)
    else:
        pass
    # Real realization: the shared basis gives the block-diagonal state matrix
    # and input vector; output coordinates are the real residue coordinates.
    state: np.ndarray
    input_vector: np.ndarray
    residue_map: np.ndarray
    _, state, input_vector, residue_map = build_jmarti_real_pole_basis(np.empty(0, dtype=np.complex128), poles)
    output: np.ndarray = np.real(np.linalg.solve(residue_map, fit.get_residues())) / gain
    b_column: np.ndarray = input_vector[:, None]
    c_row: np.ndarray = output[None, :]
    scale: float = 1.0 - direct * direct
    hamiltonian: np.ndarray = np.block([
        [state + (b_column @ c_row) * direct / scale, (b_column @ b_column.T) / scale],
        [-(c_row.T @ c_row) / scale, -state.T - (c_row.T @ b_column.T) * direct / scale],
    ])
    eigenvalues: np.ndarray = np.linalg.eigvals(hamiltonian)
    # Keep numerically imaginary eigenvalues, then confirm each one on the
    # actual response so that near-axis rounding cannot invent a crossing.
    imaginary: np.ndarray = eigenvalues[(eigenvalues.imag > 0.0) &
                                        (np.abs(eigenvalues.real) <= 1.0e-6 * np.abs(eigenvalues) + 1.0e-9)]
    candidates: np.ndarray = np.sort(imaginary.imag) / (2.0 * np.pi)
    crossings: list[float] = list()
    frequency: float
    for frequency in candidates:
        value: float = float(np.abs(evaluate_jmarti_rational_mode_fit(fit, np.asarray((frequency,)))[0])) / gain
        if abs(value - 1.0) <= 1.0e-3 and (len(crossings) == 0 or frequency > crossings[-1] * (1.0 + 1.0e-9)):
            crossings.append(float(frequency))
        else:
            pass
    return np.asarray(crossings, dtype=np.float64)


def enforce_jmarti_hres_passivity(fit: JMartiRationalModeFit,
                                  frequency_hz: Sequence[float],
                                  response_values: np.ndarray,
                                  options: JMartiFitOptions | None = None,
                                  max_iterations: int = 20) -> JMartiRationalModeFit:
    """
    Enforce ``|H(jw)| <= 1`` for all frequencies by minimal residue changes.

    Standard residue perturbation (Gustavsen and Semlyen 2001): poles stay
    fixed; at the gain peak of every band located by the Hamiltonian test, the
    gain is linearized in the real residue coordinates and the smallest change
    of the response over the fitted samples is found by a quadratic program,
    solved exactly through its nonnegative dual. Iterations repeat until the
    Hamiltonian test shows no band above ``1 - tolerance``, the configured Hres
    gain tolerance being used as the safety margin below unity.

    :param fit: Proper scalar Hres fit with ``|D| < 1``.
    :param frequency_hz: Fitted sample frequencies in Hz.
    :param response_values: Fitted target samples, used for the reported errors.
    :param options: Optional user-configurable JMARTI fitting options.
    :param max_iterations: Maximum number of linearized corrections.
    :return: The same fit if already bounded, otherwise a corrected copy.
    :raises ValueError: If the fit is improper or the correction does not converge.
    """
    resolved_options: JMartiFitOptions = JMartiFitOptions() if options is None else options
    limit: float = 1.0 - resolved_options.get_passivity_maximum_hres_gain_tolerance()
    if fit.get_proportional_term() == 0.0 and abs(fit.get_constant_term()) < limit:
        pass
    else:
        raise ValueError("JMARTI passivity enforcement requires a proper fit with |D| < 1")
    poles: np.ndarray = fit.get_poles_s()
    if poles.size == 0:
        return fit
    else:
        pass
    fit_basis: np.ndarray
    residue_map: np.ndarray
    fit_basis, _, _, residue_map = build_jmarti_real_pole_basis(build_jmarti_complex_frequency_points(frequency_hz), poles)
    # The response change over the fitted samples is linear in the real
    # coordinates; its Gram matrix defines the minimal-change metric.
    stacked: np.ndarray = np.concatenate((fit_basis.real, fit_basis.imag), axis=0)
    gram: np.ndarray = stacked.T @ stacked
    gram = gram + 1.0e-12 * max(float(np.trace(gram)) / gram.shape[0], 1.0e-300) * np.eye(gram.shape[0])
    lower: np.ndarray = np.linalg.cholesky(gram)
    coordinates: np.ndarray = np.real(np.linalg.solve(residue_map, fit.get_residues()))
    direct: complex = complex(fit.get_constant_term())
    pole_scale: float = float(np.max(np.abs(poles))) / (2.0 * np.pi)
    constraint_hz: list[float] = list()
    candidate: JMartiRationalModeFit = fit
    iteration: int = 0
    while iteration <= max_iterations:
        candidate = JMartiRationalModeFit(
            mode_index=fit.get_mode_index(), target_name=fit.get_target_name(), poles_s=poles,
            residues=residue_map @ coordinates, constant_term=direct, proportional_term=0.0 + 0.0j,
            fit_error_rms=fit.get_fit_error_rms(), max_relative_error=fit.get_max_relative_error(),
            iterations_completed=fit.get_iterations_completed(), converged=fit.get_converged(),
            stable=fit.get_stable())
        # Bands between consecutive crossings of the margin level: the peak of
        # each band above the margin becomes a constraint frequency.
        edges: np.ndarray = np.concatenate((np.zeros(1), find_jmarti_unit_gain_crossings_hz(candidate, limit)))
        violated: bool = False
        band: int
        for band in range(edges.size):
            low_hz: float = float(edges[band])
            high_hz: float = float(edges[band + 1]) if band + 1 < edges.size else 1.0e3 * max(low_hz, pole_scale)
            grid: np.ndarray = np.concatenate((np.asarray((low_hz,)), np.geomspace(
                max(low_hz, 1.0e-6 * max(high_hz, pole_scale)), high_hz, 512)))
            gain: np.ndarray = np.abs(evaluate_jmarti_rational_mode_fit(candidate, grid))
            if float(np.max(gain)) > limit:
                violated = True
                constraint_hz.append(float(grid[int(np.argmax(gain))]))
            else:
                pass
        if not violated:
            if iteration == 0:
                return fit
            else:
                break
        elif iteration == max_iterations:
            raise ValueError("JMARTI passivity enforcement did not converge; widen the fitting band "
                             "(for example 0.1 Hz to 100 MHz)")
        else:
            pass
        # Linearize |H| at every accumulated constraint frequency.
        peak_basis: np.ndarray = build_jmarti_real_pole_basis(
            build_jmarti_complex_frequency_points(np.asarray(constraint_hz)), poles)[0]
        values: np.ndarray = peak_basis @ coordinates + direct
        magnitudes: np.ndarray = np.abs(values)
        gradients: np.ndarray = np.real(np.conj(values / magnitudes)[:, None] * peak_basis)
        # Target slightly inside the check level so linearization rounding
        # cannot leave an eps-sized excess that never clears.
        bounds: np.ndarray = (limit - resolved_options.get_passivity_maximum_hres_gain_tolerance()) - magnitudes
        coordinates = coordinates + _solve_jmarti_minimal_residue_change(lower, gram, gradients, bounds)
        iteration += 1
    fitted: np.ndarray = evaluate_jmarti_rational_mode_fit(candidate, frequency_hz)
    target: np.ndarray = np.asarray(response_values, dtype=np.complex128)
    return JMartiRationalModeFit(
        mode_index=fit.get_mode_index(), target_name=fit.get_target_name(), poles_s=poles,
        residues=candidate.get_residues(), constant_term=direct, proportional_term=0.0 + 0.0j,
        fit_error_rms=float(np.linalg.norm(fitted - target) / max(np.linalg.norm(target), 1.0e-16)),
        max_relative_error=float(np.max(np.abs(fitted - target) / (np.abs(target) + 1.0e-16))),
        iterations_completed=fit.get_iterations_completed(), converged=fit.get_converged(),
        stable=fit.get_stable())


def _solve_jmarti_minimal_residue_change(lower: np.ndarray, gram: np.ndarray,
                                        gradients: np.ndarray, bounds: np.ndarray) -> np.ndarray:
    """
    Solve ``min d^T Q d`` subject to ``G d <= b`` exactly through its dual.

    With ``P = G Q^-1 G^T = U^T U`` the nonnegative multipliers minimize
    ``||(U/2) lambda + U^-T b||^2`` (an NNLS problem) and the primal step is
    ``d = -Q^-1 G^T lambda / 2``. ``Q`` is the Gram matrix of the response
    change over the fitted samples, so ``d`` is the smallest response change.

    :param lower: Cholesky factor of ``gram``.
    :param gram: Minimal-change metric ``Q``.
    :param gradients: Constraint rows ``G``, one per constraint frequency.
    :param bounds: Constraint right-hand sides ``b``.
    :return: Real coordinate change ``d``.
    """
    whitened: np.ndarray = np.linalg.solve(lower, gradients.T)
    dual: np.ndarray = whitened.T @ whitened
    dual = dual + 1.0e-12 * max(float(np.trace(dual)) / dual.shape[0], 1.0e-300) * np.eye(dual.shape[0])
    upper: np.ndarray = np.linalg.cholesky(dual).T
    multipliers: np.ndarray = nnls(0.5 * upper, -np.linalg.solve(upper.T, bounds))[0]
    return -0.5 * np.linalg.solve(gram, gradients.T @ multipliers)


def find_jmarti_real_part_crossings_hz(fit: JMartiRationalModeFit) -> np.ndarray:
    """
    Find every frequency where a proper scalar admittance has ``Re Y(jw) = 0``.

    The zeros of ``Y(s) + Y(-s)`` are the eigenvalues of the positive-real
    Hamiltonian ``[[A - B C / R, -B B^T / R], [C^T C / R, -A^T + C^T B^T / R]]``
    with ``R = 2 D``; its purely imaginary eigenvalues are the crossings at
    every frequency, out of the fitted band too (Grivet-Talocia).

    :param fit: Proper scalar fit with a positive feedthrough ``D``.
    :return: Sorted positive crossing frequencies in Hz, empty if none.
    :raises ValueError: If the fit is improper or ``D <= 0``.
    """
    direct: float = float(np.real(fit.get_constant_term()))
    if fit.get_proportional_term() == 0.0 and direct > 0.0:
        pass
    else:
        raise ValueError("JMARTI Yc passivity requires a proper fit with D > 0")
    poles: np.ndarray = fit.get_poles_s()
    if poles.size == 0:
        return np.empty(0, dtype=np.float64)
    else:
        pass
    state: np.ndarray
    input_vector: np.ndarray
    residue_map: np.ndarray
    _, state, input_vector, residue_map = build_jmarti_real_pole_basis(np.empty(0, dtype=np.complex128), poles)
    b_column: np.ndarray = input_vector[:, None]
    c_row: np.ndarray = np.real(np.linalg.solve(residue_map, fit.get_residues()))[None, :]
    scale: float = 2.0 * direct
    hamiltonian: np.ndarray = np.block([
        [state - (b_column @ c_row) / scale, -(b_column @ b_column.T) / scale],
        [(c_row.T @ c_row) / scale, -state.T + (c_row.T @ b_column.T) / scale],
    ])
    eigenvalues: np.ndarray = np.linalg.eigvals(hamiltonian)
    imaginary: np.ndarray = eigenvalues[(eigenvalues.imag > 0.0) &
                                        (np.abs(eigenvalues.real) <= 1.0e-6 * np.abs(eigenvalues) + 1.0e-9)]
    crossings: list[float] = list()
    frequency: float
    for frequency in np.sort(imaginary.imag) / (2.0 * np.pi):
        value: complex = complex(evaluate_jmarti_rational_mode_fit(fit, np.asarray((frequency,)))[0])
        if abs(value.real) <= 1.0e-3 * max(abs(value), direct) and (
                len(crossings) == 0 or frequency > crossings[-1] * (1.0 + 1.0e-9)):
            crossings.append(float(frequency))
        else:
            pass
    return np.asarray(crossings, dtype=np.float64)


def enforce_jmarti_yc_passivity(fit: JMartiRationalModeFit,
                                frequency_hz: Sequence[float],
                                response_values: np.ndarray,
                                options: JMartiFitOptions | None = None,
                                max_iterations: int = 20) -> JMartiRationalModeFit:
    """
    Enforce ``Re Yc(jw) >= 0`` for all frequencies by minimal residue changes.

    Poles and the positive feedthrough stay fixed. The real part is linear in
    the real residue coordinates, so the minimum of every band located by the
    positive-real Hamiltonian is constrained exactly to ``Re Yc >= 2 * tolerance``
    (the configured Yc tolerance used as a margin inside the ``Re Yc >= 0``
    check), with the smallest change of the response over the fitted samples (Gustavsen and Semlyen 2001).

    :param fit: Proper scalar Yc fit with ``D > 0``.
    :param frequency_hz: Fitted sample frequencies in Hz.
    :param response_values: Fitted target samples, used for the reported errors.
    :param options: Optional user-configurable JMARTI fitting options.
    :param max_iterations: Maximum number of corrections.
    :return: The same fit if already positive-real, otherwise a corrected copy.
    :raises ValueError: If the fit is improper, ``D <= 0`` or no convergence.
    """
    resolved_options: JMartiFitOptions = JMartiFitOptions() if options is None else options
    margin: float = resolved_options.get_passivity_minimum_real_yc_tolerance()
    poles: np.ndarray = fit.get_poles_s()
    crossings: np.ndarray = find_jmarti_real_part_crossings_hz(fit)
    if poles.size == 0:
        return fit
    else:
        pass
    fit_basis: np.ndarray
    residue_map: np.ndarray
    fit_basis, _, _, residue_map = build_jmarti_real_pole_basis(build_jmarti_complex_frequency_points(frequency_hz), poles)
    stacked: np.ndarray = np.concatenate((fit_basis.real, fit_basis.imag), axis=0)
    gram: np.ndarray = stacked.T @ stacked
    gram = gram + 1.0e-12 * max(float(np.trace(gram)) / gram.shape[0], 1.0e-300) * np.eye(gram.shape[0])
    lower: np.ndarray = np.linalg.cholesky(gram)
    coordinates: np.ndarray = np.real(np.linalg.solve(residue_map, fit.get_residues()))
    direct: complex = complex(fit.get_constant_term())
    pole_scale: float = float(np.max(np.abs(poles))) / (2.0 * np.pi)
    constraint_hz: list[float] = list()
    candidate: JMartiRationalModeFit = fit
    iteration: int = 0
    while iteration <= max_iterations:
        candidate = JMartiRationalModeFit(
            mode_index=fit.get_mode_index(), target_name=fit.get_target_name(), poles_s=poles,
            residues=residue_map @ coordinates, constant_term=direct, proportional_term=0.0 + 0.0j,
            fit_error_rms=fit.get_fit_error_rms(), max_relative_error=fit.get_max_relative_error(),
            iterations_completed=fit.get_iterations_completed(), converged=fit.get_converged(),
            stable=fit.get_stable())
        if iteration > 0:
            crossings = find_jmarti_real_part_crossings_hz(candidate)
        else:
            pass
        edges: np.ndarray = np.concatenate((np.zeros(1), crossings))
        violated: bool = False
        band: int
        for band in range(edges.size):
            low_hz: float = float(edges[band])
            high_hz: float = float(edges[band + 1]) if band + 1 < edges.size else 1.0e3 * max(low_hz, pole_scale)
            grid: np.ndarray = np.concatenate((np.asarray((low_hz,)), np.geomspace(
                max(low_hz, 1.0e-6 * max(high_hz, pole_scale)), high_hz, 512)))
            real_part: np.ndarray = np.real(evaluate_jmarti_rational_mode_fit(candidate, grid))
            if float(np.min(real_part)) < 0.0:
                violated = True
                constraint_hz.append(float(grid[int(np.argmin(real_part))]))
            else:
                pass
        if not violated:
            if iteration == 0:
                return fit
            else:
                break
        elif iteration == max_iterations:
            raise ValueError("JMARTI Yc passivity enforcement did not converge; widen the fitting band "
                             "(for example 0.1 Hz to 100 MHz)")
        else:
            pass
        # Re Y is linear in the coordinates: -Re(phi) d <= Re(Y) - margin is exact.
        peak_basis: np.ndarray = build_jmarti_real_pole_basis(
            build_jmarti_complex_frequency_points(np.asarray(constraint_hz)), poles)[0]
        values: np.ndarray = peak_basis @ coordinates + direct
        coordinates = coordinates + _solve_jmarti_minimal_residue_change(
            lower, gram, -np.real(peak_basis), np.real(values) - 2.0 * margin)
        iteration += 1
    fitted: np.ndarray = evaluate_jmarti_rational_mode_fit(candidate, frequency_hz)
    target: np.ndarray = np.asarray(response_values, dtype=np.complex128)
    return JMartiRationalModeFit(
        mode_index=fit.get_mode_index(), target_name=fit.get_target_name(), poles_s=poles,
        residues=candidate.get_residues(), constant_term=direct, proportional_term=0.0 + 0.0j,
        fit_error_rms=float(np.linalg.norm(fitted - target) / max(np.linalg.norm(target), 1.0e-16)),
        max_relative_error=float(np.max(np.abs(fitted - target) / (np.abs(target) + 1.0e-16))),
        iterations_completed=fit.get_iterations_completed(), converged=fit.get_converged(),
        stable=fit.get_stable())


def build_jmarti_passivity_frequency_grid(low_hz: float,
                                          high_hz: float,
                                          sample_count: int) -> np.ndarray:
    """
    Build one dense frequency grid for passivity checks.

    :param low_hz: Lower frequency in Hz.
    :param high_hz: Upper frequency in Hz.
    :param sample_count: Number of samples requested by the user.
    :return: Dense logarithmic or affine frequency grid.
    """
    if low_hz > 0.0:
        return np.logspace(np.log10(low_hz), np.log10(high_hz), sample_count, dtype=np.float64)
    else:
        return np.linspace(low_hz, high_hz, sample_count, dtype=np.float64)


def evaluate_jmarti_mode_passivity(fit: JMartiRationalModeFit,
                                   frequency_hz: Sequence[float],
                                   options: JMartiFitOptions | None = None) -> JMartiModePassivityReport:
    """
    Evaluate one scalar JMARTI mode on a dense frequency grid.

    ``Yc`` is checked through its minimum real part, while propagation-like
    targets such as ``Hres`` are checked through their maximum gain.

    :param fit: Scalar rational fit.
    :param frequency_hz: Dense frequency grid in Hz.
    :param options: Optional user-configurable JMARTI fitting options.
    :return: Scalar passivity/boundedness report.
    """
    resolved_options: JMartiFitOptions = JMartiFitOptions() if options is None else options
    response_values: np.ndarray = evaluate_jmarti_rational_mode_fit(fit, frequency_hz)
    real_part: np.ndarray = np.real(response_values)
    gain: np.ndarray = np.abs(response_values)
    minimum_real_index: int = int(np.argmin(real_part))
    maximum_gain_index: int = int(np.argmax(gain))
    minimum_real_part: float = float(real_part[minimum_real_index])
    maximum_gain: float = float(gain[maximum_gain_index])
    passes_real_part_check: bool = minimum_real_part >= -resolved_options.get_passivity_minimum_real_yc_tolerance()
    passes_gain_check: bool = maximum_gain <= 1.0 + resolved_options.get_passivity_maximum_hres_gain_tolerance()

    if fit.get_target_name() == 'Yc':
        passes_gain_check = True
    else:
        pass

    if fit.get_target_name() == 'Hres':
        passes_real_part_check = True
    else:
        pass

    return JMartiModePassivityReport(
        mode_index=fit.get_mode_index(),
        target_name=fit.get_target_name(),
        minimum_real_part=minimum_real_part,
        maximum_gain=maximum_gain,
        minimum_real_frequency_hz=float(np.asarray(frequency_hz, dtype=np.float64)[minimum_real_index]),
        maximum_gain_frequency_hz=float(np.asarray(frequency_hz, dtype=np.float64)[maximum_gain_index]),
        passes_real_part_check=passes_real_part_check,
        passes_gain_check=passes_gain_check,
    )


def evaluate_jmarti_passivity_report(fits: Sequence[JMartiRationalModeFit],
                                     low_hz: float,
                                     high_hz: float,
                                     options: JMartiFitOptions | None = None) -> JMartiPassivityReport:
    """
    Evaluate passivity-like metrics for a set of scalar JMARTI fits.

    :param fits: Scalar rational fits to inspect.
    :param low_hz: Lower frequency of the dense check grid.
    :param high_hz: Upper frequency of the dense check grid.
    :param options: Optional user-configurable JMARTI fitting options.
    :return: Aggregate passivity report.
    """
    resolved_options: JMartiFitOptions = JMartiFitOptions() if options is None else options
    frequency_hz: np.ndarray = build_jmarti_passivity_frequency_grid(
        low_hz=float(low_hz),
        high_hz=float(high_hz),
        sample_count=resolved_options.get_passivity_frequency_sample_count(),
    )
    reports: list[JMartiModePassivityReport] = list()
    fit_index: int = 0

    while fit_index < len(fits):
        reports.append(
            evaluate_jmarti_mode_passivity(
                fit=fits[fit_index],
                frequency_hz=frequency_hz,
                options=resolved_options,
            )
        )
        fit_index += 1

    return JMartiPassivityReport(frequency_hz=frequency_hz, mode_reports=reports)
