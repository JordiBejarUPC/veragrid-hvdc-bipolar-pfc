# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""SDDP driver with persistent native HiGHS stage models.

The production OPF formulation builds each template once, preserving the exact
VeraGrid model.  Subsequent SDDP state and cut solves bypass PuLP and update the
native HiGHS model in place.
"""
from __future__ import annotations

import datetime
from typing import Dict, List, Tuple, Union

import highspy
import numpy as np
import numpy.typing as npt
import pulp

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Simulations.Clustering.clustering_results import ClusteringResults
from VeraGridEngine.Simulations.driver_template import TimeSeriesDriverTemplate
from VeraGridEngine.Simulations.OPF.Formulations.linear_opf_ts import OpfVars, get_time_increment_seconds, run_linear_opf_ts
from VeraGridEngine.Simulations.Sddp.sddp_cut import (
    SddpCut, compute_cvar_weights, create_terminal_salvage_cut, evaluate_fcf_cuts, prune_dominated_cuts,
)
from VeraGridEngine.Simulations.Sddp.sddp_options import SddpOptions
from VeraGridEngine.Simulations.Sddp.sddp_results import SddpResults
from VeraGridEngine.Utils.MIP.pulp_interface import PulpLpModel
from VeraGridEngine.basic_structures import IntVec, Vec, Mat, get_time_groups
from VeraGridEngine.enumerations import EngineType, MIPFramework, MIPSolvers, OpfDispatchMode, SimulationTypes, TimeGrouping


def build_stage_slices(
    grid: MultiCircuit,
    time_indices: IntVec,
    grouping: TimeGrouping,
    stage_length: int = 0,
) -> Tuple[List[IntVec], List[IntVec]]:
    """
    Partition the modeled time indices into contiguous SDDP stage slices.

    When ``stage_length > 0``, the horizon is partitioned into contiguous blocks of
    ``stage_length`` steps. Otherwise, when ``grouping == TimeGrouping.NoGrouping``, each
    individual time step becomes its own stage; for ``Daily``, ``Weekly``, ``Monthly``,
    or ``Hourly``, stages follow calendar boundaries via ``get_time_groups``.

    :param grid: MultiCircuit instance holding ``time_profile``.
    :param time_indices: Modeled global time indices.
    :param grouping: Selected TimeGrouping granularity.
    :param stage_length: Optional fixed number of time steps per stage (>0 overrides grouping).
    :return: Tuple ``(stage_global_time_indices, stage_local_result_indices)``.
    """
    nt: int = len(time_indices)
    stage_global_list: List[IntVec] = list()
    stage_result_list: List[IntVec] = list()

    if nt == 0:
        return stage_global_list, stage_result_list
    else:
        pass

    if stage_length > 0:
        start_idx: int = 0
        while start_idx < nt:
            end_idx: int = min(nt, start_idx + stage_length)
            res_chunk: IntVec = np.arange(start_idx, end_idx, dtype=int)
            stage_result_list.append(res_chunk)
            stage_global_list.append(time_indices[res_chunk])
            start_idx = end_idx
        return stage_global_list, stage_result_list
    elif grouping == TimeGrouping.NoGrouping:
        idx: int
        for idx in range(nt):
            stage_result_list.append(np.array([idx], dtype=int))
            stage_global_list.append(np.array([int(time_indices[idx])], dtype=int))
        return stage_global_list, stage_result_list
    else:
        groups: List[int] = get_time_groups(
            t_array=grid.time_profile[time_indices],
            grouping=grouping,
        )
        n_bounds: int = len(groups)
        if n_bounds <= 1:
            res_idx: IntVec = np.arange(0, nt, dtype=int)
            stage_result_list.append(res_idx)
            stage_global_list.append(time_indices[res_idx])
            return stage_global_list, stage_result_list
        else:
            g_idx: int
            for g_idx in range(1, n_bounds):
                start_: int = int(groups[g_idx - 1])
                end_: int = int(groups[g_idx])
                if g_idx == n_bounds - 1:
                    res_slice: IntVec = np.arange(start_, end_ + 1, dtype=int)
                else:
                    res_slice = np.arange(start_, end_, dtype=int)

                if len(res_slice) > 0:
                    stage_result_list.append(res_slice)
                    stage_global_list.append(time_indices[res_slice])
                else:
                    pass
            return stage_global_list, stage_result_list


def get_initial_storage_states(grid: MultiCircuit) -> Tuple[Vec, Vec]:
    """
    Extract the initial battery stored energies (in MWh) and initial reservoir fluid levels (in m3)
    from the circuit devices.

    :param grid: MultiCircuit instance.
    :return: Tuple ``(energy_0_mwh, fluid_level_0_m3)``.
    """
    n_batt: int = grid.get_batteries_number()
    n_fluid: int = grid.get_fluid_nodes_number()

    energy_0: Vec = np.zeros(n_batt, dtype=float)
    b_idx: int
    for b_idx in range(n_batt):
        batt = grid.batteries[b_idx]
        energy_0[b_idx] = float(batt.soc_0) * float(batt.Enom)

    fluid_0: Vec = np.zeros(n_fluid, dtype=float)
    f_idx: int
    for f_idx in range(n_fluid):
        fnode = grid.fluid_nodes[f_idx]
        fluid_0[f_idx] = 1e6 * float(fnode.initial_level)

    return energy_0, fluid_0


def get_storage_bounds(grid: MultiCircuit) -> Tuple[Vec, Vec, Vec, Vec]:
    """
    Extract deliverable minimum and maximum storage bounds for all batteries (in MWh)
    and all fluid nodes (in m3).

    :param grid: MultiCircuit instance.
    :return: Tuple ``(batt_min_mwh, batt_max_mwh, fluid_min_m3, fluid_max_m3)``.
    """
    n_batt: int = grid.get_batteries_number()
    n_fluid: int = grid.get_fluid_nodes_number()

    batt_min: Vec = np.zeros(n_batt, dtype=float)
    batt_max: Vec = np.zeros(n_batt, dtype=float)
    b_idx: int
    for b_idx in range(n_batt):
        batt = grid.batteries[b_idx]
        enom: float = float(batt.Enom)
        batt_min[b_idx] = float(batt.min_soc) * enom
        batt_max[b_idx] = float(batt.max_soc) * enom

    fluid_min: Vec = np.zeros(n_fluid, dtype=float)
    fluid_max: Vec = np.zeros(n_fluid, dtype=float)
    f_idx: int
    for f_idx in range(n_fluid):
        fnode = grid.fluid_nodes[f_idx]
        min_lvl_m3: float = 1e6 * float(fnode.min_level)
        max_lvl_m3: float = 1e6 * float(fnode.max_level)
        fluid_min[f_idx] = max(min_lvl_m3, float(fnode.min_soc) * max_lvl_m3)
        fluid_max[f_idx] = min(max_lvl_m3, float(fnode.max_soc) * max_lvl_m3)

    return batt_min, batt_max, fluid_min, fluid_max


def build_scenario_transition_matrix(grid: MultiCircuit) -> Mat | None:
    """Build and validate the stage transition matrix from circuit devices.

    :param grid: Circuit containing ordered scenarios and their transition associations.
    :return: Transition matrix, or None for independent scenarios.
    """
    scenarios = grid.get_scenarios()
    if not any(len(scenario.transition_probabilities) for scenario in scenarios):
        return None
    else:
        scenario_indices: Dict[str, int] = {scenario.idtag: index for index, scenario in enumerate(scenarios)}
        matrix: Mat = np.zeros((len(scenarios), len(scenarios)), dtype=float)
        for from_idx, scenario in enumerate(scenarios):
            for association in scenario.transition_probabilities:
                if association.api_object is None:
                    raise ValueError("Scenario transition has no destination")
                else:
                    to_idx: int | None = scenario_indices.get(association.api_object.idtag, None)
                    if to_idx is None:
                        raise ValueError("Scenario transition references a scenario outside the circuit")
                    elif not np.isfinite(association.value) or not 0.0 <= association.value <= 1.0:
                        raise ValueError("Scenario transition probability must be between 0 and 1")
                    else:
                        matrix[from_idx, to_idx] = association.value
        if not np.allclose(matrix.sum(axis=1), 1.0, rtol=0.0, atol=1e-8):
            raise ValueError("Scenario transition probabilities must sum to 1 for each scenario")
        else:
            return matrix


def get_normalized_transition_matrix(
    transition_matrix: Union[Mat, None],
    base_probs: Vec,
) -> Tuple[bool, Mat]:
    """
    Validate and row-normalize an optional Markov scenario transition matrix.
    If ``transition_matrix`` is ``None`` or does not match ``(n_scn, n_scn)``,
    returns ``(False, P_iid)`` where every row of ``P_iid`` equals ``base_probs``.

    :param transition_matrix: Optional ``(n_scn, n_scn)`` matrix where row ``w`` gives ``P(w_next | w)``.
    :param base_probs: Normalized 1D scenario probability vector of shape ``(n_scn,)``.
    :return: Tuple ``(use_markov, normalized_matrix)``.
    """
    n_scn: int = int(base_probs.size)
    p_iid: Mat = np.tile(base_probs, (n_scn, 1))
    if transition_matrix is None:
        return False, p_iid
    else:
        mat: Mat = np.asarray(transition_matrix, dtype=float)
        if mat.ndim != 2 or mat.shape[0] != n_scn or mat.shape[1] != n_scn:
            return False, p_iid
        else:
            norm_mat: Mat = np.zeros((n_scn, n_scn), dtype=float)
            row_i: int
            for row_i in range(n_scn):
                row_vec: Vec = np.maximum(0.0, mat[row_i, :])
                row_sum: float = float(np.sum(row_vec))
                if row_sum <= 0.0:
                    norm_mat[row_i, :] = base_probs
                else:
                    norm_mat[row_i, :] = row_vec / row_sum
            return True, norm_mat


def get_normalized_scenario_probabilities(grid: MultiCircuit) -> Vec:
    """
    Extract and normalize the scenario probability vector from ``grid.scenarios``.

    :param grid: MultiCircuit instance.
    :return: Normalized 1D numpy array of scenario probabilities summing to 1.0.
    """
    n_scn: int = len(grid.scenarios)
    if n_scn <= 0:
        return np.ones(1, dtype=float)
    else:
        probs: Vec = np.zeros(n_scn, dtype=float)
        i: int
        for i in range(n_scn):
            probs[i] = float(grid.scenarios[i].probability)
        total_p: float = float(np.sum(probs))
        if total_p <= 0.0:
            return np.ones(n_scn, dtype=float) / float(n_scn)
        else:
            return probs / total_p


def get_stage_initial_remaining_factors(
    grid: MultiCircuit,
    first_global_t_idx: int,
    scn_idx: int,
) -> Vec:
    """
    Compute the stored-fluid retention factor ``(1 - loss_factor) ** (dt_hours)`` at the first
    time step of a stage for every fluid node. This factor scales the water-balance dual at
    ``local_t = 0`` to obtain the exact derivative with respect to incoming ``fluid_level_0``.

    :param grid: MultiCircuit instance.
    :param first_global_t_idx: Global time index of the first step in the stage.
    :param scn_idx: Scenario index.
    :return: Vector of retention factors of shape ``(n_fluid_node,)``.
    """
    n_fluid: int = grid.get_fluid_nodes_number()
    factors: Vec = np.ones(n_fluid, dtype=float)
    if n_fluid == 0 or grid.time_profile is None:
        return factors
    else:
        dt_sec: float = get_time_increment_seconds(
            time_array=grid.time_profile,
            idx=first_global_t_idx,
        )
        dt_hours: float = dt_sec / 3600.0
        m: int
        for m in range(n_fluid):
            loss_factor: float = float(
                grid.fluid_nodes[m].get_loss_factor_at(first_global_t_idx, scn_idx)
            )
            factors[m] = max(0.0, 1.0 - loss_factor) ** dt_hours
        return factors


class CachedHighsStage:
    """Own one stage/scenario native HiGHS model and its mutable SDDP rows."""

    __slots__ = (
        "_grid",
        "_stage_time_indices",
        "_scenario_index",
        "_pulp_model",
        "_symbolic_vars",
        "_native_model",
        "_result_reader",
        "_fluid_initial_reference",
        "_fluid_base_rhs",
        "_fluid_volume_scale_m3",
        "_fluid_remaining_factors",
        "_battery_row_indices",
        "_fluid_row_indices",
        "_battery_terminal_columns",
        "_fluid_terminal_columns",
        "_theta_column",
        "_applied_cuts",
    )

    def __init__(
        self,
        grid: MultiCircuit,
        stage_time_indices: IntVec,
        scenario_index: int,
        pulp_model: PulpLpModel,
        symbolic_vars: OpfVars,
        fluid_reference: Vec,
        applied_cuts: List[SddpCut],
        fluid_volume_scale_m3: float,
    ) -> None:
        """Capture one solved PuLP template and its native HiGHS representation.

        :param grid: Circuit that owns all static result-conversion data.
        :param stage_time_indices: Global time indices of this stage.
        :param scenario_index: Scenario column represented by this model.
        :param pulp_model: Solved PuLP model that owns the native HiGHS model.
        :param symbolic_vars: Symbolic OPF variables and constraints from the template.
        :param fluid_reference: Incoming fluid level used when building the template.
        :param applied_cuts: FCF cut rows already embedded in the initial template.
        :param fluid_volume_scale_m3: Physical m3 represented by one formulation state unit.
        :return: None.
        """
        self._grid: MultiCircuit = grid
        self._stage_time_indices: IntVec = np.array(stage_time_indices, dtype=int, copy=True)
        self._scenario_index: int = scenario_index
        self._pulp_model: PulpLpModel = pulp_model
        self._symbolic_vars: OpfVars = symbolic_vars
        self._native_model: highspy.Highs = pulp_model.model.solverModel
        self._result_reader: pulp.HiGHS = pulp.HiGHS(mip=False, msg=False)
        self._fluid_initial_reference: Vec = np.array(fluid_reference, dtype=float, copy=True)
        self._fluid_volume_scale_m3: float = fluid_volume_scale_m3

        first_global_time: int = int(self._stage_time_indices[0])
        self._fluid_remaining_factors: Vec = get_stage_initial_remaining_factors(
            grid=grid,
            first_global_t_idx=first_global_time,
            scn_idx=scenario_index,
        )
        self._battery_row_indices: IntVec = self._get_battery_row_indices()
        self._fluid_row_indices: IntVec = self._get_fluid_row_indices()
        self._fluid_base_rhs: Vec = self._get_fluid_base_rhs()
        self._battery_terminal_columns: IntVec = self._get_terminal_columns(
            values=symbolic_vars.batt_vars.e,
        )
        self._fluid_terminal_columns: IntVec = self._get_terminal_columns(
            values=symbolic_vars.fluid_node_vars.current_level,
        )
        self._theta_column: int = self._get_theta_column()
        self._applied_cuts: List[SddpCut] = list(applied_cuts)

    def _get_battery_row_indices(self) -> IntVec:
        """Return native equality-row indices for the incoming battery state.

        :return: One row index per battery, or an empty vector when no battery exists.
        """
        count: int = self._symbolic_vars.nb
        indices: IntVec = np.zeros(count, dtype=int)
        battery_index: int
        for battery_index in range(count):
            constraint = self._symbolic_vars.batt_vars.energy_balance[0, battery_index]
            indices[battery_index] = int(constraint.id)
        return indices

    def _get_fluid_row_indices(self) -> IntVec:
        """Return native equality-row indices for the incoming reservoir state.

        :return: One row index per fluid node, or an empty vector when none exists.
        """
        count: int = self._symbolic_vars.n_fluid_node
        indices: IntVec = np.zeros(count, dtype=int)
        fluid_index: int
        for fluid_index in range(count):
            constraint = self._symbolic_vars.fluid_node_vars.water_balance[0, fluid_index]
            indices[fluid_index] = int(constraint.id)
        return indices

    def _get_fluid_base_rhs(self) -> Vec:
        """Capture immutable reservoir-balance RHS values from the template model.

        :return: Equality right-hand side per fluid node at the template state.
        """
        count: int = self._fluid_row_indices.size
        rhs_values: Vec = np.zeros(count, dtype=float)
        fluid_index: int
        for fluid_index in range(count):
            row_index: int = int(self._fluid_row_indices[fluid_index])
            status, lower, upper, _ = self._native_model.getRow(row_index)
            if status == highspy.HighsStatus.kOk and np.isclose(lower, upper):
                rhs_values[fluid_index] = float(lower)
            else:
                raise RuntimeError("Cached HiGHS stage found a non-equality fluid-state row.")
        return rhs_values

    def _get_terminal_columns(self, values: np.ndarray) -> IntVec:
        """Map terminal storage variables to native HiGHS column indices.

        :param values: Symbolic storage-variable matrix with time as its first axis.
        :return: Native column index per terminal storage state.
        """
        exported_variables: List[pulp.LpVariable] = self._pulp_model.model.exported_variables()
        id_to_column: Dict[int, int] = dict()
        column_index: int
        variable: pulp.LpVariable
        for column_index, variable in enumerate(exported_variables):
            id_to_column[variable.id] = column_index

        count: int = int(values.shape[1])
        columns: IntVec = np.full(count, -1, dtype=int)
        terminal_time: int = int(values.shape[0] - 1)
        storage_index: int
        for storage_index in range(count):
            variable_object = values[terminal_time, storage_index]
            if isinstance(variable_object, pulp.LpVariable):
                mapped_column: Union[int, None] = id_to_column.get(variable_object.id, None)
                if mapped_column is None:
                    raise RuntimeError("Cached HiGHS stage could not map a storage variable column.")
                else:
                    columns[storage_index] = mapped_column
            else:
                pass
        return columns

    def _get_theta_column(self) -> int:
        """Return the native FCF epigraph column, or -1 before cuts exist.

        :return: Native theta column index or -1 when this template has no FCF variable.
        """
        theta = self._symbolic_vars.future_cost_var
        theta_column: int = -1
        if isinstance(theta, pulp.LpVariable):
            exported_variables: List[pulp.LpVariable] = self._pulp_model.model.exported_variables()
            column_index: int
            variable: pulp.LpVariable
            for column_index, variable in enumerate(exported_variables):
                if variable.id == theta.id:
                    theta_column = column_index
                    break
                else:
                    pass
        else:
            pass
        return theta_column

    def has_same_cut_prefix(self, cuts: List[SddpCut]) -> bool:
        """Check whether the current cut list only appends to this model's rows.

        :param cuts: Active SDDP cut family requested for the next solve.
        :return: True when native rows can be retained and only new rows are needed.
        """
        same_prefix: bool = len(cuts) >= len(self._applied_cuts)
        cut_index: int
        if same_prefix:
            for cut_index in range(len(self._applied_cuts)):
                if cuts[cut_index] is self._applied_cuts[cut_index]:
                    pass
                else:
                    same_prefix = False
                    break
        else:
            pass
        return same_prefix

    def has_theta_variable(self) -> bool:
        """Report whether this template contains the FCF epigraph variable.

        :return: True when the native model can accept appended FCF cut rows.
        """
        return self._theta_column >= 0

    def update_state(self, energy_0: Vec, fluid_level_0: Vec) -> None:
        """Update the incoming-storage equality rows without rebuilding the LP.

        :param energy_0: Current incoming battery energy in MWh.
        :param fluid_level_0: Current incoming reservoir volume in m3.
        :return: None.
        """
        sbase: float = float(self._grid.Sbase)
        battery_index: int
        for battery_index in range(self._battery_row_indices.size):
            rhs: float = float(energy_0[battery_index]) / sbase
            row_index: int = int(self._battery_row_indices[battery_index])
            self._native_model.changeRowBounds(row_index, rhs, rhs)

        fluid_index: int
        for fluid_index in range(self._fluid_row_indices.size):
            row_index = int(self._fluid_row_indices[fluid_index])
            reference_delta: float = float(
                fluid_level_0[fluid_index] - self._fluid_initial_reference[fluid_index]
            )
            rhs = float(
                self._fluid_base_rhs[fluid_index]
                + self._fluid_remaining_factors[fluid_index]
                * reference_delta / self._fluid_volume_scale_m3
            )
            self._native_model.changeRowBounds(row_index, rhs, rhs)


    def append_cuts(self, cuts: List[SddpCut]) -> None:
        """Append new FCF rows to the persistent native model.

        :param cuts: Active cut family whose prefix already exists in the native model.
        :return: None.
        """
        if self._theta_column < 0 < len(cuts):
            raise RuntimeError("Cached HiGHS stage needs a rebuild before its first FCF cut.")
        else:
            pass

        cut_index: int
        for cut_index in range(len(self._applied_cuts), len(cuts)):
            cut: SddpCut = cuts[cut_index]
            indices: List[int] = [self._theta_column]
            coefficients: List[float] = [1.0]
            if cut.lp_pi_battery_pu.size == self._battery_terminal_columns.size:
                battery_index: int
                for battery_index in range(self._battery_terminal_columns.size):
                    column: int = int(self._battery_terminal_columns[battery_index])
                    slope: float = float(cut.lp_pi_battery_pu[battery_index])
                    if column >= 0 and slope != 0.0:
                        indices.append(column)
                        coefficients.append(-slope)
                    else:
                        pass
            else:
                pass

            if cut.lp_pi_fluid.size == self._fluid_terminal_columns.size:
                fluid_index: int
                for fluid_index in range(self._fluid_terminal_columns.size):
                    column = int(self._fluid_terminal_columns[fluid_index])
                    # Stored cuts use public currency/m3; this native column uses
                    # the canonical formulation state unit (hm3 when scaled).
                    slope = float(cut.lp_pi_fluid[fluid_index]) * self._fluid_volume_scale_m3
                    if column >= 0 and slope != 0.0:
                        indices.append(column)
                        coefficients.append(-slope)
                    else:
                        pass
            else:
                pass

            self._native_model.addRow(
                float(cut.lp_intercept),
                highspy.kHighsInf,
                len(indices),
                np.asarray(indices, dtype=np.int32),
                np.asarray(coefficients, dtype=np.float64),
            )
            self._applied_cuts.append(cut)

    def solve(self) -> OpfVars:
        """Solve the persistent model and convert its native values into OPF results.

        :return: Fully populated OPF variables for compatibility with the SDDP driver.
        """
        self._native_model.run()
        status = self._native_model.getModelStatus()
        self._symbolic_vars.acceptable_solution = status == highspy.HighsModelStatus.kOptimal
        self._symbolic_vars.fobj_value = float(self._native_model.getObjectiveValue())
        self._result_reader.findSolutionValues(self._pulp_model.model)

        values: OpfVars = self._symbolic_vars.get_values(
            Sbase=float(self._grid.Sbase),
            model=self._pulp_model,
            gen_emissions_rates_matrix=self._grid.get_gen_emission_rates_sparse_matrix(),
            gen_fuel_rates_matrix=self._grid.get_gen_fuel_rates_sparse_matrix(),
            gen_tech_shares_matrix=self._grid.get_gen_technology_connectivity_matrix(),
            batt_tech_shares_matrix=self._grid.get_batt_technology_connectivity_matrix(),
            fluid_volume_scale_m3=self._fluid_volume_scale_m3,
        )
        return values

class SddpDriver(TimeSeriesDriverTemplate):
    """SDDP driver that reuses native HiGHS stage LPs across solves."""

    __slots__ = ("options", "results", "_cached_stages", "_fluid_volume_scale_m3")

    name = "Stochastic Dual Dynamic Programming"
    tpe = SimulationTypes.SDDP_run

    def __init__(
        self,
        grid: MultiCircuit,
        options: SddpOptions,
        time_indices: Union[IntVec, None] = None,
        fluid_volume_scale_m3: float = 1.0,
        clustering_results: Union[ClusteringResults, None] = None,
        engine: EngineType = EngineType.VeraGrid,
    ) -> None:
        """Initialize the cached-HiGHS SDDP driver.

        :param grid: Study circuit.
        :param options: SDDP options using the required PuLP/HiGHS solver configuration.
        :param time_indices: Optional modeled time-index subset.
        :param fluid_volume_scale_m3: Physical m3 represented by one formulation state unit.
        :param clustering_results: Optional clustering results.
        :param engine: Calculation engine.
        :return: None.
        """
        if options.mip_framework == MIPFramework.PuLP and options.mip_solver == MIPSolvers.HIGHS:
            pass
        else:
            raise ValueError("SDDP requires the PuLP/HiGHS solver configuration.")
        losses_disabled: bool = options.opf_options.add_losses_approximation
        if losses_disabled:
            options.opf_options.add_losses_approximation = False
        else:
            pass
        discrete_dispatch: bool = (options.dispatch_mode == OpfDispatchMode.UnitCommitment or
                                   options.dispatch_mode == OpfDispatchMode.GenerationExpansionPlanning or
                                   options.opf_options.dispatch_mode == OpfDispatchMode.UnitCommitment or
                                   options.opf_options.dispatch_mode == OpfDispatchMode.GenerationExpansionPlanning)
        if discrete_dispatch:
            options.dispatch_mode = OpfDispatchMode.Normal
            options.opf_options.dispatch_mode = OpfDispatchMode.Normal
        else:
            pass
        up_down_disabled: bool = options.opf_options.consider_time_up_down
        if up_down_disabled:
            options.opf_options.consider_time_up_down = False
        else:
            pass
        TimeSeriesDriverTemplate.__init__(
            self,
            grid=grid,
            time_indices=(
                time_indices if time_indices is not None else grid.get_all_time_indices()
            ),
            clustering_results=clustering_results,
            engine=engine,
        )

        if options is None:
            self.options: SddpOptions = SddpOptions()
        else:
            self.options = options

        nt: int = len(self.time_indices) if self.time_indices is not None else 1
        n_scn: int = max(1, len(self.grid.scenarios))

        stage_global_list: List[IntVec]
        stage_result_list: List[IntVec]
        if self.time_indices is not None and len(self.time_indices) > 0:
            stage_global_list, stage_result_list = build_stage_slices(
                grid=self.grid,
                time_indices=self.time_indices,
                grouping=self.options.time_grouping,
                stage_length=self.options.stage_length,
            )
        else:
            stage_global_list = list()
            stage_result_list = list()

        n_stages: int = max(1, len(stage_global_list))

        self.results: SddpResults = SddpResults(
            bus_names=self.grid.get_bus_names(),
            branch_names=self.grid.get_branch_names(add_hvdc=False, add_vsc=False, add_switch=True),
            load_names=self.grid.get_load_names(),
            generator_names=self.grid.get_generator_names(),
            battery_names=self.grid.get_battery_names(),
            shunt_like_names=self.grid.get_shunt_like_devices_names(),
            hvdc_names=self.grid.get_hvdc_names(),
            vsc_names=self.grid.get_vsc_names(),
            fuel_names=self.grid.get_fuel_names(),
            emission_names=self.grid.get_emission_names(),
            technology_names=self.grid.get_technology_names(),
            fluid_node_names=self.grid.get_fluid_node_names(),
            fluid_path_names=self.grid.get_fluid_path_names(),
            fluid_injection_names=self.grid.get_fluid_injection_names(),
            nt=nt,
            n_stages=n_stages,
            n_scenarios=n_scn,
            time_array=(
                self.grid.time_profile[self.time_indices]
                if self.time_indices is not None
                else [datetime.datetime.now()]
            ),
            bus_types=np.ones(self.grid.get_bus_number(), dtype=int),
            clustering_results=clustering_results,
        )

        self.logger.add_info(
            msg="SDDP solver",
            value="PuLP/HiGHS",
            comment="Persistent native HiGHS stage models are required.",
        )
        if losses_disabled:
            self.logger.add_warning("Loss approximation disabled for SDDP: stage problems must remain continuous")
        else:
            pass
        if discrete_dispatch:
            self.logger.add_warning("Unit commitment or expansion planning disabled for SDDP; using normal dispatch")
        else:
            pass
        if up_down_disabled:
            self.logger.add_warning("Minimum up/down times disabled for SDDP: stage problems must remain continuous")
        else:
            pass
        self._cached_stages: Dict[Tuple[Tuple[int, ...], int], CachedHighsStage] = dict()
        self._fluid_volume_scale_m3: float = fluid_volume_scale_m3

    def _accumulate_stage_results(
        self,
        result_indices: IntVec,
        scn_idx: int,
        weight: float,
        opf_vars: OpfVars,
    ) -> None:
        """
        Accumulate one scenario's solved stage variables into both the scenario-specific 3D
        arrays and the probability-weighted expected 2D time-series result arrays.

        :param result_indices: Local indices into ``self.results`` corresponding to this stage.
        :param scn_idx: Scenario index.
        :param weight: Probability weight of this scenario.
        :param opf_vars: Solved stage ``OpfVars``.
        :return: None.
        """
        vm_arr: Mat = np.asarray(opf_vars.bus_vars.Vm, dtype=float)
        va_arr: Mat = np.asarray(opf_vars.bus_vars.Va, dtype=float)
        self.results.voltage[result_indices, :] += weight * (vm_arr * np.exp(1j * va_arr))
        self.results.bus_shadow_prices[result_indices, :] += weight * np.asarray(
            opf_vars.bus_vars.shadow_prices, dtype=float
        )

        self.results.load_power[result_indices, :] += weight * np.asarray(opf_vars.load_vars.p, dtype=float)
        self.results.load_shedding[result_indices, :] += weight * np.asarray(
            opf_vars.load_vars.shedding, dtype=float
        )
        self.results.load_shedding_cost[result_indices, :] += weight * np.asarray(
            opf_vars.load_vars.shedding_cost, dtype=float
        )

        self.results.battery_power[result_indices, :] += weight * np.asarray(opf_vars.batt_vars.p, dtype=float)
        self.results.battery_energy[result_indices, :] += weight * np.asarray(opf_vars.batt_vars.e, dtype=float)
        self.results.battery_energy_value[result_indices, :] += weight * np.asarray(
            opf_vars.batt_vars.energy_value, dtype=float
        )

        self.results.generator_power[result_indices, :] += weight * np.asarray(opf_vars.gen_vars.p, dtype=float)
        self.results.generator_shedding[result_indices, :] += weight * np.asarray(
            opf_vars.gen_vars.shedding, dtype=float
        )
        self.results.generator_cost[result_indices, :] += weight * np.asarray(opf_vars.gen_vars.cost, dtype=float)
        self.results.generator_reserve[result_indices, :] += weight * np.asarray(
            opf_vars.gen_vars.reserve, dtype=float
        )

        br_flows: Mat = np.asarray(opf_vars.branch_vars.flows, dtype=float)
        self.results.Sf[result_indices, :] += weight * br_flows
        self.results.St[result_indices, :] += weight * (-br_flows)
        self.results.overloads[result_indices, :] += weight * (
            np.asarray(opf_vars.branch_vars.flow_slacks_pos, dtype=float)
            - np.asarray(opf_vars.branch_vars.flow_slacks_neg, dtype=float)
        )
        self.results.overloads_cost[result_indices, :] += weight * np.asarray(
            opf_vars.branch_vars.overload_cost, dtype=float
        )
        self.results.losses[result_indices, :] += weight * np.asarray(opf_vars.branch_vars.losses, dtype=float)
        self.results.loading[result_indices, :] += weight * np.asarray(opf_vars.branch_vars.loading, dtype=float)
        self.results.tap_angle[result_indices, :] += weight * np.asarray(
            opf_vars.branch_vars.tap_angles, dtype=float
        )

        self.results.hvdc_Pf[result_indices, :] += weight * np.asarray(opf_vars.hvdc_vars.flows, dtype=float)
        self.results.hvdc_loading[result_indices, :] += weight * np.asarray(
            opf_vars.hvdc_vars.loading, dtype=float
        )

        self.results.vsc_Pf[result_indices, :] += weight * np.asarray(opf_vars.vsc_vars.flows, dtype=float)
        self.results.vsc_loading[result_indices, :] += weight * np.asarray(opf_vars.vsc_vars.loading, dtype=float)

        self.results.fluid_node_current_level[result_indices, :] += weight * np.asarray(
            opf_vars.fluid_node_vars.current_level, dtype=float
        )
        self.results.fluid_node_fluid_value[result_indices, :] += weight * np.asarray(
            opf_vars.fluid_node_vars.fluid_value, dtype=float
        )
        self.results.fluid_node_flow_in[result_indices, :] += weight * np.asarray(
            opf_vars.fluid_node_vars.flow_in, dtype=float
        )
        self.results.fluid_node_flow_out[result_indices, :] += weight * np.asarray(
            opf_vars.fluid_node_vars.flow_out, dtype=float
        )
        self.results.fluid_node_p2x_flow[result_indices, :] += weight * np.asarray(
            opf_vars.fluid_node_vars.p2x_flow, dtype=float
        )
        self.results.fluid_node_spillage[result_indices, :] += weight * np.asarray(
            opf_vars.fluid_node_vars.spillage, dtype=float
        )
        self.results.fluid_path_flow[result_indices, :] += weight * np.asarray(
            opf_vars.fluid_path_vars.flow, dtype=float
        )
        self.results.fluid_injection_flow[result_indices, :] += weight * np.asarray(
            opf_vars.fluid_inject_vars.flow, dtype=float
        )

        self.results.system_fuel[result_indices, :] += weight * np.asarray(
            opf_vars.sys_vars.system_fuel, dtype=float
        )
        self.results.system_emissions[result_indices, :] += weight * np.asarray(
            opf_vars.sys_vars.system_emissions, dtype=float
        )
        self.results.system_energy_cost[result_indices] += weight * np.asarray(
            opf_vars.sys_vars.system_unit_energy_cost, dtype=float
        )
        self.results.system_total_energy_cost[result_indices] += weight * np.asarray(
            opf_vars.sys_vars.system_total_energy_cost, dtype=float
        )
        self.results.power_by_technology[result_indices, :] += weight * np.asarray(
            opf_vars.sys_vars.power_by_technology, dtype=float
        )

        # Store scenario-specific storage trajectories
        if 0 <= scn_idx < self.results.n_scenarios:
            if self.results.scenario_fluid_level.shape[1] > 0:
                self.results.scenario_fluid_level[result_indices, :, scn_idx] = np.asarray(
                    opf_vars.fluid_node_vars.current_level, dtype=float
                )
                self.results.scenario_fluid_value[result_indices, :, scn_idx] = np.asarray(
                    opf_vars.fluid_node_vars.fluid_value, dtype=float
                )
            else:
                pass

            if self.results.scenario_battery_energy.shape[1] > 0:
                self.results.scenario_battery_energy[result_indices, :, scn_idx] = np.asarray(
                    opf_vars.batt_vars.e, dtype=float
                )
                self.results.scenario_battery_value[result_indices, :, scn_idx] = np.asarray(
                    opf_vars.batt_vars.energy_value, dtype=float
                )
            else:
                pass

            self.results.scenario_total_cost[result_indices, scn_idx] = np.asarray(
                opf_vars.sys_vars.system_total_energy_cost, dtype=float
            )
        else:
            pass

    def run(self) -> None:
        """
        Execute the multi-stage Stochastic Dual Dynamic Programming (SDDP) algorithm:
        1. Partition the horizon into stages according to ``options.time_grouping``.
        2. Alternate Forward Monte Carlo simulation passes and Backward Benders cut generation
           passes until the lower bound stabilizes within ``options.convergence_tol``.
        3. Evaluate the converged policy across all scenarios to populate expected dispatch,
           water values, and battery electricity values.

        :return: None.
        """
        self.tic()

        if self.time_indices is None or len(self.time_indices) == 0:
            self.logger.add_error("SDDP requires a non-empty time series index range.")
            self.toc()
            return None
        else:
            pass

        stage_global_list: List[IntVec]
        stage_result_list: List[IntVec]
        stage_global_list, stage_result_list = build_stage_slices(
            grid=self.grid,
            time_indices=self.time_indices,
            grouping=self.options.time_grouping,
            stage_length=self.options.stage_length,
        )

        n_stages: int = len(stage_global_list)
        n_scn: int = max(1, len(self.grid.scenarios))
        n_batt: int = self.grid.get_batteries_number()
        n_fluid: int = self.grid.get_fluid_nodes_number()
        sbase: float = float(self.grid.Sbase)

        base_probs: Vec = get_normalized_scenario_probabilities(grid=self.grid)
        use_markov: bool
        trans_mat: Mat
        transition_matrix: Mat | None = build_scenario_transition_matrix(self.grid)
        use_markov, trans_mat = get_normalized_transition_matrix(
            transition_matrix=transition_matrix,
            base_probs=base_probs,
        )

        energy_0_init: Vec
        fluid_0_init: Vec
        energy_0_init, fluid_0_init = get_initial_storage_states(grid=self.grid)

        batt_min: Vec
        batt_max: Vec
        fluid_min: Vec
        fluid_max: Vec
        batt_min, batt_max, fluid_min, fluid_max = get_storage_bounds(grid=self.grid)

        self.results.sbase = sbase
        self.results.battery_min_energy_mwh = batt_min.copy()
        self.results.battery_max_energy_mwh = batt_max.copy()
        self.results.fluid_min_level_m3 = fluid_min.copy()
        self.results.fluid_max_level_m3 = fluid_max.copy()

        # Record stage index boundaries in results
        s_idx: int
        for s_idx in range(n_stages):
            self.results.stage_start_indices[s_idx] = int(stage_result_list[s_idx][0])
            self.results.stage_end_indices[s_idx] = int(stage_result_list[s_idx][-1])

        # Warm-start from initial Benders cuts when provided
        if self.options.initial_cuts is not None:
            for s_idx in range(min(n_stages, len(self.options.initial_cuts))):
                init_stage_list: List[SddpCut] = self.options.initial_cuts[s_idx]
                cut_init: SddpCut
                for cut_init in init_stage_list:
                    self.results.stage_cuts[s_idx].append(cut_init)
                    scn_init: int
                    for scn_init in range(n_scn):
                        self.results.scenario_stage_cuts[s_idx][scn_init].append(cut_init)
        else:
            pass

        # Initialize optional terminal salvage value cut at the final stage S-1
        if self.options.terminal_water_value > 0.0 or self.options.terminal_battery_value > 0.0:
            term_cut: SddpCut = create_terminal_salvage_cut(
                stage_idx=n_stages - 1,
                sbase=sbase,
                max_battery_energy_mwh=energy_0_init,
                max_fluid_level_m3=fluid_0_init,
                terminal_battery_value=self.options.terminal_battery_value,
                terminal_water_value=self.options.terminal_water_value,
            )
            self.results.stage_cuts[n_stages - 1].append(term_cut)
            scn_term: int
            for scn_term in range(n_scn):
                self.results.scenario_stage_cuts[n_stages - 1][scn_term].append(term_cut)
        else:
            pass

        if self.options.cyclic_horizon:
            zero_cut: SddpCut = SddpCut(
                stage_idx=n_stages - 1,
                iteration=-1,
                trial_idx=0,
                sbase=sbase,
                expected_lp_cost=0.0,
                lp_pi_battery_pu=np.zeros(n_batt, dtype=float),
                lp_pi_fluid=np.zeros(n_fluid, dtype=float),
                trial_battery_energy_mwh=energy_0_init.copy(),
                trial_fluid_level_m3=fluid_0_init.copy(),
            )
            self.results.stage_cuts[n_stages - 1].append(zero_cut)
            scn_z: int
            for scn_z in range(n_scn):
                self.results.scenario_stage_cuts[n_stages - 1][scn_z].append(zero_cut)
        else:
            pass

        rng: np.random.Generator = np.random.default_rng(self.options.random_seed)

        # Determine number of forward sample paths per iteration
        n_samples: int = self.options.n_forward_samples
        if n_scn == 1:
            n_samples = 1
        else:
            pass

        # Preallocate trial state storage: shape (n_samples, n_stages, n_elm)
        trial_batt_states: npt.NDArray[np.float64] = np.zeros(
            (n_samples, n_stages, n_batt), dtype=float
        )
        trial_fluid_states: npt.NDArray[np.float64] = np.zeros(
            (n_samples, n_stages, n_fluid), dtype=float
        )

        lower_bounds_list: List[float] = list()
        upper_bounds_list: List[float] = list()
        prev_lower_bound: float = -1e30
        stall_count: int = 0
        converged_sddp: bool = False

        it: int
        for it in range(self.options.max_iterations):
            if self.is_cancel() or converged_sddp:
                pass
            else:
                self.report_text(f"SDDP iteration {it + 1}/{self.options.max_iterations}...")
                self.report_progress2(it, self.options.max_iterations)

                # =========================================================================
                # STEP 1: FORWARD PASS (Monte Carlo simulation of trial trajectories)
                # =========================================================================
                forward_path_costs: Vec = np.zeros(n_samples, dtype=float)
                sample_idx: int
                for sample_idx in range(n_samples):
                    curr_e: Vec = energy_0_init.copy()
                    curr_v: Vec = fluid_0_init.copy()
                    discount_acc: float = 1.0
                    prev_scn: int = 0

                    stage_i: int
                    for stage_i in range(n_stages):
                        if n_scn == 1:
                            sampled_scn: int = 0
                        elif sample_idx < n_scn and it == 0:
                            # Ensure first iteration deterministically covers distinct scenarios
                            sampled_scn = sample_idx
                        elif stage_i == 0 or not use_markov:
                            sampled_scn = int(rng.choice(n_scn, p=base_probs))
                        else:
                            sampled_scn = int(rng.choice(n_scn, p=trans_mat[prev_scn, :]))

                        prev_scn = sampled_scn

                        active_forward_cuts: List[SddpCut]
                        if (
                            use_markov
                            and len(self.results.scenario_stage_cuts[stage_i][sampled_scn]) > 0
                        ):
                            active_forward_cuts = self.results.scenario_stage_cuts[stage_i][sampled_scn]
                        else:
                            active_forward_cuts = self.results.stage_cuts[stage_i]

                        f_vars: OpfVars = self._solve_stage_subproblem(
                            stage_time_indices=stage_global_list[stage_i],
                            scn_idx=sampled_scn,
                            energy_0=curr_e,
                            fluid_level_0=curr_v,
                            fcf_cuts=active_forward_cuts,
                        )
                        if not f_vars.acceptable_solution:
                            self.results.converged = np.zeros(len(self.time_indices), dtype=bool)
                            self.toc()
                            return None
                        else:
                            pass

                        # Stage immediate operating LP cost = total LP objective minus future cost variable
                        stage_immediate_lp_cost: float = (
                            f_vars.fobj_value - self.options.discount_factor * f_vars.expected_future_cost
                        )
                        forward_path_costs[sample_idx] += discount_acc * stage_immediate_lp_cost
                        discount_acc *= self.options.discount_factor

                        t_end_local: int = f_vars.nt - 1
                        if n_batt > 0:
                            curr_e = f_vars.batt_vars.e[t_end_local, :].copy()
                        else:
                            pass
                        if n_fluid > 0:
                            curr_v = f_vars.fluid_node_vars.current_level[t_end_local, :].copy()
                        else:
                            pass

                        trial_batt_states[sample_idx, stage_i, :] = curr_e
                        trial_fluid_states[sample_idx, stage_i, :] = curr_v

                upper_bound: float = float(np.mean(forward_path_costs))

                # =========================================================================
                # STEP 2: BACKWARD PASS (Benders optimality cut generation)
                # =========================================================================
                # Walk backward from the last stage S-1 down to stage 1 to build cuts for stage s-1
                back_stage: int
                for back_stage in range(n_stages - 1, 0, -1):
                    parent_stage: int = back_stage - 1
                    first_global_t: int = int(stage_global_list[back_stage][0])

                    trial_m: int
                    for trial_m in range(n_samples):
                        trial_e: Vec = trial_batt_states[trial_m, parent_stage, :].copy()
                        trial_v: Vec = trial_fluid_states[trial_m, parent_stage, :].copy()

                        scn_objectives: Vec = np.zeros(n_scn, dtype=float)
                        scn_pi_batt: Mat = np.zeros((n_scn, n_batt), dtype=float)
                        scn_pi_fluid: Mat = np.zeros((n_scn, n_fluid), dtype=float)

                        omega: int
                        for omega in range(n_scn):
                            active_back_cuts: List[SddpCut]
                            if (
                                use_markov
                                and len(self.results.scenario_stage_cuts[back_stage][omega]) > 0
                            ):
                                active_back_cuts = self.results.scenario_stage_cuts[back_stage][omega]
                            else:
                                active_back_cuts = self.results.stage_cuts[back_stage]

                            b_vars: OpfVars = self._solve_stage_subproblem(
                                stage_time_indices=stage_global_list[back_stage],
                                scn_idx=omega,
                                energy_0=trial_e,
                                fluid_level_0=trial_v,
                                fcf_cuts=active_back_cuts,
                            )
                            if not b_vars.acceptable_solution:
                                self.results.converged = np.zeros(len(self.time_indices), dtype=bool)
                                self.toc()
                                return None
                            else:
                                pass
                            scn_objectives[omega] = b_vars.fobj_value

                            if n_batt > 0:
                                # Dual of batt_energy[0, k] is -energy_value[0, k]
                                scn_pi_batt[omega, :] = -b_vars.batt_vars.energy_value[0, :]
                            else:
                                pass

                            if n_fluid > 0:
                                rem_factors: Vec = get_stage_initial_remaining_factors(
                                    grid=self.grid,
                                    first_global_t_idx=first_global_t,
                                    scn_idx=omega,
                                )
                                scn_pi_fluid[omega, :] = (
                                    -rem_factors * b_vars.fluid_node_vars.fluid_value[0, :]
                                )
                            else:
                                pass

                        # Compute risk-adjusted scenario weights (blending E[.] and CVaR_alpha[.])
                        risk_weights: Vec = compute_cvar_weights(
                            base_probabilities=base_probs,
                            scenario_costs=scn_objectives,
                            risk_lambda=self.options.risk_measure_lambda,
                            cvar_alpha=self.options.cvar_alpha,
                        )

                        expected_q: float = float(np.dot(risk_weights, scn_objectives))
                        avg_pi_batt: Vec = np.dot(risk_weights, scn_pi_batt)
                        avg_pi_fluid: Vec = np.dot(risk_weights, scn_pi_fluid)

                        new_cut: SddpCut = SddpCut(
                            stage_idx=parent_stage,
                            iteration=it,
                            trial_idx=trial_m,
                            sbase=sbase,
                            expected_lp_cost=expected_q,
                            lp_pi_battery_pu=avg_pi_batt,
                            lp_pi_fluid=avg_pi_fluid,
                            trial_battery_energy_mwh=trial_e,
                            trial_fluid_level_m3=trial_v,
                        )
                        self.results.stage_cuts[parent_stage].append(new_cut)

                        # When Markov transitions are enabled, also build scenario-conditional cuts
                        if use_markov:
                            w_prev: int
                            for w_prev in range(n_scn):
                                row_weights: Vec = compute_cvar_weights(
                                    base_probabilities=trans_mat[w_prev, :],
                                    scenario_costs=scn_objectives,
                                    risk_lambda=self.options.risk_measure_lambda,
                                    cvar_alpha=self.options.cvar_alpha,
                                )
                                cond_q: float = float(np.dot(row_weights, scn_objectives))
                                cond_pi_batt: Vec = np.dot(row_weights, scn_pi_batt)
                                cond_pi_fluid: Vec = np.dot(row_weights, scn_pi_fluid)
                                cond_cut: SddpCut = SddpCut(
                                    stage_idx=parent_stage,
                                    iteration=it,
                                    trial_idx=trial_m,
                                    sbase=sbase,
                                    expected_lp_cost=cond_q,
                                    lp_pi_battery_pu=cond_pi_batt,
                                    lp_pi_fluid=cond_pi_fluid,
                                    trial_battery_energy_mwh=trial_e,
                                    trial_fluid_level_m3=trial_v,
                                )
                                self.results.scenario_stage_cuts[parent_stage][w_prev].append(cond_cut)
                        else:
                            w_copy: int
                            for w_copy in range(n_scn):
                                self.results.scenario_stage_cuts[parent_stage][w_copy].append(new_cut)

                    if self.options.prune_cuts:
                        self.results.stage_cuts[parent_stage] = prune_dominated_cuts(
                            cuts=self.results.stage_cuts[parent_stage],
                            max_cuts=self.options.max_cuts_per_stage,
                        )
                        w_prune: int
                        for w_prune in range(n_scn):
                            self.results.scenario_stage_cuts[parent_stage][w_prune] = prune_dominated_cuts(
                                cuts=self.results.scenario_stage_cuts[parent_stage][w_prune],
                                max_cuts=self.options.max_cuts_per_stage,
                            )
                    else:
                        pass

                # Optional cyclic wrap-around: wrap Stage-0 subgradients onto terminal Stage S-1
                if self.options.cyclic_horizon:
                    first_t_s0: int = int(stage_global_list[0][0])
                    trial_c: int
                    for trial_c in range(n_samples):
                        term_trial_e: Vec = trial_batt_states[trial_c, n_stages - 1, :].copy()
                        term_trial_v: Vec = trial_fluid_states[trial_c, n_stages - 1, :].copy()
                        s0_pi_b: Mat = np.zeros((n_scn, n_batt), dtype=float)
                        s0_pi_f: Mat = np.zeros((n_scn, n_fluid), dtype=float)
                        s0_objs: Vec = np.zeros(n_scn, dtype=float)

                        w_c: int
                        for w_c in range(n_scn):
                            c_vars: OpfVars = self._solve_stage_subproblem(
                                stage_time_indices=stage_global_list[0],
                                scn_idx=w_c,
                                energy_0=term_trial_e,
                                fluid_level_0=term_trial_v,
                                fcf_cuts=self.results.stage_cuts[0],
                            )
                            if not c_vars.acceptable_solution:
                                self.results.converged = np.zeros(len(self.time_indices), dtype=bool)
                                self.toc()
                                return None
                            else:
                                pass
                            s0_objs[w_c] = c_vars.fobj_value
                            if n_batt > 0:
                                s0_pi_b[w_c, :] = -c_vars.batt_vars.energy_value[0, :]
                            else:
                                pass
                            if n_fluid > 0:
                                rem_c: Vec = get_stage_initial_remaining_factors(
                                    grid=self.grid,
                                    first_global_t_idx=first_t_s0,
                                    scn_idx=w_c,
                                )
                                s0_pi_f[w_c, :] = -rem_c * c_vars.fluid_node_vars.fluid_value[0, :]
                            else:
                                pass

                        c_weights: Vec = compute_cvar_weights(
                            base_probabilities=base_probs,
                            scenario_costs=s0_objs,
                            risk_lambda=self.options.risk_measure_lambda,
                            cvar_alpha=self.options.cvar_alpha,
                        )
                        cyc_pi_b: Vec = np.dot(c_weights, s0_pi_b)
                        cyc_pi_f: Vec = np.dot(c_weights, s0_pi_f)
                        # Anchor at zero penalty at (energy_0_init, fluid_0_init) so cyclic horizon restores initial storage
                        cyc_penalty_at_trial: float = 0.0
                        if n_batt > 0 and sbase > 0.0:
                            cyc_penalty_at_trial += float(
                                np.dot(-cyc_pi_b, (energy_0_init - term_trial_e) / sbase)
                            )
                        else:
                            pass
                        if n_fluid > 0:
                            cyc_penalty_at_trial += float(
                                np.dot(-cyc_pi_f, (fluid_0_init - term_trial_v))
                            )
                        else:
                            pass

                        cyc_cut: SddpCut = SddpCut(
                            stage_idx=n_stages - 1,
                            iteration=it,
                            trial_idx=trial_c,
                            sbase=sbase,
                            expected_lp_cost=cyc_penalty_at_trial,
                            lp_pi_battery_pu=cyc_pi_b,
                            lp_pi_fluid=cyc_pi_f,
                            trial_battery_energy_mwh=term_trial_e,
                            trial_fluid_level_m3=term_trial_v,
                        )
                        self.results.stage_cuts[n_stages - 1].append(cyc_cut)
                        w_cyc: int
                        for w_cyc in range(n_scn):
                            self.results.scenario_stage_cuts[n_stages - 1][w_cyc].append(cyc_cut)
                else:
                    pass

                # =========================================================================
                # STEP 3: STAGE-0 LOWER BOUND EVALUATION & CONVERGENCE CHECK
                # =========================================================================
                stage0_costs: Vec = np.zeros(n_scn, dtype=float)
                omega_0: int
                for omega_0 in range(n_scn):
                    s0_cuts: List[SddpCut]
                    if (
                        use_markov
                        and len(self.results.scenario_stage_cuts[0][omega_0]) > 0
                    ):
                        s0_cuts = self.results.scenario_stage_cuts[0][omega_0]
                    else:
                        s0_cuts = self.results.stage_cuts[0]

                    s0_vars: OpfVars = self._solve_stage_subproblem(
                        stage_time_indices=stage_global_list[0],
                        scn_idx=omega_0,
                        energy_0=energy_0_init,
                        fluid_level_0=fluid_0_init,
                        fcf_cuts=s0_cuts,
                    )
                    if not s0_vars.acceptable_solution:
                        self.results.converged = np.zeros(len(self.time_indices), dtype=bool)
                        self.toc()
                        return None
                    else:
                        pass
                    stage0_costs[omega_0] = s0_vars.fobj_value

                s0_weights: Vec = compute_cvar_weights(
                    base_probabilities=base_probs,
                    scenario_costs=stage0_costs,
                    risk_lambda=self.options.risk_measure_lambda,
                    cvar_alpha=self.options.cvar_alpha,
                )
                lower_bound: float = float(np.dot(s0_weights, stage0_costs))

                lower_bounds_list.append(lower_bound)
                upper_bounds_list.append(upper_bound)

                if self.options.verbose > 0:
                    print(
                        f"SDDP Iter {it + 1}: LB = {lower_bound:.6f}, UB = {upper_bound:.6f}"
                    )
                else:
                    pass

                if it >= 1:
                    rel_lb_change: float = abs(lower_bound - prev_lower_bound) / max(
                        1.0, abs(lower_bound)
                    )
                    rel_gap: float = abs(upper_bound - lower_bound) / max(1.0, abs(lower_bound))
                    if n_scn == 1:
                        if rel_gap <= self.options.convergence_tol:
                            converged_sddp = True
                        else:
                            pass
                    else:
                        if rel_lb_change <= self.options.convergence_tol:
                            stall_count += 1
                        else:
                            stall_count = 0
                        if stall_count >= max(2, n_stages - 1):
                            converged_sddp = True
                        else:
                            pass
                else:
                    pass

                prev_lower_bound = lower_bound

        self.results.lower_bounds = np.array(lower_bounds_list, dtype=float)
        self.results.upper_bounds = np.array(upper_bounds_list, dtype=float)

        # =========================================================================
        # STEP 4: FINAL POLICY SIMULATION ACROSS ALL SCENARIOS
        # =========================================================================
        # Reset accumulated arrays to zero before accumulating scenario trajectories
        self.results.voltage.fill(0.0)
        self.results.bus_shadow_prices.fill(0.0)
        self.results.load_power.fill(0.0)
        self.results.load_shedding.fill(0.0)
        self.results.load_shedding_cost.fill(0.0)
        self.results.battery_power.fill(0.0)
        self.results.battery_energy.fill(0.0)
        self.results.battery_energy_value.fill(0.0)
        self.results.generator_power.fill(0.0)
        self.results.generator_shedding.fill(0.0)
        self.results.generator_cost.fill(0.0)
        self.results.generator_reserve.fill(0.0)
        self.results.Sf.fill(0.0)
        self.results.St.fill(0.0)
        self.results.overloads.fill(0.0)
        self.results.overloads_cost.fill(0.0)
        self.results.losses.fill(0.0)
        self.results.loading.fill(0.0)
        self.results.tap_angle.fill(0.0)
        self.results.hvdc_Pf.fill(0.0)
        self.results.hvdc_loading.fill(0.0)
        self.results.vsc_Pf.fill(0.0)
        self.results.vsc_loading.fill(0.0)
        self.results.fluid_node_current_level.fill(0.0)
        self.results.fluid_node_fluid_value.fill(0.0)
        self.results.fluid_node_flow_in.fill(0.0)
        self.results.fluid_node_flow_out.fill(0.0)
        self.results.fluid_node_p2x_flow.fill(0.0)
        self.results.fluid_node_spillage.fill(0.0)
        self.results.fluid_path_flow.fill(0.0)
        self.results.fluid_injection_flow.fill(0.0)
        self.results.system_fuel.fill(0.0)
        self.results.system_emissions.fill(0.0)
        self.results.system_energy_cost.fill(0.0)
        self.results.system_total_energy_cost.fill(0.0)
        self.results.power_by_technology.fill(0.0)
        self.results.stage_water_values.fill(0.0)
        self.results.stage_battery_values.fill(0.0)

        all_acceptable: bool = True
        scn_eval: int
        for scn_eval in range(n_scn):
            prob_w: float = float(base_probs[scn_eval])
            curr_e_eval: Vec = energy_0_init.copy()
            curr_v_eval: Vec = fluid_0_init.copy()

            st_eval: int
            for st_eval in range(n_stages):
                eval_cuts: List[SddpCut]
                if (
                    use_markov
                    and len(self.results.scenario_stage_cuts[st_eval][scn_eval]) > 0
                ):
                    eval_cuts = self.results.scenario_stage_cuts[st_eval][scn_eval]
                else:
                    eval_cuts = self.results.stage_cuts[st_eval]

                eval_vars: OpfVars = self._solve_stage_subproblem(
                    stage_time_indices=stage_global_list[st_eval],
                    scn_idx=scn_eval,
                    energy_0=curr_e_eval,
                    fluid_level_0=curr_v_eval,
                    fcf_cuts=eval_cuts,
                )
                if not eval_vars.acceptable_solution:
                    self.results.converged = np.zeros(len(self.time_indices), dtype=bool)
                    self.toc()
                    return None
                else:
                    pass

                res_slice_eval: IntVec = stage_result_list[st_eval]
                self._accumulate_stage_results(
                    result_indices=res_slice_eval,
                    scn_idx=scn_eval,
                    weight=prob_w,
                    opf_vars=eval_vars,
                )

                t_end_eval: int = eval_vars.nt - 1
                if n_batt > 0:
                    curr_e_eval = eval_vars.batt_vars.e[t_end_eval, :].copy()
                    self.results.stage_battery_values[st_eval, :] += (
                        prob_w * eval_vars.batt_vars.energy_value[t_end_eval, :]
                    )
                else:
                    pass

                if n_fluid > 0:
                    curr_v_eval = eval_vars.fluid_node_vars.current_level[t_end_eval, :].copy()
                    self.results.stage_water_values[st_eval, :] += (
                        prob_w * eval_vars.fluid_node_vars.fluid_value[t_end_eval, :]
                    )
                else:
                    pass

        self.results.converged = np.array([all_acceptable] * len(self.time_indices), dtype=bool)
        self.report_done("SDDP completed!")
        self.toc()

    def _build_stage(
        self,
        stage_time_indices: IntVec,
        scn_idx: int,
        energy_0: Vec,
        fluid_level_0: Vec,
        fcf_cuts: List[SddpCut],
    ) -> Tuple[OpfVars, CachedHighsStage]:
        """Build one exact production template before handing later solves to HiGHS.

        :param stage_time_indices: Global time indices of the stage.
        :param scn_idx: Scenario column index.
        :param energy_0: Incoming battery energy in MWh.
        :param fluid_level_0: Incoming reservoir levels in m3.
        :param fcf_cuts: Active FCF cuts embedded in the initial template.
        :return: Initial OPF result and its persistent native session.
        """
        initial_values: OpfVars
        pulp_model: PulpLpModel
        initial_values, pulp_model = run_linear_opf_ts(
            grid=self.grid,
            scn_idx=scn_idx,
            use_numerical_circuit_update=self.options.opf_options.use_numerical_circuit_update,
            time_indices=stage_time_indices,
            dispatch_mode=self.options.dispatch_mode,
            solver_type=self.options.mip_solver,
            zonal_grouping=self.options.zonal_grouping,
            skip_generation_limits=self.options.opf_options.skip_generation_limits,
            consider_contingencies=self.options.opf_options.consider_contingencies,
            contingency_groups_used=self.grid.contingency_groups,
            ramp_constraints=self.options.opf_options.consider_ramps,
            consider_time_up_down=self.options.opf_options.consider_time_up_down,
            area_spinning_reserve=self.options.opf_options.area_spinning_reserve,
            quadratic_costs=self.options.opf_options.quadratic_costs,
            lodf_threshold=self.options.opf_options.lodf_tolerance,
            inter_aggregation_info=self.options.opf_options.inter_aggregation_info,
            energy_0=energy_0,
            fluid_level_0=fluid_level_0,
            fcf_cuts=fcf_cuts,
            discount_factor=self.options.discount_factor,
            fluid_volume_scale_m3=self._fluid_volume_scale_m3,
            path_delay_steps=self.options.path_delay_steps,
            use_glsk_as_cost=self.options.opf_options.use_glsk_as_cost,
            add_losses_approximation=self.options.opf_options.add_losses_approximation,
            logger=self.logger,
            verbose=0,
            robust=self.options.opf_options.robust,
            mip_framework=self.options.mip_framework,
        )
        if pulp_model.model.isMIP():
            self.logger.add_warning("SDDP stopped: device settings introduced integer variables into a stage")
            initial_values.acceptable_solution = False
        else:
            pass
        session: CachedHighsStage = CachedHighsStage(
            grid=self.grid,
            stage_time_indices=stage_time_indices,
            scenario_index=scn_idx,
            pulp_model=pulp_model,
            symbolic_vars=pulp_model.symbolic_vars,
            fluid_reference=fluid_level_0,
            applied_cuts=fcf_cuts,
            fluid_volume_scale_m3=self._fluid_volume_scale_m3,
        )
        return initial_values, session

    def _solve_stage_subproblem(
        self,
        stage_time_indices: IntVec,
        scn_idx: int,
        energy_0: Vec,
        fluid_level_0: Vec,
        fcf_cuts: List[SddpCut],
    ) -> OpfVars:
        """Solve one stage by reusing a compatible native HiGHS session.

        :param stage_time_indices: Global time indices belonging to this stage.
        :param scn_idx: Scenario column index.
        :param energy_0: Incoming battery energy in MWh.
        :param fluid_level_0: Incoming reservoir volume in m3.
        :param fcf_cuts: Active Benders-cut family for this stage and scenario.
        :return: Solved OPF variables compatible with the production SDDP loop.
        """
        key: Tuple[Tuple[int, ...], int] = (tuple(int(index) for index in stage_time_indices), scn_idx)
        session: Union[CachedHighsStage, None] = self._cached_stages.get(key, None)
        needs_rebuild: bool = session is None
        if session is not None:
            if session.has_same_cut_prefix(fcf_cuts):
                if len(fcf_cuts) == 0 or session.has_theta_variable():
                    pass
                else:
                    needs_rebuild = True
            else:
                needs_rebuild = True
        else:
            pass

        if needs_rebuild:
            values: OpfVars
            rebuilt_session: CachedHighsStage
            values, rebuilt_session = self._build_stage(
                stage_time_indices=stage_time_indices,
                scn_idx=scn_idx,
                energy_0=energy_0,
                fluid_level_0=fluid_level_0,
                fcf_cuts=fcf_cuts,
            )
            self._cached_stages[key] = rebuilt_session
        else:
            session.update_state(energy_0=energy_0, fluid_level_0=fluid_level_0)
            session.append_cuts(cuts=fcf_cuts)
            values = session.solve()
        return values


class SddpHm3Driver(SddpDriver):
    """Cached native HiGHS experiment with a canonical hm3 reservoir formulation."""

    __slots__ = ()

    def __init__(
        self,
        grid: MultiCircuit,
        options: SddpOptions,
        time_indices: Union[IntVec, None] = None,
        clustering_results: Union[ClusteringResults, None] = None,
        engine: EngineType = EngineType.VeraGrid,
    ) -> None:
        """Initialize the hm3 formulation while preserving public m3 results.

        :param grid: Study circuit.
        :param options: SDDP options restricted to the continuous PuLP/HiGHS path.
        :param time_indices: Optional modeled time-index subset.
        :param clustering_results: Optional clustering results.
        :param engine: Calculation engine.
        :return: None.
        """
        SddpDriver.__init__(
            self,
            grid=grid,
            options=options,
            time_indices=time_indices,
            fluid_volume_scale_m3=1e6,
            clustering_results=clustering_results,
            engine=engine,
        )
