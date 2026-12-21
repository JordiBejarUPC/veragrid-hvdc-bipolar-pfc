# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Black-start benchmark translated from ``black_start_september_15.slx``.

The four cumulative cases are ``vsc_startup`` (2 s),
``vsc_gfml_startup`` (6 s), ``island_load_tests`` (12.5 s) and
``full_black_start`` (23 s). Each starts from a fresh, dead 33 kV island.

Select the cases in :func:`get_cases_to_run`. Results are written below this
file in ``results/<case name>/``.
"""

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.emt_event import EmtEvent
from VeraGridEngine.Devices.Events.emt_events_group import EmtEventsGroup
from VeraGridEngine.Devices.Parents.editable_device import EditableDevice
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.EMT.solvers.solver_AD import JitAdSolver
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_options import PowerFlowOptions
from VeraGridEngine.Simulations.PowerFlow.power_flow_results import PowerFlowResults
from VeraGridEngine.Templates.Emt.load_characteristics.load_RLC_emt_template import get_shunt_r_emt_template
from VeraGridEngine.Templates.Emt.common.switch_emt_template import get_switch_emt_template
from VeraGridEngine.Templates.Emt.transformers.xfmr_emt_template import get_xfmr_emt_template
from VeraGridEngine.Utils.Symbolic.block import Block, build_name_to_var_lookup
from VeraGridEngine.Templates.Emt.buses.bus_emt_template import get_bus_emt_template
from VeraGridEngine.Utils.Symbolic.diagnostic import NewtonDiagnosticsConfig
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from VeraGridEngine.enumerations import (
    BranchImpedanceMode,
    DynamicEventTransitionType,
    DynamicIntegrationMethod,
    EmtInitializationMethod,
    EmtSolverTypes,
    GeneratorControlMode,
    ShuntConnectionType,
    SolverType,
    WindingType,
)
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.diode_rectifier import get_complete_diode_rectifier
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.external_grid import (
    attach_external_grid_pll,
    get_simulink_ideal_grid_source_emt_template,
    get_three_phase_series_rl_emt_template,
)
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.gfm_load import get_complete_gfm_load
from trunk.GridsForLoads_dynamic.complete_GFL_model.models.res_converter import get_complete_res_converter


def get_cases_to_run() -> list[str]:
    """Return the benchmark cases selected by the user.

    Edit only ``selected_cases`` to run one case, several cases, or all cases.

    :return: Ordered benchmark case names.
    """
    # Available values:
    # "vsc_startup", "vsc_gfml_startup", "island_load_tests",
    # "full_black_start", or "all".
    selected_cases: list[str] = list(["vsc_startup"])

    valid_cases: list[str] = list([
        "vsc_startup",
        "vsc_gfml_startup",
        "island_load_tests",
        "full_black_start",
    ])
    cases_to_run: list[str] = list()

    if len(selected_cases) == 1 and selected_cases[0] == "all":
        cases_to_run.extend(valid_cases)
    else:
        selected_case: str
        for selected_case in selected_cases:
            if selected_case in valid_cases:
                cases_to_run.append(selected_case)
            else:
                raise ValueError("Unknown black-start benchmark case: " + selected_case)

    return cases_to_run


def get_case_settings(case_name: str) -> tuple[str, str, float, bool, bool, bool]:
    """Return the readable settings associated with one cumulative case.

    :param case_name: Selected benchmark case name.
    :return: Event-group name, description, stop time, and three inclusion flags.
    """
    if case_name == "vsc_startup":
        settings: tuple[str, str, float, bool, bool, bool] = (
            "EG_01_vsc_startup",
            "RES/VSC voltage ramp on a dead 33 kV island.",
            2.0,
            False,
            False,
            False,
        )
    elif case_name == "vsc_gfml_startup":
        settings = (
            "EG_02_vsc_gfml_startup",
            "RES/VSC startup, GFM-load connection and RES GFM-to-GFL transition.",
            6.0,
            True,
            False,
            False,
        )
    elif case_name == "island_load_tests":
        settings = (
            "EG_03_island_load_tests",
            "Complete island startup followed by resistive and diode-load tests.",
            12.5,
            True,
            True,
            False,
        )
    elif case_name == "full_black_start":
        settings = (
            "EG_04_full_black_start",
            "Complete black start, transformer energisation and condition-based grid reconnection.",
            23.0,
            True,
            True,
            True,
        )
    else:
        raise ValueError("Unknown black-start benchmark case: " + case_name)

    return settings


def get_event_descriptions(case_name: str) -> list[tuple[str, float | None, float | None, str]]:
    """Describe the cumulative sequence for metadata and plot markers.

    :param case_name: Selected benchmark case name.
    :return: Event name, start, end and transition description tuples.
    """
    events: list[tuple[str, float | None, float | None, str]] = list([
        ("RES voltage-reference ramp", 1.0e-5, 1.5, "ramp"),
    ])

    if case_name == "vsc_startup":
        pass
    else:
        events.extend(list([
            ("Close GFM-load breaker S3", 1.75, None, "step"),
            ("Start GFM-load active-power ramp", 2.25, 3.75, "ramp"),
            ("Start RES GFM-to-GFL soft transition", 4.5, None, "step"),
        ]))

    if case_name == "island_load_tests" or case_name == "full_black_start":
        events.extend(list([
            ("Close resistive-load breaker S4", 6.0, None, "step"),
            ("Open resistive-load breaker S4", 8.0, None, "step"),
            ("Close diode-load breaker S5", 9.5, None, "step"),
            ("Open diode-load breaker S5", 11.5, None, "step"),
        ]))
    else:
        pass

    if case_name == "full_black_start":
        events.extend(list([
            ("Close transformer breaker S1", 13.0, None, "step"),
            ("Enable grid synchronizer", 17.0, None, "step"),
            ("Close grid breaker S0", None, None, "condition based"),
        ]))
    else:
        pass

    return events


def get_model_variable(model: Block, variable_name: str) -> Var:
    """Find one symbolic variable in a model hierarchy by its unique name.

    :param model: Root symbolic model block.
    :param variable_name: Exact symbolic variable name.
    :return: Matching symbolic variable.
    """
    variables_by_name: dict[str, Var] = build_name_to_var_lookup(model)
    variable: Var | None = variables_by_name.get(variable_name, None)
    if variable is not None:
        return variable
    else:
        raise KeyError("Variable '" + variable_name + "' is not present in model '" + model.name + "'.")


def configure_res_for_black_start(res_model: Block) -> None:
    """Restore the RES primitive-GFM, zero-voltage black-start state.

    :param res_model: Complete hierarchical RES converter model.
    :return: None.
    """
    res_model.set_parameter_in_model("P_initial_RES_electrical_plant", 0.0)
    res_model.set_parameter_in_model("Q_initial_RES_electrical_plant", 0.0)
    res_model.set_parameter_in_model("v_q_ref_RES_virtual_admittance", 0.0)
    res_model.set_parameter_in_model("v_d_ref_RES_virtual_admittance", 0.0)
    res_model.set_parameter_in_model("gfm_command_RES_mode_transition", 1.0)
    res_model.set_parameter_in_model("gfl_command_RES_mode_transition", 0.0)
    res_model.set_parameter_in_model("gfm_weight_RES_mode_transition", 1.0)
    res_model.set_parameter_in_model("gfl_weight_RES_mode_transition", 0.0)


def configure_gfm_load_for_black_start(gfm_load_model: Block, zero_value: Expr) -> None:
    """Restore the disconnected GFM load to its validated black-start seeds.

    The complete template also supports an already-energised operating point.
    This benchmark explicitly replaces those convenience seeds with the zero
    states used before S3 closes.

    :param gfm_load_model: Complete hierarchical GFM-load model.
    :param zero_value: Symbolic zero constant from the common variable factory.
    :return: None.
    """
    pll: Block = gfm_load_model.children[2]
    lagfm: Block = gfm_load_model.children[4]
    virtual_admittance: Block = gfm_load_model.children[6]
    current_controller: Block = gfm_load_model.children[8]

    # The GFM-load bus is dead and isolated initially, so all dynamic control
    # memories except the PLL frequency integrator start at zero.
    pll.init_eqs[pll.state_vars[0]] = gfm_load_model.children[0].event_dict[
        get_model_variable(gfm_load_model.children[0], "omega_initial_GFM_load_electrical_plant")
    ]
    initial_pll_angle: Expr = zero_value - np.pi / 2.0
    pll.init_eqs[pll.state_vars[1]] = initial_pll_angle
    pll_delayed_angle: Var = list(pll.mode_dict.keys())[0]
    pll.mode_dict[pll_delayed_angle] = initial_pll_angle
    lagfm.init_eqs[lagfm.state_vars[0]] = zero_value

    state_var: Var
    for state_var in virtual_admittance.state_vars:
        virtual_admittance.init_eqs[state_var] = zero_value
    for state_var in current_controller.state_vars:
        current_controller.init_eqs[state_var] = zero_value

    gfm_load_model.set_parameter_in_model("power_command_GFM_dc_load_control", 0.0)
    gfm_load_model.set_parameter_in_model("power_ramp_GFM_dc_load_control", 0.0)
    gfm_load_model.set_parameter_in_model("sync_start_command_GFM_synchronizer", 0.0)
    gfm_load_model.set_parameter_in_model("initially_synchronized_GFM_synchronizer", 0.0)
    gfm_load_model.set_parameter_in_model("sync_start_ramp_GFM_synchronizer", 0.0)
    gfm_load_model.set_parameter_in_model("qualified_delay_GFM_synchronizer", 0.0)
    gfm_load_model.set_parameter_in_model("close_latch_GFM_synchronizer", 0.0)
    gfm_load_model.set_parameter_in_model("limited_adjustment_GFM_synchronizer", 0.0)


def configure_rectifier_for_black_start(rectifier_model: Block) -> None:
    """Start the disconnected diode bridge with an uncharged DC link.

    :param rectifier_model: Complete diode-rectifier EMT model.
    :return: None.
    """
    rectifier_model.set_parameter_in_model("initial_dc_voltage_pu_Rectifier_DC_capacitor", 0.0)
    rectifier_model.set_parameter_in_model("initial_load_current_pu_Rectifier_DC_capacitor", 0.0)
    rectifier_model.set_parameter_in_model("initial_dc_voltage_pu_Rectifier_DC_resistor", 0.0)
    rectifier_model.set_parameter_in_model("initial_dc_voltage_pu_Rectifier_node_balance", 0.0)


def connect_grid_synchronizer(grid: gce.MultiCircuit, grid_pll: Block,
                              gfm_load_model: Block, grid_breaker_model: Block) -> Var:
    """Connect the GFM synchronizer to the measured external grid and S0.

    :param grid: Benchmark circuit containing the common variable factory.
    :param grid_pll: PLL measuring the receiving end of the external RL branch.
    :param gfm_load_model: Complete GFM-load model containing the synchronizer.
    :param grid_breaker_model: Signal-controlled external-grid breaker model.
    :return: GFM angle expressed in the zero-based Simulink coordinate.
    """
    synchronizer: Block = gfm_load_model.children[3]
    local_pll: Block = gfm_load_model.children[2]
    lagfm: Block = gfm_load_model.children[4]
    synchronization_angle: Var = lagfm.out_vars[0]

    # Simulink feeds the raw LAGFM trapezoidal-integrator angle to the
    # synchronizer. Its -pi/2 waveform transform is a separate electrical
    # convention and is not part of the synchronization coordinate.
    grid.var_factory.remove_connection(synchronizer.in_vars[0], local_pll.out_vars[0])
    grid.var_factory.remove_connection(synchronizer.in_vars[2], local_pll.out_vars[1])
    grid.var_factory.add_connection(synchronizer.in_vars[0], grid_pll.out_vars[0])
    grid.var_factory.add_connection(synchronizer.in_vars[2], grid_pll.out_vars[1])

    # The remaining synchronizer inputs continue to represent the island angle
    # and frequency generated by the LAGFM controller.
    grid.var_factory.add_shared_ref_to_var(lagfm.out_vars[1], "GFM_island_frequency_for_S0")
    grid.var_factory.add_shared_ref_to_var(synchronizer.out_vars[0], "Grid_breaker_S0_command")
    grid.var_factory.add_shared_ref_to_var(grid_breaker_model.in_vars[0], "Grid_breaker_S0_command")
    grid.var_factory.add_connection(grid_breaker_model.in_vars[0], synchronizer.out_vars[0])
    return synchronization_angle


def build_static_network() -> tuple[gce.MultiCircuit, list[EditableDevice], list[Block], Var, list[gce.Switch]]:
    """Build the common dead-network topology and attach all EMT models.

    Device/model indices are intentionally aligned and documented where the
    lists are created. This keeps the driver compact without hiding the network
    in configuration classes.

    :return: Grid, aligned devices, aligned EMT models, external-grid angle and black-start switches.
    """
    system_base_mva: float = 4.0
    frequency_hz: float = 50.0
    omega_base: float = 2.0 * np.pi * frequency_hz
    hv_impedance_base_ohm: float = 110.0 * 110.0 / system_base_mva
    lv_impedance_base_ohm: float = 33.0 * 33.0 / system_base_mva

    grid: gce.MultiCircuit = gce.MultiCircuit(
        name="GridForLoads black-start EMT benchmark",
        Sbase=system_base_mva,
        fbase=frequency_hz,
    )

    # Keep every physical switching boundary as a separate bus. This mirrors
    # the Simulink diagram and makes S0, S1, S3, S4 and S5 explicit.
    bus_grid_source: gce.Bus = gce.Bus(name="Grid source 110 kV", Vnom=110.0, is_slack=True)
    bus_after_grid_impedance: gce.Bus = gce.Bus(name="After 110 kV grid impedance", Vnom=110.0)
    bus_transformer_hv: gce.Bus = gce.Bus(name="Transformer HV 110 kV", Vnom=110.0)
    bus_transformer_lv: gce.Bus = gce.Bus(name="Transformer LV 33 kV", Vnom=33.0)
    bus_after_transformer_breaker: gce.Bus = gce.Bus(name="After transformer breaker 33 kV", Vnom=33.0)
    bus_pcc: gce.Bus = gce.Bus(name="Black-start island PCC 33 kV", Vnom=33.0)
    bus_gfm_load: gce.Bus = gce.Bus(name="GFM load terminal 33 kV", Vnom=33.0)
    bus_resistive_load: gce.Bus = gce.Bus(name="Resistive load terminal 33 kV", Vnom=33.0)
    bus_rectifier: gce.Bus = gce.Bus(name="Diode rectifier terminal 33 kV", Vnom=33.0)
    buses: list[gce.Bus] = list([
        bus_grid_source, bus_after_grid_impedance, bus_transformer_hv,
        bus_transformer_lv, bus_after_transformer_breaker, bus_pcc,
        bus_gfm_load, bus_resistive_load, bus_rectifier,
    ])
    bus: gce.Bus
    for bus in buses:
        grid.add_bus(bus)

    grid_source: gce.Generator = gce.Generator(
        name="External grid voltage source", P=1.0, vset=1.0,
        Snom=system_base_mva, freq=frequency_hz, r1=1.0e-6, x1=1.0e-6,
    )
    hv_grid_impedance: gce.Line = gce.Line(
        name="External grid 110 kV series impedance",
        bus_from=bus_grid_source, bus_to=bus_after_grid_impedance,
        r=5.55 / hv_impedance_base_ohm,
        x=omega_base * 0.21 / hv_impedance_base_ohm,
        b=0.0, rate=system_base_mva,
    )
    grid_breaker: gce.Switch = gce.Switch(
        name="S0 external-grid synchronization breaker",
        bus_from=bus_after_grid_impedance, bus_to=bus_transformer_hv,
        r=0.01 / hv_impedance_base_ohm, x=0.0, active=False,
    )

    transformer_resistance_pu: float = 0.2
    transformer_reactance_pu: float = 0.016
    transformer_short_circuit_pct: float = 100.0 * np.sqrt(
        transformer_resistance_pu * transformer_resistance_pu
        + transformer_reactance_pu * transformer_reactance_pu
    )
    transformer: gce.Transformer2W = gce.Transformer2W(
        name="Saturable Yg-Yg 110-33 kV transformer",
        bus_from=bus_transformer_hv, bus_to=bus_transformer_lv,
        HV=110.0, LV=33.0, nominal_power=system_base_mva,
        copper_losses=transformer_resistance_pu * system_base_mva * 1000.0,
        iron_losses=system_base_mva * 1000.0 / 500.0,
        no_load_current=100.0 * np.sqrt(2.0) / 500.0,
        short_circuit_voltage=transformer_short_circuit_pct,
        r=transformer_resistance_pu, x=transformer_reactance_pu,
        rate=system_base_mva,
        conn_f=WindingType.GroundedStar, conn_t=WindingType.GroundedStar,
    )
    transformer_breaker: gce.Switch = gce.Switch(
        name="S1 transformer energization breaker",
        bus_from=bus_transformer_lv, bus_to=bus_after_transformer_breaker,
        r=0.01 / lv_impedance_base_ohm, x=0.0, active=False,
    )
    lv_grid_impedance: gce.Line = gce.Line(
        name="Transformer-to-PCC 33 kV series impedance",
        bus_from=bus_after_transformer_breaker, bus_to=bus_pcc,
        r=5.55 / lv_impedance_base_ohm,
        x=omega_base * 0.21 / lv_impedance_base_ohm,
        b=0.0, rate=system_base_mva,
    )

    # The black-start power flow must seed the disconnected RES at zero power.
    # A nonzero static P is replayed into the EMT P output after the explicit
    # device initializer, even though the electrical states correctly start at
    # zero. That inconsistent replay produced a single artificial 0.5 pu sample
    # at t=0 before the first DAE step restored the physical v*i measurement.
    # The later 0.5 pu GFL order is owned by the converter control template and
    # therefore does not depend on this static initialization value.
    res_generator: gce.Generator = gce.Generator(
        name="RES black-start converter", P=0.0, Q=0.0, vset=1.0,
        control_mode=GeneratorControlMode.Q, Snom=system_base_mva,
        freq=frequency_hz, Pmin=0.0, Pmax=system_base_mva,
    )
    gfm_breaker: gce.Switch = gce.Switch(
        name="S3 GFM-load connection breaker", bus_from=bus_pcc, bus_to=bus_gfm_load,
        r=0.001 / lv_impedance_base_ohm, x=0.0, active=False,
    )
    resistive_breaker: gce.Switch = gce.Switch(
        name="S4 resistive-load breaker", bus_from=bus_pcc, bus_to=bus_resistive_load,
        r=0.01 / lv_impedance_base_ohm, x=0.0, active=False,
    )
    rectifier_breaker: gce.Switch = gce.Switch(
        name="S5 diode-rectifier breaker", bus_from=bus_pcc, bus_to=bus_rectifier,
        r=0.01 / lv_impedance_base_ohm, x=0.0, active=False,
    )
    # S3 is open at t=0 and the dynamic DC-load command starts from zero. Keep
    # the static load seed at the same black-start operating point so the PF
    # replay cannot inject an isolated -0.5 pu sample into the GFM P output.
    gfm_load: gce.Load = gce.Load(
        name="2 MW grid-forming load", P=0.0, Q=0.0,
        P1=0.0, P2=0.0, P3=0.0,
        Q1=0.0, Q2=0.0, Q3=0.0,
    )
    resistive_load: gce.Load = gce.Load(
        name="0.5 MW three-phase resistive load", P=0.5, Q=0.0,
        P1=0.5 / 3.0, P2=0.5 / 3.0, P3=0.5 / 3.0,
        Q1=0.0, Q2=0.0, Q3=0.0,
    )
    rectifier_load: gce.Load = gce.Load(
        name="0.5 MW six-pulse diode load", P=0.5, Q=0.0,
        P1=0.5 / 3.0, P2=0.5 / 3.0, P3=0.5 / 3.0,
        Q1=0.0, Q2=0.0, Q3=0.0,
    )
    transformer_hv_shunt: gce.Load = gce.Load(
        name="Transformer HV 100 W grounded shunt", P=0.0001, Q=0.0,
        P1=0.0001 / 3.0, P2=0.0001 / 3.0, P3=0.0001 / 3.0,
    )
    transformer_lv_shunt: gce.Load = gce.Load(
        name="Transformer LV 100 W grounded shunt", P=0.0001, Q=0.0,
        P1=0.0001 / 3.0, P2=0.0001 / 3.0, P3=0.0001 / 3.0,
    )
    load: gce.Load
    for load in list([gfm_load, resistive_load, rectifier_load, transformer_hv_shunt,
                      transformer_lv_shunt]):
        load.conn = ShuntConnectionType.GroundedStar

    grid.add_generator(bus=bus_grid_source, api_obj=grid_source)
    grid.add_line(hv_grid_impedance)
    grid.add_switch(grid_breaker)
    grid.add_transformer2w(transformer)
    grid.add_switch(transformer_breaker)
    grid.add_line(lv_grid_impedance)
    grid.add_generator(bus=bus_pcc, api_obj=res_generator)
    grid.add_switch(gfm_breaker)
    grid.add_load(bus=bus_gfm_load, api_obj=gfm_load)
    grid.add_switch(resistive_breaker)
    grid.add_load(bus=bus_resistive_load, api_obj=resistive_load)
    grid.add_switch(rectifier_breaker)
    grid.add_load(bus=bus_rectifier, api_obj=rectifier_load)
    grid.add_load(bus=bus_transformer_hv, api_obj=transformer_hv_shunt)
    grid.add_load(bus=bus_transformer_lv, api_obj=transformer_lv_shunt)

    for bus in buses:
        get_bus_emt_template(grid=grid, bus=bus)

    # Build every model once. Devices stay in the grid in every case; open
    # switching devices isolate the parts that are not used by shorter cases.
    grid_source_model: Block = get_simulink_ideal_grid_source_emt_template(
        vf=grid.var_factory, name="External_grid_source_EMT",
    ).block
    hv_grid_impedance_model: Block = get_three_phase_series_rl_emt_template(
        vf=grid.var_factory,
        name="External_grid_impedance_EMT",
    ).block
    grid_pll: Block = attach_external_grid_pll(
        vf=grid.var_factory,
        line_model=hv_grid_impedance_model,
    )
    grid_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=True, seed_from_pf_active=False,
        initial_closed=False, open_conductance=hv_impedance_base_ohm / 1.0e8,
        closed_parallel_conductance=hv_impedance_base_ohm / 1.0e8,
        algebraic_branch=True, name="S0_grid_breaker_EMT",
    ).block
    transformer_model: Block = get_xfmr_emt_template(
        vf=grid.var_factory, conn_f=WindingType.GroundedStar,
        conn_t=WindingType.GroundedStar, name="Saturable_transformer_EMT",
    ).block
    transformer_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False, open_conductance=lv_impedance_base_ohm / 1.0e8,
        closed_parallel_conductance=lv_impedance_base_ohm / 1.0e8,
        algebraic_branch=True, name="S1_transformer_breaker_EMT",
    ).block
    lv_grid_impedance_model: Block = get_three_phase_series_rl_emt_template(
        vf=grid.var_factory,
        name="Transformer_to_PCC_impedance_EMT",
    ).block
    res_model: Block = get_complete_res_converter(vf=grid.var_factory).block
    gfm_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False,
        # S3 is the only switch closed in Case 2. Preserve the 0.001 ohm
        # resistance configured in the Simulink Three-Phase Breaker instead of
        # accepting the switch template's generic closed-state conductance.
        manual_closed_conductance=lv_impedance_base_ohm / 0.001,
        open_conductance=lv_impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=lv_impedance_base_ohm / 1.0e9,
        algebraic_branch=True, name="S3_GFM_load_breaker_EMT",
    ).block
    gfm_load_model: Block = get_complete_gfm_load(vf=grid.var_factory).block
    resistive_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False,
        # Match the 0.01 ohm Three-Phase Breaker resistance used by Simulink.
        manual_closed_conductance=lv_impedance_base_ohm / 0.01,
        open_conductance=lv_impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=lv_impedance_base_ohm / 1.0e9,
        algebraic_branch=True, zero_current_opening=True,
        zero_current_threshold=1.0e-9, name="S4_resistive_load_breaker_EMT",
    ).block
    resistive_load_model: Block = get_shunt_r_emt_template(
        vf=grid.var_factory, name="Resistive_load_EMT",
    ).block
    rectifier_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False,
        # Match the 0.01 ohm Three-Phase Breaker resistance used by Simulink.
        manual_closed_conductance=lv_impedance_base_ohm / 0.01,
        open_conductance=lv_impedance_base_ohm / 1.0e9,
        closed_parallel_conductance=lv_impedance_base_ohm / 1.0e9,
        algebraic_branch=True, zero_current_opening=True,
        zero_current_threshold=1.0e-9, name="S5_rectifier_breaker_EMT",
    ).block
    rectifier_model: Block = get_complete_diode_rectifier(vf=grid.var_factory).block
    transformer_hv_shunt_model: Block = get_shunt_r_emt_template(
        vf=grid.var_factory, name="Transformer_HV_grounded_shunt_EMT",
    ).block
    transformer_lv_shunt_model: Block = get_shunt_r_emt_template(
        vf=grid.var_factory, name="Transformer_LV_grounded_shunt_EMT",
    ).block

    # Apply the Simulink transformer saturation curve and residual flux.
    transformer_model.set_parameter_in_model("xfmr_use_linear_core", 0.0)
    transformer_model.set_parameter_in_model("xfmr_use_piecewise_core", 1.0)
    transformer_model.set_parameter_in_model("xfmr_core_topology_code", 1.0)
    transformer_model.set_parameter_in_model("xfmr_piecewise_flux_1", 1.2 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model("xfmr_piecewise_current_1", 0.005 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model("xfmr_piecewise_flux_2", 1.9 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model("xfmr_piecewise_current_2", 0.1 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model("xfmr_use_fixed_initial_flux", 1.0)
    transformer_model.set_parameter_in_model("xfmr_initial_flux_a", 0.8 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model("xfmr_initial_flux_b", -0.4 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model("xfmr_initial_flux_c", 0.4 * np.sqrt(2.0))
    transformer_model.set_parameter_in_model("xfmr_c_term", 0.0)

    # Assign the 4 MVA system-base values to the reused 2 MVA GFM controls.
    gfm_load_model.set_parameter_in_model("r_virtual_emt_pu_GFM_virtual_admittance", 0.04)
    gfm_load_model.set_parameter_in_model("x_virtual_emt_pu_GFM_virtual_admittance", 0.40)
    gfm_load_model.set_parameter_in_model("i_max_emt_pu_GFM_current_limiter", 0.5 * 1.1 * np.sqrt(2.0))
    gfm_load_model.set_parameter_in_model("r_filter_emt_pu_GFM_current_controller", 0.02)
    gfm_load_model.set_parameter_in_model("x_filter_emt_pu_GFM_current_controller", 0.20)

    # These device-specific overrides define the EMT black-start state. Bus,
    # branch and transformer electrical seeds are supplied later by a balanced
    # power flow, as required by the generic EMT initialization machinery.
    grid_source_model.set_parameter_in_model("phi_v", 0.0)
    grid_source_model.set_parameter_in_model("Vpk", np.sqrt(2.0))
    grid_source_model.set_parameter_in_model("E_scale", 1.0)
    configure_res_for_black_start(res_model)
    zero_value: Expr = grid.var_factory.add_const(0.0)
    configure_gfm_load_for_black_start(gfm_load_model, zero_value)
    configure_rectifier_for_black_start(rectifier_model)
    connect_grid_synchronizer(grid, grid_pll, gfm_load_model, grid_breaker_model)

    # Device and model indices used by event/result functions:
    # 0 source, 1 HV impedance, 2 S0, 3 transformer, 4 S1, 5 LV impedance,
    # 6 RES, 7 S3, 8 GFM load, 9 S4, 10 resistive load, 11 S5,
    # 12 rectifier, 13 transformer HV grounded shunt,
    # 14 transformer LV grounded shunt.
    devices: list[EditableDevice] = list([
        grid_source, hv_grid_impedance, grid_breaker, transformer,
        transformer_breaker, lv_grid_impedance, res_generator, gfm_breaker,
        gfm_load, resistive_breaker, resistive_load, rectifier_breaker,
        rectifier_load, transformer_hv_shunt, transformer_lv_shunt,
    ])
    models: list[Block] = list([
        grid_source_model, hv_grid_impedance_model, grid_breaker_model, transformer_model,
        transformer_breaker_model, lv_grid_impedance_model, res_model, gfm_breaker_model,
        gfm_load_model, resistive_breaker_model, resistive_load_model, rectifier_breaker_model,
        rectifier_model, transformer_hv_shunt_model, transformer_lv_shunt_model,
    ])

    device_index: int
    for device_index in range(len(devices)):
        set_emt_model(
            device=devices[device_index],
            model=models[device_index],
            var_factory=grid.var_factory,
        )

    grid_source_angle: Var = grid_pll.out_vars[0]
    black_start_switches: list[gce.Switch] = list([
        grid_breaker,
        transformer_breaker,
        gfm_breaker,
        resistive_breaker,
        rectifier_breaker,
    ])
    return grid, devices, models, grid_source_angle, black_start_switches


def run_initialization_power_flow(grid: gce.MultiCircuit,
                                  black_start_switches: list[gce.Switch]) -> PowerFlowResults:
    """Calculate the balanced black-start snapshot used to seed the EMT problem.

    All benchmark switches remain open. VeraGrid solves the external-grid
    island because it contains the slack bus. Islands without an angular
    reference are intentionally not solved, so their preallocated power-flow
    voltages, powers and currents remain zero. Passing this result object to
    ``EmtProblemDae`` provides explicit zero seeds without replacing the dead
    network by an energized operating point.

    :param grid: Complete benchmark network with attached EMT models.
    :param black_start_switches: S0, S1, S3, S4 and S5 switching devices.
    :return: Black-start power-flow results used by ``EmtProblemDae``.
    """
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

    # Static and EMT switch states must describe the same black-start topology.
    # Failing here prevents an accidental energized initialization if a switch
    # default is changed while editing the network.
    switch: gce.Switch
    for switch in black_start_switches:
        if switch.active:
            raise RuntimeError(
                "Black-start initialization requires an open switch: " + switch.name
            )
        else:
            pass

    power_flow: PowerFlowDriver = PowerFlowDriver(grid=grid, options=power_flow_options)
    power_flow.run()

    power_flow_results: PowerFlowResults = power_flow.results
    power_flow_converged: bool = bool(power_flow_results.converged)
    dead_bus_voltage_maximum: float = float(np.max(np.abs(power_flow_results.voltage[2:])))
    print("Power flow converged: " + str(power_flow_converged))
    print(power_flow_results.get_bus_df())
    print(power_flow_results.get_branch_df())
    if power_flow_converged:
        pass
    else:
        raise RuntimeError("The external-grid initialization power flow did not converge.")

    # Buses from the transformer HV terminal onward belong to dead islands at
    # t=0. A nonzero result here would silently remove the black-start transient.
    if dead_bus_voltage_maximum <= 1.0e-12:
        pass
    else:
        raise RuntimeError(
            "The black-start power flow energized a disconnected bus; maximum dead-bus voltage is "
            + str(dead_bus_voltage_maximum)
            + " pu."
        )

    return power_flow_results


def add_benchmark_event(grid: gce.MultiCircuit, event_group: EmtEventsGroup,
                        device: EditableDevice, parameter: Var, event_name: str,
                        start_time: float, end_time: float, value: float,
                        transition: DynamicEventTransitionType) -> None:
    """Add one named and time-aligned EMT event to a benchmark group.

    :param grid: Circuit receiving the event.
    :param event_group: Cumulative event group owning the event.
    :param device: Physical device whose model contains the parameter.
    :param parameter: Runtime parameter or mode variable changed by the event.
    :param event_name: Human-readable event name.
    :param start_time: Event start in seconds.
    :param end_time: Event end in seconds; equal to start for a step.
    :param value: Final event value.
    :param transition: Step or ramp transition type.
    :return: None.
    """
    event: EmtEvent = EmtEvent(
        name=event_name,
        device=device,
        parameter=parameter,
        time=start_time,
        end_time=end_time,
        value=value,
        group=event_group,
        force_step_alignment=True,
        transition_type=transition,
    )
    grid.add_emt_event(event)


def add_res_voltage_ramp(grid: gce.MultiCircuit, event_group: EmtEventsGroup,
                         devices: list[EditableDevice], models: list[Block]) -> None:
    """Add the common dead-bus RES voltage-reference ramp.

    :param grid: Benchmark circuit.
    :param event_group: Group receiving the event.
    :param devices: Aligned physical-device list.
    :param models: Aligned EMT-model list.
    :return: None.
    """
    add_benchmark_event(
        grid=grid,
        event_group=event_group,
        device=devices[6],
        parameter=get_model_variable(models[6], "v_q_ref_RES_virtual_admittance"),
        event_name="Ramp RES voltage reference from zero to nominal",
        start_time=1.0e-5,
        end_time=1.5,
        value=np.sqrt(2.0),
        transition=DynamicEventTransitionType.Ramp,
    )


def add_gfm_load_startup(grid: gce.MultiCircuit, event_group: EmtEventsGroup,
                         devices: list[EditableDevice], models: list[Block]) -> None:
    """Add S3 closing, the GFM-load power ramp and the RES mode change.

    :param grid: Benchmark circuit.
    :param event_group: Group receiving the cumulative startup events.
    :param devices: Aligned physical-device list.
    :param models: Aligned EMT-model list.
    :return: None.
    """
    add_benchmark_event(
        grid, event_group, devices[7],
        get_model_variable(models[7], "switch_closed_mode"),
        "Close S3 and connect the GFM load", 1.75, 1.75, 1.0,
        DynamicEventTransitionType.Step,
    )
    add_benchmark_event(
        grid, event_group, devices[8],
        get_model_variable(models[8], "power_command_GFM_dc_load_control"),
        "Start the 1.5 s GFM-load power ramp", 2.25, 2.25, 1.0,
        DynamicEventTransitionType.Step,
    )
    add_benchmark_event(
        grid, event_group, devices[6],
        get_model_variable(models[6], "gfm_command_RES_mode_transition"),
        "Ramp the RES primitive-GFM weight down", 4.5, 4.5, 0.0,
        DynamicEventTransitionType.Step,
    )
    add_benchmark_event(
        grid, event_group, devices[6],
        get_model_variable(models[6], "gfl_command_RES_mode_transition"),
        "Ramp the RES GFL weight up", 4.5, 4.5, 1.0,
        DynamicEventTransitionType.Step,
    )


def add_island_load_tests(grid: gce.MultiCircuit, event_group: EmtEventsGroup,
                          devices: list[EditableDevice], models: list[Block]) -> None:
    """Add the S4 resistive-load and S5 nonlinear-load disturbance tests.

    :param grid: Benchmark circuit.
    :param event_group: Group receiving the cumulative load events.
    :param devices: Aligned physical-device list.
    :param models: Aligned EMT-model list.
    :return: None.
    """
    add_benchmark_event(
        grid, event_group, devices[9], get_model_variable(models[9], "switch_closed_mode"),
        "Close S4 resistive-load breaker", 6.0, 6.0, 1.0, DynamicEventTransitionType.Step,
    )
    add_benchmark_event(
        grid, event_group, devices[9], get_model_variable(models[9], "switch_closed_mode"),
        "Open S4 resistive-load breaker", 8.0, 8.0, 0.0, DynamicEventTransitionType.Step,
    )
    add_benchmark_event(
        grid, event_group, devices[11], get_model_variable(models[11], "switch_closed_mode"),
        "Close S5 diode-rectifier breaker", 9.5, 9.5, 1.0, DynamicEventTransitionType.Step,
    )
    add_benchmark_event(
        grid, event_group, devices[11], get_model_variable(models[11], "switch_closed_mode"),
        "Open S5 diode-rectifier breaker", 11.5, 11.5, 0.0, DynamicEventTransitionType.Step,
    )


def add_grid_reconnection_sequence(grid: gce.MultiCircuit, event_group: EmtEventsGroup,
                                   devices: list[EditableDevice], models: list[Block]) -> None:
    """Add transformer energisation and enable condition-based S0 closing.

    :param grid: Benchmark circuit.
    :param event_group: Full black-start event group.
    :param devices: Aligned physical-device list.
    :param models: Aligned EMT-model list.
    :return: None.
    """
    add_benchmark_event(
        grid, event_group, devices[4], get_model_variable(models[4], "switch_closed_mode"),
        "Close S1 and energise the transformer", 13.0, 13.0, 1.0,
        DynamicEventTransitionType.Step,
    )
    add_benchmark_event(
        grid, event_group, devices[8],
        get_model_variable(models[8], "sync_start_command_GFM_synchronizer"),
        "Enable GFM-load to external-grid synchronization", 17.0, 17.0, 1.0,
        DynamicEventTransitionType.Step,
    )
    # There is deliberately no event for S0. The signal-controlled switch is
    # closed only by the qualified synchronizer output.


def build_case_event_groups(grid: gce.MultiCircuit, devices: list[EditableDevice],
                            models: list[Block], selected_case: str) -> EmtEventsGroup:
    """Build the four explicit cumulative groups and return the selected one.

    :param grid: Fresh benchmark circuit.
    :param devices: Aligned physical-device list.
    :param models: Aligned EMT-model list.
    :param selected_case: Case that will be simulated on this fresh circuit.
    :return: Selected cumulative EMT event group.
    """
    group_1: EmtEventsGroup = EmtEventsGroup(name="EG_01_vsc_startup")
    group_2: EmtEventsGroup = EmtEventsGroup(name="EG_02_vsc_gfml_startup")
    group_3: EmtEventsGroup = EmtEventsGroup(name="EG_03_island_load_tests")
    group_4: EmtEventsGroup = EmtEventsGroup(name="EG_04_full_black_start")
    event_groups: list[EmtEventsGroup] = list([group_1, group_2, group_3, group_4])
    event_group: EmtEventsGroup
    for event_group in event_groups:
        grid.add_emt_events_group(event_group)

    add_res_voltage_ramp(grid, group_1, devices, models)

    add_res_voltage_ramp(grid, group_2, devices, models)
    add_gfm_load_startup(grid, group_2, devices, models)

    add_res_voltage_ramp(grid, group_3, devices, models)
    add_gfm_load_startup(grid, group_3, devices, models)
    add_island_load_tests(grid, group_3, devices, models)

    add_res_voltage_ramp(grid, group_4, devices, models)
    add_gfm_load_startup(grid, group_4, devices, models)
    add_island_load_tests(grid, group_4, devices, models)
    add_grid_reconnection_sequence(grid, group_4, devices, models)

    event_group_name: str = get_case_settings(selected_case)[0]
    selected_group: EmtEventsGroup | None = None
    for event_group in event_groups:
        if event_group.name == event_group_name:
            selected_group = event_group
        else:
            pass

    if selected_group is not None:
        return selected_group
    else:
        raise RuntimeError("The selected EMT event group was not built: " + event_group_name)


def get_result_series(problem: EmtProblemDae, values: np.ndarray, variable: Var) -> np.ndarray | None:
    """Get one EMT output by stable symbolic identity.

    :param problem: Compiled EMT problem.
    :param values: State and algebraic result matrix.
    :param variable: Symbolic result variable.
    :return: One-dimensional series, or ``None`` when it was not retained.
    """
    candidate_var: Var
    for candidate_var in problem.get_state_vars():
        if candidate_var.uid == variable.uid:
            return values[:, problem.get_var_idx(candidate_var)]
        else:
            pass
    for candidate_var in problem.get_algebraic_vars():
        if candidate_var.uid == variable.uid:
            return values[:, problem.get_var_idx(candidate_var)]
        else:
            pass
    return None


def append_signal(signals: list[tuple[str, str, np.ndarray]], signal_name: str,
                  unit: str, problem: EmtProblemDae, values: np.ndarray,
                  variable: Var, scale: float) -> None:
    """Append one available scaled result channel to the export list.

    :param signals: Mutable list receiving the result channel.
    :param signal_name: Stable output name.
    :param unit: Physical or per-unit display unit.
    :param problem: Compiled EMT problem.
    :param values: State and algebraic result matrix.
    :param variable: Symbolic variable to extract.
    :param scale: Multiplicative result conversion.
    :return: None.
    """
    raw_series: np.ndarray | None = get_result_series(problem, values, variable)
    if raw_series is not None:
        signals.append((signal_name, unit, raw_series * scale))
    else:
        print("Result channel unavailable: " + signal_name + " (" + variable.name + ")")


def append_three_phase_signals(signals: list[tuple[str, str, np.ndarray]], signal_prefix: str,
                               unit: str, problem: EmtProblemDae, values: np.ndarray,
                               variables: list[Var], scale: float) -> None:
    """Append A, B and C channels with a common name and unit.

    :param signals: Mutable list receiving the channels.
    :param signal_prefix: Base output name.
    :param unit: Physical or per-unit display unit.
    :param problem: Compiled EMT problem.
    :param values: State and algebraic result matrix.
    :param variables: Phase A, B and C variables.
    :param scale: Multiplicative result conversion.
    :return: None.
    """
    phase_index: int
    phase_names: list[str] = list(["a", "b", "c"])
    if len(variables) == 3:
        for phase_index in range(3):
            append_signal(
                signals, signal_prefix + "_" + phase_names[phase_index], unit,
                problem, values, variables[phase_index], scale,
            )
    else:
        raise ValueError("Three variables are required for signal: " + signal_prefix)


def add_derived_power_signals(signals: list[tuple[str, str, np.ndarray]],
                              voltage_prefix: str, current_prefix: str,
                              power_prefix: str) -> None:
    """Calculate amplitude-invariant instantaneous P and Q from saved abc signals.

    :param signals: Result signals containing the requested abc channels.
    :param voltage_prefix: Voltage-channel prefix.
    :param current_prefix: Current-channel prefix.
    :param power_prefix: Prefix for the appended active and reactive powers.
    :return: None.
    """
    voltage_phases: list[np.ndarray] = list()
    current_phases: list[np.ndarray] = list()
    phase_name: str
    signal_name: str
    unit: str
    series: np.ndarray
    for phase_name in list(["a", "b", "c"]):
        for signal_name, unit, series in signals:
            if signal_name == voltage_prefix + "_" + phase_name:
                voltage_phases.append(series)
            elif signal_name == current_prefix + "_" + phase_name:
                current_phases.append(series)
            else:
                pass

    if len(voltage_phases) == 3 and len(current_phases) == 3:
        voltage_abc: np.ndarray = np.column_stack(voltage_phases)
        current_abc: np.ndarray = np.column_stack(current_phases)
        power_base_per_phase_va: float = 4.0e6 / 3.0
        active_power: np.ndarray = (
            np.sum(voltage_abc * current_abc, axis=1) / 3.0
        ) / power_base_per_phase_va
        reactive_power: np.ndarray = (
            (voltage_abc[:, 0] - voltage_abc[:, 1]) * current_abc[:, 2]
            + (voltage_abc[:, 1] - voltage_abc[:, 2]) * current_abc[:, 0]
            + (voltage_abc[:, 2] - voltage_abc[:, 0]) * current_abc[:, 1]
        ) / (3.0 * np.sqrt(3.0) * power_base_per_phase_va)
        signals.append((power_prefix + "_p", "pu", active_power))
        signals.append((power_prefix + "_q", "pu", reactive_power))
    else:
        print("Derived power unavailable: " + power_prefix)


def collect_case_signals(case_name: str, problem: EmtProblemDae, time_values: np.ndarray,
                         state_values: np.ndarray, models: list[Block],
                         grid_source_angle: Var) -> list[tuple[str, str, np.ndarray]]:
    """Collect physical, control and switching signals used by all plots.

    :param case_name: Selected benchmark case.
    :param problem: Compiled EMT problem.
    :param time_values: Solver time samples.
    :param state_values: Solver state and algebraic values.
    :param models: Aligned EMT-model list.
    :param grid_source_angle: Measured external-grid PLL angle.
    :return: Flat list of signal name, unit and series tuples.
    """
    signals: list[tuple[str, str, np.ndarray]] = list()
    res_model: Block = models[6]
    gfm_load_model: Block = models[8]
    transformer_model: Block = models[3]
    rectifier_model: Block = models[12]

    res_plant: Block = res_model.children[0]
    res_measurement: Block = res_model.children[3]
    res_transition: Block = res_model.children[6]
    gfm_plant: Block = gfm_load_model.children[0]
    gfm_dc_control: Block = gfm_load_model.children[1]
    gfm_pll: Block = gfm_load_model.children[2]
    gfm_synchronizer: Block = gfm_load_model.children[3]
    gfm_lagfm: Block = gfm_load_model.children[4]
    gfm_measurement: Block = gfm_load_model.children[5]
    grid_pll: Block = models[1].children[1]

    phase_voltage_base_v: float = 33000.0 / np.sqrt(3.0)
    current_base_a: float = 4.0e6 / (3.0 * phase_voltage_base_v)
    frequency_scale_hz: float = 1.0 / (2.0 * np.pi)

    append_three_phase_signals(
        signals, "pcc_voltage", "V", problem, state_values,
        list(res_plant.in_vars[0:3]), phase_voltage_base_v,
    )
    append_three_phase_signals(
        signals, "res_current", "A", problem, state_values,
        list(res_plant.out_vars[0:3]), current_base_a,
    )
    append_signal(signals, "res_p", "pu", problem, state_values, res_plant.out_vars[3], 1.0)
    append_signal(signals, "res_q", "pu", problem, state_values, res_plant.out_vars[4], 1.0)
    append_signal(signals, "res_v_q", "pu peak", problem, state_values, res_measurement.out_vars[0], 1.0)
    append_signal(signals, "res_v_d", "pu peak", problem, state_values, res_measurement.out_vars[1], 1.0)
    append_signal(signals, "res_i_q", "pu peak", problem, state_values, res_measurement.out_vars[2], 1.0)
    append_signal(signals, "res_i_d", "pu peak", problem, state_values, res_measurement.out_vars[3], 1.0)
    append_signal(signals, "res_angle", "rad", problem, state_values, res_transition.out_vars[0], 1.0)
    append_signal(signals, "res_frequency", "Hz", problem, state_values,
                  res_transition.out_vars[1], frequency_scale_hz)

    append_three_phase_signals(
        signals, "gfm_load_voltage", "V", problem, state_values,
        list(gfm_plant.in_vars[0:3]), phase_voltage_base_v,
    )
    append_three_phase_signals(
        signals, "gfm_load_current", "A", problem, state_values,
        list(gfm_plant.out_vars[0:3]), current_base_a,
    )
    append_signal(signals, "gfm_load_p", "pu", problem, state_values, gfm_plant.out_vars[3], 1.0)
    append_signal(signals, "gfm_load_dc_voltage", "pu", problem, state_values, gfm_plant.out_vars[4], 1.0)
    append_signal(signals, "gfm_load_dc_current", "pu", problem, state_values, gfm_plant.out_vars[5], 1.0)
    append_signal(signals, "gfm_load_converter_power", "pu", problem, state_values, gfm_plant.out_vars[6], 1.0)
    append_signal(signals, "gfm_load_power_reference", "pu", problem, state_values,
                  gfm_dc_control.out_vars[1], 1.0)
    append_signal(signals, "gfm_load_v_q", "pu peak", problem, state_values,
                  gfm_measurement.out_vars[0], 1.0)
    append_signal(signals, "gfm_load_v_d", "pu peak", problem, state_values,
                  gfm_measurement.out_vars[1], 1.0)
    append_signal(signals, "gfm_load_i_q", "pu peak", problem, state_values,
                  gfm_measurement.out_vars[2], 1.0)
    append_signal(signals, "gfm_load_i_d", "pu peak", problem, state_values,
                  gfm_measurement.out_vars[3], 1.0)
    append_signal(signals, "gfm_load_angle", "rad", problem, state_values,
                  gfm_lagfm.out_vars[0], 1.0)
    append_signal(signals, "gfm_load_frequency", "Hz", problem, state_values,
                  gfm_lagfm.out_vars[1], frequency_scale_hz)
    append_signal(signals, "gfm_load_pll_angle", "rad", problem, state_values,
                  gfm_pll.out_vars[0], 1.0)
    append_signal(signals, "gfm_load_pll_frequency", "Hz", problem, state_values,
                  gfm_pll.out_vars[1], frequency_scale_hz)
    append_signal(signals, "s0_grid_breaker_closed", "boolean", problem, state_values,
                  gfm_synchronizer.out_vars[0], 1.0)
    append_signal(signals, "synchronizer_frequency_adjustment", "rad/s", problem, state_values,
                  gfm_synchronizer.out_vars[1], 1.0)

    rectifier_node_balance: Block = rectifier_model.children[-1]
    append_three_phase_signals(
        signals, "rectifier_voltage", "V", problem, state_values,
        list(rectifier_node_balance.out_vars[0:3]), phase_voltage_base_v,
    )
    append_three_phase_signals(
        signals, "rectifier_current", "A", problem, state_values,
        list(rectifier_model.out_vars[0:3]), current_base_a,
    )
    append_signal(signals, "rectifier_dc_positive", "V", problem, state_values,
                  rectifier_node_balance.out_vars[3], phase_voltage_base_v)
    append_signal(signals, "rectifier_dc_negative", "V", problem, state_values,
                  rectifier_node_balance.out_vars[4], phase_voltage_base_v)
    rectifier_dc_positive: np.ndarray | None = get_saved_signal(signals, "rectifier_dc_positive")
    rectifier_dc_negative: np.ndarray | None = get_saved_signal(signals, "rectifier_dc_negative")
    if rectifier_dc_positive is not None and rectifier_dc_negative is not None:
        signals.append((
            "rectifier_dc_voltage", "V", rectifier_dc_positive - rectifier_dc_negative,
        ))
    else:
        pass

    append_three_phase_signals(
        signals, "transformer_lv_current", "A", problem, state_values,
        list([
            get_model_variable(transformer_model, "it_A"),
            get_model_variable(transformer_model, "it_B"),
            get_model_variable(transformer_model, "it_C"),
        ]),
        -4.0e6 / (3.0 * phase_voltage_base_v),
    )
    append_signal(signals, "external_grid_angle", "rad", problem, state_values,
                  grid_source_angle, 1.0)
    append_signal(signals, "external_grid_frequency", "Hz", problem, state_values,
                  grid_pll.out_vars[1], frequency_scale_hz)

    # Breakers controlled by scheduled events do not expose their mode as a
    # solver output. Their exact commanded traces are saved next to actual S0.
    if case_name == "vsc_startup":
        s3_closed: np.ndarray = np.zeros_like(time_values)
    else:
        s3_closed = np.where(time_values >= 1.75, 1.0, 0.0)
    if case_name == "island_load_tests" or case_name == "full_black_start":
        s4_closed: np.ndarray = np.where(
            np.logical_and(time_values >= 6.0, time_values < 8.0), 1.0, 0.0,
        )
        s5_closed: np.ndarray = np.where(
            np.logical_and(time_values >= 9.5, time_values < 11.5), 1.0, 0.0,
        )
    else:
        s4_closed = np.zeros_like(time_values)
        s5_closed = np.zeros_like(time_values)
    if case_name == "full_black_start":
        s1_closed: np.ndarray = np.where(time_values >= 13.0, 1.0, 0.0)
    else:
        s1_closed = np.zeros_like(time_values)
    signals.append(("s3_gfm_load_breaker_command", "boolean", s3_closed))
    signals.append(("s4_resistive_breaker_command", "boolean", s4_closed))
    signals.append(("s5_rectifier_breaker_command", "boolean", s5_closed))
    signals.append(("s1_transformer_breaker_command", "boolean", s1_closed))

    add_derived_power_signals(signals, "pcc_voltage", "res_current", "res_calculated")
    add_derived_power_signals(signals, "gfm_load_voltage", "gfm_load_current", "gfm_load_calculated")

    # Synchronisation comparisons use unwrapped angles so the result remains
    # continuous across each 2*pi boundary.
    grid_angle: np.ndarray | None = None
    gfm_angle: np.ndarray | None = None
    grid_frequency: np.ndarray | None = None
    gfm_frequency: np.ndarray | None = None
    signal_name: str
    unit: str
    series: np.ndarray
    for signal_name, unit, series in signals:
        if signal_name == "external_grid_angle":
            grid_angle = series
        elif signal_name == "gfm_load_angle":
            gfm_angle = series
        elif signal_name == "external_grid_frequency":
            grid_frequency = series
        elif signal_name == "gfm_load_frequency":
            gfm_frequency = series
        else:
            pass

    if grid_angle is not None and gfm_angle is not None:
        angle_difference: np.ndarray = np.angle(np.exp(1j * (grid_angle - gfm_angle)))
        signals.append(("grid_gfm_angle_difference", "rad", angle_difference))
    else:
        pass
    if grid_frequency is not None and gfm_frequency is not None:
        signals.append(("grid_gfm_frequency_difference", "Hz", grid_frequency - gfm_frequency))
    else:
        pass

    return signals


def get_saved_signal(signals: list[tuple[str, str, np.ndarray]], signal_name: str) -> np.ndarray | None:
    """Return one named exported series.

    :param signals: Flat result-channel list.
    :param signal_name: Stable channel name.
    :return: Signal series, or ``None`` when unavailable.
    """
    saved_name: str
    unit: str
    series: np.ndarray
    for saved_name, unit, series in signals:
        if saved_name == signal_name:
            return series
        else:
            pass
    return None


def save_signals(output_folder: Path, time_values: np.ndarray,
                 state_values: np.ndarray, derivative_values: np.ndarray,
                 signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Save raw solver arrays, individual signals and one comparison CSV.

    :param output_folder: Case-specific deterministic output directory.
    :param time_values: Solver time samples.
    :param state_values: State and algebraic result matrix.
    :param derivative_values: Differential result matrix.
    :param signals: Flat named result-channel list.
    :return: None.
    """
    raw_folder: Path = output_folder / "raw"
    signal_folder: Path = output_folder / "signals"
    csv_folder: Path = output_folder / "csv"
    raw_folder.mkdir(parents=True, exist_ok=True)
    signal_folder.mkdir(parents=True, exist_ok=True)
    csv_folder.mkdir(parents=True, exist_ok=True)

    np.save(raw_folder / "time_s.npy", time_values)
    np.save(raw_folder / "state_and_algebraic_values.npy", state_values)
    np.save(raw_folder / "differential_values.npy", derivative_values)

    signal_name: str
    unit: str
    series: np.ndarray
    for signal_name, unit, series in signals:
        np.save(signal_folder / (signal_name + ".npy"), series)

    csv_path: Path = csv_folder / "veragrid_black_start_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer: csv.writer = csv.writer(csv_file)
        header: list[str] = list(["time_s"])
        for signal_name, unit, series in signals:
            header.append(signal_name + " [" + unit + "]")
        writer.writerow(header)

        sample_index: int
        for sample_index in range(len(time_values)):
            row: list[float] = list([float(time_values[sample_index])])
            for signal_name, unit, series in signals:
                row.append(float(series[sample_index]))
            writer.writerow(row)


