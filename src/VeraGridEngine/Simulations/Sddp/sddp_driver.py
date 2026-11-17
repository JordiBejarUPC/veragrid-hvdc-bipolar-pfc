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

from typing import Dict, List, Tuple, Union

import highspy
import numpy as np
import pulp

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Simulations.OPF.Formulations.linear_opf_ts import OpfVars, run_linear_opf_ts
from VeraGridEngine.Simulations.Sddp.sddp_cut import SddpCut
from VeraGridEngine.Simulations.Sddp.sddp_driver_base import SddpDriverBase, get_stage_initial_remaining_factors
from VeraGridEngine.Simulations.Sddp.sddp_options import SddpOptions
from VeraGridEngine.Utils.MIP.pulp_interface import PulpLpModel
from VeraGridEngine.basic_structures import IntVec, Vec
from VeraGridEngine.enumerations import MIPFramework, MIPSolvers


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

class SddpDriver(SddpDriverBase):
    """SDDP driver that reuses native HiGHS stage LPs across solves."""

    __slots__ = ("_cached_stages", "_fluid_volume_scale_m3", "_use_cached_highs")

    def __init__(
        self,
        grid: MultiCircuit,
        options: SddpOptions,
        time_indices: Union[IntVec, None] = None,
        fluid_volume_scale_m3: float = 1.0,
    ) -> None:
        """Initialize the cached-HiGHS SDDP driver.

        :param grid: Study circuit.
        :param options: SDDP options; non-PuLP/HiGHS selections use the base solver path.
        :param time_indices: Optional modeled time-index subset.
        :param fluid_volume_scale_m3: Physical m3 represented by one formulation state unit.
        :return: None.
        """
        SddpDriverBase.__init__(self, grid=grid, options=options, time_indices=time_indices)
        self._cached_stages: Dict[Tuple[Tuple[int, ...], int], CachedHighsStage] = dict()
        self._fluid_volume_scale_m3: float = fluid_volume_scale_m3
        # Native model mutation is available only for the continuous PuLP/HiGHS path.
        self._use_cached_highs: bool = (
            options.mip_framework == MIPFramework.PuLP and options.mip_solver == MIPSolvers.HIGHS
        )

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
        values: OpfVars
        if self._use_cached_highs:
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
        else:
            # Preserve all solver configurations exposed by the GUI and public API.
            values = SddpDriverBase._solve_stage_subproblem(
                self,
                stage_time_indices=stage_time_indices,
                scn_idx=scn_idx,
                energy_0=energy_0,
                fluid_level_0=fluid_level_0,
                fcf_cuts=fcf_cuts,
            )
        return values


class SddpHm3Driver(SddpDriver):
    """Cached native HiGHS experiment with a canonical hm3 reservoir formulation."""

    __slots__ = ()

    def __init__(
        self,
        grid: MultiCircuit,
        options: SddpOptions,
        time_indices: Union[IntVec, None] = None,
    ) -> None:
        """Initialize the hm3 formulation while preserving public m3 results.

        :param grid: Study circuit.
        :param options: SDDP options restricted to the continuous PuLP/HiGHS path.
        :param time_indices: Optional modeled time-index subset.
        :return: None.
        """
        SddpDriver.__init__(
            self,
            grid=grid,
            options=options,
            time_indices=time_indices,
            fluid_volume_scale_m3=1e6,
        )
