# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Variable-order BDF1--5 for the semi-explicit RMS DAE."""

import numpy as np

from VeraGridEngine.Simulations.Rms.numerical.adaptive_bdf12 import AdaptiveBdf12Integration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_template import project_initial_algebraic_state


def bdf_weights(nodes: np.ndarray) -> np.ndarray:
    """Derivative weights at nodes[0], scaled to avoid powers of a small h."""
    step = nodes[0] - nodes[1]
    if step <= 0 or np.any(np.diff(nodes) >= 0):
        raise ValueError("BDF nodes must be strictly decreasing in time")
    offsets = (nodes - nodes[0]) / step
    matrix = np.array([offsets ** degree for degree in range(len(nodes))])
    rhs = np.zeros(len(nodes))
    rhs[1] = 1.0 / step
    return np.linalg.solve(matrix, rhs)


def divided_difference(nodes: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Highest Newton divided difference of vector-valued samples."""
    differences = np.array(values, dtype=float, copy=True)
    for level in range(1, len(nodes)):
        differences = (differences[:-1] - differences[1:]) / (
            nodes[:-level] - nodes[level:]
        )[:, None]
    return differences[0]


def extrapolate(target: float, times: list[float], values: list[np.ndarray],
                degree: int) -> np.ndarray:
    """Evaluate the polynomial through the newest degree+1 accepted values."""
    count = min(degree + 1, len(times))
    prediction = np.zeros_like(values[0])
    for i in range(count):
        weight = 1.0
        for j in range(count):
            if i != j:
                weight *= (target - times[j]) / (times[i] - times[j])
        prediction += weight * values[i]
    return prediction


def ida_error_coefficient(target: float, times: list[float], order: int) -> float:
    """IDA's variable-step predictor-corrector error multiplier ``ck``.

    ``times`` contains the newest accepted time first and needs one more
    history point than the BDF formula itself.
    """
    step = target - times[0]
    alpha = np.empty(order + 1)
    alpha[0] = 1.0
    for i in range(1, order + 1):
        alpha[i] = step / (target - times[i])
    alphas = -sum(1.0 / i for i in range(1, order + 1))
    alpha0 = -float(np.sum(alpha[:order]))
    return max(abs(alpha[order] + alphas - alpha0), alpha[order])


class AcceptedHistory:
    """Bounded accepted-step history shared by prediction and dense output."""

    def __init__(self, time: float, value: np.ndarray):
        self.times = [time]
        self.values = [value]

    def append(self, time: float, value: np.ndarray) -> None:
        self.times.insert(0, time)
        self.values.insert(0, value)
        del self.times[7:]
        del self.values[7:]

    def reset(self, time: float, value: np.ndarray) -> None:
        self.times[:] = [time]
        self.values[:] = [value]

    def interpolate(self, time: float, degree: int) -> np.ndarray:
        """Interpolate within the newest accepted step, without extrapolation."""
        if len(self.times) < 2 or not self.times[1] - 1e-12 <= time <= self.times[0] + 1e-12:
            raise ValueError("Output time is outside the newest accepted step")
        if abs(time - self.times[0]) <= 1e-13:
            return self.values[0].copy()
        if abs(time - self.times[1]) <= 1e-13:
            return self.values[1].copy()
        count = min(degree + 1, len(self.times))
        result = np.zeros_like(self.values[0])
        for i in range(count):
            weight = 1.0
            for j in range(count):
                if i != j:
                    weight *= (time - self.times[j]) / (self.times[i] - self.times[j])
            result += weight * self.values[i]
        return result


class AdaptiveBdf15Integration(AdaptiveBdf12Integration):
    """Select BDF orders 1--5 using variable-step divided differences.

    This is an in-house variable-order implementation, not a literal copy of
    IDA's fixed-leading-coefficient history and order-selection heuristics.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.order_counts = np.zeros(5, dtype=int)
        self.last_order = 1
        self.last_failure = None

    def _ida_error_norm(self, candidate: np.ndarray,
                        predictor: np.ndarray, coefficient: float) -> float:
        """Use IDA's default WRMS test over differential and algebraic values."""
        scale = self.absolute_tolerance + self.relative_tolerance * np.abs(candidate)
        return float(coefficient * np.sqrt(np.mean(((candidate - predictor) / scale) ** 2)))

    def _error_from_history(self, new_time: float, candidate: np.ndarray,
                            times: list[float], values: list[np.ndarray],
                            order: int, alpha: float) -> float:
        nodes = np.array([new_time, *times[:order + 1]])
        samples = np.array([candidate, *values[:order + 1]])
        difference = divided_difference(nodes, samples)
        product = float(np.prod(new_time - nodes[1:order + 1]))
        estimate = candidate.copy()
        # The corrected value also enters the divided difference. At order one
        # this halves the estimate on a smooth quadratic with equal steps.
        safety = 2.0 if order == 1 else 1.0
        estimate[:self.state_count] += safety * (product / alpha) * difference[:self.state_count]
        return self._error_norm(estimate, candidate)

    def _step(self, times: list[float], values: list[np.ndarray],
              step: float, order: int) -> tuple[np.ndarray | None, float]:
        new_time = times[0] + step
        nodes = np.array([new_time, *times[:order]])
        coefficients = bdf_weights(nodes)
        beta = np.zeros_like(values[0])
        for coefficient, value in zip(coefficients[1:], values):
            beta += coefficient * value
        predictor = extrapolate(new_time, times, values, order)
        candidate = self._solve(coefficients[0], beta, predictor)
        if candidate is None:
            return None, np.inf
        if len(times) < order + 1:
            return candidate, np.nan
        error = self._ida_error_norm(
            candidate, predictor, ida_error_coefficient(new_time, times, order),
        )
        return candidate, error

    def _choose_order(self, times: list[float], values: list[np.ndarray],
                      step: float, current_order: int) -> int:
        """Use IDA's neighboring-order comparisons on accepted history."""
        available = min(5, len(times) - 2)
        if available < current_order:
            return current_order
        target = times[0] + step
        errors = {}
        for order in range(max(1, current_order - 2), min(available, current_order + 1) + 1):
            nodes = np.array([target, *times[:order]])
            alpha = bdf_weights(nodes)[0]
            history_nodes = np.array(times[:order + 2])
            difference = divided_difference(history_nodes,
                                            np.array(values[:order + 2]))
            product = float(np.prod(target - np.array(times[:order])))
            estimate = values[0].copy()
            safety = 2.0 if order == 1 else 1.0
            estimate[:self.state_count] += safety * (product / alpha) * difference[:self.state_count]
            errors[order] = (order + 1) * self._ida_error_norm(
                estimate, values[0], 1.0,
            )
        q = current_order
        if q == 1:
            return 2 if 2 in errors and errors[2] < 0.5 * errors[1] else 1
        if errors[q - 1] <= errors[q] and (q < 3 or errors[q - 2] <= errors[q]):
            return q - 1
        return q + 1 if q + 1 in errors and errors[q + 1] < errors[q] else q

    @staticmethod
    def _next_step(step: float, error: float, order: int, maximum: float,
                   rejected: bool) -> float:
        if rejected:
            factor = (0.25 if not np.isfinite(error) else
                      np.clip(0.9 / max(2.0 * error, 1e-30) ** (1.0 / (order + 1)),
                              0.25, 0.9))
        else:
            raw = (2.0 * error + 1e-4) ** (-1.0 / (order + 1))
            factor = (2.0 if raw >= 2.0 else
                      max(0.5, min(0.9, raw)) if raw <= 1.0 else 1.0)
        return min(maximum, step * factor)

    def simulate(self) -> tuple[np.ndarray, np.ndarray, bool, bool]:
        problem = self.problem
        if problem._fmu_cs_adapters or problem._fmu_me_adapters:
            raise NotImplementedError("Adaptive BDF does not yet manage RMS FMU devices")
        if problem._manufacturer_native_runtime_session is not None:
            raise NotImplementedError("Adaptive BDF does not yet manage manufacturer native runtime models")
        current = problem.get_x0()
        dx0 = problem.get_dx0()
        problem.update_variable_params(self.t0, x_snapshot=current, scheduled_t=self.t0)
        problem.update(self.t0, current, problem._variable_parameters_values)
        current, initialized, residual = project_initial_algebraic_state(
            problem=problem, initial_values=current, differential_values=dx0,
            tolerance=self.tolerance, max_iter=self.max_iter,
        )
        self.t[0] = self.t0
        self.y[0] = current
        if not initialized:
            if problem.logger is not None:
                problem.logger.add_error("RMS algebraic initial projection did not converge",
                                         device="AdaptiveBdf15Integration", value=residual)
            return self.t[:1].copy(), self.y[:1].copy(), False, False

        history = AcceptedHistory(self.t0, current)
        now = self.t0
        next_h = self.h
        order = 1
        output_index = 1
        initial_phase = True
        failures = 0
        constant_steps = 0
        previous_step = None
        previous_order = None
        while output_index <= self.steps:
            if self.cancel_checker is not None and self.cancel_checker():
                return self.t[:output_index].copy(), self.y[:output_index].copy(), True, False
            problem.report_progress2(output_index - 1, self.steps)
            forced = problem.get_next_forced_event_time(now, self.t_end)
            boundary = self.t_end if forced is None else forced
            next_output = min(self.t0 + output_index * self.h, self.t_end)
            snap_time = min(boundary, next_output)
            if 0.0 <= snap_time - now <= max(1e-10, self.h * 1e-8):
                # A rejected step can leave us a few ulps before a scheduled
                # event. Treat that negligible gap as the event boundary rather
                # than asking the DAE to resolve an almost zero length step.
                now = snap_time
                history.times[0] = now
                while output_index <= self.steps:
                    output_time = min(self.t0 + output_index * self.h, self.t_end)
                    if output_time > now + 1e-12:
                        break
                    self.t[output_index] = output_time
                    self.y[output_index] = current
                    output_index += 1
                history.reset(now, current)
                order = 1
                initial_phase = True
                constant_steps = 0
                previous_step = None
                previous_order = None
                self._cached_alpha = None
                self._cached_factorization = None
                problem.update_variable_params(now, x_snapshot=current, scheduled_t=now)
                problem.update(now, current, problem._variable_parameters_values)
                next_h = self.h
                failures = 0
                continue
            requested_h = next_h
            step = min(next_h, boundary - now)
            if step <= 0.0:
                self.last_failure = (now, step, order, np.inf)
                return self.t[:output_index].copy(), self.y[:output_index].copy(), True, False
            if len(history.times) > 1:
                ratio = step / (history.times[0] - history.times[1])
                if ratio > 2.0:
                    order = 1
                elif ratio > 1.5:
                    order = min(order, 2)
            order = min(order, 5, len(history.times))
            trial_time = now + step
            at_event = forced is not None and abs(trial_time - forced) < 1e-12
            evaluation_time = np.nextafter(trial_time, now) if at_event else trial_time
            params_before = problem._variable_parameters_values.copy()
            problem.update_variable_params(evaluation_time, x_snapshot=current,
                                           scheduled_t=now)
            problem.update(evaluation_time, current, problem._variable_parameters_values)
            if order == 1 and len(history.times) < 2:
                candidate, error, order = self._candidate(current, None, None,
                                                          step, now, evaluation_time)
            else:
                candidate, error = self._step(history.times, history.values, step, order)
                if not np.isfinite(error):
                    candidate, error, order = self._candidate(current, None, None,
                                                              step, now, evaluation_time)
            if candidate is None or not np.isfinite(error) or error > 1.0:
                self.rejected_steps += 1
                failures += 1
                initial_phase = False
                problem._variable_parameters_values[:] = params_before
                next_h = self._next_step(step, error, order, self.h, rejected=True)
                if failures >= 2:
                    next_h = min(next_h, step * 0.25)
                order = 1 if failures >= 3 else max(1, order - 1)
                if 0.0 <= snap_time - now <= max(1e-10, self.h * 1e-8):
                    continue
                if next_h < max(1e-12, self.h * 1e-9) or failures >= 10:
                    self.last_failure = (now, step, order, error)
                    if problem.logger is not None:
                        problem.logger.add_error(
                            f"Adaptive BDF step failed at t={now:g}, h={step:g}, "
                            f"order={order}, error={error:g}",
                            device="AdaptiveBdf15Integration",
                        )
                    return self.t[:output_index].copy(), self.y[:output_index].copy(), True, False
                continue
            failures = 0
            self.accepted_steps += 1
            self.order_counts[order - 1] += 1
            self.last_order = order
            current = candidate
            now = trial_time
            history.append(now, current)
            while output_index <= self.steps:
                output_time = min(self.t0 + output_index * self.h, self.t_end)
                if output_time > now + 1e-12:
                    break
                self.t[output_index] = output_time
                self.y[output_index] = history.interpolate(output_time, order)
                output_index += 1
            if at_event:
                history.reset(now, current)
                order = 1
                initial_phase = True
                constant_steps = 0
                previous_step = None
                previous_order = None
                self._cached_alpha = None
                self._cached_factorization = None
                problem.update_variable_params(now, x_snapshot=current,
                                               scheduled_t=now)
                problem.update(now, current, problem._variable_parameters_values)
            if previous_step is not None and previous_order == order and np.isclose(
                    step, previous_step, rtol=1e-10, atol=1e-14):
                constant_steps += 1
            else:
                constant_steps = 1
            previous_step, previous_order = step, order
            next_h = self._next_step(step, error, order, self.h, rejected=False)
            if step < requested_h:
                next_h = max(next_h, requested_h)
            if initial_phase:
                if self.accepted_steps > 1 and len(history.times) >= order + 2 and order < 5:
                    order += 1
                if order == 5:
                    initial_phase = False
            elif constant_steps >= order + 1 and len(history.times) >= order + 2:
                order = self._choose_order(history.times, history.values, next_h, order)
        return self.t.copy(), self.y.copy(), True, True
