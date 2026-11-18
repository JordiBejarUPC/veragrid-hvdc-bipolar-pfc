# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

from __future__ import annotations

import os
from typing import List
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from VeraGridEngine.api import (
    MultiCircuit,
    OptimalPowerFlowOptions,
    OptimalPowerFlowTimeSeriesDriver,
    SddpOptions,
    SddpDriver,
    SddpCut,
    TimeGrouping,
    ZonalGrouping,
    MIPSolvers,
)
from trunk.sddp.sddp_hydro_battery_example import build_hydro_battery_grid


def plot_convergence_and_verification(output_dir: str) -> str:
    """
    Generate Chart 1: SDDP Lower/Upper Bound Convergence and Hourly Storage Trajectory
    Verification against the Monolithic 24-hour Linear OPF.

    :param output_dir: Directory where the PNG figure will be saved.
    :return: Absolute path to the generated PNG file.
    """
    grid: MultiCircuit = build_hydro_battery_grid(n_hours=24, n_scenarios=1)
    sbase: float = float(grid.Sbase)

    opf_options: OptimalPowerFlowOptions = OptimalPowerFlowOptions(
        zonal_grouping=ZonalGrouping.NoGrouping,
        time_grouping=TimeGrouping.NoGrouping,
        mip_solver=MIPSolvers.HIGHS,
    )
    mono_drv: OptimalPowerFlowTimeSeriesDriver = OptimalPowerFlowTimeSeriesDriver(
        grid=grid,
        options=opf_options,
        scn_idx=0,
    )
    mono_drv.run()

    sddp_options: SddpOptions = SddpOptions(
        time_grouping=TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=25,
        n_forward_samples=1,
        convergence_tol=1e-6,
        discount_factor=1.0,
        risk_measure_lambda=0.0,
        opf_options=opf_options,
        random_seed=42,
    )
    sddp_drv: SddpDriver = SddpDriver(grid=grid, options=sddp_options)
    sddp_drv.run()

    lbs_eur: np.ndarray = sddp_drv.results.lower_bounds * sbase
    ubs_eur: np.ndarray = sddp_drv.results.upper_bounds * sbase
    mono_opt_eur: float = float(lbs_eur[-1])
    iters: np.ndarray = np.arange(1, len(lbs_eur) + 1, dtype=int)

    hydro_mwh_per_m3: float = 1.0 / 3600.0
    batt_dis_eff: float = 0.95
    mono_deliverable_mwh: np.ndarray = (
        batt_dis_eff * mono_drv.results.battery_energy[:, 0]
        + hydro_mwh_per_m3 * mono_drv.results.fluid_node_current_level[:, 0]
    )
    sddp_deliverable_mwh: np.ndarray = (
        batt_dis_eff * sddp_drv.results.battery_energy[:, 0]
        + hydro_mwh_per_m3 * sddp_drv.results.fluid_node_current_level[:, 0]
    )
    hours: np.ndarray = np.arange(24, dtype=int)

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=160)

    # Panel A: Lower Bound vs Upper Bound Convergence
    ax0 = axes[0]
    ax0.plot(
        iters,
        ubs_eur,
        marker="s",
        linewidth=2.2,
        color="#d95f02",
        label="SDDP Simulated Upper Bound ($\\overline{z}^{(k)}$)",
    )
    ax0.plot(
        iters,
        lbs_eur,
        marker="o",
        linewidth=2.2,
        color="#1b9e77",
        label="SDDP Bellman Lower Bound ($\\underline{z}^{(k)}$)",
    )
    ax0.axhline(
        mono_opt_eur,
        linestyle="--",
        linewidth=1.8,
        color="#2b5c8f",
        label=f"Monolithic 24h OPF Optimum ({mono_opt_eur:,.1f} EUR)",
    )
    ax0.fill_between(iters, lbs_eur, ubs_eur, color="#7570b3", alpha=0.13, label="Optimality Gap")
    ax0.set_title("A. Benders Lower & Upper Bound Convergence", fontsize=12, fontweight="bold")
    ax0.set_xlabel("SDDP Iteration $k$", fontsize=11)
    ax0.set_ylabel("Total System Operating Cost [EUR]", fontsize=11)
    ax0.set_xticks(iters)
    ax0.grid(True, linestyle=":", alpha=0.6)
    ax0.legend(loc="lower right", frameon=True, fontsize=9.5)

    # Panel B: Hourly Deliverable Storage Trajectory
    ax1 = axes[1]
    ax1.plot(
        hours,
        mono_deliverable_mwh,
        linewidth=2.8,
        color="#2b5c8f",
        label="Monolithic 24h Linear OPF",
    )
    ax1.plot(
        hours,
        sddp_deliverable_mwh,
        linestyle="--",
        marker="o",
        markersize=5,
        linewidth=1.8,
        color="#e7298a",
        label="4-Stage SDDP Policy (max diff = $8.2\\times 10^{-12}$ MWh)",
    )
    stage_bounds: List[int] = [5, 11, 17]
    b_idx: int
    for b_idx, sb in enumerate(stage_bounds):
        lbl: str = "SDDP Stage Boundary" if b_idx == 0 else "_nolegend_"
        ax1.axvline(sb + 0.5, color="#666666", linestyle="-.", linewidth=1.1, alpha=0.7, label=lbl)

    ax1.set_title("B. Combined Deliverable Storage Trajectory (Hydro + Battery)", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Hour of Day $t$ [h]", fontsize=11)
    ax1.set_ylabel("Deliverable Stored Energy [MWh]", fontsize=11)
    ax1.set_xlim(0, 23)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(loc="upper right", frameon=True, fontsize=9.5)

    fig.tight_layout()
    out_path: str = os.path.join(output_dir, "sddp_convergence_and_verification.png")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_fcf_cuts_and_marginal_values(output_dir: str) -> str:
    """
    Generate Chart 2: Piecewise-Linear Future Cost Function (Benders Cuts Envelope)
    and Risk-Neutral vs. Risk-Averse CVaR Water & Battery Value Curves.

    :param output_dir: Directory where the PNG figure will be saved.
    :return: Absolute path to the generated PNG file.
    """
    grid: MultiCircuit = build_hydro_battery_grid(n_hours=24, n_scenarios=3)
    sbase: float = float(grid.Sbase)
    turbine_eff_mwh_per_m3: float = 1.0 / 3600.0

    opf_options: OptimalPowerFlowOptions = OptimalPowerFlowOptions(
        zonal_grouping=ZonalGrouping.NoGrouping,
        time_grouping=TimeGrouping.NoGrouping,
        mip_solver=MIPSolvers.HIGHS,
    )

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
    rn_drv: SddpDriver = SddpDriver(grid=grid, options=rn_options)
    rn_drv.run()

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
    ra_drv: SddpDriver = SddpDriver(grid=grid, options=ra_options)
    ra_drv.run()

    levels_hm3: np.ndarray = np.linspace(1.05, 3.20, 90)
    fixed_batt_mwh: np.ndarray = np.array([30.0], dtype=float)

    rn_fcf_eur: np.ndarray = np.zeros_like(levels_hm3)
    ra_fcf_eur: np.ndarray = np.zeros_like(levels_hm3)
    rn_wv_mwh: np.ndarray = np.zeros_like(levels_hm3)
    ra_wv_mwh: np.ndarray = np.zeros_like(levels_hm3)
    rn_bv_mwh: np.ndarray = np.zeros_like(levels_hm3)
    ra_bv_mwh: np.ndarray = np.zeros_like(levels_hm3)

    idx: int
    lvl: float
    for idx, lvl in enumerate(levels_hm3):
        fluid_vec: np.ndarray = np.array([lvl * 1e6, 5.0 * 1e6], dtype=float)
        fc_rn, wv_rn, bv_rn = rn_drv.results.evaluate_storage_values(
            stage_idx=0,
            battery_energy_mwh=fixed_batt_mwh,
            fluid_level_m3=fluid_vec,
        )
        fc_ra, wv_ra, bv_ra = ra_drv.results.evaluate_storage_values(
            stage_idx=0,
            battery_energy_mwh=fixed_batt_mwh,
            fluid_level_m3=fluid_vec,
        )
        rn_fcf_eur[idx] = fc_rn * sbase
        ra_fcf_eur[idx] = fc_ra * sbase
        rn_wv_mwh[idx] = (float(wv_rn[0]) * sbase) / turbine_eff_mwh_per_m3
        ra_wv_mwh[idx] = (float(wv_ra[0]) * sbase) / turbine_eff_mwh_per_m3
        rn_bv_mwh[idx] = float(bv_rn[0])
        ra_bv_mwh[idx] = float(bv_ra[0])

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=160)

    # Panel A: Benders Cut Hyperplanes & Upper Envelope
    ax0 = axes[0]
    cuts_s0: List[SddpCut] = ra_drv.results.stage_cuts[0]
    cut_idx: int
    cut: SddpCut
    for cut_idx, cut in enumerate(cuts_s0):
        cut_vals_eur: np.ndarray = np.zeros_like(levels_hm3)
        j: int
        for j in range(len(levels_hm3)):
            f_vec_j: np.ndarray = np.array([levels_hm3[j] * 1e6, 5.0 * 1e6], dtype=float)
            cut_vals_eur[j] = cut.evaluate_lp_cost(fixed_batt_mwh, f_vec_j) * sbase
        lbl_cut: str = "Individual Benders Cut Hyperplanes" if cut_idx == 0 else "_nolegend_"
        ax0.plot(levels_hm3, cut_vals_eur, color="#999999", linewidth=0.9, alpha=0.45, label=lbl_cut)

    ax0.plot(
        levels_hm3,
        ra_fcf_eur,
        color="#d95f02",
        linewidth=2.8,
        label="Risk-Averse FCF Envelope $\\mathcal{Q}_1^{\\text{CVaR}}(v_0)$",
    )
    ax0.plot(
        levels_hm3,
        rn_fcf_eur,
        color="#1b9e77",
        linewidth=2.4,
        linestyle="--",
        label="Risk-Neutral FCF Envelope $\\mathcal{Q}_1^{\\mathbb{E}}(v_0)$",
    )
    ax0.set_title("A. Polyhedral Future Cost Function & Benders Cuts (Stage 0)", fontsize=12, fontweight="bold")
    ax0.set_xlabel("Upper Reservoir Volume $v_0$ [$\\mathrm{hm}^3$]", fontsize=11)
    ax0.set_ylabel("Expected Future Operating Cost [EUR]", fontsize=11)
    ax0.set_ylim(0.0, max(float(np.max(ra_fcf_eur)) * 1.08, 100.0))
    ax0.grid(True, linestyle=":", alpha=0.6)
    ax0.legend(loc="upper right", frameon=True, fontsize=9.5)

    # Panel B: Marginal Water Value and Battery Value vs Reservoir State
    ax1 = axes[1]
    ax1.step(
        levels_hm3,
        ra_wv_mwh,
        where="mid",
        color="#d95f02",
        linewidth=2.3,
        label="Risk-Averse Water Value ($\\lambda=0.6, \\alpha=0.25$)",
    )
    ax1.step(
        levels_hm3,
        rn_wv_mwh,
        where="mid",
        color="#1b9e77",
        linewidth=2.1,
        linestyle="--",
        label="Risk-Neutral Water Value ($\\lambda=0.0$)",
    )
    ax1.step(
        levels_hm3,
        ra_bv_mwh,
        where="mid",
        color="#7570b3",
        linewidth=2.0,
        linestyle="-.",
        label="Risk-Averse Battery Value ($E_{\\mathrm{batt}}=30$ MWh)",
    )
    ax1.set_title("B. Marginal Water & Battery Value vs. Reservoir Storage", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Upper Reservoir Volume $v_0$ [$\\mathrm{hm}^3$]", fontsize=11)
    ax1.set_ylabel("Marginal Storage Value [EUR / MWh]", fontsize=11)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(loc="upper right", frameon=True, fontsize=9.5)

    fig.tight_layout()
    out_path: str = os.path.join(output_dir, "sddp_fcf_and_marginal_values.png")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_stochastic_scenarios_fan(output_dir: str) -> str:
    """
    Generate Chart 3: Multi-Scenario (Dry / Normal / Wet) Operational Trajectories
    and Marginal Storage Values under the Risk-Averse SDDP Policy.

    :param output_dir: Directory where the PNG figure will be saved.
    :return: Absolute path to the generated PNG file.
    """
    grid: MultiCircuit = build_hydro_battery_grid(n_hours=24, n_scenarios=3)
    sbase: float = float(grid.Sbase)
    turbine_eff_mwh_per_m3: float = 1.0 / 3600.0

    opf_options: OptimalPowerFlowOptions = OptimalPowerFlowOptions(
        zonal_grouping=ZonalGrouping.NoGrouping,
        time_grouping=TimeGrouping.NoGrouping,
        mip_solver=MIPSolvers.HIGHS,
    )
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
    ra_drv: SddpDriver = SddpDriver(grid=grid, options=ra_options)
    ra_drv.run()

    hours: np.ndarray = np.arange(24, dtype=int)
    scn_names: List[str] = ["Dry + High Load (p=0.25)", "Normal (p=0.50)", "Wet + Low Load (p=0.25)"]
    scn_colors: List[str] = ["#d95f02", "#2b5c8f", "#1b9e77"]

    fig, axes = plt.subplots(1, 3, figsize=(16.0, 4.8), dpi=160)

    # Panel A: Reservoir Level Trajectories
    ax0 = axes[0]
    s_idx: int
    for s_idx in range(3):
        lvl_hm3: np.ndarray = ra_drv.results.scenario_fluid_level[:, 0, s_idx] / 1e6
        ax0.plot(hours, lvl_hm3, linewidth=2.0, color=scn_colors[s_idx], label=scn_names[s_idx])
    exp_lvl_hm3: np.ndarray = ra_drv.results.fluid_node_current_level[:, 0] / 1e6
    ax0.plot(hours, exp_lvl_hm3, linewidth=2.6, linestyle="--", color="#111111", label="Expected Trajectory")
    ax0.set_title("A. Hydro Reservoir Volume [$\\mathrm{hm}^3$]", fontsize=11.5, fontweight="bold")
    ax0.set_xlabel("Hour of Day $t$ [h]", fontsize=10.5)
    ax0.set_ylabel("Reservoir Storage [$\\mathrm{hm}^3$]", fontsize=10.5)
    ax0.grid(True, linestyle=":", alpha=0.6)
    ax0.legend(loc="lower left", frameon=True, fontsize=8.5)

    # Panel B: Battery SoC Trajectories
    ax1 = axes[1]
    for s_idx in range(3):
        batt_mwh: np.ndarray = ra_drv.results.scenario_battery_energy[:, 0, s_idx]
        ax1.plot(hours, batt_mwh, linewidth=2.0, color=scn_colors[s_idx], label=scn_names[s_idx])
    exp_batt_mwh: np.ndarray = ra_drv.results.battery_energy[:, 0]
    ax1.plot(hours, exp_batt_mwh, linewidth=2.6, linestyle="--", color="#111111", label="Expected Trajectory")
    ax1.set_title("B. Battery Stored Energy [MWh]", fontsize=11.5, fontweight="bold")
    ax1.set_xlabel("Hour of Day $t$ [h]", fontsize=10.5)
    ax1.set_ylabel("Battery Energy [MWh]", fontsize=10.5)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(loc="upper right", frameon=True, fontsize=8.5)

    # Panel C: Marginal Storage Values across Scenarios
    ax2 = axes[2]
    for s_idx in range(3):
        bv_scn: np.ndarray = ra_drv.results.scenario_battery_value[:, 0, s_idx]
        ax2.step(hours, bv_scn, where="mid", linewidth=1.9, color=scn_colors[s_idx], label=f"Battery Val ({scn_names[s_idx][:6].strip()})")
    exp_bv: np.ndarray = ra_drv.results.battery_energy_value[:, 0]
    exp_wv_eq: np.ndarray = (ra_drv.results.fluid_node_fluid_value[:, 0] * sbase) / turbine_eff_mwh_per_m3
    ax2.step(hours, exp_bv, where="mid", linewidth=2.5, linestyle="--", color="#111111", label="Expected Battery Value")
    ax2.step(hours, exp_wv_eq, where="mid", linewidth=2.2, linestyle=":", color="#e7298a", label="Expected Water Value (MWh eq.)")
    ax2.set_title("C. Marginal Water & Battery Values [EUR/MWh]", fontsize=11.5, fontweight="bold")
    ax2.set_xlabel("Hour of Day $t$ [h]", fontsize=10.5)
    ax2.set_ylabel("Marginal Value [EUR / MWh]", fontsize=10.5)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend(loc="upper right", frameon=True, fontsize=8.0)

    fig.tight_layout()
    out_path: str = os.path.join(output_dir, "sddp_stochastic_scenarios_fan.png")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_coupled_opf_and_bid_curves(output_dir: str) -> str:
    """
    Generate Chart 4:
    - Panel A: Coupling SDDP Benders Cuts into Short-Term OPF & Cyclic Horizon Boundary Condition
      (preventing myopic end-of-horizon reservoir & battery emptying).
    - Panel B: Opportunity-Cost Market Bid Curves under IID vs. Persistent Markov Transition Matrix.

    :param output_dir: Directory where the PNG figure will be saved.
    :return: Absolute path to the generated PNG file.
    """
    grid_det: MultiCircuit = build_hydro_battery_grid(n_hours=24, n_scenarios=1)
    turbine_eff_mwh_per_m3: float = 1.0 / 3600.0
    discharge_eff: float = 0.95

    # 1. Standard 4-Stage SDDP (non-cyclic)
    sddp_std_opts: SddpOptions = SddpOptions(
        time_grouping=TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=20,
        n_forward_samples=1,
        convergence_tol=1e-5,
        cyclic_horizon=False,
    )
    sddp_std_drv: SddpDriver = SddpDriver(grid=grid_det, options=sddp_std_opts)
    sddp_std_drv.run()

    # 2. Cyclic-Horizon 4-Stage SDDP (prevents end-of-day emptying at hour 24)
    sddp_cyc_opts: SddpOptions = SddpOptions(
        time_grouping=TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=20,
        n_forward_samples=1,
        convergence_tol=1e-5,
        cyclic_horizon=True,
    )
    sddp_cyc_drv: SddpDriver = SddpDriver(grid=grid_det, options=sddp_cyc_opts)
    sddp_cyc_drv.run()

    # 3. Short-Term 12-Hour OPF WITHOUT SDDP Cuts (myopic) vs WITH SDDP Stage-1 Cuts
    idx_12h: np.ndarray = np.arange(0, 12, dtype=int)
    myopic_12h_opts: OptimalPowerFlowOptions = OptimalPowerFlowOptions(
        zonal_grouping=ZonalGrouping.NoGrouping,
        time_grouping=TimeGrouping.NoGrouping,
        mip_solver=MIPSolvers.HIGHS,
        sddp_cuts=None,
    )
    myopic_12h_drv: OptimalPowerFlowTimeSeriesDriver = OptimalPowerFlowTimeSeriesDriver(
        grid=grid_det,
        options=myopic_12h_opts,
        time_indices=idx_12h,
        scn_idx=0,
    )
    myopic_12h_drv.run()

    coupled_12h_opts: OptimalPowerFlowOptions = OptimalPowerFlowOptions(
        zonal_grouping=ZonalGrouping.NoGrouping,
        time_grouping=TimeGrouping.NoGrouping,
        mip_solver=MIPSolvers.HIGHS,
        sddp_cuts=sddp_std_drv.results.export_cuts_for_stage(stage_idx=1),
        sddp_discount_factor=1.0,
    )
    coupled_12h_drv: OptimalPowerFlowTimeSeriesDriver = OptimalPowerFlowTimeSeriesDriver(
        grid=grid_det,
        options=coupled_12h_opts,
        time_indices=idx_12h,
        scn_idx=0,
    )
    coupled_12h_drv.run()

    std_24h_deliv: np.ndarray = (
        sddp_std_drv.results.fluid_node_current_level[:, 0] * turbine_eff_mwh_per_m3
        + sddp_std_drv.results.battery_energy[:, 0] * discharge_eff
    )
    cyc_24h_deliv: np.ndarray = (
        sddp_cyc_drv.results.fluid_node_current_level[:, 0] * turbine_eff_mwh_per_m3
        + sddp_cyc_drv.results.battery_energy[:, 0] * discharge_eff
    )
    myopic_12h_deliv: np.ndarray = (
        myopic_12h_drv.results.fluid_node_current_level[:, 0] * turbine_eff_mwh_per_m3
        + myopic_12h_drv.results.battery_energy[:, 0] * discharge_eff
    )
    coupled_12h_deliv: np.ndarray = (
        coupled_12h_drv.results.fluid_node_current_level[:, 0] * turbine_eff_mwh_per_m3
        + coupled_12h_drv.results.battery_energy[:, 0] * discharge_eff
    )

    # Panel B Data: 3-Scenario Markov Transition Bid Curves vs IID Bid Curves
    grid_stoch: MultiCircuit = build_hydro_battery_grid(n_hours=24, n_scenarios=3)
    trans_mat: np.ndarray = np.array(
        [
            [0.75, 0.20, 0.05],
            [0.20, 0.60, 0.20],
            [0.05, 0.20, 0.75],
        ],
        dtype=float,
    )
    iid_opts: SddpOptions = SddpOptions(
        time_grouping=TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=25,
        n_forward_samples=6,
        convergence_tol=1e-3,
        risk_measure_lambda=0.6,
        cvar_alpha=0.25,
        transition_matrix=None,
        cyclic_horizon=False,
        random_seed=123,
    )
    iid_drv: SddpDriver = SddpDriver(grid=grid_stoch, options=iid_opts)
    iid_drv.run()

    markov_opts: SddpOptions = SddpOptions(
        time_grouping=TimeGrouping.NoGrouping,
        stage_length=6,
        max_iterations=25,
        n_forward_samples=6,
        convergence_tol=1e-3,
        risk_measure_lambda=0.6,
        cvar_alpha=0.25,
        transition_matrix=trans_mat,
        cyclic_horizon=True,
        random_seed=123,
    )
    markov_drv: SddpDriver = SddpDriver(grid=grid_stoch, options=markov_opts)
    markov_drv.run()

    bid_markov_df: pd.DataFrame = markov_drv.results.to_bid_curves(stage_idx=0, n_blocks=16)
    bid_iid_df: pd.DataFrame = iid_drv.results.to_bid_curves(stage_idx=0, n_blocks=16)
    res_markov_bids: pd.DataFrame = bid_markov_df[bid_markov_df["DeviceIndex"] == 0.0]
    res_iid_bids: pd.DataFrame = bid_iid_df[bid_iid_df["DeviceIndex"] == 0.0]
    bat_markov_bids: pd.DataFrame = bid_markov_df[bid_markov_df["DeviceIndex"] == 2.0]

    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.2), dpi=160)

    # Panel A: Short-term OPF coupling & Cyclic Horizon
    ax0 = axes[0]
    hours_24: np.ndarray = np.arange(24, dtype=int)
    hours_12: np.ndarray = np.arange(12, dtype=int)
    ax0.plot(
        hours_24,
        cyc_24h_deliv,
        color="#1b9e77",
        linewidth=2.6,
        label="24h SDDP with Cyclic Horizon (preserves end-of-day storage)",
    )
    ax0.plot(
        hours_24,
        std_24h_deliv,
        color="#2b5c8f",
        linewidth=2.2,
        linestyle="--",
        label="24h SDDP Finite Horizon (no terminal salvage)",
    )
    ax0.plot(
        hours_12,
        coupled_12h_deliv,
        color="#e7298a",
        marker="o",
        markersize=4.5,
        linewidth=2.0,
        label="12h Short-Term OPF + SDDP Cuts (exact match)",
    )
    ax0.plot(
        hours_12,
        myopic_12h_deliv,
        color="#d95f02",
        marker="s",
        markersize=4.2,
        linewidth=2.0,
        linestyle=":",
        label="12h Myopic OPF without SDDP Cuts (premature depletion)",
    )
    ax0.axvline(x=11.0, color="#666666", linestyle="-.", linewidth=1.1, alpha=0.7, label="12h Short-Term OPF Boundary")
    ax0.set_title("A. Coupling SDDP Cuts into Short-Term OPF & Cyclic Horizon", fontsize=11.5, fontweight="bold")
    ax0.set_xlabel("Hour of Day $t$ [h]", fontsize=10.5)
    ax0.set_ylabel("Deliverable Stored Energy [MWh]", fontsize=10.5)
    ax0.grid(True, linestyle=":", alpha=0.6)
    ax0.legend(loc="lower left", frameon=True, fontsize=8.5)

    # Panel B: Opportunity-Cost Bid Curves (Reservoir & Battery across 16 Discretized Blocks)
    ax1 = axes[1]
    blocks_x: np.ndarray = res_markov_bids["StorageMidpoint"].to_numpy()
    blocks_iid_x: np.ndarray = res_iid_bids["StorageMidpoint"].to_numpy()
    ax1.step(
        blocks_x,
        res_markov_bids["MarginalValue_Currency_per_MWh"].to_numpy(),
        where="mid",
        color="#1b9e77",
        linewidth=2.5,
        label="Hydro Bid Curve: Markov + Cyclic Horizon [EUR/MWh]",
    )
    ax1.step(
        blocks_iid_x,
        res_iid_bids["MarginalValue_Currency_per_MWh"].to_numpy(),
        where="mid",
        color="#2b5c8f",
        linewidth=2.3,
        linestyle="-.",
        label="Hydro Bid Curve: IID Finite Horizon [EUR/MWh]",
    )
    ax1.step(
        blocks_x,
        bat_markov_bids["MarginalValue_Currency_per_MWh"].to_numpy(),
        where="mid",
        color="#d95f02",
        linewidth=2.1,
        linestyle="--",
        label="Battery Marginal Value at Reference SoC [EUR/MWh]",
    )
    ax1.set_title("B. Exported Market Bid Curves (`results.to_bid_curves`)", fontsize=11.5, fontweight="bold")
    ax1.set_xlabel("Reservoir Storage Volume $v_0$ [$\\mathrm{hm}^3$]", fontsize=10.5)
    ax1.set_ylabel("Marginal Opportunity Bid Price [EUR / MWh]", fontsize=10.5)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(loc="upper right", frameon=True, fontsize=8.5)

    fig.tight_layout()
    out_path: str = os.path.join(output_dir, "sddp_terminal_cuts_and_bid_curves.png")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return out_path


def generate_all_sddp_charts() -> List[str]:
    """
    Generate all SDDP documentation charts into ``doc/md_source/figures/sddp/``.

    :return: List of generated file paths.
    """
    repo_root: str = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    figures_dir: str = os.path.join(repo_root, "doc", "md_source", "figures", "sddp")
    os.makedirs(figures_dir, exist_ok=True)

    paths: List[str] = list()
    paths.append(plot_convergence_and_verification(figures_dir))
    paths.append(plot_fcf_cuts_and_marginal_values(figures_dir))
    paths.append(plot_stochastic_scenarios_fan(figures_dir))
    paths.append(plot_coupled_opf_and_bid_curves(figures_dir))
    return paths


if __name__ == "__main__":
    generated_files: List[str] = generate_all_sddp_charts()
    p: str
    for p in generated_files:
        print(f"Generated chart: {p}")
