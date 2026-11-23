# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

from typing import List
import numpy as np
import pandas as pd
import pytest

import VeraGridEngine.api as gce
from VeraGridEngine.Simulations.Clustering.clustering_results import ClusteringResults
from VeraGridEngine.Simulations.driver_handler import create_driver
from VeraGridEngine.IO.veragrid.pack_unpack import gather_model_as_jsons, parse_veragrid_data
from VeraGridEngine.data_logger import DataLogger
from VeraGridEngine.Simulations.Sddp.sddp_driver import build_scenario_transition_matrix


def _build_sddp_test_grid(
    n_hours: int = 24,
    n_scenarios: int = 1,
) -> gce.MultiCircuit:
    """
    Construct a 2-bus hydrothermal + battery test grid for SDDP unit tests.

    :param n_hours: Number of hourly steps.
    :param n_scenarios: Number of scenarios (1 = deterministic, 3 = Dry/Normal/Wet).
    :return: Configured MultiCircuit.
    """
    grid: gce.MultiCircuit = gce.MultiCircuit(name="SDDP_Unit_Test_Grid")
    dates: pd.DatetimeIndex = pd.date_range(
        start="2026-01-01 00:00:00",
        periods=n_hours,
        freq="1h",
    )
    grid.time_profile = dates

    if n_scenarios == 3:
        grid.scenarios = [
            gce.StochasticScenario(name="Dry_HighLoad", probability=0.25),
            gce.StochasticScenario(name="Normal", probability=0.50),
            gce.StochasticScenario(name="Wet_LowLoad", probability=0.25),
        ]
    else:
        grid.scenarios = [
            gce.StochasticScenario(name="Base", probability=1.0),
        ]

    bus_1: gce.Bus = gce.Bus(name="Bus_1_Hydro", Vnom=110.0)
    bus_2: gce.Bus = gce.Bus(name="Bus_2_Load", Vnom=110.0)
    grid.add_bus(bus_1)
    grid.add_bus(bus_2)
    grid.add_line(
        gce.Line(
            name="Line_1_2",
            bus_from=bus_1,
            bus_to=bus_2,
            r=0.005,
            x=0.05,
            rate=100.0,
        )
    )

    gen_hydro: gce.Generator = gce.Generator(
        name="Hydro_Turbine_Gen",
        P=0.0,
        Pmin=0.0,
        Pmax=50.0,
        Cost=0.0,
    )
    gen_base: gce.Generator = gce.Generator(
        name="Thermal_Base_Gen",
        P=20.0,
        Pmin=0.0,
        Pmax=35.0,
        Cost=35.0,
    )
    gen_peaker: gce.Generator = gce.Generator(
        name="Thermal_Peaker_Gen",
        P=10.0,
        Pmin=0.0,
        Pmax=80.0,
        Cost=95.0,
    )
    grid.add_generator(bus=bus_1, api_obj=gen_hydro)
    grid.add_generator(bus=bus_1, api_obj=gen_base)
    grid.add_generator(bus=bus_2, api_obj=gen_peaker)

    battery: gce.Battery = gce.Battery(
        name="Grid_Battery_1",
        P=0.0,
        Pmin=-25.0,
        Pmax=25.0,
        Cost=0.5,
        Enom=60.0,
        soc=0.50,
        min_soc=0.10,
        max_soc=0.95,
        charge_efficiency=0.95,
        discharge_efficiency=0.95,
    )
    grid.add_battery(bus=bus_2, api_obj=battery)

    upper_reservoir: gce.FluidNode = gce.FluidNode(
        name="Upper_Reservoir",
        min_level=1.0,
        max_level=10.0,
        min_soc=0.10,
        max_soc=1.00,
        current_level=2.2,
        spillage_cost=500.0,
        inflow=12.0,
        loss_factor=0.0,
        bus=bus_1,
    )
    downstream_sink: gce.FluidNode = gce.FluidNode(
        name="Downstream_River_Sink",
        min_level=0.0,
        max_level=50.0,
        min_soc=0.0,
        max_soc=1.0,
        current_level=5.0,
        spillage_cost=0.0,
        inflow=0.0,
        loss_factor=0.0,
    )
    grid.add_fluid_node(upper_reservoir)
    grid.add_fluid_node(downstream_sink)
    grid.add_fluid_path(
        gce.FluidPath(
            name="Tailrace_River_Path",
            source=upper_reservoir,
            target=downstream_sink,
            min_flow=0.0,
            max_flow=200.0,
            loss_factor=0.0,
        )
    )
    grid.add_fluid_turbine(
        upper_reservoir,
        gce.FluidTurbine(
            name="Hydro_Turbine_1",
            efficiency=0.90,
            max_flow_rate=45.0,
            plant=upper_reservoir,
            generator=gen_hydro,
        ),
    )

    load: gce.Load = gce.Load(name="City_Load", P=50.0, Q=10.0)
    grid.add_load(bus=bus_2, api_obj=load)

    grid.format_profiles(index=dates)
    grid.scenarios = grid.scenarios

    hours_vec: np.ndarray = np.arange(n_hours, dtype=float)
    base_load_mw: np.ndarray = (
        48.0
        + 18.0 * np.sin(2.0 * np.pi * (hours_vec - 6.0) / 24.0)
        + 12.0 * np.sin(4.0 * np.pi * (hours_vec - 4.0) / 24.0)
    )
    base_inflow_m3s: np.ndarray = 12.0 + 4.0 * np.cos(2.0 * np.pi * hours_vec / 24.0)
    base_cost_profile: np.ndarray = (
        32.0 + 3.0 * np.cos(2.0 * np.pi * hours_vec / 24.0) + 0.15 * hours_vec
    )
    peaker_cost_profile: np.ndarray = (
        90.0 + 15.0 * np.sin(2.0 * np.pi * (hours_vec - 7.0) / 24.0) + 0.25 * hours_vec
    )

    if n_scenarios == 3:
        load.P_prof.set(
            np.column_stack([1.10 * base_load_mw, 1.00 * base_load_mw, 0.90 * base_load_mw])
        )
        upper_reservoir.inflow_prof.set(
            np.column_stack(
                [0.40 * base_inflow_m3s, 1.00 * base_inflow_m3s, 1.80 * base_inflow_m3s]
            )
        )
        gen_base.Cost_prof.set(
            np.column_stack([base_cost_profile, base_cost_profile, base_cost_profile])
        )
        gen_peaker.Cost_prof.set(
            np.column_stack([peaker_cost_profile, peaker_cost_profile, peaker_cost_profile])
        )
    else:
        load.P_prof.set(base_load_mw)
        upper_reservoir.inflow_prof.set(base_inflow_m3s)
        gen_base.Cost_prof.set(base_cost_profile)
        gen_peaker.Cost_prof.set(peaker_cost_profile)

    return grid


