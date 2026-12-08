# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations
from abc import ABC
from typing import Dict, List, Optional, Set, Tuple
from pathlib import Path
import numpy as np
from VeraGridEngine.Utils.Sparse.csc_numba import Csc, as_csc, csc_stack_2x2, csc_zeros
from VeraGridEngine.Devices.types import ALL_DEV_TYPES, INJECTION_DEVICE_TYPES
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.Injections.static_generator import StaticGenerator
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.enumerations import (StaticGeneratorControlMode, ShuntControlMode, BusMode,
                                         GeneratorControlMode, VarPowerFlowReferenceType)
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.common_functions import (
    voltage_q_droop, split_reactive_power_between_generators_and_batteries,
)
from VeraGridEngine.Compilers.circuit_to_data import compile_numerical_circuit_at
from VeraGridEngine.DataStructures.numerical_circuit import NumericalCircuit
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.shunt_droop import ShuntDroop
from VeraGridEngine.Simulations.PowerFlow.NumericalMethods.static_generator_droop import StaticGeneratorDroop
from VeraGridEngine.Utils.Symbolic.symbolic import Var, Const, Expr, hard_sat, piecewise
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Devices.Events.rms_event import RmsEvent
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.fmu.model_exchange import get_next_rms_fmu_me_event_time
from VeraGridEngine.Utils.Symbolic.explicit_initialization_symbolic import CircularInitializationReport
from VeraGridEngine.Simulations.Rms.initialization_rms import (
    project_initial_algebraic_state, solve_rms_newton_correction,
)
from VeraGridEngine.Simulations.Rms.jacobian_assembler import JacobianAssembler
from VeraGridEngine.basic_structures import Vec, ObjVec, BoolVec, Logger
from VeraGridEngine.enumerations import SparseSolver, DynamicEventTransitionType
from VeraGridEngine.Utils.NumericalMethods.external_sparse_solver_interface import SparseLinearSolverBackendProvider
from VeraGridEngine.Utils.Sparse.sparse_solve import resolve_sparse_lu_provider
from VeraGridEngine.Simulations.driver_template import DummySignal
from VeraGridEngine.Utils.Symbolic.blocks_cache import BlockStringCache


def rectangular_current_from_power(
        power: complex,
        voltage: complex,
) -> Tuple[float, float]:
    """
    Convert one complex-power operating point to rectangular current.

    The RMS injection convention is ``S = V * conj(I)``. This helper supplies
    the exact current seed associated with an already-converged power-flow
    voltage and avoids an artificial first-step residual in models that expose
    both power and current variables.

    :param power: Complex injected power in per unit.
    :param voltage: Complex terminal voltage in per unit.
    :return: Real and imaginary current components in per unit.
    """
    voltage_squared: float = float(
        voltage.real * voltage.real + voltage.imag * voltage.imag
    )
    if voltage_squared > 1.0e-18:
        current_real: float = float(
            (power.real * voltage.real + power.imag * voltage.imag)
            / voltage_squared
        )
        current_imaginary: float = float(
            (power.real * voltage.imag - power.imag * voltage.real)
            / voltage_squared
        )
    else:
        current_real = 0.0
        current_imaginary = 0.0
    return current_real, current_imaginary



def static_generator_droop_power(reference: complex, voltage: complex,
                                 snom: float, droop: float, vset: float,
                                 vmin: float, vmax: float, sbase: float) -> complex:
    """Return the solved AC injection in system pu for one Q-V droop device.

    ``reference`` is its saved P/Q setpoint in system pu. The underlying VSC
    curve uses absorbed Q, while a static generator uses injected Q.
    """
    return complex(reference.real, -voltage_q_droop(
        ut=voltage, u_setpoint_min=vmin, u_setpoint_max=vmax,
        u_setpoint=vset, Q_setpoint=-reference.imag,
        S_r=snom, droop=droop, Q_min=-np.inf, Q_max=np.inf, S_base=sbase))


def schedule_ramp_on_retained_mode_as_step(rms_evt: RmsEvent,
                                           event_list: List[Tuple[float, float, bool]],
                                           logger: Logger | None) -> None:
    """Keep a Ramp on a retained mode parameter as a scheduled Step.

    A mode parameter only changes at solver boundaries, so it cannot follow a
    ramp profile. Like a Ramp on a nonconstant baseline, it keeps the Step
    behavior at the event start, and the user is told instead of losing the event.

    :param rms_evt: Ramp event whose target is a retained mode parameter.
    :param event_list: Scheduled ``(time, value, force_step_alignment)`` updates of that parameter.
    :param logger: Owner of configuration warnings, if any.
    :return: None.
    """
    event_list.append((float(rms_evt.time), float(rms_evt.value), bool(rms_evt.force_step_alignment)))
    if logger is not None:
        logger.add_warning("RMS Ramp on a retained mode parameter keeps Step behavior.",
                           device=rms_evt.parameter.name,
                           expected_value="Continuous runtime parameter for Ramp interpolation")
    else:
        pass


def report_events_overridden_by_procedural_logic(events: List[RmsEvent],
                                                 uid2idx_event_params: Dict[int, int],
                                                 procedural_output_indices: Tuple[int, ...],
                                                 logger: Logger | None) -> None:
    """Report user events whose parameter is also written by model procedural logic.

    Procedural logic runs after the scheduled events at each solver boundary, so
    it overrides the user value whenever both write in the same update.

    :param events: Selected user events.
    :param uid2idx_event_params: Runtime parameter index of each parameter uid.
    :param procedural_output_indices: Runtime parameter indices written by procedural logic.
    :param logger: Owner of configuration warnings, if any.
    :return: None.
    """
    if logger is None or len(procedural_output_indices) == 0:
        return None
    else:
        pass
    written: set[int] = set(procedural_output_indices)
    reported: set[int] = set()
    rms_evt: RmsEvent
    for rms_evt in events:
        if isinstance(rms_evt.parameter, Var):
            parameter_index: int | None = uid2idx_event_params.get(rms_evt.parameter.uid, None)
            if parameter_index is not None and parameter_index in written and parameter_index not in reported:
                reported.add(parameter_index)
                logger.add_warning("RMS event parameter is also written by model procedural logic, "
                                   "which is applied after the event and overrides it.",
                                   device=rms_evt.parameter.name,
                                   expected_value="One writer per runtime parameter")
            else:
                pass
        else:
            pass
    return None


def _is_time_aligned(t_curr: float, event_time: float) -> bool:
    """
    Return whether ``t_curr`` is aligned with ``event_time`` within numeric tolerance.
    """
    machine_eps: float = float(np.finfo(np.float64).eps)
    time_tol: float = 10.0 * machine_eps * max(1.0, abs(event_time))
    return bool(abs(t_curr - event_time) <= time_tol)

def _get_mode_event_sort_key(event: Tuple[float, float, bool]) -> float:
    """
    Return the sorting key of one mode event.

    :param event: Mode event tuple ``(time, value, force_step_alignment)``.
    :return: Event time.
    """
    return event[0]

def _get_next_forced_mode_event_time(
        scheduled_mode_events: Dict[int, List[Tuple[float, float, bool]]],
        t_prev: float,
        t_target: float,
) -> Optional[float]:
    """
    Return the earliest forced-alignment mode event time in ``(t_prev, t_target]``.

    :param scheduled_mode_events: Mapping uid -> sorted list of (time, value, force_step_alignment).
    :param t_prev: Previous local solver time.
    :param t_target: Nominal macro target time.
    :return: Earliest forced event time or ``None``.
    """
    next_time: Optional[float] = None

    for _, event_list in scheduled_mode_events.items():
        for event_time, _, force_step_alignment in event_list:
            if force_step_alignment and (t_prev < event_time <= t_target):
                if next_time is None or event_time < next_time:
                    next_time = event_time

    return next_time

def _is_rms_time_strictly_after_event(t_curr: float, event_time: float) -> bool:
    """
    Return whether the current RMS time is strictly after one event time.

    The RMS reference trajectories treat the event sample itself as still
    belonging to the pre-event branch. Floating-point time accumulation can make
    a nominal sample such as ``0.1`` appear as ``0.10000000000000007``. Using
    the same alignment tolerance already employed elsewhere in the solver keeps
    boundary decisions stable and prevents one-sample-early event activation.

    :param t_curr: Current solver time.
    :param event_time: Event activation time.
    :return: ``True`` only when the current time is beyond the aligned boundary.
    """

    if _is_time_aligned(t_curr=t_curr, event_time=event_time):
        return False
    else:
        return t_curr > event_time


