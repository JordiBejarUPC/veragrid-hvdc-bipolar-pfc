# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Final operating-point EMT case translated from the GRACE Simulink model."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.emt_events_group import EmtEventsGroup
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.EMT.solvers.StructuralVectorizedSolver import StructuralVectorizedSolver
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver, PowerFlowOptions
from VeraGridEngine.Templates.Emt.load_RLC_emt_template import get_shunt_r_emt_template
from VeraGridEngine.Templates.Emt.pi_line_emt_template import get_pi_line_emt_template
from VeraGridEngine.Templates.Emt.switch_emt_template import get_switch_emt_template
from VeraGridEngine.Templates.Emt.thevenin_equivalent_emt_generator_template import (
    get_generator_thevenin_rl_emt_template_with_ref,
)
from VeraGridEngine.Templates.Emt.xfmr_emt_template import get_xfmr_emt_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.bus_emt_template import get_bus_emt_template
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from VeraGridEngine.enumerations import (
    BranchImpedanceMode,
    DynamicIntegrationMethod,
    EmtInitializationMethod,
    EmtSolverTypes,
    GeneratorControlMode,
    ShuntConnectionType,
    SolverType,
    WindingType,
    WindingsConnection,
)

from trunk.GridsForLoads_dynamic.complete_GFL_model.diode_rectifier import get_complete_diode_rectifier
from trunk.GridsForLoads_dynamic.complete_GFL_model.gfm_load import get_complete_gfm_load
from trunk.GridsForLoads_dynamic.complete_GFL_model.res_converter import get_complete_res_converter


def get_result_series(problem: EmtProblemDae, values: np.ndarray, variable: Var) -> np.ndarray | None:
    """Get one EMT result series from its stable symbolic identity.

    :param problem: Compiled EMT problem.
    :param values: State and algebraic result matrix.
    :param variable: Exact symbolic variable object used to build the problem.
    :return: Matching result series, or ``None`` when it is unavailable.
    """
    candidate_var: Var
    for candidate_var in problem.get_state_vars():
        if candidate_var.uid == variable.uid:
            return values[:, problem.get_var_idx(candidate_var)]
        else:
            pass

    # State and algebraic collections are inspected separately because adding
    # both lists would allocate an avoidable temporary for every exported signal.
    for candidate_var in problem.get_algebraic_vars():
        if candidate_var.uid == variable.uid:
            return values[:, problem.get_var_idx(candidate_var)]
        else:
            pass
    return None


def get_three_phase_result(
        problem: EmtProblemDae,
        values: np.ndarray,
        variables: list[Var],
) -> np.ndarray | None:
    """Collect three phase variables into one fixed-width result matrix.

    :param problem: Compiled EMT problem.
    :param values: State and algebraic result matrix.
    :param variables: Phase A, B and C symbolic variables, in that order.
    :return: Matrix with one column per phase, or ``None`` when a phase is unavailable.
    """
    phase_count: int = 3
    if len(variables) == phase_count:
        pass
    else:
        print("A three-phase export requested a variable list whose length is not three.")
        return None

    phase_values: np.ndarray = np.empty((values.shape[0], phase_count), dtype=float)
    phase_index: int
    for phase_index in range(phase_count):
        result_series: np.ndarray | None = get_result_series(
            problem=problem,
            values=values,
            variable=variables[phase_index],
        )
        if result_series is not None:
            phase_values[:, phase_index] = result_series
        else:
            print("Result channel unavailable: " + variables[phase_index].name)
            return None
    return phase_values


def calculate_instantaneous_power(
        voltage_abc: np.ndarray | None,
        current_abc: np.ndarray | None,
) -> tuple[np.ndarray | None, np.ndarray | None]:
    """Calculate instantaneous three-phase active and reactive power in per unit.

    The reactive-power expression is the same amplitude-invariant definition
    used by the converter templates and the Simulink three-phase power blocks.

    :param voltage_abc: Phase-to-ground voltages in per unit.
    :param current_abc: Terminal currents in per unit.
    :return: Active and reactive power series in per unit, or two ``None`` values.
    """
    if voltage_abc is not None and current_abc is not None:
        active_power: np.ndarray = np.sum(voltage_abc * current_abc, axis=1) / 3.0
        reactive_power: np.ndarray = (
            (voltage_abc[:, 0] - voltage_abc[:, 1]) * current_abc[:, 2]
            + (voltage_abc[:, 1] - voltage_abc[:, 2]) * current_abc[:, 0]
            + (voltage_abc[:, 2] - voltage_abc[:, 0]) * current_abc[:, 1]
        ) / (3.0 * np.sqrt(3.0))
        return active_power, reactive_power
    else:
        return None, None


def prepare_export_series(
        channel_name: str,
        raw_series: np.ndarray | None,
        scale: float,
        sample_count: int,
) -> np.ndarray:
    """Scale one result channel and make an unavailable channel explicit.

    Missing channels are written as ``NaN`` instead of being silently omitted.
    This preserves a stable CSV schema and lets the comparison script report all
    unavailable variables in a single validation pass.

    :param channel_name: CSV column name.
    :param raw_series: Unscaled VeraGrid result series.
    :param scale: Multiplicative conversion from per unit to the CSV unit.
    :param sample_count: Number of rows required by the common time vector.
    :return: Scaled values, or a fixed-size ``NaN`` series when unavailable.
    """
    if raw_series is not None:
        return raw_series * scale
    else:
        print("CSV export channel unavailable: " + channel_name)
        return np.full(sample_count, np.nan, dtype=float)