def test_sddp_deterministic_equivalence() -> None:
    """
    Verify that 4-stage SDDP on a deterministic 24-hour hydrothermal + battery system
    converges to the exact monolithic 24-hour Linear OPF objective, deliverable storage
    trajectory, and Stage-0 marginal water and battery values.
    """
    grid: gce.MultiCircuit = _build_sddp_test_grid(n_hours=24, n_scenarios=1)

    opf_opts: gce.OptimalPowerFlowOptions = gce.OptimalPowerFlowOptions(
        zonal_grouping=gce.ZonalGrouping.NoGrouping,
        time_grouping=gce.TimeGrouping.NoGrouping,
        mip_solver=gce.MIPSolvers.HIGHS,
    )
    mono_drv: gce.OptimalPowerFlowTimeSeriesDriver = gce.OptimalPowerFlowTimeSeriesDriver(
        grid=grid,
        options=opf_opts,
        scn_idx=0,
    )
    mono_drv.run()

    sddp_opts: gce.SddpOptions = gce.SddpOptions(
        time_grouping=gce.TimeGrouping.NoGrouping,
        stage_length=6,
        zonal_grouping=gce.ZonalGrouping.NoGrouping,
        mip_solver=gce.MIPSolvers.HIGHS,
        max_iterations=25,
        n_forward_samples=1,
        convergence_tol=1e-5,
        discount_factor=1.0,
        risk_measure_lambda=0.0,
        opf_options=opf_opts,
    )
    sddp_res: gce.SddpResults = gce.sddp(grid=grid, options=sddp_opts)

    final_lb: float = float(sddp_res.lower_bounds[-1])
    final_ub: float = float(sddp_res.upper_bounds[-1])
    assert np.isclose(final_lb, final_ub, rtol=1e-5)

    # Combined deliverable storage in MWh (1 m3 = 1/3600 MWh + battery SoC * 0.95)
    turbine_eff_mwh_per_m3: float = 1.0 / 3600.0
    mono_deliv: np.ndarray = (
        mono_drv.results.fluid_node_current_level[:, 0] * turbine_eff_mwh_per_m3
        + mono_drv.results.battery_energy[:, 0] * 0.95
    )
    sddp_deliv: np.ndarray = (
        sddp_res.fluid_node_current_level[:, 0] * turbine_eff_mwh_per_m3
        + sddp_res.battery_energy[:, 0] * 0.95
    )
    assert np.allclose(mono_deliv, sddp_deliv, atol=1e-4)

    # Stage-0 Water Value and Battery Value equivalence
    assert np.isclose(
        mono_drv.results.fluid_node_fluid_value[0, 0],
        sddp_res.fluid_node_fluid_value[0, 0],
        atol=1e-5,
    )
    assert np.isclose(
        mono_drv.results.battery_energy_value[0, 0],
        sddp_res.battery_energy_value[0, 0],
        atol=1e-5,
    )