def _build_ramp_runtime_expr(time_var: Var,
                             start_time: float,
                             end_time: float,
                             before_expr: Expr | Const,
                             final_value: float) -> Expr:
    """
    Build one linear ramp transition on top of an existing runtime expression.

    The expression keeps the previous runtime behavior before ``start_time``,
    evolves linearly toward ``final_value`` until ``end_time``, and finally holds
    the final value after the ramp completes.

    :param time_var: Global simulation time variable.
    :param start_time: Ramp start time.
    :param end_time: Ramp end time.
    :param before_expr: Expression active before the ramp starts.
    :param final_value: Final runtime value after the ramp ends.
    :return: Runtime expression including the ramp segment.
    """
    start_expr: Expr | Const = _freeze_runtime_expr_at_time(expr=before_expr,
                                                            time_var=time_var,
                                                            sample_time=start_time)
    duration_expr: Const = Const(float(end_time - start_time))
    time_offset_expr: Expr = time_var - Const(float(start_time))
    progress_expr: Expr = hard_sat(time_offset_expr / duration_expr, Const(0.0), Const(1.0))

    # The RMS symbolic backend defines ``heaviside(0)`` as zero. A gate that is
    # multiplied directly by ``heaviside(t - start_time)`` therefore keeps the
    # pre-event branch active exactly at the ramp start and can make the first
    # post-event samples look like an immediate step after implicit integration.
    # Clamping the normalized progress and blending between the frozen pre-event
    # value and the final target removes that boundary ambiguity while preserving
    # the intended linear ramp on the open interval and the final hold after the
    # ramp end.
    return start_expr + progress_expr * (Const(float(final_value)) - start_expr)

def _is_rms_event_routed_to_scheduled_mode(
        transition_tpe: DynamicEventTransitionType,
        parameter_uid: int,
        discrete_parameter_uids: Set[int],
        continuous_parameter_uids: Set[int],
) -> bool:
    """
    Decide whether one RMS event must use the scheduled step path.

    The RMS runtime parameter layer must support two behaviors for the same
    symbolic parameter. Step events must keep the historical scheduled update
    path used by existing reference trajectories, while ramp events must stay on
    the continuous symbolic path so the runtime parameter evolves smoothly over
    time. This helper therefore routes each event from its transition profile
    first, and only falls back to the registered parameter class when the event
    profile does not force a unique path.

    :param transition_tpe: Normalized event transition type.
    :param parameter_uid: Runtime parameter unique identifier.
    :param discrete_parameter_uids: Registered discrete/mode parameter UIDs.
    :param continuous_parameter_uids: Registered continuous parameter UIDs.
    :return: ``True`` when the event must use scheduled step handling.
    """

    if transition_tpe == DynamicEventTransitionType.Step:
        return True
    else:
        if transition_tpe == DynamicEventTransitionType.Ramp:
            return False
        else:
            if parameter_uid in discrete_parameter_uids:
                return True
            else:
                if parameter_uid in continuous_parameter_uids:
                    return False
                else:
                    return True

def _freeze_runtime_expr_at_time(expr: Expr | Const,
                                 time_var: Var,
                                 sample_time: float) -> Expr | Const:
    """
    Freeze one runtime expression at a specific time sample.

    The ramp interpolation must start from the pre-event runtime value evaluated
    exactly at the ramp start. Replacing the symbolic time variable by the start
    time preserves that baseline even when the pre-event expression also depends
    on time.

    :param expr: Runtime expression to freeze.
    :param time_var: Global simulation time variable.
    :param sample_time: Time sample used to freeze the expression.
    :return: Expression evaluated at the supplied time sample.
    """
    if isinstance(expr, Const):
        return expr
    else:
        time_binding: Dict[Var, Expr] = dict({time_var: Const(float(sample_time))})
        return expr.subs(time_binding)


def _get_rms_event_time_sort_key(evt: RmsEvent) -> tuple[float, float]:
    """
    Build the chronological sort key for one RMS event.

    :param evt: RMS event.
    :return: Tuple containing start and end times.

    Multi-event runtime replay must apply events in deterministic time order.
    Sorting by start time first and end time second keeps the replay stable for
    any combination of step and ramp events.
    """
    end_time_value: float
    # A step has no duration; an end time stored on it must not change the order.
    if evt.end_time is not None and evt.transition_type == DynamicEventTransitionType.Ramp:
        end_time_value = float(evt.end_time)
    else:
        end_time_value = float(evt.time)

    return float(evt.time), end_time_value

def _replay_rms_event_value(base_value: float,
                            event_list: List[RmsEvent],
                            ramp_start_values: List[float],
                            t_curr: float,
                            right_limit: bool) -> float:
    """
    Replay ordered RMS events at one time with known ramp start values.

    :param base_value: Baseline parameter value before any event happens.
    :param event_list: Ordered RMS events affecting the parameter.
    :param ramp_start_values: Start value of each event when it is a ramp, same order.
    :param t_curr: Evaluated time.
    :param right_limit: Include events at exactly ``t_curr`` (value from t+), else only strictly earlier ones.
    :return: Runtime parameter value.
    """
    current_value: float = float(base_value)
    event_index: int
    event_item: RmsEvent
    for event_index, event_item in enumerate(event_list):
        start_time: float = float(event_item.time)
        active: bool = (_is_rms_time_strictly_after_event(t_curr=t_curr, event_time=start_time)
                        or (right_limit and _is_time_aligned(t_curr=t_curr, event_time=start_time)))
        if active:
            end_time: float | None = None if event_item.end_time is None else float(event_item.end_time)
            if (event_item.transition_type == DynamicEventTransitionType.Ramp
                    and end_time is not None and end_time > start_time and t_curr < end_time):
                start_value: float = ramp_start_values[event_index]
                ramp_progress: float = min(1.0, max(0.0, (float(t_curr) - start_time) / (end_time - start_time)))
                current_value = start_value + ramp_progress * (float(event_item.value) - start_value)
            else:
                current_value = float(event_item.value)
        else:
            pass
    return current_value


def evaluate_rms_runtime_parameter_value_from_events(base_value: float,
                                                      event_list: List[RmsEvent],
                                                      t_curr: float) -> float:
    """
    Evaluate one RMS runtime parameter by replaying its events procedurally.

    Every event acts from its instant on (strictly after it at ``t_curr``). A
    ramp is linear from the value the earlier events give just after its start
    (right limit, so a step at the same instant counts) to its final value. One
    forward pass computes those start values, so the cost is quadratic in the
    number of events of one parameter, never exponential.

    :param base_value: Baseline parameter value before any event happens.
    :param event_list: Ordered RMS events affecting the parameter.
    :param t_curr: Current simulation time.
    :return: Runtime parameter value.
    """
    ramp_start_values: List[float] = list()
    event_index: int
    event_item: RmsEvent
    for event_index, event_item in enumerate(event_list):
        ramp_start_values.append(_replay_rms_event_value(
            base_value=base_value, event_list=event_list[:event_index], ramp_start_values=ramp_start_values,
            t_curr=float(event_item.time), right_limit=True))
    return _replay_rms_event_value(base_value=base_value, event_list=event_list,
                                   ramp_start_values=ramp_start_values, t_curr=float(t_curr), right_limit=False)

def build_runtime_expression_from_single_rms_event(time_var: Var,
                                                    base_expression: Expr | Const,
                                                    event_item: RmsEvent) -> Expr | Const:
    """
    Build the legacy symbolic runtime expression for one RMS event.

    :param time_var: Global simulation time variable.
    :param base_expression: Baseline runtime expression before the event.
    :param event_item: Single RMS event affecting the parameter.
    :return: Runtime expression including the event.

    The historical RMS references were generated with a symbolic event path for
    single continuous events. Preserving that exact path keeps the legacy CSV
    tests stable while the procedural replay path is reserved for true
    multi-event combinations that are fragile under nested symbolic composition.
    """
    transition_tpe: DynamicEventTransitionType = event_item.transition_type

    if transition_tpe == DynamicEventTransitionType.Ramp:
        end_time_raw: float | None = event_item.end_time
        if end_time_raw is not None:
            end_time: float = float(end_time_raw)
            start_time: float = float(event_item.time)
            if end_time > start_time:
                return _build_ramp_runtime_expr(time_var=time_var,
                                                start_time=start_time,
                                                end_time=end_time,
                                                before_expr=base_expression,
                                                final_value=float(event_item.value))
            else:
                return piecewise(time_var=time_var,
                                 t_events=np.asarray([float(event_item.time)], dtype=np.float64),
                                 new_values=np.asarray([float(event_item.value)], dtype=np.float64),
                                 default_value=base_expression)
        else:
            return piecewise(time_var=time_var,
                             t_events=np.asarray([float(event_item.time)], dtype=np.float64),
                             new_values=np.asarray([float(event_item.value)], dtype=np.float64),
                             default_value=base_expression)
    else:
        return piecewise(time_var=time_var,
                         t_events=np.asarray([float(event_item.time)], dtype=np.float64),
                         new_values=np.asarray([float(event_item.value)], dtype=np.float64),
                         default_value=base_expression)


class GlobalJacobianBlock:
    """Prebuilt sparse CSC template and per-category scatter indices for one global Jacobian block."""

    __slots__ = ("template", "scatter_map")

    def __init__(self, template: Csc, scatter_map: Dict[int, np.ndarray]) -> None:
        """Store a pre-sorted global CSC template and category-to-data scatter arrays.

        :param template: Pre-sorted global CSC template for the Jacobian block.
        :param scatter_map: Mapping from model type UID to CSC data-position indices.
        :return: None.
        """
        self.template: Csc = template
        self.scatter_map: Dict[int, np.ndarray] = scatter_map