def save_results(
        output_folder: Path,
        problem: EmtProblemDae,
        time_values: np.ndarray,
        state_values: np.ndarray,
        derivative_values: np.ndarray,
        grid_source_angle: Var,
        high_voltage_grid_impedance_model: Block,
        res_model: Block,
        gfm_load_model: Block,
        resistive_load_model: Block,
        rectifier_model: Block,
) -> None:
    """Save raw arrays and all channels exported by the Simulink ``To Workspace`` blocks.

    :param output_folder: Destination folder.
    :param problem: Compiled EMT problem.
    :param time_values: Simulation time vector.
    :param state_values: State and algebraic result matrix.
    :param derivative_values: Differential result matrix.
    :param grid_source_angle: Electrical-angle state retained before model registration.
    :param high_voltage_grid_impedance_model: Explicit 110 kV grid-impedance block.
    :param res_model: Complete RES-converter EMT block.
    :param gfm_load_model: Complete GFM-load EMT block.
    :param resistive_load_model: Three-phase resistive-load EMT block.
    :param rectifier_model: Complete diode-rectifier EMT block.
    :return: None.
    """
    output_folder.mkdir(parents=True, exist_ok=True)
    np.save(output_folder / "time_s.npy", time_values)
    np.save(output_folder / "state_and_algebraic_values.npy", state_values)
    np.save(output_folder / "differential_values.npy", derivative_values)

    # Simulink exports physical phase-to-ground voltages and physical currents.
    # VeraGrid uses the conventional three-phase current base
    # Sbase/(sqrt(3)*VLL). The custom device power equations therefore divide
    # the instantaneous three-phase product sum by three.
    system_power_base_va: float = 4.0e6
    low_voltage_phase_base_v: float = 33000.0 / np.sqrt(3.0)
    high_voltage_phase_base_v: float = 110000.0 / np.sqrt(3.0)
    low_voltage_current_base_a: float = system_power_base_va / (3.0 * low_voltage_phase_base_v)
    high_voltage_current_base_a: float = system_power_base_va / (3.0 * high_voltage_phase_base_v)
    angular_frequency_base_rad_s: float = 2.0 * np.pi * 50.0

    # Resolve each physical terminal by its symbolic identity. This is necessary
    # because bus connections intentionally make several variables share a name.
    res_plant: Block = res_model.children[0]
    res_measurement: Block = res_model.children[3]
    res_transition: Block = res_model.children[6]
    gfm_plant: Block = gfm_load_model.children[0]
    gfm_pll: Block = gfm_load_model.children[2]
    gfm_lagfm: Block = gfm_load_model.children[4]
    gfm_measurement: Block = gfm_load_model.children[5]

    res_voltage_pu: np.ndarray | None = get_three_phase_result(
        problem, state_values, res_plant.in_vars[0:3],
    )
    res_current_pu: np.ndarray | None = get_three_phase_result(
        problem, state_values, res_plant.out_vars[0:3],
    )
    gfm_voltage_pu: np.ndarray | None = get_three_phase_result(
        problem, state_values, gfm_plant.in_vars[0:3],
    )
    gfm_current_pu: np.ndarray | None = get_three_phase_result(
        problem, state_values, gfm_plant.out_vars[0:3],
    )
    grid_voltage_pu: np.ndarray | None = get_three_phase_result(
        problem, state_values, high_voltage_grid_impedance_model.in_vars[3:6],
    )
    grid_current_pu: np.ndarray | None = get_three_phase_result(
        problem, state_values, high_voltage_grid_impedance_model.out_vars[3:6],
    )
    rectifier_voltage_pu: np.ndarray | None = get_three_phase_result(
        problem, state_values, rectifier_model.in_vars[0:3],
    )
    rectifier_current_pu: np.ndarray | None = get_three_phase_result(
        problem, state_values, rectifier_model.out_vars[0:3],
    )
    resistive_voltage_pu: np.ndarray | None = get_three_phase_result(
        problem, state_values, resistive_load_model.in_vars[0:3],
    )
    resistive_current_pu: np.ndarray | None = get_three_phase_result(
        problem, state_values, resistive_load_model.out_vars[0:3],
    )

    gfm_active_power_pu: np.ndarray | None
    gfm_reactive_power_pu: np.ndarray | None
    grid_active_power_pu: np.ndarray | None
    grid_reactive_power_pu: np.ndarray | None
    rectifier_active_power_pu: np.ndarray | None
    rectifier_reactive_power_pu: np.ndarray | None
    resistive_active_power_pu: np.ndarray | None
    resistive_reactive_power_pu: np.ndarray | None
    gfm_active_power_pu, gfm_reactive_power_pu = calculate_instantaneous_power(
        gfm_voltage_pu, gfm_current_pu,
    )
    grid_active_power_pu, grid_reactive_power_pu = calculate_instantaneous_power(
        grid_voltage_pu, grid_current_pu,
    )
    rectifier_active_power_pu, rectifier_reactive_power_pu = calculate_instantaneous_power(
        rectifier_voltage_pu, rectifier_current_pu,
    )
    resistive_active_power_pu, resistive_reactive_power_pu = calculate_instantaneous_power(
        resistive_voltage_pu, resistive_current_pu,
    )

    # The MATLAB live script creates these exact names when it expands each
    # vector-valued timeseries into scalar CSV columns.
    channel_specs: list[tuple[str, np.ndarray | None, float]] = list([
        ("vabc_inv_1", None if res_voltage_pu is None else res_voltage_pu[:, 0], low_voltage_phase_base_v),
        ("vabc_inv_2", None if res_voltage_pu is None else res_voltage_pu[:, 1], low_voltage_phase_base_v),
        ("vabc_inv_3", None if res_voltage_pu is None else res_voltage_pu[:, 2], low_voltage_phase_base_v),
        ("iabc_inv_1", None if res_current_pu is None else res_current_pu[:, 0], low_voltage_current_base_a),
        ("iabc_inv_2", None if res_current_pu is None else res_current_pu[:, 1], low_voltage_current_base_a),
        ("iabc_inv_3", None if res_current_pu is None else res_current_pu[:, 2], low_voltage_current_base_a),
        ("wgen", get_result_series(problem, state_values, res_transition.out_vars[1]), 1.0),
        ("iqdgen_1", get_result_series(problem, state_values, res_measurement.out_vars[2]), low_voltage_current_base_a),
        ("iqdgen_2", get_result_series(problem, state_values, res_measurement.out_vars[3]), low_voltage_current_base_a),
        ("vqd_gen_1", get_result_series(problem, state_values, res_measurement.out_vars[0]), low_voltage_phase_base_v),
        ("vqd_gen_2", get_result_series(problem, state_values, res_measurement.out_vars[1]), low_voltage_phase_base_v),
        ("P_inv", get_result_series(problem, state_values, res_plant.out_vars[3]), system_power_base_va),
        ("Q_inv", get_result_series(problem, state_values, res_plant.out_vars[4]), system_power_base_va),
        ("vabc_lag_1", None if gfm_voltage_pu is None else gfm_voltage_pu[:, 0], low_voltage_phase_base_v),
        ("vabc_lag_2", None if gfm_voltage_pu is None else gfm_voltage_pu[:, 1], low_voltage_phase_base_v),
        ("vabc_lag_3", None if gfm_voltage_pu is None else gfm_voltage_pu[:, 2], low_voltage_phase_base_v),
        ("iabc_lag_1", None if gfm_current_pu is None else gfm_current_pu[:, 0], low_voltage_current_base_a),
        ("iabc_lag_2", None if gfm_current_pu is None else gfm_current_pu[:, 1], low_voltage_current_base_a),
        ("iabc_lag_3", None if gfm_current_pu is None else gfm_current_pu[:, 2], low_voltage_current_base_a),
        ("P_lag", gfm_active_power_pu, system_power_base_va),
        ("Q_lag", gfm_reactive_power_pu, system_power_base_va),
        ("f_lag", get_result_series(problem, state_values, gfm_lagfm.out_vars[1]), 1.0 / (2.0 * np.pi)),
        ("w_lag", get_result_series(problem, state_values, gfm_lagfm.out_vars[1]), 1.0),
        ("idq_lag_1", get_result_series(problem, state_values, gfm_measurement.out_vars[2]), low_voltage_current_base_a),
        ("idq_lag_2", get_result_series(problem, state_values, gfm_measurement.out_vars[3]), low_voltage_current_base_a),
        ("vqd_lag_1", get_result_series(problem, state_values, gfm_measurement.out_vars[0]), low_voltage_phase_base_v),
        ("vqd_lag_2", get_result_series(problem, state_values, gfm_measurement.out_vars[1]), low_voltage_phase_base_v),
        ("lag_w", get_result_series(problem, state_values, gfm_pll.out_vars[1]), 1.0),
        ("vabc_grid_1", None if grid_voltage_pu is None else grid_voltage_pu[:, 0], high_voltage_phase_base_v),
        ("vabc_grid_2", None if grid_voltage_pu is None else grid_voltage_pu[:, 1], high_voltage_phase_base_v),
        ("vabc_grid_3", None if grid_voltage_pu is None else grid_voltage_pu[:, 2], high_voltage_phase_base_v),
        ("iabc_grid_1", None if grid_current_pu is None else grid_current_pu[:, 0], high_voltage_current_base_a),
        ("iabc_grid_2", None if grid_current_pu is None else grid_current_pu[:, 1], high_voltage_current_base_a),
        ("iabc_grid_3", None if grid_current_pu is None else grid_current_pu[:, 2], high_voltage_current_base_a),
        ("P_grid", grid_active_power_pu, system_power_base_va),
        ("Q_grid", grid_reactive_power_pu, system_power_base_va),
        ("grid_angle", get_result_series(problem, state_values, grid_source_angle), 1.0),
        ("grid_w", np.full(time_values.size, angular_frequency_base_rad_s, dtype=float), 1.0),
        ("vabc_diload_1", None if rectifier_voltage_pu is None else rectifier_voltage_pu[:, 0], low_voltage_phase_base_v),
        ("vabc_diload_2", None if rectifier_voltage_pu is None else rectifier_voltage_pu[:, 1], low_voltage_phase_base_v),
        ("vabc_diload_3", None if rectifier_voltage_pu is None else rectifier_voltage_pu[:, 2], low_voltage_phase_base_v),
        ("iabc_diload_1", None if rectifier_current_pu is None else rectifier_current_pu[:, 0], low_voltage_current_base_a),
        ("iabc_diload_2", None if rectifier_current_pu is None else rectifier_current_pu[:, 1], low_voltage_current_base_a),
        ("iabc_diload_3", None if rectifier_current_pu is None else rectifier_current_pu[:, 2], low_voltage_current_base_a),
        ("P_diload", rectifier_active_power_pu, system_power_base_va),
        ("Q_diload", rectifier_reactive_power_pu, system_power_base_va),
        ("vabc_rload_1", None if resistive_voltage_pu is None else resistive_voltage_pu[:, 0], low_voltage_phase_base_v),
        ("vabc_rload_2", None if resistive_voltage_pu is None else resistive_voltage_pu[:, 1], low_voltage_phase_base_v),
        ("vabc_rload_3", None if resistive_voltage_pu is None else resistive_voltage_pu[:, 2], low_voltage_phase_base_v),
        ("iabc_rload_1", None if resistive_current_pu is None else resistive_current_pu[:, 0], low_voltage_current_base_a),
        ("iabc_rload_2", None if resistive_current_pu is None else resistive_current_pu[:, 1], low_voltage_current_base_a),
        ("iabc_rload_3", None if resistive_current_pu is None else resistive_current_pu[:, 2], low_voltage_current_base_a),
        ("P_rload", resistive_active_power_pu, system_power_base_va),
        ("Q_rload", resistive_reactive_power_pu, system_power_base_va),
    ])
    column_count: int = len(channel_specs) + 1
    column_names: list[str] = [""] * column_count
    csv_table: np.ndarray = np.empty((time_values.size, column_count), dtype=float)
    column_names[0] = "time"
    csv_table[:, 0] = time_values
    channel_index: int
    channel_name: str
    raw_series: np.ndarray | None
    scale: float
    for channel_index in range(len(channel_specs)):
        channel_name, raw_series, scale = channel_specs[channel_index]
        column_names[channel_index + 1] = channel_name
        csv_table[:, channel_index + 1] = prepare_export_series(
            channel_name=channel_name,
            raw_series=raw_series,
            scale=scale,
            sample_count=time_values.size,
        )

    np.savetxt(
        output_folder / "veragrid_complete_GFL_results.csv",
        csv_table,
        delimiter=",",
        header=",".join(column_names),
        comments="",
    )