def test_sddp_coupling_into_short_term_opf() -> None:
    """
    Verify that passing Stage-0 Benders cuts learned by SDDP into a short-term (6-hour)
    OptimalPowerFlowTimeSeriesDriver eliminates the end-of-horizon storage emptying effect
    and matches the exact Stage-0 terminal storage of the full 24-hour optimal policy.
    """
    grid_24h: gce.MultiCircuit = _build_sddp_test_grid(n_hours=24, n_scenarios=1)
    sddp_opts: gce.SddpOptions = gce.SddpOptions(
        time_grouping=gce.TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=20,
        n_forward_samples=1,
        convergence_tol=1e-5,
    )
    sddp_res: gce.SddpResults = gce.sddp(grid=grid_24h, options=sddp_opts)
    stage0_cuts: List[gce.SddpCut] = sddp_res.export_cuts_for_stage(stage_idx=0)
    assert len(stage0_cuts) > 0

    first_6h_indices: np.ndarray = np.arange(0, 6, dtype=int)

    # 1. Myopic 6-hour OPF without SDDP cuts (empties storage at hour 5)
    myopic_opts: gce.OptimalPowerFlowOptions = gce.OptimalPowerFlowOptions(
        zonal_grouping=gce.ZonalGrouping.NoGrouping,
        time_grouping=gce.TimeGrouping.NoGrouping,
        mip_solver=gce.MIPSolvers.HIGHS,
        sddp_cuts=None,
    )
    myopic_drv: gce.OptimalPowerFlowTimeSeriesDriver = gce.OptimalPowerFlowTimeSeriesDriver(
        grid=grid_24h,
        options=myopic_opts,
        time_indices=first_6h_indices,
        scn_idx=0,
    )
    myopic_drv.run()

    # 2. Coupled 6-hour OPF with SDDP Stage-0 Benders cuts
    coupled_opts: gce.OptimalPowerFlowOptions = gce.OptimalPowerFlowOptions(
        zonal_grouping=gce.ZonalGrouping.NoGrouping,
        time_grouping=gce.TimeGrouping.NoGrouping,
        mip_solver=gce.MIPSolvers.HIGHS,
        sddp_cuts=stage0_cuts,
        sddp_discount_factor=1.0,
    )
    coupled_drv: gce.OptimalPowerFlowTimeSeriesDriver = gce.OptimalPowerFlowTimeSeriesDriver(
        grid=grid_24h,
        options=coupled_opts,
        time_indices=first_6h_indices,
        scn_idx=0,
    )
    coupled_drv.run()

    # Coupled 6h OPF preserves significantly more terminal water+battery storage than myopic 6h OPF
    turbine_eff_mwh_per_m3: float = 1.0 / 3600.0
    myopic_end_deliv: float = float(
        myopic_drv.results.fluid_node_current_level[-1, 0] * turbine_eff_mwh_per_m3
        + myopic_drv.results.battery_energy[-1, 0] * 0.95
    )
    coupled_end_deliv: float = float(
        coupled_drv.results.fluid_node_current_level[-1, 0] * turbine_eff_mwh_per_m3
        + coupled_drv.results.battery_energy[-1, 0] * 0.95
    )
    full24_end_stage0_deliv: float = float(
        sddp_res.fluid_node_current_level[5, 0] * turbine_eff_mwh_per_m3
        + sddp_res.battery_energy[5, 0] * 0.95
    )

    assert coupled_end_deliv > myopic_end_deliv + 20.0
    assert np.isclose(coupled_end_deliv, full24_end_stage0_deliv, atol=1e-4)


