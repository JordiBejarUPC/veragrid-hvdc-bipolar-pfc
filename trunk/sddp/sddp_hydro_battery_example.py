# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

from typing import List, Dict
import numpy as np
import pandas as pd

from VeraGridEngine.api import (
    MultiCircuit,
    Bus,
    Line,
    Generator,
    Battery,
    Load,
    FluidNode,
    FluidTurbine,
    FluidPath,
    StochasticScenario,
    OptimalPowerFlowOptions,
    OptimalPowerFlowTimeSeriesDriver,
    SddpOptions,
    SddpDriver,
    TimeGrouping,
    ZonalGrouping,
    MIPSolvers,
)


def build_hydro_battery_grid(
    n_hours: int = 24,
    n_scenarios: int = 1,
) -> MultiCircuit:
    """
    Build a 2-bus hydrothermal + battery storage test system with optional
    stochastic inflow and load scenarios.

    System topology:
    - Bus 1 (Hydro + Base Thermal):
      * Upper Hydro Reservoir (FluidNode) -> FluidTurbine -> Hydro Generator (50 MW, cost=0 EUR/MWh)
      * River Channel (FluidPath) -> Downstream River Sink (FluidNode)
      * Base Thermal Generator (40 MW, cost=35 EUR/MWh)
    - Bus 2 (Load Center + Battery + Peaker):
      * Utility-scale Li-ion Battery (Enom=60 MWh, Pmax=25 MW, Pmin=-25 MW)
      * Peaker Gas Generator (80 MW, cost=95 EUR/MWh)
      * Electrical Load (time-varying profile)
    - Transmission Line Bus 1 -> Bus 2 (rate=100 MW)

    :param n_hours: Number of hourly time steps.
    :param n_scenarios: Number of stochastic scenarios (1 = deterministic, 3 = Dry/Normal/Wet).
    :return: Configured MultiCircuit instance.
    """
    grid: MultiCircuit = MultiCircuit(name="Hydro_Battery_SDDP_System")

    # 1. Configure time profile (hourly steps)
    dates: pd.DatetimeIndex = pd.date_range(
        start="2026-01-01 00:00:00",
        periods=n_hours,
        freq="1h",
    )
    grid.time_profile = dates

    # 2. Configure stochastic scenarios if n_scenarios > 1
    if n_scenarios == 3:
        scn_dry: StochasticScenario = StochasticScenario(
            name="Dry_HighLoad",
            probability=0.25,
        )
        scn_normal: StochasticScenario = StochasticScenario(
            name="Normal",
            probability=0.50,
        )
        scn_wet: StochasticScenario = StochasticScenario(
            name="Wet_LowLoad",
            probability=0.25,
        )
        grid.scenarios = [scn_dry, scn_normal, scn_wet]
    else:
        scn_base: StochasticScenario = StochasticScenario(
            name="Base",
            probability=1.0,
        )
        grid.scenarios = [scn_base]

    # 3. Electrical buses and transmission line
    bus_1: Bus = Bus(name="Bus_1_Hydro", Vnom=110.0)
    bus_2: Bus = Bus(name="Bus_2_Load", Vnom=110.0)
    grid.add_bus(bus_1)
    grid.add_bus(bus_2)

    line_12: Line = Line(
        name="Line_1_2",
        bus_from=bus_1,
        bus_to=bus_2,
        r=0.005,
        x=0.05,
        rate=100.0,
    )
    grid.add_line(line_12)

    # 4. Thermal generators and Hydro electrical generator
    gen_hydro: Generator = Generator(
        name="Hydro_Turbine_Gen",
        P=0.0,
        Pmin=0.0,
        Pmax=50.0,
        Cost=0.0,
    )
    gen_base: Generator = Generator(
        name="Thermal_Base_Gen",
        P=20.0,
        Pmin=0.0,
        Pmax=35.0,
        Cost=35.0,
    )
    gen_peaker: Generator = Generator(
        name="Thermal_Peaker_Gen",
        P=10.0,
        Pmin=0.0,
        Pmax=80.0,
        Cost=95.0,
    )
    grid.add_generator(bus=bus_1, api_obj=gen_hydro)
    grid.add_generator(bus=bus_1, api_obj=gen_base)
    grid.add_generator(bus=bus_2, api_obj=gen_peaker)

    # 5. Battery storage on Bus 2
    battery: Battery = Battery(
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

    # 6. Hydro Reservoir, Downstream Sink, River Path, and Fluid Turbine
    # Note: min_level, max_level, current_level are in hm3 (1 hm3 = 1e6 m3).
    upper_reservoir: FluidNode = FluidNode(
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
    downstream_sink: FluidNode = FluidNode(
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

    river_path: FluidPath = FluidPath(
        name="Tailrace_River_Path",
        source=upper_reservoir,
        target=downstream_sink,
        min_flow=0.0,
        max_flow=200.0,
        loss_factor=0.0,
    )
    grid.add_fluid_path(river_path)

    # Hydraulic efficiency = 0.90 p.u., max_flow_rate = 45 m3/s -> 50 m3/s full-gate flow for 50 MW (1 MW per m3/s)
    turbine: FluidTurbine = FluidTurbine(
        name="Hydro_Turbine_1",
        efficiency=0.90,
        max_flow_rate=45.0,
        plant=upper_reservoir,
        generator=gen_hydro,
    )
    grid.add_fluid_turbine(upper_reservoir, turbine)

    # 7. Electrical Load on Bus 2
    load: Load = Load(name="City_Load", P=50.0, Q=10.0)
    grid.add_load(bus=bus_2, api_obj=load)

    # Format profiles so all devices allocate profile arrays of shape (n_hours, n_scenarios)
    grid.format_profiles(index=dates)
    grid.scenarios = grid.scenarios

    # Populate hourly profiles across scenarios
    hours_vec: np.ndarray = np.arange(n_hours, dtype=float)
    # Daily double-peak load shape between 30 MW and 82 MW
    base_load_mw: np.ndarray = (
        48.0
        + 18.0 * np.sin(2.0 * np.pi * (hours_vec - 6.0) / 24.0)
        + 12.0 * np.sin(4.0 * np.pi * (hours_vec - 4.0) / 24.0)
    )
    base_inflow_m3s: np.ndarray = 12.0 + 4.0 * np.cos(2.0 * np.pi * hours_vec / 24.0)
    # Time-varying thermal marginal costs (EUR/MWh) reflecting diurnal fuel/market price shape
    base_cost_profile: np.ndarray = 32.0 + 3.0 * np.cos(2.0 * np.pi * hours_vec / 24.0) + 0.15 * hours_vec
    peaker_cost_profile: np.ndarray = (
        90.0
        + 15.0 * np.sin(2.0 * np.pi * (hours_vec - 7.0) / 24.0)
        + 0.25 * hours_vec
    )

    if n_scenarios == 3:
        load_matrix: np.ndarray = np.column_stack([
            1.10 * base_load_mw,   # Dry + High Load
            1.00 * base_load_mw,   # Normal
            0.90 * base_load_mw,   # Wet + Low Load
        ])
        inflow_matrix: np.ndarray = np.column_stack([
            0.40 * base_inflow_m3s,  # Dry inflow (40% of normal)
            1.00 * base_inflow_m3s,  # Normal inflow
            1.80 * base_inflow_m3s,  # Wet inflow (180% of normal)
        ])
        base_cost_matrix: np.ndarray = np.column_stack([
            base_cost_profile,
            base_cost_profile,
            base_cost_profile,
        ])
        peaker_cost_matrix: np.ndarray = np.column_stack([
            peaker_cost_profile,
            peaker_cost_profile,
            peaker_cost_profile,
        ])
        load.P_prof.set(load_matrix)
        upper_reservoir.inflow_prof.set(inflow_matrix)
        gen_base.Cost_prof.set(base_cost_matrix)
        gen_peaker.Cost_prof.set(peaker_cost_matrix)
    else:
        load.P_prof.set(base_load_mw)
        upper_reservoir.inflow_prof.set(base_inflow_m3s)
        gen_base.Cost_prof.set(base_cost_profile)
        gen_peaker.Cost_prof.set(peaker_cost_profile)

    return grid


def run_deterministic_verification() -> None:
    """
    Example 1: Deterministic Multi-Stage SDDP vs. Monolithic Full-Horizon OPF.
    Verifies that decomposing a 24-hour hydrothermal + battery problem into 4 stages
    of 6 hours each via Benders cuts converges to the exact monolithic LP optimum,
    reservoir trajectories, battery state of charge, water values, and battery energy values.

    :return: None.
    """
    print("=" * 84)
    print("EXAMPLE 1: Deterministic Multi-Stage SDDP vs. Monolithic Full-Horizon OPF")
    print("=" * 84)

    grid: MultiCircuit = build_hydro_battery_grid(n_hours=24, n_scenarios=1)

    # 1. Solve monolithic 24-hour Linear OPF Time Series
    opf_options: OptimalPowerFlowOptions = OptimalPowerFlowOptions(
        zonal_grouping=ZonalGrouping.NoGrouping,
        time_grouping=TimeGrouping.NoGrouping,
        mip_solver=MIPSolvers.HIGHS,
    )
    monolithic_driver: OptimalPowerFlowTimeSeriesDriver = OptimalPowerFlowTimeSeriesDriver(
        grid=grid,
        options=opf_options,
        scn_idx=0,
    )
    monolithic_driver.run()

    # 2. Solve 4-stage SDDP (4 stages x 6 hours = 24 hours)
    sddp_options: SddpOptions = SddpOptions(
        time_grouping=TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=25,
        n_forward_samples=1,
        convergence_tol=1e-5,
        discount_factor=1.0,
        risk_measure_lambda=0.0,
        opf_options=opf_options,
        random_seed=42,
    )
    sddp_driver: SddpDriver = SddpDriver(
        grid=grid,
        options=sddp_options,
    )
    sddp_driver.run()

    lb_final: float = float(sddp_driver.results.lower_bounds[-1])
    ub_final: float = float(sddp_driver.results.upper_bounds[-1])
    n_iters: int = len(sddp_driver.results.lower_bounds)

    print(f"SDDP converged in {n_iters} iterations:")
    print(f"  Final Lower Bound (Bellman Policy): {lb_final:12.4f} LP cost units")
    print(f"  Final Upper Bound (Simulated Cost): {ub_final:12.4f} LP cost units")
    print(f"  Relative Optimality Gap:            {abs(ub_final - lb_final) / max(1.0, abs(lb_final)):.2e}")

    # Compare state trajectories (Reservoir Level & Battery Energy)
    mono_res_hm3: np.ndarray = monolithic_driver.results.fluid_node_current_level[:, 0] / 1e6
    sddp_res_hm3: np.ndarray = sddp_driver.results.fluid_node_current_level[:, 0] / 1e6

    mono_batt_mwh: np.ndarray = monolithic_driver.results.battery_energy[:, 0]
    sddp_batt_mwh: np.ndarray = sddp_driver.results.battery_energy[:, 0]

    # Combined deliverable stored energy (MWh) at every hour:
    # E_deliverable(t) = eta_discharge * E_batt(t) + (1 / 3600 MWh/m3) * V_res(t)
    hydro_mwh_per_m3: float = 1.0 / 3600.0
    batt_dis_eff: float = 0.95
    mono_deliverable_mwh: np.ndarray = (
        batt_dis_eff * mono_batt_mwh
        + hydro_mwh_per_m3 * monolithic_driver.results.fluid_node_current_level[:, 0]
    )
    sddp_deliverable_mwh: np.ndarray = (
        batt_dis_eff * sddp_batt_mwh
        + hydro_mwh_per_m3 * sddp_driver.results.fluid_node_current_level[:, 0]
    )

    mono_wv_stage0: float = float(monolithic_driver.results.fluid_node_fluid_value[0, 0])
    sddp_wv_stage0: float = float(sddp_driver.results.fluid_node_fluid_value[0, 0])

    mono_bv_stage0: float = float(monolithic_driver.results.battery_energy_value[0, 0])
    sddp_bv_stage0: float = float(sddp_driver.results.battery_energy_value[0, 0])

    deliverable_max_diff: float = float(np.max(np.abs(mono_deliverable_mwh - sddp_deliverable_mwh)))
    terminal_res_diff: float = float(abs(mono_res_hm3[-1] - sddp_res_hm3[-1]))
    terminal_batt_diff: float = float(abs(mono_batt_mwh[-1] - sddp_batt_mwh[-1]))
    wv_stage0_diff: float = float(abs(mono_wv_stage0 - sddp_wv_stage0))
    bv_stage0_diff: float = float(abs(mono_bv_stage0 - sddp_bv_stage0))

    print("\nTrajectory & Marginal Value Verification (Monolithic OPF vs. 4-Stage SDDP):")
    print(f"  Max Combined Stored Energy Diff:     {deliverable_max_diff:.6e} MWh")
    print(f"  Terminal Reservoir Level Difference: {terminal_res_diff:.6e} hm3")
    print(f"  Terminal Battery Energy Difference:  {terminal_batt_diff:.6e} MWh")
    print(f"  Stage-0 Water Value (Mono / SDDP):   {mono_wv_stage0:.6f} / {sddp_wv_stage0:.6f} EUR/m3 "
          f"(diff={wv_stage0_diff:.2e})")
    print(f"  Stage-0 Battery Val (Mono / SDDP):   {mono_bv_stage0:.4f} / {sddp_bv_stage0:.4f} EUR/MWh "
          f"(diff={bv_stage0_diff:.2e})")

    assert np.isclose(lb_final, ub_final, rtol=1e-4), "SDDP LB and UB did not converge!"
    assert deliverable_max_diff < 1e-4, f"Combined deliverable storage trajectory mismatch: {deliverable_max_diff}"
    assert terminal_res_diff < 1e-5, f"Terminal reservoir level mismatch: {terminal_res_diff}"
    assert terminal_batt_diff < 1e-4, f"Terminal battery energy mismatch: {terminal_batt_diff}"
    assert wv_stage0_diff < 1e-6, f"Stage-0 water value mismatch: {wv_stage0_diff}"
    assert bv_stage0_diff < 1e-4, f"Stage-0 battery value mismatch: {bv_stage0_diff}"


def run_stochastic_sddp_example() -> None:
    """
    Example 2: Multi-Scenario Stochastic SDDP (Dry / Normal / Wet Inflows & Load)
    comparing Risk-Neutral SDDP and Risk-Averse Nested CVaR SDDP.

    Demonstrates:
    - Stage-by-stage Expected Water Value (EUR/m3 and EUR/MWh equivalent)
    - Stage-by-stage Expected Battery Energy Value (EUR/MWh)
    - Extracting the Benders Future Cost Function (FCF) cuts table
    - Querying marginal water and battery values at arbitrary storage states

    :return: None.
    """
    print("\n" + "=" * 84)
    print("EXAMPLE 2: Multi-Scenario Stochastic SDDP (Dry / Normal / Wet Scenarios)")
    print("=" * 84)

    grid: MultiCircuit = build_hydro_battery_grid(n_hours=24, n_scenarios=3)
    opf_options: OptimalPowerFlowOptions = OptimalPowerFlowOptions(
        zonal_grouping=ZonalGrouping.NoGrouping,
        time_grouping=TimeGrouping.NoGrouping,
        mip_solver=MIPSolvers.HIGHS,
    )

    # 2A. Risk-Neutral SDDP (lambda = 0.0)
    rn_options: SddpOptions = SddpOptions(
        time_grouping=TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=30,
        n_forward_samples=6,
        convergence_tol=1e-3,
        discount_factor=1.0,
        risk_measure_lambda=0.0,
        cvar_alpha=0.25,
        opf_options=opf_options,
        random_seed=123,
    )
    rn_driver: SddpDriver = SddpDriver(grid=grid, options=rn_options)
    rn_driver.run()

    # 2B. Risk-Averse Nested CVaR SDDP (lambda = 0.6, alpha = 0.25)
    ra_options: SddpOptions = SddpOptions(
        time_grouping=TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=30,
        n_forward_samples=6,
        convergence_tol=1e-3,
        discount_factor=1.0,
        risk_measure_lambda=0.6,
        cvar_alpha=0.25,
        opf_options=opf_options,
        random_seed=123,
    )
    ra_driver: SddpDriver = SddpDriver(grid=grid, options=ra_options)
    ra_driver.run()

    print(f"Risk-Neutral SDDP Lower Bound: {rn_driver.results.lower_bounds[-1]:10.2f} LP units "
          f"(Iterations: {len(rn_driver.results.lower_bounds)})")
    print(f"Risk-Averse  SDDP Lower Bound: {ra_driver.results.lower_bounds[-1]:10.2f} LP units "
          f"(Iterations: {len(ra_driver.results.lower_bounds)})")

    # Convert water value from LP dual units ((EUR/Sbase)/m3) to equivalent EUR/MWh:
    # 50 MW / (45 m3/s / 0.90) = 1.0 MW per m3/s = (1.0 / 3600.0) MWh/m3
    turbine_eff_mwh_per_m3: float = 1.0 / 3600.0
    sbase: float = float(grid.Sbase)

    stage_summary_rows: List[Dict[str, float | str]] = list()
    n_stages: int = rn_driver.results.stage_water_values.shape[0]
    for s in range(n_stages):
        rn_wv_m3: float = float(rn_driver.results.stage_water_values[s, 0])
        ra_wv_m3: float = float(ra_driver.results.stage_water_values[s, 0])
        rn_wv_mwh: float = (rn_wv_m3 * sbase) / turbine_eff_mwh_per_m3
        ra_wv_mwh: float = (ra_wv_m3 * sbase) / turbine_eff_mwh_per_m3
        rn_bv_mwh: float = float(rn_driver.results.stage_battery_values[s, 0])
        ra_bv_mwh: float = float(ra_driver.results.stage_battery_values[s, 0])
        stage_summary_rows.append({
            "Stage": f"Stage {s} (h={s * 6}..{s * 6 + 5})",
            "RN Water Val [LP/m3]": rn_wv_m3,
            "RA Water Val [LP/m3]": ra_wv_m3,
            "RN Water Val [EUR/MWh_eq]": rn_wv_mwh,
            "RA Water Val [EUR/MWh_eq]": ra_wv_mwh,
            "RN Battery Val [EUR/MWh]": rn_bv_mwh,
            "RA Battery Val [EUR/MWh]": ra_bv_mwh,
        })

    stage_df: pd.DataFrame = pd.DataFrame(stage_summary_rows)
    print("\nStage-Boundary Water Values & Battery Energy Values (Risk-Neutral vs. Risk-Averse CVaR):")
    print(stage_df.to_string(index=False))

    # Query Future Cost Function and marginal storage values at different reservoir states at Stage 0
    print("\nQuerying Stage 0 Future Cost Function & Marginal Values across Reservoir Levels:")
    test_levels_hm3: List[float] = [1.20, 1.80, 2.20, 3.00]
    for lvl_hm3 in test_levels_hm3:
        f_cost, wv_vec, bv_vec = ra_driver.results.evaluate_storage_values(
            stage_idx=0,
            battery_energy_mwh=np.array([30.0], dtype=float),
            fluid_level_m3=np.array([lvl_hm3 * 1e6, 5.0 * 1e6], dtype=float),
        )
        wv_equiv_mwh: float = (float(wv_vec[0]) * sbase) / turbine_eff_mwh_per_m3
        print(
            f"  Reservoir = {lvl_hm3:4.2f} hm3, Battery = 30.0 MWh -> "
            f"Future Cost = {f_cost * sbase:9.2f} EUR | "
            f"Water Value = {wv_vec[0]:.6f} LP/m3 ({wv_equiv_mwh:6.2f} EUR/MWh) | "
            f"Battery Value = {bv_vec[0]:6.2f} EUR/MWh"
        )

    cuts_df: pd.DataFrame = ra_driver.results.cuts_to_dataframe()
    print(f"\nTotal Benders cuts generated (Risk-Averse policy): {len(cuts_df)}")
    print(cuts_df.tail(8).to_string(index=False))


def run_advanced_sddp_features() -> None:
    """
    Example 3: Advanced SDDP Workflows:
    - Coupling learned SDDP Benders cuts into a short-term (6-hour) OptimalPowerFlowTimeSeriesDriver
    - Persistent Markov-Chain Scenario Transition Matrix + Cyclic Horizon + Cut Pruning
    - Opportunity-Cost Market Bid Curve export via ``results.to_bid_curves(...)``

    :return: None.
    """
    print("\n" + "=" * 84)
    print("EXAMPLE 3: Coupled Short-Term OPF, Markov Transitions, Cyclic Horizon & Bid Curves")
    print("=" * 84)

    grid: MultiCircuit = build_hydro_battery_grid(n_hours=24, n_scenarios=3)
    trans_mat: np.ndarray = np.array(
        [
            [0.75, 0.20, 0.05],
            [0.20, 0.60, 0.20],
            [0.05, 0.20, 0.75],
        ],
        dtype=float,
    )

    adv_opts: SddpOptions = SddpOptions(
        time_grouping=TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=20,
        n_forward_samples=6,
        convergence_tol=1e-3,
        risk_measure_lambda=0.6,
        cvar_alpha=0.25,
        cyclic_horizon=True,
        prune_cuts=True,
        max_cuts_per_stage=25,
        transition_matrix=trans_mat,
        random_seed=42,
    )
    adv_drv: SddpDriver = SddpDriver(grid=grid, options=adv_opts)
    adv_drv.run()

    # 1. Couple Stage-0 Benders cuts into a 6-hour Short-Term OPF run
    idx_6h: np.ndarray = np.arange(0, 6, dtype=int)
    coupled_opf_opts: OptimalPowerFlowOptions = OptimalPowerFlowOptions(
        zonal_grouping=ZonalGrouping.NoGrouping,
        time_grouping=TimeGrouping.NoGrouping,
        mip_solver=MIPSolvers.HIGHS,
        sddp_cuts=adv_drv.results.export_cuts_for_stage(stage_idx=0, scn_idx=0),
        sddp_discount_factor=1.0,
    )
    coupled_opf_drv: OptimalPowerFlowTimeSeriesDriver = OptimalPowerFlowTimeSeriesDriver(
        grid=grid,
        options=coupled_opf_opts,
        time_indices=idx_6h,
        scn_idx=0,
    )
    coupled_opf_drv.run()
    print(
        f"Coupled 6h Short-Term OPF Terminal Reservoir Volume (h=5): "
        f"{coupled_opf_drv.results.fluid_node_current_level[-1, 0] / 1e6:.4f} hm3, "
        f"Battery SoC: {coupled_opf_drv.results.battery_energy[-1, 0]:.2f} MWh"
    )

    # 2. Export Opportunity-Cost Bid Curves at Stage 0
    bid_df: pd.DataFrame = adv_drv.results.to_bid_curves(stage_idx=0, n_blocks=6)
    print("\nExported Opportunity-Cost Market Bid Curves (Stage 0):")
    print(bid_df.to_string(index=False))


if __name__ == "__main__":
    run_deterministic_verification()
    run_stochastic_sddp_example()
    run_advanced_sddp_features()