def save_plots(
        output_folder: Path,
        problem: EmtProblemDae,
        time_values: np.ndarray,
        state_values: np.ndarray,
        res_model: Block,
        gfm_load_model: Block,
        rectifier_model: Block,
) -> None:
    """Save the main power, DC-voltage and current comparison figure.

    :param output_folder: Destination folder.
    :param problem: Compiled EMT problem.
    :param time_values: Simulation time vector.
    :param state_values: State and algebraic result matrix.
    :param res_model: Complete RES-converter EMT block.
    :param gfm_load_model: Complete GFM-load EMT block.
    :param rectifier_model: Complete diode-rectifier EMT block.
    :return: None.
    """
    phase_voltage_base_v: float = 33000.0 / np.sqrt(3.0)
    current_base_a: float = 4.0e6 / (3.0 * phase_voltage_base_v)
    res_plant: Block = res_model.children[0]
    gfm_plant: Block = gfm_load_model.children[0]
    rectifier_node_balance: Block = rectifier_model.children[-1]
    res_power: np.ndarray | None = get_result_series(
        problem, state_values, res_plant.out_vars[3],
    )
    gfm_power: np.ndarray | None = get_result_series(
        problem, state_values, gfm_plant.out_vars[3],
    )
    gfm_vdc: np.ndarray | None = get_result_series(
        problem, state_values, gfm_plant.out_vars[4],
    )
    res_current: np.ndarray | None = get_result_series(
        problem, state_values, res_plant.out_vars[0],
    )
    gfm_current: np.ndarray | None = get_result_series(
        problem, state_values, gfm_plant.out_vars[0],
    )
    rectifier_current: np.ndarray | None = get_result_series(
        problem, state_values, rectifier_model.out_vars[0],
    )
    dc_positive: np.ndarray | None = get_result_series(
        problem, state_values, rectifier_node_balance.out_vars[3],
    )
    dc_negative: np.ndarray | None = get_result_series(
        problem, state_values, rectifier_node_balance.out_vars[4],
    )

    figure: plt.Figure
    axes: np.ndarray
    figure, axes = plt.subplots(4, 1, figsize=(14.0, 13.0), sharex=True)

    if res_power is not None:
        axes[0].plot(time_values, 4.0 * res_power, label="RES injection")
    else:
        pass
    if gfm_power is not None:
        axes[0].plot(time_values, 4.0 * gfm_power, label="GFM-load injection")
    else:
        pass
    axes[0].set_ylabel("Power [MW]")
    axes[0].grid(True)
    axes[0].legend(loc="best")

    if gfm_vdc is not None:
        axes[1].plot(time_values, 850.0 * gfm_vdc, label="GFM DC link")
    else:
        pass
    axes[1].axhline(850.0, color="black", linestyle="--", label="Reference")
    axes[1].set_ylabel("DC voltage [V]")
    axes[1].grid(True)
    axes[1].legend(loc="best")

    if res_current is not None:
        axes[2].plot(time_values, current_base_a * res_current, label="RES phase A")
    else:
        pass
    if gfm_current is not None:
        axes[2].plot(time_values, current_base_a * gfm_current, label="GFM-load phase A")
    else:
        pass
    if rectifier_current is not None:
        axes[2].plot(time_values, current_base_a * rectifier_current, label="Rectifier phase A")
    else:
        pass
    axes[2].set_ylabel("Current [A]")
    axes[2].grid(True)
    axes[2].legend(loc="best")

    if dc_positive is not None and dc_negative is not None:
        rectifier_dc_kv: np.ndarray = (dc_positive - dc_negative) * phase_voltage_base_v / 1000.0
        axes[3].plot(time_values, rectifier_dc_kv, label="Rectifier DC voltage")
    else:
        pass
    axes[3].set_ylabel("DC voltage [kV]")
    axes[3].set_xlabel("Time [s]")
    axes[3].grid(True)
    axes[3].legend(loc="best")

    figure.suptitle("GRACE complete system - final operational EMT state")
    figure.tight_layout()
    figure.savefig(output_folder / "operational_emt_overview.png", dpi=160, bbox_inches="tight")
    plt.close(figure)