def test_sddp_risk_averse_cvar_and_bid_curves() -> None:
    """
    Verify Risk-Neutral vs. Risk-Averse CVaR SDDP on a 3-scenario grid, along with
    Future Cost Function evaluation, opportunity-cost bid curve export, and cut serialization.
    """
    grid: gce.MultiCircuit = _build_sddp_test_grid(n_hours=24, n_scenarios=3)

    rn_opts: gce.SddpOptions = gce.SddpOptions(
        time_grouping=gce.TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=15,
        n_forward_samples=4,
        convergence_tol=1e-3,
        risk_measure_lambda=0.0,
        random_seed=42,
    )
    rn_res: gce.SddpResults = gce.sddp(grid=grid, options=rn_opts)

    ra_opts: gce.SddpOptions = gce.SddpOptions(
        time_grouping=gce.TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=15,
        n_forward_samples=4,
        convergence_tol=1e-3,
        risk_measure_lambda=0.6,
        cvar_alpha=0.25,
        random_seed=42,
    )
    ra_res: gce.SddpResults = gce.sddp(grid=grid, options=ra_opts)

    # Risk-averse expected future cost at Stage 0 must dominate risk-neutral expected future cost
    fcf_rn, wv_rn, bv_rn = rn_res.evaluate_storage_values(
        stage_idx=0,
        battery_energy_mwh=np.array([25.0], dtype=float),
        fluid_level_m3=np.array([1.6e6, 5.0e6], dtype=float),
    )
    fcf_ra, wv_ra, bv_ra = ra_res.evaluate_storage_values(
        stage_idx=0,
        battery_energy_mwh=np.array([25.0], dtype=float),
        fluid_level_m3=np.array([1.6e6, 5.0e6], dtype=float),
    )
    assert fcf_ra >= fcf_rn - 1e-6
    assert wv_ra[0] >= wv_rn[0] - 1e-6
    assert bv_ra[0] >= bv_rn[0] - 1e-6

    # Bid curves generation and ResultTypes tables
    bid_df: pd.DataFrame = ra_res.to_bid_curves(stage_idx=0, n_blocks=8)
    assert len(bid_df) == 8 * (grid.get_fluid_nodes_number() + grid.get_batteries_number())
    assert np.all(bid_df["MarginalValue_Currency_per_MWh"].to_numpy() >= -1e-9)

    for rtype in (
        gce.ResultTypes.SddpConvergence,
        gce.ResultTypes.SddpStageWaterValue,
        gce.ResultTypes.SddpStageBatteryValue,
        gce.ResultTypes.SddpBendersCuts,
        gce.ResultTypes.SddpBidCurves,
    ):
        tbl = ra_res.mdl(rtype)
        assert tbl is not None

    # Cut dictionary round-trip serialization
    first_cut: gce.SddpCut = ra_res.stage_cuts[0][0]
    cut_dict = first_cut.to_dict()
    reconstructed_cut: gce.SddpCut = gce.SddpCut.from_dict(cut_dict)
    assert np.isclose(first_cut.lp_intercept, reconstructed_cut.lp_intercept)
    assert np.allclose(first_cut.lp_pi_fluid, reconstructed_cut.lp_pi_fluid)
    assert np.allclose(first_cut.lp_pi_battery_pu, reconstructed_cut.lp_pi_battery_pu)