def find_grid_breaker_close_time(time_values: np.ndarray,
                                 signals: list[tuple[str, str, np.ndarray]]) -> float | None:
    """Find the actual condition-based S0 closing instant.

    :param time_values: Solver time samples.
    :param signals: Exported result-channel list.
    :return: First closed sample time, or ``None`` when S0 never closes.
    """
    breaker_status: np.ndarray | None = get_saved_signal(signals, "s0_grid_breaker_closed")
    if breaker_status is not None:
        closed_indices: np.ndarray = np.flatnonzero(breaker_status >= 0.5)
        if len(closed_indices) > 0:
            return float(time_values[int(closed_indices[0])])
        else:
            return None
    else:
        return None


def save_metadata(output_folder: Path, case_name: str, description: str,
                  stop_time: float, time_step: float, include_gfm: bool,
                  include_loads: bool, include_grid: bool, event_group: EmtEventsGroup,
                  well_initialized: bool, converged: bool,
                  grid_breaker_close_time: float | None,
                  signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Save the selected case, topology, event sequence and runtime outcome.

    :param output_folder: Case-specific deterministic output directory.
    :param case_name: Benchmark case name.
    :param description: Human-readable case purpose.
    :param stop_time: Requested EMT stop time in seconds.
    :param time_step: EMT integration step in seconds.
    :param include_gfm: Whether the case connects the GFM load.
    :param include_loads: Whether the two island load tests are executed.
    :param include_grid: Whether transformer/grid reconnection is executed.
    :param event_group: Selected VeraGrid EMT event group.
    :param well_initialized: Solver initialization flag.
    :param converged: Solver convergence flag.
    :param grid_breaker_close_time: Measured S0 closure time.
    :param signals: Saved result-channel list.
    :return: None.
    """
    event_records: list[dict[str, str | float | None]] = list()
    event_name: str
    start_time: float | None
    end_time: float | None
    transition: str
    for event_name, start_time, end_time, transition in get_event_descriptions(case_name):
        event_records.append(dict({
            "name": event_name,
            "start_time_s": start_time,
            "end_time_s": end_time,
            "transition": transition,
        }))

    signal_records: list[dict[str, str]] = list()
    signal_name: str
    unit: str
    series: np.ndarray
    for signal_name, unit, series in signals:
        signal_records.append(dict({"name": signal_name, "unit": unit}))

    metadata: dict[str, object] = dict({
        "case_name": case_name,
        "description": description,
        "event_group": event_group.name,
        "emt_time_step_s": time_step,
        "stop_time_s": stop_time,
        "initialization": (
            "balanced power flow with S0, S1, S3, S4 and S5 open; only the "
            "external-grid island is solved and every dead island remains at zero"
        ),
        "initial_switches": dict({"S0": "open", "S1": "open", "S3": "open", "S4": "open", "S5": "open"}),
        "sequence_includes_gfm_load": include_gfm,
        "sequence_includes_load_tests": include_loads,
        "sequence_includes_transformer_and_grid": include_grid,
        "events": event_records,
        "actual_s0_close_time_s": grid_breaker_close_time,
        "well_initialized": well_initialized,
        "converged": converged,
        "signals": signal_records,
        "common_parameters": "Defined once in build_static_network() and in the reused device templates.",
    })
    metadata_path: Path = output_folder / "metadata.json"
    with metadata_path.open("w", encoding="utf-8") as metadata_file:
        json.dump(metadata, metadata_file, indent=2)


def plot_signal(axis: Axes, time_values: np.ndarray,
                signals: list[tuple[str, str, np.ndarray]], signal_name: str,
                label: str) -> bool:
    """Plot one named channel when it is available.

    :param axis: Matplotlib axes receiving the curve.
    :param time_values: Common time vector.
    :param signals: Exported result-channel list.
    :param signal_name: Stable channel name.
    :param label: Legend label.
    :return: True when the signal was plotted.
    """
    series: np.ndarray | None = get_saved_signal(signals, signal_name)
    if series is not None:
        axis.plot(time_values, series, label=label)
        return True
    else:
        return False


def mark_case_events(axes: np.ndarray, case_name: str) -> None:
    """Draw the selected case's fixed-time events on every subplot.

    :param axes: One-dimensional array of Matplotlib axes.
    :param case_name: Benchmark case whose markers are required.
    :return: None.
    """
    event_name: str
    start_time: float | None
    end_time: float | None
    transition: str
    axis: Axes
    for event_name, start_time, end_time, transition in get_event_descriptions(case_name):
        if start_time is not None:
            for axis in axes:
                axis.axvline(start_time, color="0.55", linewidth=0.7, linestyle="--")
        else:
            pass
        if end_time is not None and end_time != start_time:
            for axis in axes:
                axis.axvline(end_time, color="0.72", linewidth=0.7, linestyle=":")
        else:
            pass


def finish_plot(figure: Figure, axes: np.ndarray, title: str,
                plot_path: Path, time_window: tuple[float, float] | None) -> None:
    """Apply common labels, grids, legends and save one comparison figure.

    :param figure: Matplotlib figure to finish.
    :param axes: One-dimensional axes array.
    :param title: Figure title.
    :param plot_path: Deterministic PNG destination.
    :param time_window: Optional common x-axis limits.
    :return: None.
    """
    axis: Axes
    for axis in axes:
        axis.grid(True)
        handles: list[object]
        labels: list[str]
        handles, labels = axis.get_legend_handles_labels()
        if len(handles) > 0:
            axis.legend(loc="best")
        else:
            pass
        if time_window is not None:
            axis.set_xlim(time_window[0], time_window[1])
        else:
            pass
    axes[-1].set_xlabel("Time [s]")
    figure.suptitle(title)
    figure.tight_layout()
    figure.savefig(plot_path, dpi=160, bbox_inches="tight")
    plt.close(figure)


def plot_vsc_energization(plot_folder: Path, case_name: str, time_values: np.ndarray,
                          signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Plot the dead-island voltage ramp and the main RES quantities.

    :param plot_folder: Destination plot directory.
    :param case_name: Benchmark case name used in the title.
    :param time_values: Solver time samples.
    :param signals: Exported result channels.
    :return: None.
    """
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(4, 1, figsize=(12.0, 12.0), sharex=True)
    plot_signal(axes[0], time_values, signals, "pcc_voltage_a", "PCC vA")
    plot_signal(axes[0], time_values, signals, "pcc_voltage_b", "PCC vB")
    plot_signal(axes[0], time_values, signals, "pcc_voltage_c", "PCC vC")
    axes[0].set_ylabel("Voltage [V]")
    plot_signal(axes[1], time_values, signals, "res_v_q", "RES vq")
    plot_signal(axes[1], time_values, signals, "res_v_d", "RES vd")
    plot_signal(axes[1], time_values, signals, "res_i_q", "RES iq")
    plot_signal(axes[1], time_values, signals, "res_i_d", "RES id")
    axes[1].set_ylabel("qd [pu peak]")
    plot_signal(axes[2], time_values, signals, "res_frequency", "RES frequency")
    axes[2].set_ylabel("Frequency [Hz]")
    plot_signal(axes[3], time_values, signals, "res_p", "RES P")
    plot_signal(axes[3], time_values, signals, "res_q", "RES Q")
    axes[3].set_ylabel("Power [pu]")
    mark_case_events(axes, "vsc_startup")
    finish_plot(
        figure, axes, case_name + " - VSC energisation",
        plot_folder / "01_vsc_energization.png", (0.0, min(2.0, float(time_values[-1]))),
    )


def plot_startup_overview(plot_folder: Path, case_name: str, time_values: np.ndarray,
                          signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Plot the common RES and GFM-load startup sequence.

    :param plot_folder: Destination plot directory.
    :param case_name: Benchmark case name used in the title.
    :param time_values: Solver time samples.
    :param signals: Exported result channels.
    :return: None.
    """
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(5, 1, figsize=(12.0, 14.0), sharex=True)
    plot_signal(axes[0], time_values, signals, "res_p", "RES P")
    plot_signal(axes[0], time_values, signals, "gfm_load_p", "GFM-load P")
    plot_signal(axes[0], time_values, signals, "gfm_load_power_reference", "GFM-load P reference")
    axes[0].set_ylabel("Active power [pu]")
    plot_signal(axes[1], time_values, signals, "res_q", "RES Q")
    plot_signal(axes[1], time_values, signals, "gfm_load_calculated_q", "GFM-load Q")
    axes[1].set_ylabel("Reactive power [pu]")
    plot_signal(axes[2], time_values, signals, "res_frequency", "RES frequency")
    plot_signal(axes[2], time_values, signals, "gfm_load_frequency", "GFM-load frequency")
    axes[2].set_ylabel("Frequency [Hz]")
    plot_signal(axes[3], time_values, signals, "res_i_q", "RES iq")
    plot_signal(axes[3], time_values, signals, "res_i_d", "RES id")
    plot_signal(axes[3], time_values, signals, "gfm_load_i_q", "GFM-load iq")
    plot_signal(axes[3], time_values, signals, "gfm_load_i_d", "GFM-load id")
    axes[3].set_ylabel("Current [pu peak]")
    plot_signal(axes[4], time_values, signals, "gfm_load_dc_voltage", "GFM-load DC voltage")
    plot_signal(axes[4], time_values, signals, "gfm_load_dc_current", "GFM-load DC current")
    axes[4].set_ylabel("DC [pu]")
    mark_case_events(axes, "vsc_gfml_startup")
    finish_plot(
        figure, axes, case_name + " - startup overview",
        plot_folder / "02_startup_overview.png", (0.0, min(6.0, float(time_values[-1]))),
    )


def plot_load_disturbance(plot_folder: Path, case_name: str, time_values: np.ndarray,
                          signals: list[tuple[str, str, np.ndarray]], diode_test: bool) -> None:
    """Plot either the resistive or the six-pulse load disturbance window.

    :param plot_folder: Destination plot directory.
    :param case_name: Benchmark case name used in the title.
    :param time_values: Solver time samples.
    :param signals: Exported result channels.
    :param diode_test: True for the nonlinear load, False for the resistive load.
    :return: None.
    """
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(3, 1, figsize=(12.0, 10.0), sharex=True)
    plot_signal(axes[0], time_values, signals, "pcc_voltage_a", "PCC vA")
    plot_signal(axes[0], time_values, signals, "pcc_voltage_b", "PCC vB")
    plot_signal(axes[0], time_values, signals, "pcc_voltage_c", "PCC vC")
    axes[0].set_ylabel("Voltage [V]")
    plot_signal(axes[1], time_values, signals, "res_p", "RES P")
    plot_signal(axes[1], time_values, signals, "gfm_load_p", "GFM-load P")
    axes[1].set_ylabel("Power [pu]")
    if diode_test:
        plot_signal(axes[2], time_values, signals, "rectifier_current_a", "Rectifier iA")
        plot_signal(axes[2], time_values, signals, "rectifier_current_b", "Rectifier iB")
        plot_signal(axes[2], time_values, signals, "rectifier_current_c", "Rectifier iC")
        axes[2].set_ylabel("Current [A]")
        title_suffix: str = "diode-rectifier disturbance"
        file_name: str = "04_diode_rectifier_disturbance.png"
        time_window: tuple[float, float] = (9.4, 11.6)
    else:
        plot_signal(axes[2], time_values, signals, "res_frequency", "RES frequency")
        plot_signal(axes[2], time_values, signals, "gfm_load_frequency", "GFM-load frequency")
        axes[2].set_ylabel("Frequency [Hz]")
        title_suffix = "resistive-load disturbance"
        file_name = "03_resistive_load_disturbance.png"
        time_window = (5.9, 8.1)
    mark_case_events(axes, "island_load_tests")
    finish_plot(figure, axes, case_name + " - " + title_suffix,
                plot_folder / file_name, time_window)


def plot_transformer_energization(plot_folder: Path, case_name: str,
                                  time_values: np.ndarray,
                                  signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Plot transformer energisation voltage and LV inrush current.

    :param plot_folder: Destination plot directory.
    :param case_name: Benchmark case name used in the title.
    :param time_values: Solver time samples.
    :param signals: Exported result channels.
    :return: None.
    """
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(2, 1, figsize=(12.0, 8.0), sharex=True)
    plot_signal(axes[0], time_values, signals, "pcc_voltage_a", "PCC vA")
    plot_signal(axes[0], time_values, signals, "pcc_voltage_b", "PCC vB")
    plot_signal(axes[0], time_values, signals, "pcc_voltage_c", "PCC vC")
    axes[0].set_ylabel("Voltage [V]")
    plot_signal(axes[1], time_values, signals, "transformer_lv_current_a", "Transformer LV iA")
    plot_signal(axes[1], time_values, signals, "transformer_lv_current_b", "Transformer LV iB")
    plot_signal(axes[1], time_values, signals, "transformer_lv_current_c", "Transformer LV iC")
    axes[1].set_ylabel("Current [A]")
    mark_case_events(axes, "full_black_start")
    finish_plot(
        figure, axes, case_name + " - transformer energisation and inrush",
        plot_folder / "05_transformer_energization_and_inrush.png", (12.8, 14.0),
    )


def plot_grid_synchronization(plot_folder: Path, case_name: str,
                              time_values: np.ndarray,
                              signals: list[tuple[str, str, np.ndarray]],
                              grid_breaker_close_time: float | None) -> None:
    """Plot phase, frequency and actual S0 status during grid synchronization.

    :param plot_folder: Destination plot directory.
    :param case_name: Benchmark case name used in the title.
    :param time_values: Solver time samples.
    :param signals: Exported result channels.
    :param grid_breaker_close_time: Actual qualified S0 close time.
    :return: None.
    """
    figure: Figure
    axes: np.ndarray
    figure, axes = plt.subplots(3, 1, figsize=(12.0, 10.0), sharex=True)
    plot_signal(axes[0], time_values, signals, "grid_gfm_angle_difference", "Grid-GFM angle difference")
    axes[0].set_ylabel("Angle [rad]")
    plot_signal(axes[1], time_values, signals, "external_grid_frequency", "Grid frequency")
    plot_signal(axes[1], time_values, signals, "gfm_load_frequency", "GFM-load frequency")
    plot_signal(axes[1], time_values, signals, "grid_gfm_frequency_difference", "Frequency difference")
    axes[1].set_ylabel("Frequency [Hz]")
    plot_signal(axes[2], time_values, signals, "s0_grid_breaker_closed", "Actual S0 state")
    axes[2].set_ylabel("S0 closed")
    mark_case_events(axes, "full_black_start")
    if grid_breaker_close_time is not None:
        axis: Axes
        for axis in axes:
            axis.axvline(grid_breaker_close_time, color="tab:red", linewidth=1.2,
                         linestyle="-", label="Actual S0 closure")
    else:
        pass
    finish_plot(
        figure, axes, case_name + " - condition-based grid synchronization",
        plot_folder / "06_grid_synchronization.png", (16.5, float(time_values[-1])),
    )


def save_case_plots(output_folder: Path, case_name: str, time_values: np.ndarray,
                    signals: list[tuple[str, str, np.ndarray]],
                    grid_breaker_close_time: float | None) -> None:
    """Create only the physical comparison plots applicable to one case.

    :param output_folder: Case-specific output directory.
    :param case_name: Selected benchmark case.
    :param time_values: Solver time samples.
    :param signals: Exported result channels.
    :param grid_breaker_close_time: Actual condition-based S0 closing instant.
    :return: None.
    """
    plot_folder: Path = output_folder / "plots"
    plot_folder.mkdir(parents=True, exist_ok=True)
    plot_vsc_energization(plot_folder, case_name, time_values, signals)

    if case_name == "vsc_startup":
        pass
    else:
        plot_startup_overview(plot_folder, case_name, time_values, signals)

    if case_name == "island_load_tests" or case_name == "full_black_start":
        plot_load_disturbance(plot_folder, case_name, time_values, signals, False)
        plot_load_disturbance(plot_folder, case_name, time_values, signals, True)
    else:
        pass

    if case_name == "full_black_start":
        plot_transformer_energization(plot_folder, case_name, time_values, signals)
        plot_grid_synchronization(
            plot_folder, case_name, time_values, signals, grid_breaker_close_time,
        )
    else:
        pass


def validate_event_time_grid(case_name: str, time_step: float) -> None:
    """Verify that every fixed benchmark time lies on the EMT time grid.

    :param case_name: Selected benchmark case.
    :param time_step: EMT integration step in seconds.
    :return: None.
    """
    event_name: str
    start_time: float | None
    end_time: float | None
    transition: str
    for event_name, start_time, end_time, transition in get_event_descriptions(case_name):
        if start_time is not None:
            start_steps: float = start_time / time_step
            if abs(start_steps - round(start_steps)) <= 1.0e-9:
                pass
            else:
                raise ValueError(event_name + " does not align with the EMT time grid.")
        else:
            pass
        if end_time is not None:
            end_steps: float = end_time / time_step
            if abs(end_steps - round(end_steps)) <= 1.0e-9:
                pass
            else:
                raise ValueError(event_name + " end time does not align with the EMT time grid.")
        else:
            pass


def write_failure_report(output_folder: Path, case_name: str, error: Exception) -> None:
    """Store a visible report before propagating a case failure.

    :param output_folder: Case-specific output directory.
    :param case_name: Failed benchmark case.
    :param error: Original exception.
    :return: None.
    """
    output_folder.mkdir(parents=True, exist_ok=True)
    failure: dict[str, str] = dict({
        "case_name": case_name,
        "status": "FAILED",
        "error_type": error.__class__.__name__,
        "message": str(error),
    })
    failure_path: Path = output_folder / "failure.json"
    with failure_path.open("w", encoding="utf-8") as failure_file:
        json.dump(failure, failure_file, indent=2)


def run_case(case_name: str, results_root: Path) -> None:
    """Build and simulate one case from a clean black-start initial state.

    :param case_name: Selected cumulative benchmark case.
    :param results_root: Common deterministic result root.
    :return: None.
    """
    event_group_name: str
    description: str
    stop_time: float
    include_gfm: bool
    include_loads: bool
    include_grid: bool
    event_group_name, description, stop_time, include_gfm, include_loads, include_grid = get_case_settings(case_name)

    time_step: float = 1.0e-5
    validate_event_time_grid(case_name, time_step)
    output_folder: Path = results_root / case_name
    output_folder.mkdir(parents=True, exist_ok=True)

    # Rebuilding here is essential when running "all": procedural modes and
    # event parameters from one simulation cannot leak into the next case.
    grid: gce.MultiCircuit
    devices: list[EditableDevice]
    models: list[Block]
    grid_source_angle: Var
    black_start_switches: list[gce.Switch]
    grid, devices, models, grid_source_angle, black_start_switches = build_static_network()

    # EmtProblemDae requires a PF result object to initialize the line,
    # transformer, bus and injection variables without algebraic cycles. With
    # all switches open, only the external-grid island is solved; every dead
    # island contributes explicit zero seeds.
    power_flow_results: PowerFlowResults = run_initialization_power_flow(
        grid=grid,
        black_start_switches=black_start_switches,
    )
    event_group: EmtEventsGroup = build_case_event_groups(
        grid=grid, devices=devices, models=models, selected_case=case_name,
    )
    if event_group.name == event_group_name:
        pass
    else:
        raise RuntimeError("Selected event group does not match the case settings.")

    model_path: Path = output_folder / (case_name + ".veragrid")
    gce.save_file(grid=grid, filename=str(model_path))

    # The PF supplies zero electrical seeds for the dead islands, while the
    # open switch modes and zeroed device-control references define the EMT
    # black-start sequence.
    initialization_newton_tolerance: float = 1.0e-11
    runtime_newton_tolerance: float = 1.0e-7
    integration_method: DynamicIntegrationMethod = DynamicIntegrationMethod.DaeTrapezoidal
    emt_options: EmtOptions = EmtOptions(
        time_step=time_step,
        simulation_time=stop_time,
        tolerance=runtime_newton_tolerance,
        solver_type=EmtSolverTypes.Automatic,
        initialization_method=EmtInitializationMethod.Auto,
        init_newton_tol=initialization_newton_tolerance,
        # Match the benchmark powergui Tustin discretization and its 10 us
        # fixed-step discrete controller integrators exactly.
        integration_method=integration_method,
        newton_enable_fallback=True,
        verbose=1,
    )
    problem: EmtProblemDae = EmtProblemDae(
        grid=grid,
        options=emt_options,
        pf_results=power_flow_results,
        pf_results_3ph=None,
    )
    problem.set_events_group(event_group)
    # Open breakers intentionally leave inactive controller paths and isolated
    # device islands almost unconstrained at t=0. The Jacobian is structurally
    # complete, but its inactive directions are numerically rank deficient.
    # VeraGrid's supported least-squares fallback selects the minimum-norm
    # correction for those inactive variables without changing device equations.
    newton_diagnostics: NewtonDiagnosticsConfig = NewtonDiagnosticsConfig(
        compute_dense_cond=False,
        enable_fallback=emt_options.newton_enable_fallback,
        enable_index1_check=False,
        enable_backtracking=False,
    )
    print("EMT solver: standard sparse automatic differentiation (JitAdSolver)")
    solver: JitAdSolver = JitAdSolver(
        problem=problem,
        t0=0.0,
        t_end=stop_time,
        h=time_step,
        method=emt_options.integration_method,
        pred_method=DynamicIntegrationMethod.OdeEuler,
        dense_threshold=100,
        verbose=True,
        newton_max_iter=emt_options.init_newton_max_iter,
        newton_diag_config=newton_diagnostics,
        newton_tolerance=emt_options.tolerance,
    )

    time_values: np.ndarray
    state_values: np.ndarray
    derivative_values: np.ndarray
    well_initialized: bool
    converged: bool
    time_values, state_values, derivative_values, well_initialized, converged = solver.simulate(
        boundary_updater=problem,
    )
    print(case_name + " EMT well initialized: " + str(well_initialized))
    print(case_name + " EMT converged: " + str(converged))
    print("Initialization status: " + str(problem.initialization_report.status))
    print("Initialization message: " + str(problem.initialization_report.message))
    solver_status_lines: list[str] = list([
        "initialization_newton_tolerance=" + str(initialization_newton_tolerance),
        "runtime_newton_tolerance=" + str(runtime_newton_tolerance),
        "integration_method=" + str(integration_method),
        "native_initialization_status=" + str(problem.initialization_report.status),
        "native_initialization_method=" + str(problem.initialization_report.method_used),
        "native_initial_residual_inf=" + str(problem.initialization_report.initial_residual_inf),
        "native_final_residual_inf=" + str(problem.initialization_report.final_residual_inf),
        "native_newton_iterations=" + str(problem.initialization_report.newton_iterations),
        "well_initialized=" + str(well_initialized),
        "converged=" + str(converged),
        "results_saved=True",
    ])
    solver_status_path: Path = output_folder / "solver_status.txt"
    solver_status_path.write_text("\n".join(solver_status_lines) + "\n", encoding="utf-8")

    signals: list[tuple[str, str, np.ndarray]] = collect_case_signals(
        case_name=case_name,
        problem=problem,
        time_values=time_values,
        state_values=state_values,
        models=models,
        grid_source_angle=grid_source_angle,
    )
    grid_breaker_close_time: float | None = find_grid_breaker_close_time(time_values, signals)
    save_signals(
        output_folder=output_folder,
        time_values=time_values,
        state_values=state_values,
        derivative_values=derivative_values,
        signals=signals,
    )
    save_metadata(
        output_folder=output_folder,
        case_name=case_name,
        description=description,
        stop_time=stop_time,
        time_step=time_step,
        include_gfm=include_gfm,
        include_loads=include_loads,
        include_grid=include_grid,
        event_group=event_group,
        well_initialized=well_initialized,
        converged=converged,
        grid_breaker_close_time=grid_breaker_close_time,
        signals=signals,
    )
    save_case_plots(
        output_folder=output_folder,
        case_name=case_name,
        time_values=time_values,
        signals=signals,
        grid_breaker_close_time=grid_breaker_close_time,
    )

    if well_initialized and converged:
        pass
    else:
        raise RuntimeError(case_name + " did not initialize and converge successfully.")
    if case_name == "full_black_start":
        if grid_breaker_close_time is not None:
            print("Actual condition-based S0 closure: " + str(grid_breaker_close_time) + " s")
        else:
            raise RuntimeError(
                "The full black-start simulation finished without a qualified S0 closure."
            )
    else:
        pass

    print("Model, data and plots saved in: " + str(output_folder))


def main() -> None:
    """Run the human-selected benchmark cases independently.

    :return: None.
    """
    results_root: Path = Path(__file__).resolve().parent / "results"
    cases_to_run: list[str] = get_cases_to_run()
    case_name: str
    for case_name in cases_to_run:
        output_folder: Path = results_root / case_name
        print("Starting black-start benchmark case: " + case_name)
        try:
            run_case(case_name=case_name, results_root=results_root)
        except Exception as error:
            write_failure_report(output_folder, case_name, error)
            raise RuntimeError("Black-start benchmark case failed: " + case_name) from error


if __name__ == "__main__":
    main()
else:
    pass