class GlobalJacobianTemplates:
    """Structured container holding the prebuilt CSC templates for all Jacobian blocks."""

    __slots__ = (
        "j11", "j12", "j21", "j22",
        "j11_raw", "j12_raw", "j13_raw", "j21_raw", "j22_raw", "j23_raw",
    )

    def __init__(self) -> None:
        """Initialize empty slots for the 4 DAE Jacobian blocks and 6 raw derivative partials.

        :return: None.
        """
        self.j11: GlobalJacobianBlock | None = None
        self.j12: GlobalJacobianBlock | None = None
        self.j21: GlobalJacobianBlock | None = None
        self.j22: GlobalJacobianBlock | None = None
        self.j11_raw: GlobalJacobianBlock | None = None
        self.j12_raw: GlobalJacobianBlock | None = None
        self.j13_raw: GlobalJacobianBlock | None = None
        self.j21_raw: GlobalJacobianBlock | None = None
        self.j22_raw: GlobalJacobianBlock | None = None
        self.j23_raw: GlobalJacobianBlock | None = None


class RmsProfTimings:
    """Fixed-slot runtime profiler accumulators for vectorized RMS evaluations."""

    __slots__ = (
        "total_gather_time",
        "rhs_state_filler_total",
        "rhs_state_scatter_total",
        "rhs_algeb_filler_total",
        "rhs_algeb_scatter_total",
        "jac_filler_total",
    )

    def __init__(self) -> None:
        """Zero all runtime evaluation and scatter accumulators.

        :return: None.
        """
        self.total_gather_time: float = 0.0
        self.rhs_state_filler_total: float = 0.0
        self.rhs_state_scatter_total: float = 0.0
        self.rhs_algeb_filler_total: float = 0.0
        self.rhs_algeb_scatter_total: float = 0.0
        self.jac_filler_total: float = 0.0