def test_sddp_markov_terminal_salvage_and_cyclic() -> None:
    """
    Verify Markov transition matrix support, terminal salvage values, cyclic horizon
    wrap-around cuts, dominated cut pruning, and driver_handler registration.
    """
    grid: gce.MultiCircuit = _build_sddp_test_grid(n_hours=12, n_scenarios=3)

    # Persistent Markov transition matrix (Dry stays Dry with p=0.70, etc.)
    trans_mat: np.ndarray = np.array(
        [
            [0.70, 0.25, 0.05],
            [0.20, 0.60, 0.20],
            [0.05, 0.25, 0.70],
        ],
        dtype=float,
    )

    for from_idx, scenario_from in enumerate(grid.scenarios):
        for to_idx, scenario_to in enumerate(grid.scenarios):
            scenario_from.transition_probabilities.add_object(scenario_to, float(trans_mat[from_idx, to_idx]))

    opts: gce.SddpOptions = gce.SddpOptions(
        time_grouping=gce.TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=8,
        n_forward_samples=4,
        convergence_tol=1e-3,
        terminal_water_value=1e-4,
        terminal_battery_value=35.0,
        cyclic_horizon=True,
        prune_cuts=True,
        max_cuts_per_stage=6,
        random_seed=7,
    )
    res: gce.SddpResults = gce.sddp(grid=grid, options=opts)

    assert len(res.stage_cuts[0]) <= 6
    # Under persistent Markov transitions, Dry scenario (0) has higher future cost than Wet scenario (2)
    fcf_dry, wv_dry, _ = res.evaluate_storage_values(
        stage_idx=0,
        battery_energy_mwh=np.array([30.0], dtype=float),
        fluid_level_m3=np.array([1.8e6, 5.0e6], dtype=float),
        scn_idx=0,
    )
    fcf_wet, wv_wet, _ = res.evaluate_storage_values(
        stage_idx=0,
        battery_energy_mwh=np.array([30.0], dtype=float),
        fluid_level_m3=np.array([1.8e6, 5.0e6], dtype=float),
        scn_idx=2,
    )
    assert fcf_dry > fcf_wet
    assert wv_dry[0] >= wv_wet[0] - 1e-9

    # Terminal stage S-1 has non-zero water/battery valuation due to salvage + cyclic cuts
    fcf_term, wv_term, bv_term = res.evaluate_storage_values(
        stage_idx=res.n_stages - 1,
        battery_energy_mwh=np.array([20.0], dtype=float),
        fluid_level_m3=np.array([1.5e6, 5.0e6], dtype=float),
    )
    assert fcf_term > 0.0
    assert wv_term[0] > 0.0
    assert bv_term[0] > 0.0

    # Verify create_driver supports SimulationTypes.SDDP_run
    drv = create_driver(
        grid=grid,
        driver_tpe=gce.SimulationTypes.SDDP_run,
        time_indices=grid.get_all_time_indices(),
        scn_idx=0,
    )
    assert isinstance(drv, gce.SddpDriver)


def test_sddp_disables_discrete_options() -> None:
    """Disable discrete formulations before solving SDDP stages.

    :return: None.
    """
    grid: gce.MultiCircuit = _build_sddp_test_grid(n_hours=2)
    for mode in (gce.OpfDispatchMode.UnitCommitment, gce.OpfDispatchMode.GenerationExpansionPlanning):
        opf_options: gce.OptimalPowerFlowOptions = gce.OptimalPowerFlowOptions(
            add_losses_approximation=True, consider_time_up_down=True, dispatch_mode=mode)
        options: gce.SddpOptions = gce.SddpOptions(
            dispatch_mode=mode, opf_options=opf_options, max_iterations=1, n_forward_samples=1)
        driver: gce.SddpDriver = gce.SddpDriver(grid=grid, options=options)
        assert options.dispatch_mode == gce.OpfDispatchMode.Normal
        assert options.opf_options.dispatch_mode == gce.OpfDispatchMode.Normal
        assert not options.opf_options.add_losses_approximation
        assert not options.opf_options.consider_time_up_down
        assert "disabled" in str(driver.logger)
        driver.run()
        assert np.all(driver.results.converged)