def main() -> None:
    """Build, simulate and save the final operational EMT case.

    :return: None.
    """
    ################################################################################################
    # Base values
    ################################################################################################
    system_base_mva: float = 4.0
    frequency_hz: float = 50.0
    omega_base: float = 2.0 * np.pi * frequency_hz
    grid_impedance_base_ohm: float = 110.0 * 110.0 / system_base_mva
    lv_impedance_base_ohm: float = 33.0 * 33.0 / system_base_mva
    high_voltage_impedance_base_ohm: float = grid_impedance_base_ohm
    low_voltage_impedance_base_ohm: float = lv_impedance_base_ohm

    ################################################################################################
    # Static grid
    ################################################################################################
    grid: gce.MultiCircuit = gce.MultiCircuit(
        name="GridForLoads complete operational EMT system",
        Sbase=system_base_mva,
        fbase=frequency_hz,
    )

    # "Final operational counterpart of black_start_september_15.slx. "
    # "All breakers are closed, the RES is in GFL mode and the GFM load is synchronized."

    # A separate bus is kept at every breaker terminal so the static diagram
    # has the same device boundaries as the Simulink network.
    bus_grid_source: gce.Bus = gce.Bus(name="Grid source 110 kV", Vnom=110.0, is_slack=True)
    bus_after_hv_grid_impedance: gce.Bus = gce.Bus(name="After 110 kV grid impedance", Vnom=110.0)
    bus_transformer_hv: gce.Bus = gce.Bus(name="Transformer HV 110 kV", Vnom=110.0)
    bus_transformer_lv: gce.Bus = gce.Bus(name="Transformer LV 33 kV", Vnom=33.0)
    bus_after_lv_grid_impedance: gce.Bus = gce.Bus(name="After 33 kV grid impedance", Vnom=33.0)
    bus_pcc: gce.Bus = gce.Bus(name="PCC 33 kV", Vnom=33.0)
    bus_gfm_load: gce.Bus = gce.Bus(name="GFM load terminal 33 kV", Vnom=33.0)
    bus_resistive_load: gce.Bus = gce.Bus(name="Resistive load terminal 33 kV", Vnom=33.0)
    bus_rectifier: gce.Bus = gce.Bus(name="Rectifier terminal 33 kV", Vnom=33.0)

    buses: list[gce.Bus] = list([
        bus_grid_source, bus_after_hv_grid_impedance, bus_transformer_hv, bus_transformer_lv,
        bus_after_lv_grid_impedance, bus_pcc, bus_gfm_load, bus_resistive_load, bus_rectifier,
    ])
    bus: gce.Bus
    for bus in buses:
        grid.add_bus(bus)

    # Ideal 110 kV source followed by the explicit 5.55-ohm, 0.21-H grid impedance.
    grid_source: gce.Generator = gce.Generator(
        name="Grid voltage source",
        P=1.0,
        vset=1.0,
        Snom=system_base_mva,
        freq=frequency_hz,
        r1=1.0e-6,
        x1=1.0e-6,
    )
    high_voltage_grid_impedance: gce.Line = gce.Line(
        name="110 kV grid impedance",
        bus_from=bus_grid_source,
        bus_to=bus_after_hv_grid_impedance,
        r=5.55 / grid_impedance_base_ohm,
        x=omega_base * 0.21 / grid_impedance_base_ohm,
        b=0.0,
        rate=system_base_mva,
    )
    grid_breaker: gce.Switch = gce.Switch(
        name="Grid synchronization breaker",
        bus_from=bus_after_hv_grid_impedance,
        bus_to=bus_transformer_hv,
        r=0.01 / high_voltage_impedance_base_ohm,
        x=0.0,
        active=True,
    )

    # Simulink defines 0.1 pu resistance and 0.008 pu leakage per winding.
    transformer_resistance_pu: float = 0.2
    transformer_reactance_pu: float = 0.016
    transformer_short_circuit_pct: float = 100.0 * np.sqrt(
        transformer_resistance_pu * transformer_resistance_pu
        + transformer_reactance_pu * transformer_reactance_pu
    )
    transformer: gce.Transformer2W = gce.Transformer2W(
        name="Yg-Yg 110-33 kV transformer",
        bus_from=bus_transformer_hv,
        bus_to=bus_transformer_lv,
        HV=110.0,
        LV=33.0,
        nominal_power=system_base_mva,
        copper_losses=transformer_resistance_pu * system_base_mva * 1000.0,
        iron_losses=system_base_mva * 1000.0 / 500.0,
        no_load_current=100.0 * np.sqrt(2.0) / 500.0,
        short_circuit_voltage=transformer_short_circuit_pct,
        r=transformer_resistance_pu,
        x=transformer_reactance_pu,
        rate=system_base_mva,
        conn=WindingsConnection.GG,
    )
    transformer_breaker: gce.Switch = gce.Switch(
        name="Transformer energization breaker",
        bus_from=bus_transformer_lv,
        bus_to=bus_after_lv_grid_impedance,
        r=0.01 / low_voltage_impedance_base_ohm,
        x=0.0,
        active=True,
    )
    low_voltage_grid_impedance: gce.Line = gce.Line(
        name="33 kV grid interconnection impedance",
        bus_from=bus_after_lv_grid_impedance,
        bus_to=bus_pcc,
        r=5.55 / lv_impedance_base_ohm,
        x=omega_base * 0.21 / lv_impedance_base_ohm,
        b=0.0,
        rate=system_base_mva,
    )

    # RES, GFM load and the two auxiliary load branches connected to the PCC.
    # The final Simulink GFL order is P=2 MW and Q=0, so the static RES must be
    # a PQ injection. A PV representation would create a different reactive
    # current before the EMT initialization even starts.
    res_generator: gce.Generator = gce.Generator(
        name="RES converter",
        P=2.0,
        Q=0.0,
        vset=1.0,
        control_mode=GeneratorControlMode.Q,
        Snom=system_base_mva,
        freq=frequency_hz,
        Pmin=0.0,
        Pmax=system_base_mva,
    )
    gfm_breaker: gce.Switch = gce.Switch(
        name="GFM load breaker", bus_from=bus_pcc, bus_to=bus_gfm_load,
        r=0.001 / low_voltage_impedance_base_ohm, x=0.0, active=True,
    )
    resistive_breaker: gce.Switch = gce.Switch(
        name="Resistive load breaker", bus_from=bus_pcc, bus_to=bus_resistive_load,
        r=0.01 / low_voltage_impedance_base_ohm, x=0.0, active=True,
    )
    rectifier_breaker: gce.Switch = gce.Switch(
        name="Rectifier breaker", bus_from=bus_pcc, bus_to=bus_rectifier,
        r=0.01 / low_voltage_impedance_base_ohm, x=0.0, active=True,
    )
    gfm_load: gce.Load = gce.Load(
        name="GFM load", P=2.0, Q=0.0,
        P1=2.0 / 3.0, P2=2.0 / 3.0, P3=2.0 / 3.0,
        Q1=0.0, Q2=0.0, Q3=0.0,
    )
    resistive_load: gce.Load = gce.Load(
        name="0.5 MW resistive load", P=0.5, Q=0.0,
        P1=0.5 / 3.0, P2=0.5 / 3.0, P3=0.5 / 3.0,
        Q1=0.0, Q2=0.0, Q3=0.0,
    )
    rectifier_load: gce.Load = gce.Load(
        name="0.5 MW diode rectifier", P=0.5, Q=0.0,
        P1=0.5 / 3.0, P2=0.5 / 3.0, P3=0.5 / 3.0,
        Q1=0.0, Q2=0.0, Q3=0.0,
    )
    hv_damping_load: gce.Load = gce.Load(
        name="HV numerical damping load", P=0.0001, Q=0.0,
        P1=0.0001 / 3.0, P2=0.0001 / 3.0, P3=0.0001 / 3.0,
    )
    lv_damping_load: gce.Load = gce.Load(
        name="LV transformer-side numerical damping load", P=0.0001, Q=0.0,
        P1=0.0001 / 3.0, P2=0.0001 / 3.0, P3=0.0001 / 3.0,
    )
    loads: list[gce.Load] = list([
        gfm_load, resistive_load, rectifier_load, hv_damping_load, lv_damping_load,
    ])
    load: gce.Load
    for load in loads:
        load.conn = ShuntConnectionType.GroundedStar

    grid.add_generator(bus=bus_grid_source, api_obj=grid_source)
    grid.add_line(high_voltage_grid_impedance)
    grid.add_switch(grid_breaker)
    grid.add_transformer2w(transformer)
    grid.add_switch(transformer_breaker)
    grid.add_line(low_voltage_grid_impedance)
    grid.add_generator(bus=bus_pcc, api_obj=res_generator)
    grid.add_switch(gfm_breaker)
    grid.add_load(bus=bus_gfm_load, api_obj=gfm_load)
    grid.add_switch(resistive_breaker)
    grid.add_load(bus=bus_resistive_load, api_obj=resistive_load)
    grid.add_switch(rectifier_breaker)
    grid.add_load(bus=bus_rectifier, api_obj=rectifier_load)
    grid.add_load(bus=bus_transformer_hv, api_obj=hv_damping_load)
    # Simulink connects the 100 W LV damping shunt directly to the
    # transformer terminal, before the transformer energization breaker.
    grid.add_load(bus=bus_transformer_lv, api_obj=lv_damping_load)

    ################################################################################################
    # One-line diagram stored in the .veragrid file
    ################################################################################################
    positions: list[tuple[gce.Bus, float, float]] = list([
        (bus_grid_source, 0.0, 0.0), (bus_after_hv_grid_impedance, 220.0, 0.0),
        (bus_transformer_hv, 440.0, 0.0), (bus_transformer_lv, 660.0, 0.0),
        (bus_after_lv_grid_impedance, 880.0, 0.0), (bus_pcc, 1100.0, 0.0),
        (bus_gfm_load, 1100.0, 180.0), (bus_resistive_load, 1320.0, 180.0),
        (bus_rectifier, 1540.0, 180.0),
    ])
    diagram: gce.SchematicDiagram = gce.SchematicDiagram(name="GridForLoads complete operational one-line")
    position_bus: gce.Bus
    position_x: float
    position_y: float
    for position_bus, position_x, position_y in positions:
        position_bus.x = position_x
        position_bus.y = position_y
        diagram.update_graphic_location(
            api_object=position_bus, x=position_x, y=position_y, w=100.0, h=24.0,
        )
    diagram.update_graphic_location(api_object=high_voltage_grid_impedance)
    diagram.update_graphic_location(api_object=grid_breaker)
    diagram.update_graphic_location(api_object=transformer)
    diagram.update_graphic_location(api_object=transformer_breaker)
    diagram.update_graphic_location(api_object=low_voltage_grid_impedance)
    diagram.update_graphic_location(api_object=gfm_breaker)
    diagram.update_graphic_location(api_object=resistive_breaker)
    diagram.update_graphic_location(api_object=rectifier_breaker)
    grid.add_diagram(diagram)

    ################################################################################################
    # EMT models
    ################################################################################################
    for bus in grid.buses:
        get_bus_emt_template(grid=grid, bus=bus)

    grid_source_model: Block = get_generator_thevenin_rl_emt_template_with_ref(
        vf=grid.var_factory, name="Grid_source_EMT",
    ).block
    # The wrapper exposes only terminal ports; its physical child owns theta.
    # Keep the angle Var itself so result export does not depend on hierarchy.
    grid_source_angle: Var = grid_source_model.children[0].state_vars[3]
    high_voltage_grid_impedance_model: Block = get_pi_line_emt_template(
        vf=grid.var_factory, name="Grid_source_impedance_EMT", numerical_damping_conductance=0.0,
    ).block
    grid_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory,
        signal_controlled=False,
        open_conductance=high_voltage_impedance_base_ohm / 1.0e8,
        closed_parallel_conductance=high_voltage_impedance_base_ohm / 1.0e8,
        algebraic_branch=True,
        name="Grid_synchronization_breaker_EMT",
    ).block
    transformer_model: Block = get_xfmr_emt_template(
        vf=grid.var_factory,
        conn_f=WindingType.GroundedStar,
        conn_t=WindingType.GroundedStar,
        name="GRACE_transformer_EMT",
    ).block
    transformer_model.set_parameter_in_model("xfmr_use_linear_core", 0.0)
    transformer_model.set_parameter_in_model("xfmr_use_piecewise_core", 1.0)
    transformer_model.set_parameter_in_model("xfmr_core_topology_code", 1.0)
    # Simulink's saturation table uses peak flux and peak current bases. The
    # VeraGrid EMT equations use RMS-derived conventional pu bases, hence sqrt(2).
    transformer_model.set_parameter_in_model("xfmr_piecewise_flux_1", 1.2 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model(
        "xfmr_piecewise_current_1",
        0.005 * np.sqrt(2.0),
    )
    transformer_model.set_parameter_in_model("xfmr_piecewise_flux_2", 1.9 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model(
        "xfmr_piecewise_current_2",
        0.1 * np.sqrt(2.0),
    )
    # Keep the Simulink residual-flux values in the model, but do not activate
    # them in this already-operational case. The later black-start script will
    # enable the fixed initial-flux selector.
    transformer_model.set_parameter_in_model("xfmr_use_fixed_initial_flux", 0.0)
    transformer_model.set_parameter_in_model("xfmr_initial_flux_a", 0.8 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model("xfmr_initial_flux_b", -0.4 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model("xfmr_initial_flux_c", 0.4 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model("xfmr_c_term", 0.0)
    transformer_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory,
        signal_controlled=False,
        open_conductance=low_voltage_impedance_base_ohm / 1.0e8,
        closed_parallel_conductance=low_voltage_impedance_base_ohm / 1.0e8,
        algebraic_branch=True,
        name="Transformer_energization_breaker_EMT",
    ).block
    low_voltage_grid_impedance_model: Block = get_pi_line_emt_template(
        vf=grid.var_factory, name="LV_interconnection_impedance_EMT", numerical_damping_conductance=0.0,
    ).block
    res_model: Block = get_complete_res_converter(vf=grid.var_factory).block
    gfm_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory,
        signal_controlled=True,
        open_conductance=low_voltage_impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=low_voltage_impedance_base_ohm / 1.0e9,
        algebraic_branch=True,
        name="GFM_load_breaker_EMT",
    ).block
    gfm_load_model: Block = get_complete_gfm_load(vf=grid.var_factory).block

    # The GFM control blocks are reused from the validated 2 MVA model. Their
    # coefficients are event parameters, so this 4 MVA case only has to assign
    # the corresponding system-base values without changing the block equations.
    gfm_load_model.set_parameter_in_model(
        "r_virtual_emt_pu_GFM_virtual_admittance",
        0.04,
    )
    gfm_load_model.set_parameter_in_model(
        "x_virtual_emt_pu_GFM_virtual_admittance",
        0.40,
    )
    gfm_load_model.set_parameter_in_model(
        "i_max_emt_pu_GFM_current_limiter",
        0.5 * 1.1 * np.sqrt(2.0),
    )
    gfm_load_model.set_parameter_in_model(
        "r_filter_emt_pu_GFM_current_controller",
        0.02,
    )
    gfm_load_model.set_parameter_in_model(
        "x_filter_emt_pu_GFM_current_controller",
        0.20,
    )
    gfm_breaker_command: Var = gfm_load_model.out_vars[3]
    gfm_breaker_command_input: Var = gfm_breaker_model.in_vars[0]
    grid.var_factory.add_shared_ref_to_var(
        gfm_breaker_command,
        "GFM_synchronizer_breaker_command",
    )
    grid.var_factory.add_shared_ref_to_var(
        gfm_breaker_command_input,
        "GFM_synchronizer_breaker_command",
    )
    grid.var_factory.add_connection(
        var_to_subs=gfm_breaker_command_input,
        incoming_var=gfm_breaker_command,
    )
    resistive_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory,
        signal_controlled=False,
        open_conductance=low_voltage_impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=low_voltage_impedance_base_ohm / 1.0e9,
        algebraic_branch=True,
        name="Resistive_load_breaker_EMT",
    ).block
    resistive_load_model: Block = get_shunt_r_emt_template(
        vf=grid.var_factory, name="Resistive_load_EMT",
    ).block
    rectifier_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory,
        signal_controlled=False,
        open_conductance=low_voltage_impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=low_voltage_impedance_base_ohm / 1.0e9,
        algebraic_branch=True,
        name="Rectifier_breaker_EMT",
    ).block
    rectifier_model: Block = get_complete_diode_rectifier(vf=grid.var_factory).block
    hv_damping_model: Block = get_shunt_r_emt_template(
        vf=grid.var_factory, name="HV_damping_load_EMT",
    ).block
    lv_damping_model: Block = get_shunt_r_emt_template(
        vf=grid.var_factory, name="LV_damping_load_EMT",
    ).block

    set_emt_model(device=grid_source, model=grid_source_model, var_factory=grid.var_factory)
    set_emt_model(
        device=high_voltage_grid_impedance,
        model=high_voltage_grid_impedance_model,
        var_factory=grid.var_factory,
    )
    set_emt_model(device=grid_breaker, model=grid_breaker_model, var_factory=grid.var_factory)
    set_emt_model(device=transformer, model=transformer_model, var_factory=grid.var_factory)
    set_emt_model(device=transformer_breaker, model=transformer_breaker_model, var_factory=grid.var_factory)
    set_emt_model(
        device=low_voltage_grid_impedance,
        model=low_voltage_grid_impedance_model,
        var_factory=grid.var_factory,
    )
    set_emt_model(device=res_generator, model=res_model, var_factory=grid.var_factory)
    set_emt_model(device=gfm_breaker, model=gfm_breaker_model, var_factory=grid.var_factory)
    set_emt_model(device=gfm_load, model=gfm_load_model, var_factory=grid.var_factory)
    set_emt_model(device=resistive_breaker, model=resistive_breaker_model, var_factory=grid.var_factory)
    set_emt_model(device=resistive_load, model=resistive_load_model, var_factory=grid.var_factory)
    set_emt_model(device=rectifier_breaker, model=rectifier_breaker_model, var_factory=grid.var_factory)
    set_emt_model(device=rectifier_load, model=rectifier_model, var_factory=grid.var_factory)
    set_emt_model(device=hv_damping_load, model=hv_damping_model, var_factory=grid.var_factory)
    set_emt_model(device=lv_damping_load, model=lv_damping_model, var_factory=grid.var_factory)

    ################################################################################################
    # EMT events
    ################################################################################################
    # This is the already-operational case, so it contains no switching event.
    # The empty group is kept so a later disturbance can be added without
    # changing the simulation setup.
    event_group: EmtEventsGroup = EmtEventsGroup(name="operational_steady_state")
    grid.add_emt_events_group(event_group)

    ################################################################################################
    # Save the GUI-loadable model
    ################################################################################################
    output_folder: Path = Path(__file__).resolve().parent / "results_operational_emt"
    output_folder.mkdir(parents=True, exist_ok=True)
    model_path: Path = output_folder / "complete_GFL_model_operational.veragrid"
    gce.save_file(grid=grid, filename=str(model_path))

    ################################################################################################
    # Power flow
    ################################################################################################
    power_flow_options: PowerFlowOptions = PowerFlowOptions(
        solver_type=SolverType.NR,
        retry_with_other_methods=False,
        verbose=0,
        initialize_with_existing_solution=True,
        tolerance=1.0e-8,
        max_iter=50,
        control_q=False,
        control_taps_modules=False,
        control_taps_phase=False,
        control_remote_voltage=False,
        orthogonalize_controls=False,
        apply_temperature_correction=False,
        branch_impedance_tolerance_mode=BranchImpedanceMode.Specified,
        distributed_slack=False,
        ignore_single_node_islands=False,
        trust_radius=1.0,
        backtracking_parameter=0.05,
        use_stored_guess=False,
        initialize_angles=False,
        generate_report=False,
    )
    power_flow: PowerFlowDriver = PowerFlowDriver(grid=grid, options=power_flow_options)
    power_flow.run()
    print(f"Power flow converged: {power_flow.results.converged}")
    print(power_flow.results.get_bus_df())
    print(power_flow.results.get_branch_df())

    ################################################################################################
    # EMT simulation
    ################################################################################################
    emt_options: EmtOptions = EmtOptions(
        time_step=1.0e-5,
        simulation_time=0.020,
        tolerance=1.0e-7,
        solver_type=EmtSolverTypes.Automatic,
        initialization_method=EmtInitializationMethod.Auto,
        integration_method=DynamicIntegrationMethod.DaeBackEuler,
        verbose=1,
    )
    problem: EmtProblemDae = EmtProblemDae(
        grid=grid,
        options=emt_options,
        pf_results=power_flow.results,
        pf_results_3ph=None,
    )
    problem.set_events_group(event_group)
    solver: StructuralVectorizedSolver = StructuralVectorizedSolver(
        problem=problem,
        t0=0.0,
        t_end=emt_options.simulation_time,
        h=emt_options.time_step,
        method=emt_options.integration_method,
        pred_method=DynamicIntegrationMethod.OdeEuler,
        dense_threshold=0,
        verbose=True,
        auto_vectorization=False,
    )
    time_values: np.ndarray
    state_values: np.ndarray
    derivative_values: np.ndarray
    well_initialized: bool
    converged: bool
    time_values, state_values, derivative_values, well_initialized, converged = solver.simulate(
        boundary_updater=problem,
    )
    print(f"EMT well initialized: {well_initialized}")
    print(f"EMT converged: {converged}")
    print(f"Initialization status: {problem.initialization_report.status}")
    print(f"Initialization message: {problem.initialization_report.message}")

    ################################################################################################
    # Results and plots
    ################################################################################################
    save_results(
        output_folder=output_folder,
        problem=problem,
        time_values=time_values,
        state_values=state_values,
        derivative_values=derivative_values,
        grid_source_angle=grid_source_angle,
        high_voltage_grid_impedance_model=high_voltage_grid_impedance_model,
        res_model=res_model,
        gfm_load_model=gfm_load_model,
        resistive_load_model=resistive_load_model,
        rectifier_model=rectifier_model,
    )
    save_plots(
        output_folder=output_folder,
        problem=problem,
        time_values=time_values,
        state_values=state_values,
        res_model=res_model,
        gfm_load_model=gfm_load_model,
        rectifier_model=rectifier_model,
    )
    print(f"Model and results saved in: {output_folder}")


if __name__ == "__main__":
    main()
else:
    pass
