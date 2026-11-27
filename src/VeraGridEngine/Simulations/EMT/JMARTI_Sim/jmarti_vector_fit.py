# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

from fractions import Fraction
from typing import Sequence

import numpy as np
import scipy.linalg as la

from VeraGridEngine.Devices.Branches.jmarti_line_data import JMartiRationalModeFit
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_fit_options import JMartiFitOptions
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_loewner_seed import JMartiModeLoewnerSeed


def build_jmarti_complex_frequency_points(frequency_hz: Sequence[float]) -> np.ndarray:
    """
    Map one real frequency grid to the continuous-time imaginary axis.

    :param frequency_hz: Frequency grid in Hz.
    :return: Complex s-plane samples ``j*2*pi*f``.
    """
    return 1j * 2.0 * np.pi * np.asarray(frequency_hz, dtype=np.float64)


def _build_reciprocal_pole_basis(s_values: np.ndarray, poles_s: np.ndarray) -> np.ndarray:
    """
    Build the reciprocal pole basis ``1 / (s - p)``.

    :param s_values: Complex frequency samples.
    :param poles_s: Pole vector.
    :return: Basis matrix with shape ``(ns, npoles)``.
    """
    return 1.0 / (s_values[:, None] - poles_s[None, :])


def _build_jmarti_real_pole_basis(s_values: np.ndarray, poles_s: np.ndarray
                                  ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Parameterize a real rational function without adding pole states.

    :param s_values: Complex evaluation points, possibly empty for relocation.
    :param poles_s: Finite real poles and exact conjugate pairs.
    :return: Basis, real state matrix, real input vector and complex residue map.
    :raises ValueError: If the seed is nonfinite or not closed under conjugation.
    """
    if np.all(np.isfinite(poles_s)):
        pass
    else:
        raise ValueError("JMARTI real fitting requires finite conjugate-paired poles")
    count: int = poles_s.size
    basis: np.ndarray = np.empty((s_values.size, count), dtype=np.complex128)
    state: np.ndarray = np.zeros((count, count), dtype=np.float64)
    input_vector: np.ndarray = np.zeros(count, dtype=np.float64)
    residue_map: np.ndarray = np.zeros((count, count), dtype=np.complex128)
    used: np.ndarray = np.zeros(count, dtype=np.bool_)
    column: int = 0
    index: int
    partner: int
    pole: complex
    matches: np.ndarray
    first: np.ndarray
    second: np.ndarray
    for index in range(count):
        if not used[index]:
            pole = complex(poles_s[index])
            if pole.imag == 0.0:
                basis[:, column] = 1.0 / (s_values - pole)
                state[column, column] = pole.real
                input_vector[column] = 1.0
                residue_map[index, column] = 1.0
                used[index] = True
                column += 1
            else:
                matches = np.flatnonzero((poles_s == pole.conjugate()) & ~used)
                if matches.size > 0:
                    partner = int(matches[0])
                else:
                    raise ValueError("JMARTI real fitting requires finite conjugate-paired poles")
                first = 1.0 / (s_values - pole)
                second = 1.0 / (s_values - pole.conjugate())
                # A pair r/(s-p)+r*/(s-p*) has two REAL unknowns, Re(r)
                # and Im(r). Its equivalent real state block also constrains
                # sigma relocation, rather than repairing poles afterwards.
                basis[:, column] = first + second
                basis[:, column + 1] = 1j * (first - second)
                state[column, column] = pole.real
                state[column + 1, column + 1] = pole.real
                state[column, column + 1] = pole.imag
                state[column + 1, column] = -pole.imag
                input_vector[column] = 2.0
                residue_map[index, column] = 1.0
                residue_map[partner, column] = 1.0
                residue_map[index, column + 1] = 1j
                residue_map[partner, column + 1] = -1j
                used[index] = True
                used[partner] = True
                column += 2
        else:
            pass
    return basis, state, input_vector, residue_map


def _solve_jmarti_real_least_squares(system_matrix: np.ndarray, rhs_vector: np.ndarray) -> np.ndarray:
    """Fit complex samples using real rational-coordinate unknowns.

    :param system_matrix: Complex response basis with real unknown parameters.
    :param rhs_vector: Complex target samples.
    :return: Real least-squares coefficients fitting both sample components.
    """
    rows: int = system_matrix.shape[0]
    real_matrix: np.ndarray = np.empty((2 * rows, system_matrix.shape[1]), dtype=np.float64)
    real_rhs: np.ndarray = np.empty(2 * rows, dtype=np.float64)
    # Positive data and its conjugate mirror carry the same independent
    # information; stacking real/imaginary equations imposes that symmetry.
    real_matrix[:rows] = system_matrix.real
    real_matrix[rows:] = system_matrix.imag
    real_rhs[:rows] = rhs_vector.real
    real_rhs[rows:] = rhs_vector.imag
    return np.linalg.lstsq(real_matrix, real_rhs, rcond=None)[0]


def _sort_poles_by_real_imag(poles_s: np.ndarray) -> np.ndarray:
    """
    Sort poles deterministically by real part and then by imaginary part.

    :param poles_s: Complex pole vector.
    :return: Sorted pole vector.
    """
    sort_index: np.ndarray = np.lexsort((np.imag(poles_s), np.real(poles_s)))
    return np.asarray(poles_s[sort_index], dtype=np.complex128)


def _enforce_stable_poles(poles_s: np.ndarray, real_part_floor: float) -> np.ndarray:
    """
    Reflect unstable poles into the left half-plane.

    :param poles_s: Candidate pole vector.
    :param real_part_floor: Minimum absolute negative real part after reflection.
    :return: Stable pole vector.
    """
    stabilized_poles_s: np.ndarray = np.asarray(poles_s, dtype=np.complex128).copy()
    pole_index: int = 0
    real_part_value: float
    imag_part_value: float

    while pole_index < stabilized_poles_s.size:
        real_part_value = float(np.real(stabilized_poles_s[pole_index]))
        imag_part_value = float(np.imag(stabilized_poles_s[pole_index]))

        if real_part_value < -real_part_floor:
            pass
        else:
            stabilized_poles_s[pole_index] = complex(-max(abs(real_part_value), real_part_floor), imag_part_value)

        pole_index += 1

    return stabilized_poles_s


def _build_vector_fit_relocation_system(s_values: np.ndarray,
                                        response_values: np.ndarray,
                                        poles_s: np.ndarray,
                                        include_constant_term: bool,
                                        include_proportional_term: bool,
                                        real_model: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """
    Build the relaxed scalar Vector Fitting relocation least-squares system.

    :param s_values: Complex frequency samples.
    :param response_values: Complex scalar response samples.
    :param poles_s: Current pole vector.
    :param include_constant_term: Whether to include one constant term.
    :param include_proportional_term: Whether to include one proportional ``s`` term.
    :param real_model: Parameterize conjugate pairs using real unknowns.
    :return: Tuple ``(A, b)``; solve in real coordinates when requested.
    """
    basis_matrix: np.ndarray = (_build_jmarti_real_pole_basis(s_values, poles_s)[0]
                                if real_model else _build_reciprocal_pole_basis(s_values, poles_s))
    column_blocks: list[np.ndarray] = list([basis_matrix])
    row_count: int = int(s_values.size)

    if include_constant_term:
        column_blocks.append(np.ones((row_count, 1), dtype=np.complex128))
    else:
        pass

    if include_proportional_term:
        column_blocks.append(s_values.reshape(-1, 1))
    else:
        pass

    # The denominator perturbation is solved in the same least-squares system by
    # multiplying the scalar samples against the reciprocal pole basis.
    column_blocks.append(-response_values.reshape(-1, 1) * basis_matrix)
    system_matrix: np.ndarray = np.hstack(column_blocks)
    rhs_vector: np.ndarray = response_values.astype(np.complex128)
    return system_matrix, rhs_vector


def _extract_relocation_coefficients(solution_vector: np.ndarray,
                                     pole_count: int,
                                     include_constant_term: bool,
                                     include_proportional_term: bool) -> tuple[np.ndarray, complex, complex, np.ndarray]:
    """
    Unpack one relocation least-squares solution vector.

    :param solution_vector: Complex least-squares solution vector.
    :param pole_count: Number of poles.
    :param include_constant_term: Whether one constant term is present.
    :param include_proportional_term: Whether one proportional term is present.
    :return: Tuple ``(residues, constant_term, proportional_term, sigma_residues)``.
    """
    offset: int = pole_count
    residues: np.ndarray = np.asarray(solution_vector[:pole_count], dtype=np.complex128)
    constant_term: complex = 0.0 + 0.0j
    proportional_term: complex = 0.0 + 0.0j

    if include_constant_term:
        constant_term = complex(solution_vector[offset])
        offset += 1
    else:
        pass

    if include_proportional_term:
        proportional_term = complex(solution_vector[offset])
        offset += 1
    else:
        pass

    sigma_residues: np.ndarray = np.asarray(solution_vector[offset:offset + pole_count], dtype=np.complex128)
    return residues, constant_term, proportional_term, sigma_residues


def _relocate_poles_from_sigma(current_poles_s: np.ndarray,
                               sigma_residues: np.ndarray,
                               real_model: bool = False) -> np.ndarray:
    """
    Compute the zeros of the relaxed sigma function.

    :param current_poles_s: Current pole vector.
    :param sigma_residues: Sigma residues, or real basis coordinates for a real model.
    :param real_model: Relocate the equivalent real state matrix.
    :return: Relocated poles with unchanged cardinality.
    """
    state_matrix: np.ndarray
    if real_model:
        basis: np.ndarray
        input_vector: np.ndarray
        residue_map: np.ndarray
        basis, state_matrix, input_vector, residue_map = _build_jmarti_real_pole_basis(
            np.empty(0, dtype=np.complex128), current_poles_s)
        state_matrix = state_matrix - np.outer(input_vector, sigma_residues.real)
    else:
        state_matrix = np.diag(current_poles_s) - np.outer(np.ones(current_poles_s.size, dtype=np.complex128), sigma_residues)
    return np.asarray(la.eigvals(state_matrix), dtype=np.complex128)


def _compute_relative_pole_shift(old_poles_s: np.ndarray, new_poles_s: np.ndarray) -> float:
    """
    Compute one relative pole-shift metric.

    :param old_poles_s: Previous pole vector.
    :param new_poles_s: Updated pole vector.
    :return: Maximum relative pole shift.
    """
    denominator: np.ndarray = 1.0 + np.abs(old_poles_s)
    return float(np.max(np.abs(new_poles_s - old_poles_s) / denominator))


def _build_final_vector_fit_system(s_values: np.ndarray,
                                   poles_s: np.ndarray,
                                   include_constant_term: bool,
                                   include_proportional_term: bool,
                                   real_model: bool = False) -> np.ndarray:
    """
    Build the final fixed-pole rational least-squares system.

    :param s_values: Complex frequency samples.
    :param poles_s: Fixed pole vector.
    :param include_constant_term: Whether to include one constant term.
    :param include_proportional_term: Whether to include one proportional term.
    :param real_model: Parameterize conjugate pairs using real unknowns.
    :return: Complex sample matrix; its unknown coefficients may be constrained real.
    """
    basis_matrix: np.ndarray = (_build_jmarti_real_pole_basis(s_values, poles_s)[0]
                                if real_model else _build_reciprocal_pole_basis(s_values, poles_s))
    column_blocks: list[np.ndarray] = list([basis_matrix])
    row_count: int = int(s_values.size)

    if include_constant_term:
        column_blocks.append(np.ones((row_count, 1), dtype=np.complex128))
    else:
        pass

    if include_proportional_term:
        column_blocks.append(s_values.reshape(-1, 1))
    else:
        pass

    return np.hstack(column_blocks)


def evaluate_jmarti_rational_mode_fit(fit: JMartiRationalModeFit,
                                      frequency_hz: Sequence[float]) -> np.ndarray:
    """
    Evaluate one fitted scalar rational mode on the imaginary axis.

    :param fit: Fitted scalar rational mode.
    :param frequency_hz: Frequency grid in Hz.
    :return: Complex response samples.
    """
    s_values: np.ndarray = build_jmarti_complex_frequency_points(frequency_hz)
    basis_matrix: np.ndarray = _build_reciprocal_pole_basis(s_values, fit.get_poles_s())
    response_values: np.ndarray = basis_matrix @ fit.get_residues()

    response_values = response_values + fit.get_constant_term()
    response_values = response_values + fit.get_proportional_term() * s_values
    return np.asarray(response_values, dtype=np.complex128)


def _project_jmarti_gain_budget(values: np.ndarray, radius: float) -> np.ndarray:
    """Project an optimizer iterate onto a real absolute-sum budget.

    :param values: Real atom weights, not coefficients of a stored model.
    :param radius: Nonnegative numerical working radius below one.
    :return: Euclidean projection used inside the constrained construction.
    """
    absolute: np.ndarray = np.abs(values)
    if float(np.sum(absolute)) <= radius:
        return values.copy()
    else:
        ordered: np.ndarray = np.sort(absolute)[::-1]
        thresholds: np.ndarray = (np.cumsum(ordered) - radius) / np.arange(1, values.size + 1)
        active: np.ndarray = np.flatnonzero(ordered > thresholds)
        threshold: float = float(thresholds[active[-1]])
        return np.sign(values) * np.maximum(absolute - threshold, 0.0)


def _bound_jmarti_allpass_cascade(fit: JMartiRationalModeFit,
                                  include_constant_term: bool) -> float:
    """Enclose a sufficient gain bound from the actual canonical coefficients.

    Real poles ``-a_i`` are ordered by decreasing positive ``a_i``. The
    all-pass prefixes are products of ``(a_i-s)/(a_i+s)``; each is Schur on
    the right half-plane. With no direct term the common first section is
    ``a_0/(a_0+s)`` instead. An absolute-sum bound on their weights is thus
    sufficient globally, unlike a finite frequency grid. Recover the weights
    exactly from the actual binary64 canonical coefficients, including export
    rounding rather than trusting optimizer coordinates. Exact arithmetic
    avoids dependency inflation in interval triangular back substitution;
    only the final float bound is rounded upward. This offline construction
    check does not run in the EMT recurrence or mutate the declared fit.

    :param fit: Canonical real, proper rational function to verify.
    :param include_constant_term: Select the matching construction basis.
    :return: Outward upper bound, or infinity when not established.
    """
    poles: np.ndarray = fit.get_poles_s()
    residues: np.ndarray = fit.get_residues()
    count: int = poles.size
    direct: complex = fit.get_constant_term()
    if (count > 0 and residues.shape == poles.shape and np.all(np.isfinite(poles))
            and np.all(np.isfinite(residues)) and np.isfinite(direct)
            and not np.any(poles.imag) and not np.any(residues.imag)
            and direct.imag == 0.0 and fit.get_proportional_term() == 0.0):
        pass
    else:
        return float('inf')
    rates: np.ndarray = -poles.real
    if (np.all(rates > 0.0) and np.all(rates[:-1] > rates[1:])
            and (include_constant_term or direct == 0.0)):
        pass
    else:
        return float('inf')
    index: int
    exact_rates: list[Fraction] = [Fraction.from_float(float(rates[index])) for index in range(count)]
    weights: list[Fraction] = [Fraction(0) for index in range(count)]
    row: int
    column: int
    coefficient: Fraction
    diagonal: Fraction
    remainder: Fraction
    # The normalized residue of each prefix at -a_i gives one upper-triangular
    # coefficient. Form a row only when needed: exact recovery requires no
    # parallel model graph or dense interval matrices.
    for row in range(count - 1, -1, -1):
        remainder = Fraction.from_float(float(residues[row].real)) / exact_rates[row]
        diagonal = Fraction(1)
        for column in range(row, count):
            if include_constant_term:
                coefficient = Fraction(2)
            elif row == 0:
                coefficient = Fraction(1)
            else:
                coefficient = 2 * exact_rates[0] / (exact_rates[0] - exact_rates[row])
            for index in range(column + 1):
                if index != row and (include_constant_term or index > 0):
                    coefficient *= ((exact_rates[index] + exact_rates[row])
                                    / (exact_rates[index] - exact_rates[row]))
                else:
                    pass
            if column == row:
                diagonal = coefficient
            else:
                remainder -= coefficient * weights[column]
        weights[row] = remainder / diagonal
    # Infinity limits of the all-pass prefixes alternate in sign. Recover the
    # constant atom from D exactly, not by subtracting rounded large terms.
    intercept: Fraction = Fraction.from_float(float(direct.real))
    if include_constant_term:
        for index in range(count):
            if index % 2 == 0:
                intercept += weights[index]
            else:
                intercept -= weights[index]
    else:
        pass
    budget: Fraction = abs(intercept)
    for index in range(count):
        budget += abs(weights[index])
    # An exact excess above unity must not disappear in nearest float rounding.
    # Handle overflow before conversion; all other arithmetic above is exact.
    if budget > Fraction.from_float(float(np.finfo(float).max)):
        return float('inf')
    else:
        bound: float = float(budget)
        if Fraction.from_float(bound) < budget:
            return float(np.nextafter(bound, np.inf))
        else:
            return bound


def _build_jmarti_contractive_fit(frequency_hz: Sequence[float], response_values: np.ndarray,
                                   loewner_seed: JMartiModeLoewnerSeed,
                                   options: JMartiFitOptions) -> JMartiRationalModeFit:
    """Construct a proper Schur approximant in an explicit conservative family.

    :param frequency_hz: Nonnegative fitting grid, retained including DC.
    :param response_values: Unchanged dimensionless propagation samples.
    :param loewner_seed: Selected/forced cardinality and single-pole starting location.
    :param options: Existing fit settings; the improper term is necessarily zero.
    :return: Canonical fit whose actual coefficients establish a gain bound at most one.
    :raises ValueError: If construction or its outward coefficient bound is unavailable.
    """
    frequency: np.ndarray = np.asarray(frequency_hz, dtype=np.float64)
    target: np.ndarray = np.asarray(response_values, dtype=np.complex128)
    s_values: np.ndarray = build_jmarti_complex_frequency_points(frequency)
    seed_poles: np.ndarray = loewner_seed.get_initial_poles_s()
    _build_jmarti_real_pole_basis(np.empty(0, dtype=np.complex128), seed_poles)
    count: int = seed_poles.size
    positive: np.ndarray = frequency[frequency > 0.0]
    if count > 0 and positive.size > 0 and np.all(np.isfinite(target)):
        pass
    else:
        raise ValueError("JMARTI contractive construction requires finite samples and a positive-frequency band")
    rates: np.ndarray
    if count == 1 and seed_poles[0].imag == 0.0 and seed_poles[0].real != 0.0:
        rates = np.asarray((max(abs(seed_poles[0].real), options.get_vf_stability_real_part_floor()),))
    else:
        rates = 2.0 * np.pi * np.geomspace(float(positive[-1]), float(positive[0]), count)
    include_constant: bool = options.get_vf_include_constant_term()
    coordinate_count: int = count + int(include_constant)
    matrix: np.ndarray = np.empty((frequency.size, coordinate_count), dtype=np.complex128)
    atom: np.ndarray = np.ones(frequency.size, dtype=np.complex128)
    residue_transform: np.ndarray = np.zeros((count, count), dtype=np.float64)
    column: int
    row: int
    index: int
    value: float
    if include_constant:
        matrix[:, 0] = 1.0
    else:
        pass
    # Products retain internal pole-residue cancellations without charging
    # every residue separately. No positivity of the source impulse is assumed.
    for column in range(count):
        if column == 0 and not include_constant:
            atom = rates[column] / (s_values + rates[column])
        else:
            atom = atom * (rates[column] - s_values) / (rates[column] + s_values)
        matrix[:, column + int(include_constant)] = atom
        for row in range(column + 1):
            if include_constant:
                value = 2.0 * rates[row]
            elif row == 0:
                value = float(rates[0])
            else:
                value = float(2.0 * rates[row] * rates[0] / (rates[0] - rates[row]))
            for index in range(column + 1):
                if index != row and (include_constant or index > 0):
                    value = value * (rates[index] + rates[row]) / (rates[index] - rates[row])
                else:
                    pass
            residue_transform[row, column] = value
    gram: np.ndarray = np.real(matrix.conj().T @ matrix) / target.size
    linear: np.ndarray = np.real(matrix.conj().T @ target) / target.size
    lipschitz: float = float(la.eigvalsh(gram)[-1])
    if lipschitz > 0.0 and np.isfinite(lipschitz):
        pass
    else:
        raise ValueError("JMARTI contractive construction has no finite optimization basis")
    # The interior radius is a machine-precision guard, not permission for gain
    # above one. The independent canonical bound below remains the final guard.
    radius: float = 1.0 - float(np.sqrt(np.finfo(float).eps))
    current: np.ndarray = _project_jmarti_gain_budget(_solve_jmarti_real_least_squares(matrix, target), radius)
    momentum: np.ndarray = current.copy()
    factor: float = 1.0
    next_factor: float
    candidate: np.ndarray
    fixed: np.ndarray
    iteration: int = 0
    converged: bool = False
    while iteration < 20000:
        candidate = _project_jmarti_gain_budget(momentum - (gram @ momentum - linear) / lipschitz, radius)
        fixed = _project_jmarti_gain_budget(candidate - (gram @ candidate - linear) / lipschitz, radius)
        iteration += 1
        if lipschitz * np.linalg.norm(candidate - fixed) <= np.sqrt(np.finfo(float).eps) * max(1.0, float(np.linalg.norm(linear))):
            current = candidate
            converged = True
            break
        else:
            pass
        if float((momentum - candidate) @ (candidate - current)) > 0.0:
            factor = 1.0
            momentum = candidate.copy()
        else:
            next_factor = 0.5 * (1.0 + np.sqrt(1.0 + 4.0 * factor * factor))
            momentum = candidate + ((factor - 1.0) / next_factor) * (candidate - current)
            factor = next_factor
        current = candidate
    weights: np.ndarray = current[int(include_constant):]
    residues: np.ndarray = np.asarray(residue_transform @ weights, dtype=np.complex128)
    direct: float = (float(current[0] + ((-1.0) ** np.arange(1, count + 1)) @ weights)
                     if include_constant else 0.0)
    poles: np.ndarray = np.asarray(-rates, dtype=np.complex128)
    evaluated: np.ndarray = direct + np.sum(residues[None, :] / (s_values[:, None] - poles[None, :]), axis=1)
    fit: JMartiRationalModeFit = JMartiRationalModeFit(
        mode_index=loewner_seed.get_mode_index(), target_name=loewner_seed.get_target_name(),
        poles_s=poles, residues=residues, constant_term=complex(direct), proportional_term=0.0j,
        fit_error_rms=float(np.linalg.norm(evaluated - target) / max(float(np.linalg.norm(target)), 1.0e-16)),
        max_relative_error=float(np.max(np.abs(evaluated - target) / (np.abs(target) + 1.0e-16))),
        iterations_completed=iteration, converged=converged, stable=bool(np.all(rates > 0.0)))
    if _bound_jmarti_allpass_cascade(fit, include_constant) <= 1.0:
        return fit
    else:
        raise ValueError("JMARTI contractive propagation bound could not be established from canonical coefficients")


def build_jmarti_mode_vector_fit(frequency_hz: Sequence[float],
                                 response_values: np.ndarray,
                                 loewner_seed: JMartiModeLoewnerSeed,
                                 options: JMartiFitOptions | None = None,
                                 real_model: bool = False,
                                 contractive: bool = False,
                                 strictly_proper: bool = False) -> JMartiRationalModeFit:
    """
    Build one scalar Vector Fitting refinement from a Loewner seed.

    :param frequency_hz: Frequency grid in Hz.
    :param response_values: Complex scalar response samples on that grid.
    :param loewner_seed: Loewner order/pole seed.
    :param options: Optional user-configurable JMARTI fitting options.
    :param real_model: Constrain a real-system fit; requires a finite conjugate-closed seed.
    :param contractive: Opt into a conservative proper all-pass-prefix construction,
        requiring real_model; verify a global scalar gain bound from actual coefficients.
        Its real pole family retains cardinality, not the VF pole locations. The
        proportional term is zero; general VF options/behavior remain unchanged otherwise.
    :param strictly_proper: Fit without constant or proportional terms regardless of the
        options, as Marti and Gustavsen do for propagation functions, so the response
        vanishes at infinite frequency instead of keeping an out-of-band feedthrough.
    :return: Scalar rational fit; the default mathematical path remains complex.
    :raises ValueError: If real fitting or canonical gain verification is unavailable.
    """
    resolved_options: JMartiFitOptions = JMartiFitOptions() if options is None else options
    if contractive:
        if real_model:
            return _build_jmarti_contractive_fit(frequency_hz, response_values, loewner_seed, resolved_options)
        else:
            raise ValueError("JMARTI contractive construction requires real_model=True")
    else:
        pass
    s_values: np.ndarray = build_jmarti_complex_frequency_points(frequency_hz)
    response_array: np.ndarray = np.asarray(response_values, dtype=np.complex128)
    current_poles_s: np.ndarray = _sort_poles_by_real_imag(loewner_seed.get_initial_poles_s())
    relocation_iteration: int = 0
    converged: bool = False
    # A strictly proper fit overrides the shared options only for this target.
    include_constant_term: bool = resolved_options.get_vf_include_constant_term() and not strictly_proper
    include_proportional_term: bool = resolved_options.get_vf_include_proportional_term() and not strictly_proper
    system_matrix: np.ndarray
    rhs_vector: np.ndarray
    solution_vector: np.ndarray
    residues: np.ndarray
    constant_term: complex
    proportional_term: complex
    sigma_residues: np.ndarray
    relocated_poles_s: np.ndarray
    relative_shift: float
    final_system_matrix: np.ndarray
    final_solution_vector: np.ndarray
    fitted_response: np.ndarray
    fit_error_rms: float
    max_relative_error: float
    stable: bool

    # Stage 1: relaxed pole relocation iterations.
    while relocation_iteration < resolved_options.get_vf_max_iterations():
        system_matrix, rhs_vector = _build_vector_fit_relocation_system(
            s_values=s_values,
            response_values=response_array,
            poles_s=current_poles_s,
            include_constant_term=include_constant_term,
            include_proportional_term=include_proportional_term,
            real_model=real_model,
        )
        final_solution_vector = (_solve_jmarti_real_least_squares(system_matrix, rhs_vector)
                                 if real_model else np.linalg.lstsq(system_matrix, rhs_vector, rcond=None)[0])
        residues, constant_term, proportional_term, sigma_residues = _extract_relocation_coefficients(
            solution_vector=final_solution_vector,
            pole_count=current_poles_s.size,
            include_constant_term=include_constant_term,
            include_proportional_term=include_proportional_term,
        )
        relocated_poles_s = _relocate_poles_from_sigma(
            current_poles_s=current_poles_s,
            sigma_residues=sigma_residues,
            real_model=real_model,
        )

        if resolved_options.get_vf_enforce_stable_poles():
            relocated_poles_s = _enforce_stable_poles(
                poles_s=relocated_poles_s,
                real_part_floor=resolved_options.get_vf_stability_real_part_floor(),
            )
        else:
            pass

        relocated_poles_s = _sort_poles_by_real_imag(relocated_poles_s)
        relative_shift = _compute_relative_pole_shift(current_poles_s, relocated_poles_s)
        current_poles_s = relocated_poles_s
        relocation_iteration += 1

        if relative_shift <= resolved_options.get_vf_pole_shift_tolerance():
            converged = True
            break
        else:
            pass

    # Stage 2: final fixed-pole residue solve.
    final_system_matrix = _build_final_vector_fit_system(
        s_values=s_values,
        poles_s=current_poles_s,
        include_constant_term=include_constant_term,
        include_proportional_term=include_proportional_term,
        real_model=real_model,
    )
    final_solution_vector = (_solve_jmarti_real_least_squares(final_system_matrix, response_array)
                             if real_model else np.linalg.lstsq(final_system_matrix, response_array, rcond=None)[0])
    if real_model:
        # Decode real pair coordinates into the unchanged declared complex
        # residue representation; direct terms already come from a real solve.
        residue_map: np.ndarray = _build_jmarti_real_pole_basis(
            np.empty(0, dtype=np.complex128), current_poles_s)[3]
        residues = residue_map @ final_solution_vector[:current_poles_s.size]
    else:
        residues = np.asarray(final_solution_vector[:current_poles_s.size], dtype=np.complex128)
    constant_term = 0.0 + 0.0j
    proportional_term = 0.0 + 0.0j

    if include_constant_term:
        constant_term = complex(final_solution_vector[current_poles_s.size])
        if include_proportional_term:
            proportional_term = complex(final_solution_vector[current_poles_s.size + 1])
        else:
            pass
    else:
        if include_proportional_term:
            proportional_term = complex(final_solution_vector[current_poles_s.size])
        else:
            pass

    fitted_response = evaluate_jmarti_rational_mode_fit(
        fit=JMartiRationalModeFit(
            mode_index=loewner_seed.get_mode_index(),
            target_name=loewner_seed.get_target_name(),
            poles_s=current_poles_s,
            residues=residues,
            constant_term=constant_term,
            proportional_term=proportional_term,
            fit_error_rms=0.0,
            max_relative_error=0.0,
            iterations_completed=relocation_iteration,
            converged=converged,
            stable=False,
        ),
        frequency_hz=frequency_hz,
    )
    fit_error_rms = float(np.linalg.norm(fitted_response - response_array) / max(np.linalg.norm(response_array), 1.0e-16))
    max_relative_error = float(np.max(np.abs(fitted_response - response_array) / (np.abs(response_array) + 1.0e-16)))
    stable = bool(np.all(np.real(current_poles_s) < 0.0))

    return JMartiRationalModeFit(
        mode_index=loewner_seed.get_mode_index(),
        target_name=loewner_seed.get_target_name(),
        poles_s=current_poles_s,
        residues=residues,
        constant_term=constant_term,
        proportional_term=proportional_term,
        fit_error_rms=fit_error_rms,
        max_relative_error=max_relative_error,
        iterations_completed=relocation_iteration,
        converged=converged,
        stable=stable,
    )