def test_sddp_clustering_results_reach_driver_and_results() -> None:
    """Run SDDP on clustered indices and preserve the clustering metadata.

    :return: None.
    """
    grid: gce.MultiCircuit = _build_sddp_test_grid(n_hours=4)
    clusters: ClusteringResults = ClusteringResults(
        time_indices=np.array([0, 2], dtype=int),
        sampled_probabilities=np.array([0.5, 0.5]),
        time_array=grid.time_profile,
        original_sample_idx=np.array([0, 0, 1, 1], dtype=int),
    )
    driver: gce.SddpDriver = gce.SddpDriver(
        grid=grid,
        options=gce.SddpOptions(max_iterations=1, n_forward_samples=1),
        clustering_results=clusters,
    )
    driver.run()
    assert driver.clustering_results is clusters
    assert driver.results.clustering_results is clusters
    assert np.array_equal(driver.time_indices, clusters.time_indices)
    assert driver.results.generator_power.shape[0] == 2
    assert np.all(driver.results.converged)

    factory_driver = create_driver(grid=grid, driver_tpe=gce.SimulationTypes.SDDP_run,
                                   time_indices=grid.get_all_time_indices(), scn_idx=0,
                                   clustering_results=clusters)
    assert isinstance(factory_driver, gce.SddpDriver)
    assert factory_driver.clustering_results is clusters
    assert np.array_equal(factory_driver.time_indices, clusters.time_indices)


def test_sddp_stops_on_device_defined_integer_controls() -> None:
    """Do not produce SDDP cuts from an integer stage caused by an HVDC device.

    :return: None.
    """
    grid: gce.MultiCircuit = _build_sddp_test_grid(n_hours=2)
    grid.add_hvdc(gce.HvdcLine(bus_from=grid.buses[0], bus_to=grid.buses[1],
                               control_mode=gce.HvdcControlType.type_0_free, rate=50.0, angle_droop=1.0))
    driver: gce.SddpDriver = gce.SddpDriver(
        grid=grid, options=gce.SddpOptions(max_iterations=1, n_forward_samples=1))
    driver.run()
    assert not np.any(driver.results.converged)
    assert "device settings introduced integer variables" in str(driver.logger)


def test_sddp_par_inflow_generator_delays_and_cut_persistence(tmp_path) -> None:
    """
    Verify Periodic Autoregressive PAR(p) inflow scenario generation, cascaded river
    transport delay (`path_delay_steps`), JSON cut persistence (`save_cuts_json` /
    `load_cuts_json`), warm-starting via `SddpOptions(initial_cuts=...)`, and
    scenario quantile fan result tables (`P10`, `P50`, `P90`, `Mean`).
    """
    grid: gce.MultiCircuit = _build_sddp_test_grid(n_hours=24, n_scenarios=1)

    # 1. Fit PAR(2) model to baseline inflows and generate 3 synthetic scenarios + Markov matrix
    trans_mat: np.ndarray = gce.fit_and_generate_par_inflow_scenarios(
        grid=grid,
        n_scenarios=3,
        ar_order=2,
        period=6,
        cv=0.30,
        persistence=0.65,
        random_seed=99,
    )
    assert len(grid.scenarios) == 3
    assert trans_mat.shape == (3, 3)
    assert np.allclose(np.sum(trans_mat, axis=1), 1.0)
    assert grid.fluid_nodes[0].inflow_prof.shape == (24, 3)

    # 2. Run SDDP with a 2-step river travel time delay on the spillway path (index 0)
    opts: gce.SddpOptions = gce.SddpOptions(
        time_grouping=gce.TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=8,
        n_forward_samples=3,
        convergence_tol=1e-3,
        path_delay_steps={0: 2},
        random_seed=99,
    )
    res: gce.SddpResults = gce.sddp(grid=grid, options=opts)
    assert len(res.stage_cuts) == 4
    assert len(res.stage_cuts[0]) > 0

    # 3. Verify Scenario Quantile Fan Tables (P10 / P50 / P90 / Mean)
    for fan_rtype in (
        gce.ResultTypes.SddpScenarioFluidLevelFan,
        gce.ResultTypes.SddpScenarioWaterValueFan,
        gce.ResultTypes.SddpScenarioBatteryEnergyFan,
    ):
        fan_tbl = res.mdl(fan_rtype)
        assert fan_tbl is not None
        assert fan_tbl.data.shape[0] == 24
        assert fan_tbl.data.shape[1] % 4 == 0

    # 4. Save cuts to JSON and warm-start a new SDDP run from loaded cuts
    cuts_json_path: str = str(tmp_path / "sddp_cuts.json")
    res.save_cuts_json(cuts_json_path)
    loaded_cuts = gce.load_cuts_from_json(cuts_json_path)
    assert len(loaded_cuts) == len(res.stage_cuts)
    assert len(loaded_cuts[0]) == len(res.stage_cuts[0])

    warm_opts: gce.SddpOptions = gce.SddpOptions(
        time_grouping=gce.TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=2,
        n_forward_samples=3,
        convergence_tol=1e-3,
        path_delay_steps={0: 2},
        initial_cuts=loaded_cuts,
        random_seed=99,
    )
    warm_res: gce.SddpResults = gce.sddp(grid=grid, options=warm_opts)
    assert len(warm_res.stage_cuts[0]) >= len(loaded_cuts[0])
    assert warm_res.lower_bounds[0] >= res.lower_bounds[0] - 1e-6

    # 5. Verify session persistence declarations in SddpResults.data_variables
    for prop_name in ("lower_bounds", "upper_bounds", "stage_water_values", "stage_battery_values"):
        assert prop_name in warm_res.data_variables



