# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Unmodified production SDDP implementation used as the benchmark baseline."""
from __future__ import annotations

from typing import Union

from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Simulations.Clustering.clustering_results import ClusteringResults
from typing import List

from VeraGridEngine.Simulations.OPF.Formulations.linear_opf_ts import OpfVars, run_linear_opf_ts
from VeraGridEngine.Simulations.Sddp.sddp_cut import SddpCut
from VeraGridEngine.Simulations.Sddp.sddp_driver import SddpDriver
from VeraGridEngine.basic_structures import Vec
from VeraGridEngine.Simulations.Sddp.sddp_options import SddpOptions
from VeraGridEngine.basic_structures import IntVec


class SddpBaselineDriver(SddpDriver):
    """Benchmark the original rebuild-on-every-solve execution path."""

    __slots__ = ()

    def _solve_stage_subproblem(
        self,
        stage_time_indices: IntVec,
        scn_idx: int,
        energy_0: Vec,
        fluid_level_0: Vec,
        fcf_cuts: List[SddpCut],
    ) -> OpfVars:
        """
        Solve a single SDDP stage LP subproblem for a given scenario and initial storage state.

        :param stage_time_indices: Global time indices belonging to this stage.
        :param scn_idx: Scenario column index.
        :param energy_0: Initial battery stored energy vector in MWh.
        :param fluid_level_0: Initial reservoir fluid level vector in m3.
        :param fcf_cuts: List of Benders cuts approximating the future cost at the end of this stage.
        :return: Solved ``OpfVars`` container with primal values and dual shadow prices.
        """
        opf_vars: OpfVars
        opf_vars, _ = run_linear_opf_ts(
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
            path_delay_steps=self.options.path_delay_steps,
            use_glsk_as_cost=self.options.opf_options.use_glsk_as_cost,
            add_losses_approximation=self.options.opf_options.add_losses_approximation,
            logger=self.logger,
            verbose=0,
            robust=self.options.opf_options.robust,
            mip_framework=self.options.mip_framework,
        )
        return opf_vars


def create_driver(
    grid: MultiCircuit,
    options: SddpOptions,
    time_indices: Union[IntVec, None],
) -> SddpBaselineDriver:
    """Create the production driver without changing its formulation or execution path.

    :param grid: Study circuit loaded afresh for one benchmark repetition.
    :param options: Immutable-equivalent options shared by benchmark implementations.
    :param time_indices: Optional time horizon supplied by the benchmark.
    :return: Production SDDP driver used as the comparison reference.
    """
    clustering_results: Union[ClusteringResults, None] = None

    # The baseline preserves the retained rebuild-on-solve comparison path.
    driver: SddpBaselineDriver = SddpBaselineDriver(
        grid=grid,
        options=options,
        time_indices=time_indices,
        clustering_results=clustering_results,
    )
    return driver
