# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import List, Tuple, Union, TYPE_CHECKING
import numpy as np
import numpy.typing as npt
import pandas as pd

from VeraGridEngine.basic_structures import IntVec, Vec, StrVec, Mat
from VeraGridEngine.Simulations.results_table import ResultsTable
from VeraGridEngine.Simulations.results_template import ResultsProperty
from VeraGridEngine.Simulations.OPF.opf_ts_results import OptimalPowerFlowTimeSeriesResults
from VeraGridEngine.Simulations.Sddp.sddp_cut import SddpCut, evaluate_fcf_cuts
from VeraGridEngine.enumerations import DeviceType, ResultTypes, StudyResultsType

if TYPE_CHECKING:
    from VeraGridEngine.Simulations.Clustering.clustering_results import ClusteringResults


class SddpResults(OptimalPowerFlowTimeSeriesResults):
    """
    Results container for Stochastic Dual Dynamic Programming (SDDP) studies.

    Inherits all chronological time-series arrays from ``OptimalPowerFlowTimeSeriesResults``
    (holding the probability-weighted expected trajectory across scenarios, including
    ``fluid_node_fluid_value`` and ``battery_energy_value``) and extends them with:
    - Stage-level Benders cuts approximating the Future Cost Function (FCF)
    - Stage-boundary marginal water values and battery electricity values
    - Convergence history of SDDP lower and upper bounds
    - Scenario-by-scenario 3D trajectories of storage states and marginal storage values
    """

    LOCAL_RESULTS_DECLARATIONS = (
        ResultsProperty(name="lower_bounds", tpe=Vec, old_names=list(), expandable=False),
        ResultsProperty(name="upper_bounds", tpe=Vec, old_names=list(), expandable=False),
        ResultsProperty(name="stage_water_values", tpe=Mat, old_names=list(), expandable=False),
        ResultsProperty(name="stage_battery_values", tpe=Mat, old_names=list(), expandable=False),
    )

    __slots__ = (
        "n_stages",
        "n_scenarios",
        "stage_start_indices",
        "stage_end_indices",
        "stage_cuts",
        "lower_bounds",
        "upper_bounds",
        "stage_water_values",
        "stage_battery_values",
        "scenario_fluid_level",
        "scenario_fluid_value",
        "scenario_battery_energy",
        "scenario_battery_value",
        "scenario_total_cost",
    )

    def __init__(
        self,
        bus_names: StrVec,
        branch_names: StrVec,
        load_names: StrVec,
        generator_names: StrVec,
        battery_names: StrVec,
        shunt_like_names: StrVec,
        hvdc_names: StrVec,
        vsc_names: StrVec,
        fuel_names: StrVec,
        emission_names: StrVec,
        technology_names: StrVec,
        fluid_node_names: StrVec,
        fluid_path_names: StrVec,
        fluid_injection_names: StrVec,
        nt: int,
        n_stages: int = 1,
        n_scenarios: int = 1,
        time_array: object = None,
        bus_types: object = (),
        clustering_results: Union[None, ClusteringResults] = None,
    ) -> None:
        """
        Construct the SDDP results container.

        :param bus_names: Bus names array.
        :param branch_names: Branch names array.
        :param load_names: Load names array.
        :param generator_names: Generator names array.
        :param battery_names: Battery names array.
        :param shunt_like_names: Shunt names array.
        :param hvdc_names: HVDC names array.
        :param vsc_names: VSC names array.
        :param fuel_names: Fuel names array.
        :param emission_names: Emission names array.
        :param technology_names: Technology names array.
        :param fluid_node_names: Fluid node (reservoir) names array.
        :param fluid_path_names: Fluid path (river/conduit) names array.
        :param fluid_injection_names: Fluid injection (turbine/pump/p2x) names array.
        :param nt: Number of modeled time steps.
        :param n_stages: Number of SDDP stages.
        :param n_scenarios: Number of stochastic scenarios.
        :param time_array: Datetime array for the modeled horizon.
        :param bus_types: Bus types array.
        :param clustering_results: Optional clustering results.
        :return: None.
        """
        OptimalPowerFlowTimeSeriesResults.__init__(
            self,
            bus_names=bus_names,
            branch_names=branch_names,
            load_names=load_names,
            generator_names=generator_names,
            battery_names=battery_names,
            shunt_like_names=shunt_like_names,
            hvdc_names=hvdc_names,
            vsc_names=vsc_names,
            fuel_names=fuel_names,
            emission_names=emission_names,
            technology_names=technology_names,
            fluid_node_names=fluid_node_names,
            fluid_path_names=fluid_path_names,
            fluid_injection_names=fluid_injection_names,
            nt=nt,
            time_array=time_array,
            bus_types=bus_types,
            clustering_results=clustering_results,
        )

        self.name = "SDDP time series"
        self.study_results_type = StudyResultsType.Sddp

        self.n_stages: int = int(max(1, n_stages))
        self.n_scenarios: int = int(max(1, n_scenarios))

        n_fluid_node: int = len(fluid_node_names)
        nbat: int = len(battery_names)

        self.stage_start_indices: IntVec = np.zeros(self.n_stages, dtype=int)
        self.stage_end_indices: IntVec = np.zeros(self.n_stages, dtype=int)

        # Initialize the per-stage Benders cuts lists
        self.stage_cuts: List[List[SddpCut]] = list()
        s_idx: int
        for s_idx in range(self.n_stages):
            self.stage_cuts.append(list())

        self.lower_bounds: Vec = np.zeros(0, dtype=float)
        self.upper_bounds: Vec = np.zeros(0, dtype=float)

        self.stage_water_values: Mat = np.zeros((self.n_stages, n_fluid_node), dtype=float)
        self.stage_battery_values: Mat = np.zeros((self.n_stages, nbat), dtype=float)

        # Scenario-resolved 3D arrays: shape (nt, n_elm, n_scenarios)
        self.scenario_fluid_level: npt.NDArray[np.float64] = np.zeros(
            (nt, n_fluid_node, self.n_scenarios), dtype=float
        )
        self.scenario_fluid_value: npt.NDArray[np.float64] = np.zeros(
            (nt, n_fluid_node, self.n_scenarios), dtype=float
        )
        self.scenario_battery_energy: npt.NDArray[np.float64] = np.zeros(
            (nt, nbat, self.n_scenarios), dtype=float
        )
        self.scenario_battery_value: npt.NDArray[np.float64] = np.zeros(
            (nt, nbat, self.n_scenarios), dtype=float
        )
        self.scenario_total_cost: Mat = np.zeros((nt, self.n_scenarios), dtype=float)

        # Register SDDP-specific result tables
        self.available_results[ResultTypes.ReportsResults].append(ResultTypes.SddpBendersCuts)
        self.available_results[ResultTypes.ReportsResults].append(ResultTypes.SddpConvergence)
        self.available_results[ResultTypes.FluidNodeResults].append(ResultTypes.SddpStageWaterValue)
        self.available_results[ResultTypes.BatteryResults].append(ResultTypes.SddpStageBatteryValue)

    def evaluate_storage_values(
        self,
        stage_idx: int,
        battery_energy_mwh: Vec,
        fluid_level_m3: Vec,
    ) -> Tuple[float, Vec, Vec]:
        """
        Evaluate the learned Future Cost Function (FCF) at the end of ``stage_idx`` for any
        arbitrary reservoir fluid level and battery state of charge, returning the future cost
        and active marginal water and battery values.

        :param stage_idx: Stage index in ``0 .. n_stages - 1``.
        :param battery_energy_mwh: Battery energy vector in MWh of shape ``(n_batt,)``.
        :param fluid_level_m3: Reservoir fluid level vector in m3 of shape ``(n_fluid_node,)``.
        :return: Tuple ``(future_lp_cost, water_values_per_m3, battery_values_per_mwh)``.
        """
        if 0 <= stage_idx < len(self.stage_cuts):
            return evaluate_fcf_cuts(
                cuts=self.stage_cuts[stage_idx],
                battery_energy_mwh=battery_energy_mwh,
                fluid_level_m3=fluid_level_m3,
            )
        else:
            return (
                0.0,
                np.zeros(len(self.fluid_node_names), dtype=float),
                np.zeros(len(self.battery_names), dtype=float),
            )

    def cuts_to_dataframe(self) -> pd.DataFrame:
        """
        Export all learned Benders cuts across stages as a structured DataFrame.

        :return: Pandas DataFrame where each row is one Benders cut hyperplane.
        """
        columns: List[str] = ["Stage", "Iteration", "Trial", "Intercept_LP", "ExpectedCost_LP"]
        fn_name: str
        for fn_name in self.fluid_node_names:
            columns.append(f"WaterValue_{fn_name} (currency/m3)")
        bat_name: str
        for bat_name in self.battery_names:
            columns.append(f"BatteryValue_{bat_name} (currency/MWh)")

        rows: List[List[float]] = list()
        stage_idx: int
        cuts_at_stage: List[SddpCut]
        for stage_idx, cuts_at_stage in enumerate(self.stage_cuts):
            cut: SddpCut
            for cut in cuts_at_stage:
                row: List[float] = [
                    float(stage_idx),
                    float(cut.iteration),
                    float(cut.trial_idx),
                    float(cut.lp_intercept),
                    float(cut.expected_lp_cost),
                ]
                wv: float
                for wv in cut.water_values:
                    row.append(float(wv))
                bv: float
                for bv in cut.battery_values:
                    row.append(float(bv))
                rows.append(row)

        if len(rows) == 0:
            return pd.DataFrame(np.zeros((0, len(columns)), dtype=float), columns=columns)
        else:
            return pd.DataFrame(np.array(rows, dtype=float), columns=columns)

    def mdl(self, result_type: ResultTypes) -> ResultsTable:
        """
        Build a ``ResultsTable`` for the requested ``result_type``.

        :param result_type: Requested result enumeration entry.
        :return: ResultsTable instance.
        """
        if result_type == ResultTypes.SddpConvergence:
            n_it: int = len(self.lower_bounds)
            data: Mat = np.zeros((n_it, 2), dtype=float)
            if n_it > 0:
                data[:, 0] = self.lower_bounds
                data[:, 1] = self.upper_bounds
            else:
                pass
            idx_labels: List[str] = [f"Iter {i + 1}" for i in range(n_it)]
            return ResultsTable(
                data=data,
                index=np.array(idx_labels, dtype=str),
                idx_device_type=DeviceType.NoDevice,
                columns=np.array(["Lower Bound (LP)", "Upper Bound (LP)"], dtype=str),
                cols_device_type=DeviceType.NoDevice,
                title=str(result_type.value),
                ylabel="(LP cost units)",
                xlabel="Iteration",
                units="(LP cost units)",
            )

        elif result_type == ResultTypes.SddpStageWaterValue:
            stage_labels: List[str] = [f"Stage {s}" for s in range(self.n_stages)]
            return ResultsTable(
                data=self.stage_water_values,
                index=np.array(stage_labels, dtype=str),
                idx_device_type=DeviceType.NoDevice,
                columns=self.fluid_node_names,
                cols_device_type=DeviceType.FluidNodeDevice,
                title=str(result_type.value),
                ylabel="(currency / m3)",
                xlabel="Stage",
                units="(currency / m3)",
            )

        elif result_type == ResultTypes.SddpStageBatteryValue:
            stage_labels_b: List[str] = [f"Stage {s}" for s in range(self.n_stages)]
            return ResultsTable(
                data=self.stage_battery_values,
                index=np.array(stage_labels_b, dtype=str),
                idx_device_type=DeviceType.NoDevice,
                columns=self.battery_names,
                cols_device_type=DeviceType.BatteryDevice,
                title=str(result_type.value),
                ylabel="(currency / MWh)",
                xlabel="Stage",
                units="(currency / MWh)",
            )

        elif result_type == ResultTypes.SddpBendersCuts:
            df: pd.DataFrame = self.cuts_to_dataframe()
            row_labels: List[str] = [f"Cut {i}" for i in range(len(df))]
            return ResultsTable(
                data=df.to_numpy(dtype=float),
                index=np.array(row_labels, dtype=str),
                idx_device_type=DeviceType.NoDevice,
                columns=np.array(list(df.columns), dtype=str),
                cols_device_type=DeviceType.NoDevice,
                title=str(result_type.value),
                ylabel="",
                xlabel="",
                units="",
            )

        else:
            return super().mdl(result_type=result_type)