def test_sddp_transitions_follow_circuit() -> None:
    """Keep transition associations and their scenario references across copy and load.

    :return: None.
    """
    grid: gce.MultiCircuit = _build_sddp_test_grid(n_hours=24)
    matrix: np.ndarray = gce.fit_and_generate_par_inflow_scenarios(grid=grid, n_scenarios=3, period=6)
    assert np.allclose(build_scenario_transition_matrix(grid), matrix)
    replacements: list[gce.StochasticScenario] = [scenario.copy() for scenario in grid.scenarios]
    grid.scenarios = replacements
    assert np.allclose(build_scenario_transition_matrix(grid), matrix)
    assert grid.scenarios[0].transition_probabilities.at_key(grid.scenarios[1].idtag).api_object is grid.scenarios[1]
    copied: gce.MultiCircuit = grid.copy()
    assert np.allclose(build_scenario_transition_matrix(copied), matrix)
    assert copied.scenarios[0].transition_probabilities.at_key(copied.scenarios[0].idtag).api_object is copied.scenarios[0]
    restored: gce.MultiCircuit = parse_veragrid_data(gather_model_as_jsons(grid), logger=DataLogger())
    assert np.allclose(build_scenario_transition_matrix(restored), matrix)
    assert restored.scenarios[0].transition_probabilities.at_key(restored.scenarios[0].idtag).api_object is restored.scenarios[0]
    restored.scenarios[0].transition_probabilities.at_key(restored.scenarios[0].idtag).value = 2.0
    with pytest.raises(ValueError, match="probability"):
        build_scenario_transition_matrix(restored)
    removed_id: str = restored.scenarios[1].idtag
    restored.remove_scenario(removed_id)
    assert all(scenario.transition_probabilities.at_key(removed_id) is None for scenario in restored.scenarios)


def test_legacy_sddp_transitions_are_migrated() -> None:
    """Load old transition device records into scenario associations.

    :return: None.
    """
    grid: gce.MultiCircuit = _build_sddp_test_grid(n_hours=2, n_scenarios=3)
    payload = gather_model_as_jsons(grid)
    payload["model_data"]["scenario_transition"] = [
        {"scenario_from": scenario.idtag, "scenario_to": scenario.idtag, "probability": 1.0}
        for scenario in grid.scenarios
    ]
    restored: gce.MultiCircuit = parse_veragrid_data(payload, logger=DataLogger())
    assert np.array_equal(build_scenario_transition_matrix(restored), np.eye(3))