class RmsProblemTemplate(ABC):
    """
    Abstract base class for RMS dynamic simulation problems.

    Concrete problems also provide the attributes read directly by the RMS integrators:
    _variable_parameters_values (runtime parameter vector), _constant_params (constant
    parameter vector or None), and _fmu_me_adapters / _fmu_cs_adapters (lists of active
    FMI adapters; non-empty lists keep the backward-Euler integrator on fresh Jacobians).
    """
    __slots__ = (
        "t_idx",
        "scn_idx",
        "_is_initialized",
        "_sparse_solver_backend_provider",
        "_requested_sparse_solver",
        "progress_signal",
        "progress_text",
        "grid",
        "power_flow_results",
        "_jacobian_assembler",
        "_back_euler_gather_x",
        "_back_euler_gather_dx",
        "_block_string_cache",
        "_circular_init_report",
        "_aligned_event_times",
        "_deenergised_buses",
        "_mode_event_cursor",
    )

    def is_dae_problem(self) -> bool:
        """
        Return True if this problem is an ``RmsProblemDae`` instance.

        :return: False for non-DAE problem templates.
        """
        return False

    def __init__(self,
                 progress_signal: DummySignal | None = None,
                 progress_text: DummySignal | None = None,
                 sparse_solver: SparseSolver | None = None,
                 logger: Logger | None = None,
                 use_block_string_cache: bool = True,
                 block_string_cache_path: str | None = None,
                 t_idx: int | None = None,
                 scn_idx: int = 0) -> None:
        """Bind selection before a concrete constructor can initialize devices.

        :param progress_signal: Existing numeric progress sink.
        :param progress_text: Existing text progress sink.
        :param sparse_solver: Selected LU enum, or None for an unconfigured generic problem.
        :param logger: Existing owner of availability/fallback diagnostics.
        :param t_idx: Profile row matching the power-flow result, or None for the snapshot.
        :param scn_idx: Scenario column matching the power-flow result.
        :return: None.
        """
        self.t_idx: int | None = t_idx
        self.scn_idx: int = scn_idx
        self._sparse_solver_backend_provider: SparseLinearSolverBackendProvider | None = None
        self._requested_sparse_solver: SparseSolver | None = sparse_solver
        if sparse_solver is not None:
            self._sparse_solver_backend_provider = resolve_sparse_lu_provider(sparse_solver, logger)
        else:
            pass
        self._is_initialized = False
        self.progress_signal =  DummySignal() if progress_signal is None else progress_signal
        self.progress_text = DummySignal(str) if progress_text is None else progress_text
        self._jacobian_assembler = None
        self._back_euler_gather_x = None
        self._back_euler_gather_dx = None
        # Explicit initial values derived from a cycle-rejected default, across every model of this problem.
        self._circular_init_report: CircularInitializationReport = CircularInitializationReport(logger)
        self._aligned_event_times: np.ndarray = np.zeros(0, dtype=np.float64)
        # Buses the AC snapshot left de-energised; resolved on first use, once the concrete problem holds its seed.
        self._deenergised_buses: frozenset[Bus] | None = None
        self._mode_event_cursor: Dict[object, int] = dict()
        # One cache connection spans every source renderer used by this problem.
        if use_block_string_cache:
            cache_path: Path | None = None if block_string_cache_path is None else Path(block_string_cache_path)
            self._block_string_cache: BlockStringCache | None = BlockStringCache(cache_path)
        else:
            self._block_string_cache = None

    def get_block_string_cache(self) -> BlockStringCache | None:
        """Return the source cache owned by this RMS problem.

        :return: Cache shared by all compiler helpers for this problem lifecycle.
        """
        return self._block_string_cache

    def flush_block_string_cache(self) -> None:
        """Persist generated source accumulated during problem compilation.

        :return: Nothing.
        """
        if self._block_string_cache is not None:
            self._block_string_cache.flush()
        else:
            pass

    def get_forced_event_times(self) -> list[float]:
        """Scheduled hard boundaries exposed to adaptive integration."""
        return []

    def _refresh_aligned_event_times(self) -> None:
        """Cache the forced event times of the active event group once per group.

        The cache is a snapshot taken when the group is set; editing an event of
        the same group afterwards needs ``set_events_group`` again, like the
        compiled event parameters.

        :return: None.
        """
        self._aligned_event_times = np.asarray(sorted(set(self.get_forced_event_times())), dtype=np.float64)

    def _get_next_aligned_event_time(self, t_prev: float, t_target: float) -> float | None:
        """Return the earliest cached forced event time in ``(t_prev, t_target]``.

        Every integrator lands its local steps on ``get_next_forced_event_time``,
        so the aligned events of the group must be answered there, not only by
        the adaptive integrator that reads ``get_forced_event_times``. A time
        aligned with ``t_prev`` was already reached, and a time aligned with
        ``t_target`` is answered as ``t_target`` itself: an event on the step grid
        must not leave a residual local step of a few ulps.

        :param t_prev: Previous local solver time.
        :param t_target: Nominal target time.
        :return: Earliest aligned event time or ``None``.
        """
        position: int = int(np.searchsorted(self._aligned_event_times, t_prev, side="right"))
        n_times: int = len(self._aligned_event_times)
        while position < n_times and _is_time_aligned(t_curr=t_prev, event_time=float(self._aligned_event_times[position])):
            position += 1
        if position < n_times:
            event_time: float = float(self._aligned_event_times[position])
            if _is_time_aligned(t_curr=t_target, event_time=event_time):
                return float(t_target)
            elif event_time <= t_target:
                return event_time
            else:
                return None
        else:
            return None

    def get_next_forced_event_time(self, t_prev: float, t_target: float) -> Optional[float]:
        t_mode = _get_next_forced_mode_event_time(self._scheduled_mode_events, t_prev, t_target)
        t_aligned: Optional[float] = self._get_next_aligned_event_time(t_prev, t_target)
        if t_aligned is not None and (t_mode is None or t_aligned < t_mode):
            t_mode = t_aligned
        else:
            pass

        t_proc: Optional[float] = None
        if self._procedural_logic_updater is not None:
            t_proc = self._procedural_logic_updater.get_next_forced_event_time(t_prev, t_target)

        t_fmu: Optional[float] = get_next_rms_fmu_me_event_time(
            problem=self,
            t_prev=t_prev,
            t_target=t_target,
        )
        native_event_time: Optional[float]
        if t_mode is None:
            native_event_time = t_proc
        else:
            if t_proc is None:
                native_event_time = t_mode
            else:
                native_event_time = min(t_mode, t_proc)
        if native_event_time is None:
            return t_fmu
        else:
            if t_fmu is None:
                return native_event_time
            else:
                return min(native_event_time, t_fmu)

    def _event_targets_registered_parameter(self, evt: object, parameter_uid: int) -> bool:
        """
        Return whether the event targets a runtime parameter registered for this device.
        """
        if parameter_uid in self._event_parameter_device_idtags:
            registered_device_idtag: str | None = self._event_parameter_device_idtags[parameter_uid]
        else:
            registered_device_idtag = None

        try:
            event_device_idtag: str = str(evt.device_idtag)
        except Exception:
            event_device_idtag = ""

        if registered_device_idtag is None:
            return False

        if event_device_idtag == "":
            return True

        return registered_device_idtag == event_device_idtag

    def _get_rms_events_for_group(self, rms_events_group: RmsEventsGroup | None) -> List[RmsEvent]:
        """Resolve the requested events and reject their use with a reduced problem.

        :param rms_events_group: Group to select, or None to select all grid events.
        :return: Events matching the group.
        :raises ValueError: If selected events would run on a problem reduced at construction.
        """
        if rms_events_group is None:
            selected_events: List[RmsEvent] = list(self.grid.rms_events)
        else:
            selected_events = list()
            for evt in self.grid.rms_events:
                try:
                    if evt.group.idtag == rms_events_group.idtag:
                        selected_events.append(evt)
                    else:
                        pass
                except Exception:
                    pass

        # Switching may require equations that were removed from the event-free model.
        if self._deenergised_buses and selected_events:
            raise ValueError("RMS events require rebuilding the problem without AC de-energised bus exclusion.")
        else:
            return selected_events

    def _rebuild_runtime_parameter_partition(self) -> None:
        self._runtime_continuous_parameters = list()
        self._runtime_mode_parameters = list()
        self._runtime_continuous_eqs = list()
        self._runtime_mode_eqs = list()

        self._uid2idx_event_params = dict()
        n_source: int = len(self._runtime_all_parameters_source)
        i: int = 0

        while i < n_source:
            parameter: Var = self._runtime_all_parameters_source[i]
            equation: Expr | Const = self._runtime_all_eqs_source[i]

            if parameter.uid in self._discrete_event_parameter_uids:
                self._runtime_mode_parameters.append(parameter)
                self._runtime_mode_eqs.append(equation)
            else:
                self._runtime_continuous_parameters.append(parameter)
                self._runtime_continuous_eqs.append(equation)
            i += 1

        self._runtime_continuous_slice = slice(0, len(self._runtime_continuous_parameters))
        self._runtime_mode_slice = slice(
            len(self._runtime_continuous_parameters),
            len(self._runtime_continuous_parameters) + len(self._runtime_mode_parameters)
        )

        self._variable_parameters = list()
        self._event_parameters_eqs = list()

        for parameter in self._runtime_continuous_parameters:
            self._variable_parameters.append(parameter)

        for parameter in self._runtime_mode_parameters:
            self._variable_parameters.append(parameter)

        for equation in self._runtime_continuous_eqs:
            self._event_parameters_eqs.append(equation)

        for equation in self._runtime_mode_eqs:
            self._event_parameters_eqs.append(equation)

        self._n_event_params = len(self._variable_parameters)

        for k, parameter in enumerate(self._variable_parameters):
            self._uid2idx_event_params[parameter.uid] = k
            self._compiler_names_dict[parameter.uid] = f"{self.VARIABLE_PARAMS_NAME}[{k}]"
            self._alias_names_dict[parameter.uid] = f"{self.VARIABLE_PARAMS_NAME}_{k}"

    def _register_runtime_event_parameters(self, dev: ALL_DEV_TYPES, mdl: Block) -> None:
        """
        Register runtime-updatable parameters declared by the device block.
        """
        if not mdl.event_dict and not mdl.mode_dict:
            return

        mode_parameter_uids: set[int] = set()
        mode_parameter: Var
        for mode_parameter in mdl.mode_dict:
            mode_parameter_uids.add(mode_parameter.uid)

        for parameter in mdl.event_dict.keys():
            self._event_parameter_device_idtags[parameter.uid] = dev.idtag

            # ``Block.event_dict`` declares parameters that the user expects to be
            # externally drivable during the simulation. Some models, such as the
            # RMS load template, initialize those parameters with expressions that
            # reference algebraic outputs only to copy the steady-state operating
            # point at ``t = 0``. Classifying them as discrete just because the
            # initialization expression references system variables prevents ramp
            # events from ever using the continuous runtime path and collapses the
            # transition into a latched step. The runtime partition therefore uses
            # the initialization expression only as the starting value, while the
            # event_dict parameter itself remains a continuous event target.
            if parameter.uid in mode_parameter_uids:
                self._discrete_event_parameter_uids.add(parameter.uid)
            else:
                self._continuous_event_parameter_uids.add(parameter.uid)

        for parameter in mdl.mode_dict.keys():
            self._event_parameter_device_idtags[parameter.uid] = dev.idtag
            self._discrete_event_parameter_uids.add(parameter.uid)

    def _route_rms_events(
            self, selected_events: List[RmsEvent]
    ) -> Tuple[List[Expr | Const], Dict[int, List[Tuple[float, float, bool]]]]:
        """Route the selected user events of one group to their runtime owners.

        A step on a retained mode goes to the scheduled mode queue; a ramp on one keeps the
        Step behaviour with a warning. One continuous event becomes a compiled symbolic
        expression, the historical path of the RMS references; two or more are replayed
        procedurally by ``def_event_params_fn``, so every RMS problem gives the same values.

        :param selected_events: Events of the active group.
        :return: Runtime equations with the symbolic events, and the scheduled mode events.
        """
        active_runtime_eqs: List[Expr | Const] = list(self._runtime_all_eqs_source0)

        if self._continuous_event_parameter_uids:
            collect_continuous_events: Dict[int, List[RmsEvent]] = {
                uid: list()
                for uid in self._continuous_event_parameter_uids
            }
        else:
            collect_continuous_events = dict()

        scheduled_mode_events: Dict[int, List[Tuple[float, float, bool]]] = dict()

        for rms_evt in selected_events:
            if not isinstance(rms_evt.parameter, Var):
                pass
            else:
                if not self._event_targets_registered_parameter(rms_evt, int(rms_evt.parameter.uid)):
                    pass
                else:
                    parameter_uid: int = int(rms_evt.parameter.uid)
                    transition_tpe: DynamicEventTransitionType = rms_evt.transition_type
                    use_scheduled_mode: bool = _is_rms_event_routed_to_scheduled_mode(
                        transition_tpe=transition_tpe,
                        parameter_uid=parameter_uid,
                        discrete_parameter_uids=self._discrete_event_parameter_uids,
                        continuous_parameter_uids=self._continuous_event_parameter_uids,
                    )

                    # The event routing must preserve the legacy discrete step
                    # path while still allowing the same symbolic parameter to
                    # host a continuous ramp. Using the transition profile as the
                    # primary routing decision keeps the historical step response
                    # compatible with the reference CSVs and fixes the broken ramp
                    # behavior without splitting model parameters into separate
                    # symbolic registrations.
                    if use_scheduled_mode:
                        if parameter_uid in self._discrete_event_parameter_uids:
                            event_list = scheduled_mode_events.setdefault(parameter_uid, list())
                            force_step_alignment: bool = bool(rms_evt.force_step_alignment)

                            # Only true discrete/mode parameters should use the
                            # scheduled latch path. Event-dict parameters such as
                            # ``Pl0`` historically followed the symbolic piecewise
                            # path even for step events, and the stored RMS CSV
                            # references were generated from that behavior.
                            event_list.append(
                                (
                                    float(rms_evt.time),
                                    float(rms_evt.value),
                                    force_step_alignment,
                                )
                            )
                        else:
                            if parameter_uid in collect_continuous_events:
                                collect_continuous_events[parameter_uid].append(rms_evt)
                            else:
                                pass
                    else:
                        if parameter_uid in collect_continuous_events:
                            collect_continuous_events[parameter_uid].append(rms_evt)
                        elif parameter_uid in self._discrete_event_parameter_uids:
                            schedule_ramp_on_retained_mode_as_step(
                                rms_evt, scheduled_mode_events.setdefault(parameter_uid, list()), self.logger)
                        else:
                            pass

        self._continuous_runtime_events = dict()

        for parameter_uid, event_list in collect_continuous_events.items():
            if len(event_list) == 0:
                pass
            else:

                sorted_events: List[RmsEvent] = sorted(event_list, key=_get_rms_event_time_sort_key)

                if len(sorted_events) == 1:
                    parameter_index: int | None = None
                    runtime_parameter: Var

                    # The single-event path keeps the historical symbolic RMS
                    # behavior so existing CSV references remain valid. Only true
                    # multi-event combinations are diverted to the procedural
                    # replay path introduced to avoid fragile nested expressions.
                    for runtime_parameter_index, runtime_parameter in enumerate(self._runtime_all_parameters_source):
                        if runtime_parameter.uid == parameter_uid:
                            parameter_index = runtime_parameter_index
                            break
                        else:
                            pass

                    if parameter_index is not None:
                        active_expr: Expr | Const = active_runtime_eqs[parameter_index]
                        active_runtime_eqs[parameter_index] = build_runtime_expression_from_single_rms_event(
                            time_var=self._glob_time,
                            base_expression=active_expr,
                            event_item=sorted_events[0],
                        )
                    else:
                        pass
                else:
                    self._continuous_runtime_events[parameter_uid] = sorted_events

        return active_runtime_eqs, scheduled_mode_events

    def def_event_params_fn(self, ev_param: Vec, t: float) -> Vec:
        """
        Evaluate runtime event parameter expressions while preserving mode latches.

        :param ev_param: Current runtime parameter vector.
        :param t: Simulation time.
        :return: Updated runtime parameter vector.
        """
        runtime_continuous_eqs: List[Expr | Const] = self._runtime_continuous_eqs
        runtime_mode_slice: slice = self._runtime_mode_slice

        if len(runtime_continuous_eqs) == 0 or self._event_params_fn is None:
            return ev_param
        else:
            pass

        mode_snapshot: Optional[Vec] = None
        if runtime_mode_slice.start != runtime_mode_slice.stop:
            mode_snapshot = ev_param[runtime_mode_slice].copy()
        else:
            pass

        # The symbolic event-parameter function still evaluates the baseline
        # runtime expressions. Continuous multi-event parameters are then replayed
        # procedurally below so arbitrary event combinations do not build fragile
        # nested symbolic piecewise trees.
        updated: Vec = self._event_params_fn(ev_param, t)

        if mode_snapshot is not None:
            updated[runtime_mode_slice] = mode_snapshot
        else:
            pass

        parameter_uid: int
        event_list: List[RmsEvent]
        for parameter_uid, event_list in self._continuous_runtime_events.items():
            runtime_idx: Optional[int] = self._uid2idx_event_params.get(parameter_uid, None)
            if runtime_idx is not None:
                base_value: float = float(updated[runtime_idx])
                updated[runtime_idx] = evaluate_rms_runtime_parameter_value_from_events(
                    base_value=base_value,
                    event_list=event_list,
                    t_curr=float(t),
                )
            else:
                pass

        return updated

    def _initialize_mode_event_state(self) -> None:
        self._mode_event_cursor = dict()

        for uid, event_list in self._scheduled_mode_events.items():
            event_list.sort(key=_get_mode_event_sort_key)
            self._mode_event_cursor[uid] = 0

    def _apply_scheduled_mode_events(self, t_curr: float, full_params: Vec) -> None:
        for uid, event_list in self._scheduled_mode_events.items():
            if uid in self._mode_event_cursor:
                event_idx: int = self._mode_event_cursor[uid]
            else:
                event_idx = 0
            n_events: int = len(event_list)

            while event_idx < n_events:
                event_time: float
                event_value: float
                # The alignment flag only matters to get_next_forced_event_time.
                event_time, event_value, _ = event_list[event_idx]

                # The integrators pass the accepted start of the step as the
                # scheduled time. An event latches at the accepted point t_e
                # itself: the step that ends at t_e keeps the pre-event value and
                # the step that starts at t_e uses the new one, as continuous
                # events do (``heaviside(0) = 0``). Latching only at accepted
                # points keeps a rejected trial step from consuming the event.
                if _is_rms_time_strictly_after_event(t_curr=event_time, event_time=t_curr):
                    break
                else:
                    pass

                runtime_idx: Optional[int] = self._uid2idx_event_params.get(uid, None)
                if runtime_idx is not None:
                    full_params[runtime_idx] = event_value
                else:
                    pass

                event_idx += 1

            self._mode_event_cursor[uid] = event_idx

    def evaluate_rhs(self, x: Vec, dx: Vec):
        """Return differential and algebraic equation values at ``(x, dx)``."""
        algebraic = self.rhs_algebraic(x, dx)
        state = self.rhs_state(x, dx) if self.get_states_number() else None
        return state, algebraic

    def evaluate_equations(self, x: Vec, dx: Vec) -> Vec:
        """Return raw differential and algebraic equations in solver row order."""
        state, algebraic = self.evaluate_rhs(x, dx)
        if state is None:
            return algebraic
        return np.r_[state, algebraic]

    def evaluate_jacobian_blocks(self, x: Vec, dx: Vec, h: float):
        """Return the equation Jacobian blocks at ``(x, dx)``."""
        if not self.get_states_number():
            return None, None, None, self.get_j22(x, dx, h)
        return (self.get_j11(x, dx, h), self.get_j12(x, dx, h),
                self.get_j21(x, dx, h), self.get_j22(x, dx, h))

    def evaluate_equation_jacobian(self, x: Vec, dx: Vec) -> Csc:
        """Return d(f,g)/d(x,y), holding derivative inputs fixed."""
        j11, j12, _, j21, j22, _ = self.evaluate_jacobian_partials(x, dx)
        if not self.get_states_number():
            return as_csc(j22)
        return csc_stack_2x2(as_csc(j11), as_csc(j12), as_csc(j21), as_csc(j22))

    def has_fixed_equation_jacobian_pattern(self) -> bool:
        """Whether each returned CSC object's structure is immutable.

        Implementations opting in must return a new matrix object when the
        pattern changes. Numerical data may be updated in place.
        """
        return False

    def evaluate_jacobian_partials(self, x: Vec, dx: Vec,
                                   derivative_base_indices: np.ndarray | None = None):
        """Return J11/J12/J13/J21/J22/J23 for first-order derivative inputs.

        Problems without derivative inputs need only one four-block evaluation.
        Vectorized problems with derivative inputs override this method.
        """
        if self.get_diff_var_number():
            raise NotImplementedError("Derivative-variable Jacobian partials are not available")
        j11, j12, j21, j22 = self.evaluate_jacobian_blocks(x, dx, 1.0)
        n_states = self.get_states_number()
        n_algebraic = j22.shape[0]
        return (j11, j12, csc_zeros(n_states, 0),
                j21, j22, csc_zeros(n_algebraic, 0))

    def supports_derivative_jacobian_partials(self) -> bool:
        """Whether this problem can separate first-order derivative inputs."""
        return False

    def get_jacobian(self, x: Vec, dx: Vec, h: float) -> Csc:
        """Return the implicit Newton matrix for the current candidate."""
        j11, j12, j21, j22 = self.evaluate_jacobian_blocks(x, dx, h)
        n_states = self.get_states_number()
        if n_states == 0:
            return as_csc(j22)
        if self._jacobian_assembler is None:
            self._jacobian_assembler = JacobianAssembler()
        return self._jacobian_assembler.assemble_jacobian_implicit(n_states, h, j11, j12, j21, j22)

    def evaluate_backward_euler_residual(self, x: Vec, dx: Vec, xn: Vec, h: float) -> Vec:
        """Return the implicit residual for a Backward Euler candidate."""
        f_state, f_algeb = self.evaluate_rhs(x, dx)
        n_states = self.get_states_number()
        if n_states == 0:
            return f_algeb
        return np.r_[x[:n_states] - xn[:n_states] - h * f_state, f_algeb]

    def update_with_current_parameters(self, t: float, x: Vec) -> None:
        """Update the model using the problem's current parameter values."""
        self.update(t, x, self._variable_parameters_values)

    def get_sparse_solver_backend_provider(self, sparse_solver: SparseSolver | None = None) -> SparseLinearSolverBackendProvider | None:
        """Read the problem's resolved selection without sharing numeric factors.

        :param sparse_solver: Optional requested enum; a changed request requires resolution.
        :return: Matching resolved provider, including its effective fallback, or None.
        """
        if sparse_solver is None or sparse_solver == self._requested_sparse_solver:
            return self._sparse_solver_backend_provider
        else:
            return None

    def set_sparse_solver_backend_provider(self, provider: SparseLinearSolverBackendProvider, sparse_solver: SparseSolver | None = None) -> None:
        """Bind an explicitly resolved provider before starting a numerical phase.

        :param provider: Available provider selected by the existing options policy.
        :param sparse_solver: Original requested enum; defaults to the effective provider.
        :return: None; provider state contains no phase factorization.
        """
        self._sparse_solver_backend_provider = provider
        self._requested_sparse_solver = provider.get_solver_type() if sparse_solver is None else sparse_solver

    def set_initialize_flag(self):
        self._is_initialized = True

    def is_initialized(self) -> bool:
        return self._is_initialized

    def resolve_manufacturer_native_boundary(self, t: float, x: Vec) -> None:
        """Complete an accepted RMS step when no manufacturer controller is present.

        :param t: Accepted solver time.
        :param x: Accepted state vector.
        :return: None.
        """
        pass

    def get_vars_info(self) -> Dict[ALL_DEV_TYPES, List[Var]]:
        raise NotImplementedError("get_device_vars_dict")

    def get_all_vars_number(self) -> int:
        return 0

    def get_diff_var_number(self) -> int:
        return 0

    def get_diff_var_orders(self) -> np.ndarray:
        """Return the time derivative order of each derivative input."""
        orders = []
        for derivative in self.get_diff_vars():
            order = 0
            while derivative.base_var is not None:
                derivative = derivative.base_var
                order += 1
            orders.append(order)
        return np.asarray(orders, dtype=np.intp)

    def get_diff_var_base_indices(self) -> np.ndarray:
        """Return the trial-variable column underlying each derivative input."""
        indices = []
        for derivative in self.get_diff_vars():
            while derivative.base_var is not None:
                derivative = derivative.base_var
            indices.append(self.uid2idx_vars[derivative.uid])
        return np.asarray(indices, dtype=np.intp)

    def get_algebraic_var_number(self) -> int:
        return 0

    def get_algebraic_vars(self) -> List:
        return list()

    def get_states_number(self) -> int:
        return 0

    def get_variable_parameter_number(self) -> int:
        return 0

    @property
    def variable_parameters_values(self) -> Vec:
        """Return the runtime variable parameters vector."""
        return self._variable_parameters_values

    def set_variable_parameters_values(self, values: Vec) -> None:
        """Overwrite the runtime variable parameters vector in place."""
        self._variable_parameters_values[:] = values

    @property
    def constant_params(self) -> Vec | None:
        """Return the constant parameters vector, or None if unused."""
        return self._constant_params

    @property
    def fmu_me_adapters(self) -> list:
        """Return the list of active FMU-ME adapters."""
        return self._fmu_me_adapters

    @property
    def fmu_cs_adapters(self) -> list:
        """Return the list of active FMU-CS adapters."""
        return self._fmu_cs_adapters

    def get_state_eqs(self) -> List:
        """Return the symbolic state equations list."""
        return list()

    def get_algebraic_eqs(self) -> List:
        """Return the symbolic algebraic equations list."""
        return list()

    def get_equilibrium_reference_update_indices(self) -> tuple[int, ...]:
        """Return equilibrium reference parameter indices to freeze during initialization."""
        return tuple()

    def compute_numerical_jacobian(self, x: Vec, dx: Vec, h: float) -> Csc:
        """Compute the numerical Jacobian at ``(x, dx)`` for step size ``h``."""
        return self._compute_numerical_jacobian(x, dx, h)

    def snapshot_mode_event_cursor(self) -> Dict[object, int]:
        """Return a shallow copy of the mode-event cursor dictionary."""
        return dict(self._mode_event_cursor)

    def restore_mode_event_cursor(self, cursor: Dict[object, int]) -> None:
        """Restore the mode-event cursor dictionary from a prior snapshot."""
        self._mode_event_cursor.clear()
        self._mode_event_cursor.update(cursor)

    def algebraic_vars(self) -> List:
        return list()

    def state_vars(self):
        return list()

    # def get_constant_parameters(self) -> Vec:
    #     raise NotImplementedError("get_constant_parameters")

    def get_x0(self) -> Vec:
        raise NotImplementedError("get_x0")

    # def compute_event_params(self, parameters: Vec, time_value: float) -> Vec:
    #     raise NotImplementedError("compute_event_params")

    def update_variable_params(self,
                               t: float,
                               x_snapshot: Vec | None = None,
                               scheduled_t: float | None = None) -> None:
        raise NotImplementedError("update_variable_params")

    def get_dx(self, x: Vec, xn: Vec, dx: Vec, h: float) -> Vec:
        raise NotImplementedError("derivative")

    def rhs_state(self, x: Vec, dx: Vec) -> Vec:
        raise NotImplementedError("rhs_state")

    def rhs_algebraic(self, values: Vec, diff_values: Vec) -> Vec:
        raise NotImplementedError("rhs_algebraic")

    def get_j11(self, x: Vec, dx: Vec, h: float):
        raise NotImplementedError("get_j11")

    def get_j12(self, x: Vec, dx: Vec, h: float):
        raise NotImplementedError("get_j12")

    def get_j21(self, x: Vec, dx: Vec, h: float):
        raise NotImplementedError("get_j21")

    def get_j22(self, x: Vec, dx: Vec, h: float):
        raise NotImplementedError("get_j22")

    def get_E_matrix(self, x:Vec, dx:Vec):
        raise NotImplementedError("get_E_matrix")

    def get_static_state_matrix(self, x: Vec, dx: Vec):
        raise NotImplementedError("get_static_state_matrix")

    def get_small_signal_reference_indices(self) -> tuple[int, int] | None:
        """
        Return the augmented-Jacobian row and column used to fix the angle gauge.

        Problems without an explicit electrical angle reference do not require
        a small-signal gauge constraint and return ``None``.

        :return: Reference row and column, or ``None`` when not applicable.
        """
        return None
    
    def get_dt_value(self):
        return NotImplementedError("get_dt_value")

    def get_generator_injection_data(self, i: int, elm: ALL_DEV_TYPES) -> complex:
        if elm.get_active_at(self.t_idx, scn_idx=self.scn_idx):
            # The power-flow worker already allocates the solved slack-bus
            # active and reactive power among its individual generators (and
            # batteries) in gen_p/gen_q.  Using the aggregate Sbus here would
            # assign the complete net bus injection to every generator on a
            # multi-generator slack bus and would also include any load or
            # shunt connected to that bus.
            return complex(
                self.power_flow_results.gen_p[i],
                self.power_flow_results.gen_q[i],
            ) / self.grid.Sbase
        else:
            return complex(0.0, 0.0)

    def get_battery_injection_data(self, i: int, elm: ALL_DEV_TYPES) -> complex:
        if elm.get_active_at(self.t_idx, scn_idx=self.scn_idx):
            return complex(self.power_flow_results.battery_p[i], self.power_flow_results.battery_q[i]) / self.grid.Sbase
        else:
            return complex(0.0, 0.0)

    def get_load_injection_data(self, elm: ALL_DEV_TYPES, bus_dict: Dict[Bus, int]) -> complex:
        if elm.get_active_at(self.t_idx, scn_idx=self.scn_idx):
            bus_index = bus_dict[elm.bus]
            Vm = abs(self.power_flow_results.voltage[bus_index])
            scale = 1000.0 if elm.use_kw else 1.0
            S0 = -elm.get_S_at(self.t_idx, scn_idx=self.scn_idx) / scale / self.grid.Sbase
            I0 = -elm.get_I_at(self.t_idx, scn_idx=self.scn_idx) / scale / self.grid.Sbase
            Y0 = -elm.get_Y_at(self.t_idx, scn_idx=self.scn_idx) / scale / self.grid.Sbase
            return S0 + np.conj(I0 + Y0 * Vm) * Vm
        else:
            return complex(0.0, 0.0)

    def get_external_grid_injection_data(self, elm: ALL_DEV_TYPES) -> complex:
        if elm.get_active_at(self.t_idx, scn_idx=self.scn_idx):
            scale = 1000.0 if elm.use_kw else 1.0
            return -elm.get_S_at(self.t_idx, scn_idx=self.scn_idx) / scale / self.grid.Sbase
        else:
            return complex(0.0, 0.0)

    def get_static_generator_injection_data(self, elm: StaticGenerator,
                                            bus_dict: Dict[Bus, int]) -> complex:
        if elm.get_active_at(self.t_idx, scn_idx=self.scn_idx):
            scale = 1000.0 if elm.use_kw else 1.0
            reference = elm.get_S_at(self.t_idx, scn_idx=self.scn_idx) / scale / self.grid.Sbase
            if elm.control_mode == StaticGeneratorControlMode.QVDroop and elm.droop > 0.0:
                voltage = self.power_flow_results.voltage[bus_dict[elm.bus]]
                return static_generator_droop_power(
                    reference=reference, voltage=voltage, snom=elm.Snom / scale,
                    droop=elm.droop, vset=elm.Vset, vmin=elm.Vset_min,
                    vmax=elm.Vset_max, sbase=self.grid.Sbase)
            return reference
        else:
            return complex(0.0, 0.0)

    def get_shunt_injection_data(self, elm: ALL_DEV_TYPES, bus_dict: Dict[Bus, int]) -> complex:
        if elm.get_active_at(self.t_idx, scn_idx=self.scn_idx):
            bus_index = bus_dict[elm.bus]
            Vbus = self.power_flow_results.voltage[bus_index]
            scale = 1000.0 if elm.use_kw else 1.0
            # The RMS problem stores power injected into the bus. A shunt
            # admittance consumes ``V * conj(Y * V)``, so its network injection
            # is the negative of that consumed complex power.
            return -Vbus * np.conj((elm.get_Y_at(self.t_idx, scn_idx=self.scn_idx) / scale / self.grid.Sbase) * Vbus)
        else:
            return complex(0.0, 0.0)

    def get_controllable_shunt_injection_data(self, elm: ALL_DEV_TYPES, bus_dict: Dict[Bus, int],
                                             shunt_index: int | None = None) -> complex:
        """Seed controlled shunts from their solved reactive-power allocation.

        :param elm: Shunt whose fixed conductance remains an API property.
        :param bus_dict: Physical bus indices in the solved circuit.
        :param shunt_index: Combined fixed/controlled shunt result index, when already known.
        :return: Injected complex power in system per unit.
        """
        injection: complex = self.get_shunt_injection_data(elm=elm, bus_dict=bus_dict)
        if elm.get_active_at(self.t_idx, scn_idx=self.scn_idx):
            if shunt_index is None:
                shunt_index = len(self.grid.shunts) + self.grid.controllable_shunts.index(elm)
            else:
                pass
            # Power-flow shunt_q uses consumption convention, whereas the RMS
            # network boundary uses positive injected reactive power.
            return complex(injection.real, -self.power_flow_results.shunt_q[shunt_index] / self.grid.Sbase)
        else:
            return injection

    def recover_continuous_shunt_operating_points(
            self, injection_init_data: Dict[str, complex], bus_dict: Dict[Bus, int]) -> None:
        """Recover missing continuous-shunt Q without changing power-flow results.

        :param injection_init_data: Per-device RMS operating points to update.
        :param bus_dict: Physical bus indices matching the solved voltages.
        :return: None.
        """
        # Only continuous voltage control lacks an explicit per-shunt output.
        # Fixed and droop devices retain their existing initialization paths.
        selected: bool = any(elm.get_active_at(self.t_idx, scn_idx=self.scn_idx) and elm.control_mode == ShuntControlMode.Continuous
                             and not elm.bus.is_slack for elm in self.grid.controllable_shunts)
        if selected:
            nc: NumericalCircuit = compile_numerical_circuit_at(
                circuit=self.grid, t_idx=self.t_idx, scn_idx=self.scn_idx, bus_dict=bus_dict, logger=Logger())
            # PF solves the contracted electrical nodes. Recover controller Q
            # on those same nodes before assigning it back to physical devices.
            nc.process_reducible_branches()
            indices: np.ndarray = np.flatnonzero(
                nc.shunt_data.active
                & (nc.shunt_data.control_mode_int == ShuntControlMode.Continuous.idx())
                & (nc.bus_data.bus_types[nc.shunt_data.bus_idx] != BusMode.Slack_tpe.value))
            voltage: np.ndarray = self.power_flow_results.voltage
            vm: Vec = np.abs(voltage)
            shunt_bus: np.ndarray = nc.shunt_data.bus_idx[indices]
            count: int = nc.generator_data.nelm
            # Reuse the compiled ZIP decomposition and existing controller laws
            # so other devices are removed from the solved bus residual once.
            qfixed: Vec = nc.bus_data.q_fixed - (nc.bus_data.ii_fixed + nc.bus_data.b_fixed * vm) * vm
            # Keep RMS recovery on the same merged nodes as the PF balance.
            qfixed = np.bincount(nc.get_reduction_bus_mapping(), weights=qfixed, minlength=nc.nbus)
            qfixed += (StaticGeneratorDroop(nc).delta_q_bus(voltage, include_generators=False)
                       + ShuntDroop(nc).delta_q_bus(voltage)) * nc.Sbase
            generator_q: Vec
            battery_q: Vec
            # Recover the actual solved balance, including beyond-limit points.
            # This allocation is initialization, not a second constrained PF.
            generator_q, battery_q = split_reactive_power_between_generators_and_batteries(
                Qbus=self.power_flow_results.Sbus.imag, Qfixed_bus=qfixed,
                gen_bus_idx=np.concatenate((nc.generator_data.bus_idx, shunt_bus)),
                Qmin_gen=np.concatenate((nc.generator_data.qmin, -nc.shunt_data.qmax[indices] * vm[shunt_bus] ** 2)),
                Qmax_gen=np.concatenate((nc.generator_data.qmax, -nc.shunt_data.qmin[indices] * vm[shunt_bus] ** 2)),
                gen_status=np.concatenate((nc.generator_data.active, np.ones(len(indices), dtype=bool))),
                control_mode_int_gen=np.concatenate((nc.generator_data.control_mode_int,
                    np.full(len(indices), GeneratorControlMode.V.idx(), dtype=int))),
                Q0_gen=np.concatenate((self.power_flow_results.gen_q, np.zeros(len(indices)))),
                Vset_gen=np.concatenate((nc.generator_data.v, nc.shunt_data.vset[indices])),
                k_droop_gen=np.concatenate((nc.generator_data.k_droop, np.zeros(len(indices)))),
                dead_band_gen=np.concatenate((nc.generator_data.dead_band, np.zeros(len(indices)))),
                batt_bus_idx=nc.battery_data.bus_idx, Qmin_batt=nc.battery_data.qmin,
                Qmax_batt=nc.battery_data.qmax, batt_status=nc.battery_data.active,
                control_mode_int_batt=nc.battery_data.control_mode_int,
                Q0_batt=self.power_flow_results.battery_q,
                v_ctrl_val_gen=GeneratorControlMode.V.idx(),
                qv_droop_val_gen=GeneratorControlMode.QVDroop.idx(), Vm=vm,
                enforce_q_limits=False, atol=1e-12)
            # Update only devices sharing an affected bus. Other buses retain
            # the worker's slack and generator allocation without reinterpretation.
            affected: np.ndarray = np.zeros(nc.nbus, dtype=bool)
            affected[shunt_bus] = True
            for i, elm in enumerate(self.grid.generators):
                if affected[nc.generator_data.bus_idx[i]] and elm.get_active_at(self.t_idx, scn_idx=self.scn_idx):
                    initial: complex = injection_init_data[elm.idtag]
                    injection_init_data[elm.idtag] = complex(initial.real, generator_q[i] / nc.Sbase)
                else:
                    pass
            for i, elm in enumerate(self.grid.batteries):
                if affected[nc.battery_data.bus_idx[i]] and elm.get_active_at(self.t_idx, scn_idx=self.scn_idx):
                    initial = injection_init_data[elm.idtag]
                    injection_init_data[elm.idtag] = complex(initial.real, battery_q[i] / nc.Sbase)
                else:
                    pass
            for offset, index in enumerate(indices):
                identity: str = str(nc.shunt_data.idtag[index])
                initial = injection_init_data[identity]
                # The residual adds to any initially stamped susceptance.
                base: complex = -voltage[shunt_bus[offset]] * np.conj(
                    nc.shunt_data.Y[index] / nc.Sbase * voltage[shunt_bus[offset]])
                injection_init_data[identity] = complex(
                    initial.real, base.imag + generator_q[count + offset] / nc.Sbase)
        else:
            pass

    def get_current_injection_data(self, elm: ALL_DEV_TYPES, bus_dict: Dict[Bus, int]) -> complex:
        if elm.get_active_at(self.t_idx, scn_idx=self.scn_idx):
            bus_index = bus_dict[elm.bus]
            Vbus = self.power_flow_results.voltage[bus_index]
            scale = 1000.0 if elm.use_kw else 1.0
            return -Vbus * np.conj(elm.get_I_at(self.t_idx, scn_idx=self.scn_idx) / scale / self.grid.Sbase)
        else:
            return complex(0.0, 0.0)

    def injection_takes_part(self, elm: INJECTION_DEVICE_TYPES) -> bool:
        """Whether an injection's RMS model takes part in the problem.

        An injection out of service at the problem's profile row (t_idx, scn_idx) may own controller states; its
        subsystem is omitted rather than initialized at zero. The row is the one the injection data reads, so a
        device takes part exactly when it injects. A load is kept even out of service: that exception stands in for
        "an event can connect it" until participation follows the events of the group.

        With the event-free exclusion enabled, an injection whose bus the AC snapshot left de-energised is omitted,
        even when in service (see get_deenergised_buses).

        :param elm: Injection device.
        :return: True when the problem assembles its model.
        """
        in_service: bool = bool(elm.get_active_at(self.t_idx, scn_idx=self.scn_idx)) or isinstance(elm, Load)
        return in_service and elm.bus not in self.get_deenergised_buses()

    def get_deenergised_buses(self) -> frozenset[Bus]:
        """Buses the supplied AC snapshot left de-energised, resolved once per problem.

        For opted-in, event-free power-balance runs, a zero voltage in the AC snapshot is treated as an absent
        operating point. The RMS problem leaves out its injection models and closes the bus with the isolated-bus
        boundary. With the opt-in disabled, no bus or model is excluded.
        On first use one warning reports the count and names of the excluded injections.
        A grid without de-energised buses yields an empty set and no warning, so its problem is unchanged.

        :return: Immutable set of de-energised buses of the problem's grid.
        """
        if self._deenergised_buses is None:
            # Install an empty set first: participation evaluated below is then the one without this exclusion,
            # which is exactly what identifies the injections the exclusion removes.
            self._deenergised_buses = frozenset()
            if self.options.exclude_ac_deenergised_buses:
                voltage: np.ndarray = np.asarray(self.power_flow_results.voltage)
                deenergised: frozenset[Bus] = frozenset(self.grid.buses[int(i)] for i in np.flatnonzero(voltage == 0.0))
            else:
                deenergised = frozenset()
            excluded_names: List[str] = list()
            if len(deenergised) > 0:
                for elm in self.grid.get_injection_devices_iter():
                    if elm.bus in deenergised and self.injection_takes_part(elm):
                        excluded_names.append(elm.name)
                    else:
                        pass
            else:
                pass
            self._deenergised_buses = deenergised

            # Report the exclusion once, as one aggregate entry, so a large grid does not flood the log.
            if len(excluded_names) > 0 and self.logger is not None:
                self.logger.add_warning(
                    "RMS excluded dynamic models of in-service devices on buses de-energised in the AC snapshot",
                    device=", ".join(excluded_names), value=len(excluded_names))
            else:
                pass
        else:
            pass
        return self._deenergised_buses

    def release_deenergised_bus_balances(self, active_power_balance_used: BoolVec,
                                         reactive_power_balance_used: BoolVec) -> None:
        """Hand every de-energised bus to the isolated-bus boundary instead of its nodal power balance.

        Once its injections are excluded, a de-energised bus may still receive balance terms from branches that
        reach it, typically an out-of-service transformer whose conduction status zeroes its flow. Those terms do
        not depend on the bus voltage, so its balance rows would leave the voltage pair structurally free and the
        initial Jacobian singular. Clearing the bus's used flags makes the nodal-balance loop of every problem close
        it with the fixed-voltage boundary it already applies to buses without connections; the branch models keep
        their own equations. A grid without de-energised buses is left untouched.

        :param active_power_balance_used: Per-bus flags marking an assembled active-power balance; updated in place.
        :param reactive_power_balance_used: Per-bus flags marking an assembled reactive-power balance; updated in
            place.
        """
        deenergised: frozenset[Bus] = self.get_deenergised_buses()
        if len(deenergised) > 0:
            # The flags are indexed like the grid buses, so the bus position selects the entries to clear.
            for i, bus in enumerate(self.grid.buses):
                if bus in deenergised:
                    active_power_balance_used[i] = False
                    reactive_power_balance_used[i] = False
                else:
                    pass
        else:
            pass

    def _seed_ideal_connector_flows(self, active_balances: ObjVec, reactive_balances: ObjVec) -> None:
        """Restore ideal-connector transfers without discarding recovered PF flows.

        Redundant RMS chords have zero transfer by construction. Retain the
        recovered PF transfers on the constraint forest, then apply only the
        corrections required by the restored original-bus power balances.

        :param active_balances: Original-bus active-power residual expressions.
        :param reactive_balances: Original-bus reactive-power residual expressions.
        :return: None.
        """
        bus_indices: Dict[str, int] = {bus.idtag: i for i, bus in enumerate(self.grid.buses)}
        adjacency: List[List[Tuple[int, int]]] = [[] for _ in self.grid.buses]
        edges: List[Tuple[int, int, Var, Var, Var, Var]] = []

        branch_index: int
        for branch_index, device in enumerate(self.grid.get_branches_iter(add_vsc=False, add_hvdc=False, add_switch=True)):
            if not device.get_active_at(self.t_idx, scn_idx=self.scn_idx):
                continue
            mapping = device.rms_model.external_mapping
            # The template publishes forest membership by typed reference; it
            # is distinct from conduction (u), which a redundant chord keeps at 1.
            topology_parameter: Var | None = mapping.get(VarPowerFlowReferenceType.topology_constraint_status, None)
            topology_status: float | None = None
            if topology_parameter is not None:
                for child in device.rms_model.get_all_blocks():
                    for parameter, value in child.event_dict.items():
                        if parameter.uid == topology_parameter.uid and isinstance(value, Const):
                            topology_status = float(value.value)
                        else:
                            pass
            else:
                pass
            pf = mapping.get(VarPowerFlowReferenceType.Pf)
            pt = mapping.get(VarPowerFlowReferenceType.Pt)
            qf = mapping.get(VarPowerFlowReferenceType.Qf)
            qt = mapping.get(VarPowerFlowReferenceType.Qt)
            if pf is None or pt is None or qf is None or qt is None:
                continue
            if topology_status in (0.0, 1.0):
                # PF may already have recovered this transfer. Restore its
                # lossless pair before calculating corrections; a redundant
                # chord instead has zero flow in the chosen RMS forest.
                recovered_power: complex = complex(self.Sf[branch_index]) if topology_status == 1.0 else 0.0j
                self.init_guess[pf.uid] = recovered_power.real
                self.init_guess[pt.uid] = -recovered_power.real
                self.init_guess[qf.uid] = recovered_power.imag
                self.init_guess[qt.uid] = -recovered_power.imag
            else:
                pass
            if topology_status != 1.0:
                continue
            from_index = bus_indices[device.bus_from.idtag]
            to_index = bus_indices[device.bus_to.idtag]
            edge_index = len(edges)
            edges.append((from_index, to_index, pf, pt, qf, qt))
            adjacency[from_index].append((to_index, edge_index))
            adjacency[to_index].append((from_index, edge_index))

        if not edges:
            return

        values: Dict[int, float] = {
            uid: float(value)
            for uid, value in self.init_guess.items()
            if value is not None and not isinstance(value, complex)
        }
        residual_p = np.zeros(len(self.grid.buses))
        residual_q = np.zeros(len(self.grid.buses))
        for bus_index, neighbors in enumerate(adjacency):
            if not neighbors:
                continue
            for balance, residual in ((active_balances, residual_p), (reactive_balances, residual_q)):
                equation = balance[bus_index]
                if isinstance(equation, (Expr, Var)):
                    bindings = {variable.uid: values.get(variable.uid, 0.0)
                                for variable in equation.get_vars()}
                    residual[bus_index] = float(equation.eval_uid(bindings))

        visited: Set[int] = set()
        for root in range(len(self.grid.buses)):
            if root in visited or not adjacency[root]:
                continue
            visited.add(root)
            parent: Dict[int, Tuple[int, int]] = dict()
            order: List[int] = [root]
            order_idx: int = 0
            while order_idx < len(order):
                bus_index = order[order_idx]
                order_idx += 1
                for neighbor, edge_index in adjacency[bus_index]:
                    if neighbor in visited:
                        continue
                    visited.add(neighbor)
                    parent[neighbor] = (bus_index, edge_index)
                    order.append(neighbor)
            for bus_index in reversed(order[1:]):
                parent_index, edge_index = parent[bus_index]
                from_index, _, pf, pt, qf, qt = edges[edge_index]
                orientation = 1.0 if bus_index == from_index else -1.0
                active_flow = values.get(pf.uid, 0.0) + orientation * residual_p[bus_index]
                reactive_flow = values.get(qf.uid, 0.0) + orientation * residual_q[bus_index]
                self.init_guess[pf.uid] = active_flow
                self.init_guess[pt.uid] = -active_flow
                self.init_guess[qf.uid] = reactive_flow
                self.init_guess[qt.uid] = -reactive_flow
                residual_p[parent_index] += residual_p[bus_index]
                residual_q[parent_index] += residual_q[bus_index]

    def get_injection_init_data(self, bus_dict: Dict[Bus, int]) -> Dict[str, complex]:
        injection_init_data: Dict[str, complex] = dict()

        for i, elm in enumerate(self.grid.get_generators()):
            Sdev = self.get_generator_injection_data(i=i, elm=elm)
            injection_init_data[elm.idtag] = Sdev

        for i, elm in enumerate(self.grid.get_batteries()):
            Sdev = self.get_battery_injection_data(i=i, elm=elm)
            injection_init_data[elm.idtag] = Sdev

        for elm in self.grid.get_loads():
            Sdev = self.get_load_injection_data(elm=elm, bus_dict=bus_dict)
            injection_init_data[elm.idtag] = Sdev

        for elm in self.grid.get_external_grids():
            Sdev = self.get_external_grid_injection_data(elm=elm)
            injection_init_data[elm.idtag] = Sdev

        for elm in self.grid.get_static_generators():
            Sdev = self.get_static_generator_injection_data(elm=elm, bus_dict=bus_dict)
            injection_init_data[elm.idtag] = Sdev

        for elm in self.grid.get_shunts():
            Sdev = self.get_shunt_injection_data(elm=elm, bus_dict=bus_dict)
            injection_init_data[elm.idtag] = Sdev

        for index, elm in enumerate(self.grid.get_controllable_shunts()):
            Sdev = self.get_controllable_shunt_injection_data(
                elm=elm, bus_dict=bus_dict, shunt_index=len(self.grid.shunts) + index)
            injection_init_data[elm.idtag] = Sdev

        for elm in self.grid.get_current_injections():
            Sdev = self.get_current_injection_data(elm=elm, bus_dict=bus_dict)
            injection_init_data[elm.idtag] = Sdev

        # TODO: Report solved continuous controllable-shunt Q in power-flow
        # shunt_q; then initialize directly instead of recovering this residual.
        self.recover_continuous_shunt_operating_points(injection_init_data, bus_dict)
        return injection_init_data

    def report_progress(self, val: float) -> None:
        """
        Emit one absolute RMS progress update.

        :param val: Progress value in percent.
        :type val: float
        :return: None
        :rtype: None
        """
        if self.progress_signal is not None:
            self.progress_signal.emit(val)
        else:
            pass

    def report_progress2(self, current: int, total: int) -> None:
        """
        Emit one RMS progress update from a zero-based iteration index.

        :param current: Zero-based iteration index.
        :type current: int
        :param total: Total number of iterations.
        :type total: int
        :return: None
        :rtype: None
        """
        if self.progress_signal is not None:
            val: float = ((current + 1) / total) * 100
            self.progress_signal.emit(val)
        else:
            pass

    def report_text(self, text: str) -> None:
        """
        Emit a textual update describing the current RMS simulation stage.

        :param text: Human-readable progress message.
        :type text: str
        :return: None
        :rtype: None
        """
        if self.progress_text is not None:
            self.progress_text.emit(text)
        else:
            pass
