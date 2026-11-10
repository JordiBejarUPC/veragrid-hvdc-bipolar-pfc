# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0

"""Case 4: complete black-start, transformer energisation and reconnection.

This self-contained file builds the complete physical benchmark, but stores
only ``EG_04_full_black_start``. S0 is driven by the existing synchronizer
output; there is deliberately no hard-coded S0 closing event.
"""

import csv
from pathlib import Path
from time import perf_counter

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
from trunk.GridsForLoads_dynamic.complete_GFL_model.vsc_gfml_startup import (
    configure_gfm_load_for_black_start,
    configure_res_for_black_start,
)


def get_model_variable(model: Block, variable_name: str) -> Var:
    """Return a symbolic model variable identified by its exact name.

    :param model: Root model block.
    :param variable_name: Exact symbolic variable name.
    :return: Matching symbolic variable.
    """
    variables: dict[str, Var] = build_name_to_var_lookup(model)
    variable: Var | None = variables.get(variable_name, None)
    if variable is not None:
        return variable
    else:
        raise KeyError("Variable '" + variable_name + "' is absent from model '" + model.name + "'.")


def configure_rectifier_for_black_start(rectifier_model: Block) -> None:
    """Start the isolated diode bridge with an uncharged DC link.

    :param rectifier_model: Complete diode-rectifier block.
    :return: None.
    """
    rectifier_model.set_parameter_in_model("initial_dc_voltage_pu_Rectifier_DC_capacitor", 0.0)
    rectifier_model.set_parameter_in_model("initial_load_current_pu_Rectifier_DC_capacitor", 0.0)
    rectifier_model.set_parameter_in_model("initial_dc_voltage_pu_Rectifier_DC_resistor", 0.0)
    rectifier_model.set_parameter_in_model("initial_dc_voltage_pu_Rectifier_node_balance", 0.0)


def set_balanced_shunt_resistance(model: Block, model_name: str,
                                  total_power_mw: float, system_base_mva: float) -> None:
    """Fix a balanced shunt resistance from its nominal three-phase power.

    The generic shunt template normally derives resistance from the power-flow
    voltage. During black start the disconnected load buses correctly have zero
    voltage, so that operating-point conversion would produce a zero resistance
    and an undefined ``v / R`` residual. The Simulink resistors are physical,
    fixed components; their per-unit resistance is therefore ``Sbase / P`` and
    must not depend on the de-energized initial power flow.

    :param model: Three-phase shunt EMT block to configure.
    :param model_name: Requested model name before the ``_3ph`` suffix.
    :param total_power_mw: Balanced three-phase nominal active power in MW.
    :param system_base_mva: Three-phase network power base in MVA.
    :return: None.
    """
    if total_power_mw > 0.0:
        resistance_pu: float = system_base_mva / total_power_mw
    else:
        # A non-positive nominal power cannot define a physical resistor. Keep
        # the branch finite and effectively open instead of producing v / 0.
        resistance_pu = 1.0e12

    phase_label: str
    for phase_label in ("A", "B", "C"):
        parameter_name: str = f"R_{phase_label}_{model_name}_3ph"
        model.set_parameter_in_model(parameter_name, resistance_pu)


def connect_grid_synchronizer(grid: gce.MultiCircuit, grid_pll: Block,
                              gfm_model: Block, grid_breaker_model: Block) -> Var:
    """Connect the existing GFM synchronizer to the measured grid and S0.

    :param grid: Complete Case-4 circuit.
    :param grid_pll: PLL measuring the receiving end of the 110 kV RL branch.
    :param gfm_model: Complete GFM-load EMT block.
    :param grid_breaker_model: Signal-controlled S0 EMT block.
    :return: GFM angle expressed in the zero-based Simulink coordinate.
    """
    synchronizer: Block = gfm_model.children[3]
    local_pll: Block = gfm_model.children[2]
    lagfm: Block = gfm_model.children[4]
    synchronization_angle: Var = lagfm.out_vars[0]

    # Simulink feeds the LAGFM trapezoidal-integrator output directly to the
    # synchronizer. The -pi/2 electrical offset belongs only to the converter
    # waveform transform and must not be added to this control angle.
    grid.var_factory.remove_connection(synchronizer.in_vars[0], local_pll.out_vars[0])
    grid.var_factory.remove_connection(synchronizer.in_vars[2], local_pll.out_vars[1])
    grid.var_factory.add_connection(synchronizer.in_vars[0], grid_pll.out_vars[0])
    grid.var_factory.add_connection(synchronizer.in_vars[2], grid_pll.out_vars[1])
    grid.var_factory.add_shared_ref_to_var(lagfm.out_vars[1], "GFM_island_frequency_for_S0")
    grid.var_factory.add_shared_ref_to_var(synchronizer.out_vars[0], "Grid_breaker_S0_command")
    grid.var_factory.add_shared_ref_to_var(grid_breaker_model.in_vars[0], "Grid_breaker_S0_command")
    grid.var_factory.add_connection(grid_breaker_model.in_vars[0], synchronizer.out_vars[0])
    return synchronization_angle


def build_network() -> tuple[gce.MultiCircuit, list[EditableDevice], list[Block], Var, list[gce.Switch]]:
    """Build the complete nine-bus physical network for Case 4.

    :return: Grid, aligned devices/models, source angle and open breakers.
    """
    system_base_mva: float = 4.0
    frequency_hz: float = 50.0
    omega_base: float = 2.0 * np.pi * frequency_hz
    hv_base_ohm: float = 110.0 * 110.0 / system_base_mva
    lv_base_ohm: float = 33.0 * 33.0 / system_base_mva
    grid: gce.MultiCircuit = gce.MultiCircuit(
        name="Case 4 - complete black start", Sbase=system_base_mva, fbase=frequency_hz,
    )

    bus_source: gce.Bus = gce.Bus(name="Grid source 110 kV", Vnom=110.0, is_slack=True)
    bus_grid_impedance: gce.Bus = gce.Bus(name="After 110 kV grid impedance", Vnom=110.0)
    bus_transformer_hv: gce.Bus = gce.Bus(name="Transformer HV 110 kV", Vnom=110.0)
    bus_transformer_lv: gce.Bus = gce.Bus(name="Transformer LV 33 kV", Vnom=33.0)
    bus_after_s1: gce.Bus = gce.Bus(name="After transformer breaker 33 kV", Vnom=33.0)
    bus_pcc: gce.Bus = gce.Bus(name="Black-start island PCC 33 kV", Vnom=33.0)
    bus_gfm: gce.Bus = gce.Bus(name="GFM load terminal 33 kV", Vnom=33.0)
    bus_resistive: gce.Bus = gce.Bus(name="Resistive load terminal 33 kV", Vnom=33.0)
    bus_rectifier: gce.Bus = gce.Bus(name="Diode rectifier terminal 33 kV", Vnom=33.0)
    buses: list[gce.Bus] = list([
        bus_source, bus_grid_impedance, bus_transformer_hv, bus_transformer_lv,
        bus_after_s1, bus_pcc, bus_gfm, bus_resistive, bus_rectifier,
    ])
    bus: gce.Bus
    for bus in buses:
        grid.add_bus(bus)
        get_bus_emt_template(grid=grid, bus=bus)

    grid_source: gce.Generator = gce.Generator(
        name="External grid voltage source", P=1.0, vset=1.0,
        Snom=system_base_mva, freq=frequency_hz, r1=1.0e-6, x1=1.0e-6,
    )
    hv_impedance: gce.Line = gce.Line(
        name="External grid 110 kV series impedance", bus_from=bus_source,
        bus_to=bus_grid_impedance, r=5.55 / hv_base_ohm,
        x=omega_base * 0.21 / hv_base_ohm, b=0.0, rate=system_base_mva,
    )
    grid_breaker: gce.Switch = gce.Switch(
        name="S0 external-grid synchronization breaker", bus_from=bus_grid_impedance,
        bus_to=bus_transformer_hv, r=0.01 / hv_base_ohm, x=0.0, active=False,
    )
    transformer_r: float = 0.2
    transformer_x: float = 0.016
    transformer: gce.Transformer2W = gce.Transformer2W(
        name="Saturable Yg-Yg 110-33 kV transformer", bus_from=bus_transformer_hv,
        bus_to=bus_transformer_lv, HV=110.0, LV=33.0, nominal_power=system_base_mva,
        copper_losses=transformer_r * system_base_mva * 1000.0,
        iron_losses=system_base_mva * 1000.0 / 500.0,
        no_load_current=100.0 * np.sqrt(2.0) / 500.0,
        short_circuit_voltage=100.0 * np.sqrt(transformer_r * transformer_r + transformer_x * transformer_x),
        r=transformer_r, x=transformer_x, rate=system_base_mva,
        conn_f=WindingType.GroundedStar, conn_t=WindingType.GroundedStar,
    )
    transformer_breaker: gce.Switch = gce.Switch(
        name="S1 transformer energization breaker", bus_from=bus_transformer_lv,
        bus_to=bus_after_s1, r=0.01 / lv_base_ohm, x=0.0, active=False,
    )
    lv_impedance: gce.Line = gce.Line(
        name="Transformer-to-PCC 33 kV series impedance", bus_from=bus_after_s1,
        bus_to=bus_pcc, r=5.55 / lv_base_ohm, x=omega_base * 0.21 / lv_base_ohm,
        b=0.0, rate=system_base_mva,
    )
    res_generator: gce.Generator = gce.Generator(
        name="RES black-start converter", P=2.0, Q=0.0, vset=1.0,
        control_mode=GeneratorControlMode.Q, Snom=system_base_mva,
        freq=frequency_hz, Pmin=0.0, Pmax=system_base_mva,
    )
    gfm_breaker: gce.Switch = gce.Switch(
        name="S3 GFM-load connection breaker", bus_from=bus_pcc, bus_to=bus_gfm,
        r=0.001 / lv_base_ohm, x=0.0, active=False,
    )
    resistive_breaker: gce.Switch = gce.Switch(
        name="S4 resistive-load breaker", bus_from=bus_pcc, bus_to=bus_resistive,
        r=0.01 / lv_base_ohm, x=0.0, active=False,
    )
    rectifier_breaker: gce.Switch = gce.Switch(
        name="S5 diode-rectifier breaker", bus_from=bus_pcc, bus_to=bus_rectifier,
        r=0.01 / lv_base_ohm, x=0.0, active=False,
    )
    gfm_load: gce.Load = gce.Load(
        name="2 MW grid-forming load", P=2.0, Q=0.0,
        P1=2.0 / 3.0, P2=2.0 / 3.0, P3=2.0 / 3.0, Q1=0.0, Q2=0.0, Q3=0.0,
    )
    resistive_load: gce.Load = gce.Load(
        name="0.5 MW three-phase resistive load", P=0.5, Q=0.0,
        P1=0.5 / 3.0, P2=0.5 / 3.0, P3=0.5 / 3.0, Q1=0.0, Q2=0.0, Q3=0.0,
    )
    rectifier_load: gce.Load = gce.Load(
        name="0.5 MW six-pulse diode load", P=0.5, Q=0.0,
        P1=0.5 / 3.0, P2=0.5 / 3.0, P3=0.5 / 3.0, Q1=0.0, Q2=0.0, Q3=0.0,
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

    grid.add_generator(bus=bus_source, api_obj=grid_source)
    grid.add_line(hv_impedance)
    grid.add_switch(grid_breaker)
    grid.add_transformer2w(transformer)
    grid.add_switch(transformer_breaker)
    grid.add_line(lv_impedance)
    grid.add_generator(bus=bus_pcc, api_obj=res_generator)
    grid.add_switch(gfm_breaker)
    grid.add_load(bus=bus_gfm, api_obj=gfm_load)
    grid.add_switch(resistive_breaker)
    grid.add_load(bus=bus_resistive, api_obj=resistive_load)
    grid.add_switch(rectifier_breaker)
    grid.add_load(bus=bus_rectifier, api_obj=rectifier_load)
    grid.add_load(bus=bus_transformer_hv, api_obj=transformer_hv_shunt)
    grid.add_load(bus=bus_transformer_lv, api_obj=transformer_lv_shunt)

    grid_source_model: Block = get_simulink_ideal_grid_source_emt_template(
        vf=grid.var_factory, name="External_grid_source_EMT",
    ).block
    hv_impedance_model: Block = get_three_phase_series_rl_emt_template(
        vf=grid.var_factory,
        name="External_grid_impedance_EMT",
    ).block
    grid_pll: Block = attach_external_grid_pll(
        vf=grid.var_factory,
        line_model=hv_impedance_model,
    )
    grid_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=True, seed_from_pf_active=False,
        initial_closed=False, open_conductance=hv_base_ohm / 1.0e8,
        closed_parallel_conductance=hv_base_ohm / 1.0e8, algebraic_branch=True,
        name="S0_grid_breaker_EMT",
    ).block
    transformer_model: Block = get_xfmr_emt_template(
        vf=grid.var_factory, conn_f=WindingType.GroundedStar,
        conn_t=WindingType.GroundedStar, name="Saturable_transformer_EMT",
    ).block
    transformer_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False, open_conductance=lv_base_ohm / 1.0e8,
        closed_parallel_conductance=lv_base_ohm / 1.0e8, algebraic_branch=True,
        name="S1_transformer_breaker_EMT",
    ).block
    # Simulink uses a second exact three-phase series-RL branch here. Avoiding
    # a zero-C pi equivalent removes its non-physical trapezoidal Nyquist mode.
    lv_impedance_model: Block = get_three_phase_series_rl_emt_template(
        vf=grid.var_factory,
        name="Transformer_to_PCC_impedance_EMT",
    ).block
    res_model: Block = get_complete_res_converter(vf=grid.var_factory).block
    gfm_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False, manual_closed_conductance=lv_base_ohm / 0.001,
        open_conductance=lv_base_ohm / 1.0e9,
        closed_parallel_conductance=lv_base_ohm / 1.0e9, algebraic_branch=True,
        name="S3_GFM_load_breaker_EMT",
    ).block
    gfm_model: Block = get_complete_gfm_load(vf=grid.var_factory).block
    resistive_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False, manual_closed_conductance=lv_base_ohm / 0.01,
        open_conductance=lv_base_ohm / 1.0e9,
        closed_parallel_conductance=lv_base_ohm / 1.0e9, algebraic_branch=True,
        zero_current_opening=True, zero_current_threshold=1.0e-9,
        name="S4_resistive_load_breaker_EMT",
    ).block
    resistive_model: Block = get_shunt_r_emt_template(vf=grid.var_factory, name="Resistive_load_EMT").block
    rectifier_breaker_model: Block = get_switch_emt_template(
        vf=grid.var_factory, signal_controlled=False, seed_from_pf_active=False,
        initial_closed=False, manual_closed_conductance=lv_base_ohm / 0.01,
        open_conductance=lv_base_ohm / 1.0e9,
        closed_parallel_conductance=lv_base_ohm / 1.0e9, algebraic_branch=True,
        zero_current_opening=True, zero_current_threshold=1.0e-9,
        name="S5_rectifier_breaker_EMT",
    ).block
    rectifier_model: Block = get_complete_diode_rectifier(vf=grid.var_factory).block
    transformer_hv_shunt_model: Block = get_shunt_r_emt_template(
        vf=grid.var_factory, name="Transformer_HV_grounded_shunt_EMT",
    ).block
    transformer_lv_shunt_model: Block = get_shunt_r_emt_template(
        vf=grid.var_factory, name="Transformer_LV_grounded_shunt_EMT",
    ).block

    # These Simulink resistors retain their physical nominal values while their
    # buses are de-energized. Do not derive R from the zero-voltage black-start
    # power flow, because that creates an exact division by zero at t=0.
    set_balanced_shunt_resistance(
        model=resistive_model,
        model_name="Resistive_load_EMT",
        total_power_mw=0.5,
        system_base_mva=system_base_mva,
    )
    set_balanced_shunt_resistance(
        model=transformer_hv_shunt_model,
        model_name="Transformer_HV_grounded_shunt_EMT",
        total_power_mw=0.0001,
        system_base_mva=system_base_mva,
    )
    set_balanced_shunt_resistance(
        model=transformer_lv_shunt_model,
        model_name="Transformer_LV_grounded_shunt_EMT",
        total_power_mw=0.0001,
        system_base_mva=system_base_mva,
    )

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
    grid_source_model.set_parameter_in_model("phi_v", 0.0)
    grid_source_model.set_parameter_in_model("Vpk", np.sqrt(2.0))
    grid_source_model.set_parameter_in_model("E_scale", 1.0)
    zero_value: Expr = grid.var_factory.add_const(0.0)
    configure_res_for_black_start(res_model, zero_value)
    gfm_model.set_parameter_in_model("r_virtual_emt_pu_GFM_virtual_admittance", 0.04)
    gfm_model.set_parameter_in_model("x_virtual_emt_pu_GFM_virtual_admittance", 0.40)
    gfm_model.set_parameter_in_model("i_max_emt_pu_GFM_current_limiter", 0.5 * 1.1 * np.sqrt(2.0))
    gfm_model.set_parameter_in_model("r_filter_emt_pu_GFM_current_controller", 0.02)
    gfm_model.set_parameter_in_model("x_filter_emt_pu_GFM_current_controller", 0.20)
    configure_gfm_load_for_black_start(gfm_model, zero_value)
    configure_rectifier_for_black_start(rectifier_model)
    connect_grid_synchronizer(grid, grid_pll, gfm_model, grid_breaker_model)

    devices: list[EditableDevice] = list([
        grid_source, hv_impedance, grid_breaker, transformer, transformer_breaker,
        lv_impedance, res_generator, gfm_breaker, gfm_load, resistive_breaker,
        resistive_load, rectifier_breaker, rectifier_load,
        transformer_hv_shunt, transformer_lv_shunt,
    ])
    models: list[Block] = list([
        grid_source_model, hv_impedance_model, grid_breaker_model, transformer_model,
        transformer_breaker_model, lv_impedance_model, res_model, gfm_breaker_model,
        gfm_model, resistive_breaker_model, resistive_model, rectifier_breaker_model,
        rectifier_model, transformer_hv_shunt_model, transformer_lv_shunt_model,
    ])
    device_index: int
    for device_index in range(len(devices)):
        set_emt_model(
            device=devices[device_index], model=models[device_index],
            var_factory=grid.var_factory,
        )
    source_angle: Var = grid_pll.out_vars[0]
    open_switches: list[gce.Switch] = list([
        grid_breaker, transformer_breaker, gfm_breaker, resistive_breaker, rectifier_breaker,
    ])
    return grid, devices, models, source_angle, open_switches


def run_initialization_power_flow(grid: gce.MultiCircuit,
                                  open_switches: list[gce.Switch]) -> PowerFlowResults:
    """Solve the external-grid island and retain zero seeds elsewhere.

    :param grid: Complete Case-4 circuit.
    :param open_switches: S0, S1, S3, S4 and S5.
    :return: Balanced black-start power-flow results.
    """
    switch: gce.Switch
    for switch in open_switches:
        if switch.active:
            raise RuntimeError("Black-start initialization requires an open switch: " + switch.name)
        else:
            pass
    options: PowerFlowOptions = PowerFlowOptions(
        solver_type=SolverType.NR, retry_with_other_methods=False, verbose=0,
        initialize_with_existing_solution=True, tolerance=1.0e-8, max_iter=50,
        control_q=False, control_taps_modules=False, control_taps_phase=False,
        control_remote_voltage=False, orthogonalize_controls=False,
        apply_temperature_correction=False,
        branch_impedance_tolerance_mode=BranchImpedanceMode.Specified,
        distributed_slack=False, ignore_single_node_islands=False, trust_radius=1.0,
        backtracking_parameter=0.05, use_stored_guess=False,
        initialize_angles=False, generate_report=False,
    )
    driver: PowerFlowDriver = PowerFlowDriver(grid=grid, options=options)
    driver.run()
    results: PowerFlowResults = driver.results
    dead_voltage_maximum: float = float(np.max(np.abs(results.voltage[2:])))
    print("Power flow converged: " + str(bool(results.converged)))
    print(results.get_bus_df())
    print(results.get_branch_df())
    if bool(results.converged) and dead_voltage_maximum <= 1.0e-12:
        pass
    else:
        raise RuntimeError("Case 4 power flow did not preserve the dead island.")
    return results


def add_event(grid: gce.MultiCircuit, group: EmtEventsGroup, device: EditableDevice,
              model: Block, parameter_name: str, event_name: str,
              time: float, end_time: float, value: float,
              transition: DynamicEventTransitionType) -> None:
    """Add one fixed-time event to the sole Case-4 event group.

    :param grid: Complete Case-4 circuit.
    :param group: Sole Case-4 event group.
    :param device: Static device owning the EMT model.
    :param model: EMT model containing the event parameter.
    :param parameter_name: Exact symbolic parameter name.
    :param event_name: Human-readable event name.
    :param time: Event start in seconds.
    :param end_time: Ramp end or step time in seconds.
    :param value: Final parameter value.
    :param transition: Ramp or step transition type.
    :return: None.
    """
    event: EmtEvent = EmtEvent(
        name=event_name, device=device, parameter=get_model_variable(model, parameter_name),
        time=time, end_time=end_time, value=value, group=group,
        force_step_alignment=True, transition_type=transition,
    )
    grid.add_emt_event(event)


def build_event_group(grid: gce.MultiCircuit, devices: list[EditableDevice],
                      models: list[Block]) -> EmtEventsGroup:
    """Create only ``EG_04_full_black_start`` with the complete sequence.

    :param grid: Complete Case-4 circuit.
    :param devices: Aligned static-device list.
    :param models: Aligned EMT-model list.
    :return: Sole Case-4 event group.
    """
    group: EmtEventsGroup = EmtEventsGroup(name="EG_04_full_black_start")
    grid.add_emt_events_group(group)
    discrete_step_offset: float = 1.0e-5

    # The complete case must reproduce the already validated Case-2 and Case-3
    # prefix sample for sample before adding transformer and grid reconnection.
    add_event(
        grid, group, devices[6], models[6], "v_q_ref_RES_virtual_admittance",
        "Ramp RES voltage reference", 1.0e-5, 1.5 + discrete_step_offset,
        np.sqrt(2.0), DynamicEventTransitionType.Ramp,
    )
    add_event(
        grid, group, devices[7], models[7], "switch_closed_mode",
        "Close S3", 1.75 + discrete_step_offset, 1.75 + discrete_step_offset,
        1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[8], models[8], "v_q_ref_GFM_virtual_admittance",
        "Enable the connected GFM-load voltage reference", 1.75, 1.75,
        np.sqrt(2.0), DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[8], models[8], "pi_enable_GFM_current_controller",
        "Enable the GFM-load current-controller PI errors", 1.75, 1.75,
        1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[8], models[8], "output_enable_GFM_current_controller",
        "Enable the GFM-load voltage command before its sample delay", 1.75, 1.75,
        1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[8], models[8], "power_minimum_GFM_dc_load_control",
        "Enable the GFM-load minimum demand after the off-delay",
        3.75 + discrete_step_offset, 3.75 + discrete_step_offset,
        0.1, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[8], models[8], "power_command_GFM_dc_load_control",
        "Start GFM-load power ramp", 2.25, 2.25,
        1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[6], models[6], "gfm_command_RES_mode_transition",
        "Ramp RES GFM weight down", 4.5, 4.5,
        0.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[6], models[6], "gfl_command_RES_mode_transition",
        "Ramp RES GFL weight up", 4.5, 4.5,
        1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[9], models[9], "switch_closed_mode",
        "Close S4", 6.0 + discrete_step_offset, 6.0 + discrete_step_offset,
        1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[9], models[9], "switch_closed_mode",
        "Open S4", 8.0 + discrete_step_offset, 8.0 + discrete_step_offset,
        0.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[11], models[11], "switch_closed_mode",
        "Close S5", 9.5 + discrete_step_offset, 9.5 + discrete_step_offset,
        1.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[11], models[11], "switch_closed_mode",
        "Open S5", 11.5 + discrete_step_offset, 11.5 + discrete_step_offset,
        0.0, DynamicEventTransitionType.Step,
    )
    add_event(
        grid, group, devices[4], models[4], "switch_closed_mode",
        "Close S1 and energise transformer", 13.0 + discrete_step_offset,
        13.0 + discrete_step_offset, 1.0, DynamicEventTransitionType.Step,
    )
    add_event(grid, group, devices[8], models[8], "sync_start_command_GFM_synchronizer",
              "Enable external-grid synchronization", 17.0, 17.0, 1.0, DynamicEventTransitionType.Step)
    # S0 is intentionally absent: the synchronizer output closes it after the
    # frequency/phase qualification time has actually been satisfied.
    return group


def get_series(problem: EmtProblemDae, values: np.ndarray, variable: Var) -> np.ndarray:
    """Extract one retained EMT result series.

    :param problem: Compiled EMT problem.
    :param values: State and algebraic result matrix.
    :param variable: Symbolic variable to extract.
    :return: One-dimensional series.
    """
    candidate: Var
    for candidate in problem.get_state_vars():
        if candidate.uid == variable.uid:
            return values[:, problem.get_var_idx(candidate)]
        else:
            pass
    for candidate in problem.get_algebraic_vars():
        if candidate.uid == variable.uid:
            return values[:, problem.get_var_idx(candidate)]
        else:
            pass
    raise KeyError("EMT result variable was not retained: " + variable.name)


def calculate_three_phase_power(
        voltage_phases_pu: list[np.ndarray],
        current_phases_pu: list[np.ndarray],
) -> tuple[np.ndarray, np.ndarray]:
    """Calculate instantaneous active and reactive three-phase power.

    The returned values use the common three-phase system base and retain the
    EMT terminal-current sign convention: positive current is network injection.

    :param voltage_phases_pu: Phase-A, B and C terminal voltages in per unit.
    :param current_phases_pu: Phase-A, B and C injected currents in per unit.
    :return: Active and reactive power arrays in per unit.
    """
    if len(voltage_phases_pu) == 3 and len(current_phases_pu) == 3:
        pass
    else:
        raise ValueError("Three voltage and current phases are required to calculate power")

    active_power_pu: np.ndarray = (
        voltage_phases_pu[0] * current_phases_pu[0]
        + voltage_phases_pu[1] * current_phases_pu[1]
        + voltage_phases_pu[2] * current_phases_pu[2]
    ) / 3.0
    reactive_power_pu: np.ndarray = (
        (voltage_phases_pu[0] - voltage_phases_pu[1]) * current_phases_pu[2]
        + (voltage_phases_pu[1] - voltage_phases_pu[2]) * current_phases_pu[0]
        + (voltage_phases_pu[2] - voltage_phases_pu[0]) * current_phases_pu[1]
    ) / (3.0 * np.sqrt(3.0))
    return active_power_pu, reactive_power_pu


def collect_signals(problem: EmtProblemDae, values: np.ndarray, models: list[Block],
                    source_angle: Var) -> list[tuple[str, str, np.ndarray]]:
    """Collect Case-4 overview, inrush and synchronization channels.

    :param problem: Compiled EMT problem.
    :param values: State and algebraic result matrix.
    :param models: Aligned Case-4 EMT models.
    :param source_angle: Measured external-grid PLL angle.
    :return: Signal-name, unit and numerical-series tuples.
    """
    signals: list[tuple[str, str, np.ndarray]] = list()
    grid_impedance_model: Block = models[1]
    grid_pll: Block = grid_impedance_model.children[1]
    res_plant: Block = models[6].children[0]
    res_measurement: Block = models[6].children[3]
    res_transition: Block = models[6].children[6]
    gfm_plant: Block = models[8].children[0]
    synchronizer: Block = models[8].children[3]
    lagfm: Block = models[8].children[4]
    gfm_measurement: Block = models[8].children[5]
    resistive_model: Block = models[10]
    rectifier_model: Block = models[12]
    rectifier_node_balance: Block = rectifier_model.children[-1]
    transformer_model: Block = models[3]
    voltage_base: float = 33000.0 / np.sqrt(3.0)
    current_base: float = 4.0e6 / (3.0 * voltage_base)
    grid_voltage_base: float = 110000.0 / np.sqrt(3.0)
    grid_current_base: float = 4.0e6 / (3.0 * grid_voltage_base)
    phase_names: list[str] = list(["a", "b", "c"])
    gfm_voltage_phases_pu: list[np.ndarray] = list()
    gfm_current_phases_pu: list[np.ndarray] = list()
    resistive_voltage_phases_pu: list[np.ndarray] = list()
    resistive_current_phases_pu: list[np.ndarray] = list()
    rectifier_voltage_phases_pu: list[np.ndarray] = list()
    rectifier_current_phases_pu: list[np.ndarray] = list()
    grid_voltage_phases_pu: list[np.ndarray] = list()
    grid_current_phases_pu: list[np.ndarray] = list()
    phase_index: int
    for phase_index in range(3):
        gfm_voltage_pu: np.ndarray = get_series(problem, values, gfm_plant.in_vars[phase_index])
        gfm_current_pu: np.ndarray = get_series(problem, values, gfm_plant.out_vars[phase_index])
        resistive_voltage_pu: np.ndarray = get_series(problem, values, resistive_model.in_vars[phase_index])
        resistive_current_pu: np.ndarray = get_series(problem, values, resistive_model.out_vars[phase_index])
        # Simulink's v_abc_diload sensor is between S5 and the Universal
        # Bridge, after the three AC reactors.  Export the matching bridge-side
        # node rather than the rectifier model's grid-side external terminal.
        rectifier_voltage_pu: np.ndarray = get_series(
            problem,
            values,
            rectifier_node_balance.out_vars[phase_index],
        )
        rectifier_current_pu: np.ndarray = get_series(problem, values, rectifier_model.out_vars[phase_index])
        grid_voltage_pu: np.ndarray = get_series(problem, values, grid_impedance_model.in_vars[3 + phase_index])
        grid_current_pu: np.ndarray = get_series(problem, values, grid_impedance_model.out_vars[3 + phase_index])
        gfm_voltage_phases_pu.append(gfm_voltage_pu)
        gfm_current_phases_pu.append(gfm_current_pu)
        resistive_voltage_phases_pu.append(resistive_voltage_pu)
        resistive_current_phases_pu.append(resistive_current_pu)
        rectifier_voltage_phases_pu.append(rectifier_voltage_pu)
        rectifier_current_phases_pu.append(rectifier_current_pu)
        grid_voltage_phases_pu.append(grid_voltage_pu)
        grid_current_phases_pu.append(grid_current_pu)
        signals.append(("pcc_voltage_" + phase_names[phase_index], "V",
                        get_series(problem, values, res_plant.in_vars[phase_index]) * voltage_base))
        signals.append(("res_current_" + phase_names[phase_index], "A",
                        get_series(problem, values, res_plant.out_vars[phase_index]) * current_base))
        signals.append(("gfm_voltage_" + phase_names[phase_index], "V",
                        gfm_voltage_pu * voltage_base))
        signals.append(("gfm_current_" + phase_names[phase_index], "A",
                        gfm_current_pu * current_base))
        signals.append(("resistive_voltage_" + phase_names[phase_index], "V",
                        resistive_voltage_pu * voltage_base))
        signals.append(("resistive_current_" + phase_names[phase_index], "A",
                        resistive_current_pu * current_base))
        signals.append(("rectifier_voltage_" + phase_names[phase_index], "V",
                        rectifier_voltage_pu * voltage_base))
        signals.append(("rectifier_current_" + phase_names[phase_index], "A",
                        rectifier_current_pu * current_base))
        signals.append(("grid_voltage_" + phase_names[phase_index], "V",
                        grid_voltage_pu * grid_voltage_base))
        signals.append(("grid_current_" + phase_names[phase_index], "A",
                        grid_current_pu * grid_current_base))
        transformer_lv_current: Var = get_model_variable(
            transformer_model, list(["it_A", "it_B", "it_C"])[phase_index],
        )
        signals.append(("transformer_lv_current_" + phase_names[phase_index], "A",
                        -get_series(problem, values, transformer_lv_current) * current_base))

    # Recreate the instantaneous meters used in the paper for the GFM load and
    # both disturbance loads without adding equations to the physical model.
    gfm_calculated_p: np.ndarray
    gfm_calculated_q: np.ndarray
    resistive_p: np.ndarray
    resistive_q: np.ndarray
    rectifier_p: np.ndarray
    rectifier_q: np.ndarray
    grid_p: np.ndarray
    grid_q: np.ndarray
    gfm_calculated_p, gfm_calculated_q = calculate_three_phase_power(
        gfm_voltage_phases_pu, gfm_current_phases_pu,
    )
    resistive_p, resistive_q = calculate_three_phase_power(
        resistive_voltage_phases_pu, resistive_current_phases_pu,
    )
    rectifier_p, rectifier_q = calculate_three_phase_power(
        rectifier_voltage_phases_pu, rectifier_current_phases_pu,
    )
    grid_p, grid_q = calculate_three_phase_power(
        grid_voltage_phases_pu, grid_current_phases_pu,
    )
    signals.append(("res_p", "pu", get_series(problem, values, res_plant.out_vars[3])))
    signals.append(("res_q", "pu", get_series(problem, values, res_plant.out_vars[4])))
    signals.append(("res_v_q", "pu peak", get_series(problem, values, res_measurement.out_vars[0])))
    signals.append(("res_v_d", "pu peak", get_series(problem, values, res_measurement.out_vars[1])))
    signals.append(("res_i_q", "pu peak", get_series(problem, values, res_measurement.out_vars[2])))
    signals.append(("res_i_d", "pu peak", get_series(problem, values, res_measurement.out_vars[3])))
    signals.append(("res_frequency", "Hz", get_series(problem, values, res_transition.out_vars[1]) / (2.0 * np.pi)))
    signals.append(("gfm_p", "pu", get_series(problem, values, gfm_plant.out_vars[3])))
    signals.append(("gfm_terminal_p", "pu", gfm_calculated_p))
    signals.append(("gfm_q", "pu", gfm_calculated_q))
    signals.append(("gfm_dc_voltage", "pu", get_series(problem, values, gfm_plant.out_vars[4])))
    signals.append(("gfm_v_q", "pu peak", get_series(problem, values, gfm_measurement.out_vars[0])))
    signals.append(("gfm_v_d", "pu peak", get_series(problem, values, gfm_measurement.out_vars[1])))
    signals.append(("gfm_i_q", "pu peak", get_series(problem, values, gfm_measurement.out_vars[2])))
    signals.append(("gfm_i_d", "pu peak", get_series(problem, values, gfm_measurement.out_vars[3])))
    gfm_angle: np.ndarray = get_series(problem, values, lagfm.out_vars[0])
    gfm_frequency: np.ndarray = get_series(problem, values, lagfm.out_vars[1]) / (2.0 * np.pi)
    grid_angle: np.ndarray = get_series(problem, values, source_angle)
    grid_frequency: np.ndarray = get_series(problem, values, grid_pll.out_vars[1]) / (2.0 * np.pi)
    signals.append(("gfm_frequency", "Hz", gfm_frequency))
    signals.append(("resistive_p", "pu", resistive_p))
    signals.append(("resistive_q", "pu", resistive_q))
    signals.append(("rectifier_p", "pu", rectifier_p))
    signals.append(("rectifier_q", "pu", rectifier_q))
    signals.append(("grid_p", "pu", grid_p))
    signals.append(("grid_q", "pu", grid_q))
    dc_positive: np.ndarray = get_series(problem, values, rectifier_node_balance.out_vars[3]) * voltage_base
    dc_negative: np.ndarray = get_series(problem, values, rectifier_node_balance.out_vars[4]) * voltage_base
    signals.append(("rectifier_dc_voltage", "V", dc_positive - dc_negative))
    signals.append(("grid_angle", "rad", grid_angle))
    signals.append(("grid_frequency", "Hz", grid_frequency))
    signals.append(("gfm_angle", "rad", gfm_angle))
    signals.append(("phase_difference", "rad", np.angle(np.exp(1j * (grid_angle - gfm_angle)))))
    signals.append(("frequency_difference", "Hz", gfm_frequency - grid_frequency))
    signals.append(("s0_closed", "boolean", get_series(problem, values, synchronizer.out_vars[0])))
    return signals


def find_signal(signals: list[tuple[str, str, np.ndarray]], name_to_find: str) -> np.ndarray:
    """Return a Case-4 signal by exported name.

    :param signals: Collected Case-4 signals.
    :param name_to_find: Exported signal name.
    :return: Matching series.
    """
    name: str
    unit: str
    series: np.ndarray
    for name, unit, series in signals:
        if name == name_to_find:
            return series
        else:
            pass
    raise KeyError("Result signal was not collected: " + name_to_find)


def write_signal_csv(csv_folder: Path, time_values: np.ndarray,
                     signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Write comparison channels atomically with bounded working memory.

    :param csv_folder: Destination folder for ``signals.csv``.
    :param time_values: EMT sample times.
    :param signals: Named comparison signals.
    :return: None.
    """
    csv_folder.mkdir(parents=True, exist_ok=True)
    headers: list[str] = list(["time_s"])
    columns: list[np.ndarray] = list([time_values])
    name: str
    unit: str
    series: np.ndarray
    for name, unit, series in signals:
        headers.append(name + " [" + unit + "]")
        columns.append(series)
    # Write bounded row blocks instead of materializing the complete exported
    # table with np.column_stack. The complete 23 s case already retains more
    # than 6 GiB of solver arrays, so another full-size temporary matrix can
    # exhaust memory after an otherwise successful five-hour simulation.
    csv_path: Path = csv_folder / "signals.csv"
    partial_csv_path: Path = csv_folder / "signals.partial.csv"
    row_count: int = int(time_values.size)
    row_chunk_size: int = 100000
    with partial_csv_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer: csv.writer = csv.writer(csv_file)
        writer.writerow(headers)
        row_start: int
        for row_start in range(0, row_count, row_chunk_size):
            row_end: int = min(row_start + row_chunk_size, row_count)
            chunk_columns: list[np.ndarray] = list()
            column: np.ndarray
            for column in columns:
                chunk_columns.append(column[row_start:row_end])
            writer.writerows(np.column_stack(chunk_columns))
    partial_csv_path.replace(csv_path)


def save_results(output_folder: Path, time_values: np.ndarray, state_values: np.ndarray,
                 derivative_values: np.ndarray,
                 signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Save Case-4 raw arrays and comparison channels.

    :param output_folder: Deterministic Case-4 output directory.
    :param time_values: EMT sample times.
    :param state_values: Raw solver values.
    :param derivative_values: Raw derivative values.
    :param signals: Named comparison signals.
    :return: None.
    """
    output_folder.mkdir(parents=True, exist_ok=True)
    np.save(output_folder / "time.npy", time_values)
    np.save(output_folder / "state_values.npy", state_values)
    np.save(output_folder / "derivative_values.npy", derivative_values)
    write_signal_csv(output_folder / "csv", time_values, signals)


def plot_results(output_folder: Path, time_values: np.ndarray,
                 signals: list[tuple[str, str, np.ndarray]]) -> None:
    """Create Case-4 overview, transformer-inrush and synchronization plots.

    :param output_folder: Deterministic Case-4 output directory.
    :param time_values: EMT sample times.
    :param signals: Named Case-4 signals.
    :return: None.
    """
    plot_folder: Path = output_folder / "plots"
    plot_folder.mkdir(parents=True, exist_ok=True)
    overview: Figure
    overview_axes: np.ndarray
    overview, overview_axes = plt.subplots(3, 1, figsize=(12.0, 9.0), sharex=True)
    overview_axes[0].plot(time_values, find_signal(signals, "res_p"), label="RES P")
    overview_axes[0].plot(time_values, find_signal(signals, "gfm_p"), label="GFM-L P")
    overview_axes[1].plot(time_values, find_signal(signals, "res_frequency"), label="RES")
    overview_axes[1].plot(time_values, find_signal(signals, "gfm_frequency"), label="GFM-L")
    overview_axes[2].plot(time_values, find_signal(signals, "gfm_dc_voltage"), label="GFM-L DC voltage")
    axis: Axes
    for axis in list([overview_axes[0], overview_axes[1], overview_axes[2]]):
        axis.grid(True)
        axis.legend()
        axis.set_xlabel("Time [s]")
    overview_axes[0].set_ylabel("Power [pu]")
    overview_axes[1].set_ylabel("Frequency [Hz]")
    overview_axes[2].set_ylabel("DC voltage [pu]")
    overview.suptitle("Case 4 - complete black-start overview")
    overview.tight_layout()
    overview.savefig(plot_folder / "case_04_overview.png", dpi=160)
    plt.close(overview)

    inrush_mask: np.ndarray = np.logical_and(time_values >= 12.8, time_values <= 14.0)
    inrush_figure: Figure
    inrush_axis: Axes
    inrush_figure, inrush_axis = plt.subplots(figsize=(12.0, 5.0))
    phase_name: str
    for phase_name in list(["a", "b", "c"]):
        inrush_axis.plot(
            time_values[inrush_mask], find_signal(signals, "transformer_lv_current_" + phase_name)[inrush_mask],
            label=phase_name.upper(),
        )
    inrush_axis.axvline(13.0, color="black", linestyle="--", label="S1 closes")
    inrush_axis.set_xlabel("Time [s]")
    inrush_axis.set_ylabel("Transformer LV current [A]")
    inrush_axis.set_title("Case 4 - transformer energisation and inrush")
    inrush_axis.grid(True)
    inrush_axis.legend()
    inrush_figure.tight_layout()
    inrush_figure.savefig(plot_folder / "case_04_transformer_inrush.png", dpi=160)
    plt.close(inrush_figure)

    sync_mask: np.ndarray = time_values >= 16.5
    sync_figure: Figure
    sync_axes: np.ndarray
    sync_figure, sync_axes = plt.subplots(3, 1, figsize=(12.0, 9.0), sharex=True)
    sync_axes[0].plot(time_values[sync_mask], find_signal(signals, "phase_difference")[sync_mask])
    sync_axes[1].plot(time_values[sync_mask], find_signal(signals, "frequency_difference")[sync_mask])
    sync_axes[2].plot(time_values[sync_mask], find_signal(signals, "s0_closed")[sync_mask])
    for axis in list([sync_axes[0], sync_axes[1], sync_axes[2]]):
        axis.axvline(17.0, color="black", linestyle="--")
        axis.grid(True)
        axis.set_xlabel("Time [s]")
    sync_axes[0].set_ylabel("Angle difference [rad]")
    sync_axes[1].set_ylabel("Frequency difference [Hz]")
    sync_axes[2].set_ylabel("S0 closed")
    sync_figure.suptitle("Case 4 - condition-based external-grid synchronization")
    sync_figure.tight_layout()
    sync_figure.savefig(plot_folder / "case_04_grid_synchronization.png", dpi=160)
    plt.close(sync_figure)


def recover_saved_signal_csv() -> bool:
    """Rebuild Case-4 ``signals.csv`` from completed binary solver arrays.

    This recovery path reconstructs the symbolic variable map but never calls
    the EMT solver. The multi-gigabyte state matrix is memory mapped so a CSV
    export interrupted by memory pressure can be repaired without repeating
    the 23-second fixed-step simulation.

    :return: ``True`` when the CSV is rebuilt successfully, otherwise ``False``.
    """
    time_step: float = 1.0e-5
    stop_time: float = 23.0
    output_folder: Path = Path(__file__).resolve().parent / "results" / "full_black_start"
    time_path: Path = output_folder / "time.npy"
    state_path: Path = output_folder / "state_values.npy"
    if (time_path.is_file() and state_path.is_file()
            and time_path.stat().st_size > 0 and state_path.stat().st_size > 0):
        pass
    else:
        print("Cannot recover Case 4 CSV because completed binary arrays are missing.")
        return False

    # Recreate the exact compiled variable ordering used by collect_signals.
    # This performs model construction and power flow only; no EMT time step is
    # integrated by the recovery utility.
    grid: gce.MultiCircuit
    devices: list[EditableDevice]
    models: list[Block]
    source_angle: Var
    switches: list[gce.Switch]
    grid, devices, models, source_angle, switches = build_network()
    power_flow_results: PowerFlowResults = run_initialization_power_flow(grid, switches)
    event_group: EmtEventsGroup = build_event_group(grid, devices, models)
    emt_options: EmtOptions = EmtOptions(
        time_step=time_step,
        simulation_time=stop_time,
        tolerance=1.0e-7,
        solver_type=EmtSolverTypes.StructuralCompiled,
        initialization_method=EmtInitializationMethod.Auto,
        init_newton_tol=1.0e-11,
        integration_method=DynamicIntegrationMethod.DaeTrapezoidal,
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

    # mmap_mode keeps the saved 5.58 GiB state matrix on disk while signal
    # slices and bounded CSV chunks are produced.
    time_values: np.ndarray = np.load(time_path, mmap_mode="r")
    state_values: np.ndarray = np.load(state_path, mmap_mode="r")
    expected_column_count: int = 0
    retained_variable: Var
    for retained_variable in problem.get_state_vars():
        retained_index: int = problem.get_var_idx(retained_variable)
        if retained_index + 1 > expected_column_count:
            expected_column_count = retained_index + 1
        else:
            pass
    for retained_variable in problem.get_algebraic_vars():
        retained_index = problem.get_var_idx(retained_variable)
        if retained_index + 1 > expected_column_count:
            expected_column_count = retained_index + 1
        else:
            pass
    valid_shape: bool = (
        time_values.ndim == 1
        and state_values.ndim == 2
        and state_values.shape[0] == time_values.size
        and state_values.shape[1] == expected_column_count
        and time_values.size >= 2
    )
    if valid_shape and abs(float(time_values[-1]) - stop_time) <= time_step:
        pass
    else:
        print("Cannot recover Case 4 CSV because the saved arrays are incomplete or incompatible.")
        return False

    try:
        signals: list[tuple[str, str, np.ndarray]] = collect_signals(
            problem,
            state_values,
            models,
            source_angle,
        )
    except (IndexError, KeyError, ValueError) as recovery_error:
        print("Cannot recover Case 4 CSV from the current model mapping: " + str(recovery_error))
        return False
    write_signal_csv(output_folder / "csv", time_values, signals)

    # Correct the completion flag only after the atomic CSV replacement.
    solver_status_path: Path = output_folder / "solver_status.txt"
    if solver_status_path.is_file():
        status_lines: list[str] = solver_status_path.read_text(encoding="utf-8").splitlines()
        updated_status_lines: list[str] = list()
        results_saved_line_found: bool = False
        status_line: str
        for status_line in status_lines:
            if status_line.startswith("results_saved="):
                updated_status_lines.append("results_saved=True")
                results_saved_line_found = True
            else:
                updated_status_lines.append(status_line)
        if results_saved_line_found:
            pass
        else:
            updated_status_lines.append("results_saved=True")
        solver_status_path.write_text(
            "\n".join(updated_status_lines) + "\n",
            encoding="utf-8",
        )
    else:
        pass
    print("Recovered Case 4 CSV without running the EMT simulation: " + str(output_folder / "csv" / "signals.csv"))
    return True


def main() -> None:
    """Build, save, simulate and plot the standalone Case-4 benchmark.

    :return: None.
    """
    time_step: float = 1.0e-5
    stop_time: float = 23.0
    output_folder: Path = Path(__file__).resolve().parent / "results" / "full_black_start"
    output_folder.mkdir(parents=True, exist_ok=True)
    grid: gce.MultiCircuit
    devices: list[EditableDevice]
    models: list[Block]
    source_angle: Var
    switches: list[gce.Switch]
    grid, devices, models, source_angle, switches = build_network()
    power_flow_results: PowerFlowResults = run_initialization_power_flow(grid, switches)
    event_group: EmtEventsGroup = build_event_group(grid, devices, models)
    model_path: Path = output_folder / "full_black_start.veragrid"
    gce.save_file(grid=grid, filename=str(model_path))
    print("Saved standalone Case-4 model: " + str(model_path))

    initialization_newton_tolerance: float = 1.0e-11
    runtime_newton_tolerance: float = 1.0e-7
    integration_method: DynamicIntegrationMethod = DynamicIntegrationMethod.DaeTrapezoidal
    emt_options: EmtOptions = EmtOptions(
        time_step=time_step, simulation_time=stop_time, tolerance=runtime_newton_tolerance,
        solver_type=EmtSolverTypes.Automatic,
        initialization_method=EmtInitializationMethod.Explicit,
        init_newton_tol=initialization_newton_tolerance,
        integration_method=integration_method,
        newton_enable_fallback=True, verbose=1,
    )

    # pr = profile.Profile()
    # pr.disable()
    # pr.enable()

    problem: EmtProblemDae = EmtProblemDae(
        grid=grid, options=emt_options, pf_results=power_flow_results, pf_results_3ph=None,
    )
    print("created problem")
    problem.set_events_group(event_group)
    diagnostics: NewtonDiagnosticsConfig = NewtonDiagnosticsConfig(
        compute_dense_cond=False, enable_fallback=emt_options.newton_enable_fallback,
        enable_index1_check=False, enable_backtracking=False,
    )
    solver: JitAdSolver = JitAdSolver(
        problem=problem, t0=0.0, t_end=stop_time, h=time_step,
        method=emt_options.integration_method, pred_method=DynamicIntegrationMethod.OdeEuler,
        dense_threshold=100, verbose=True, newton_max_iter=emt_options.init_newton_max_iter,
        newton_diag_config=diagnostics, newton_tolerance=emt_options.tolerance,
    )
    print("created solver")
    time_values: np.ndarray
    state_values: np.ndarray
    derivative_values: np.ndarray
    well_initialized: bool
    converged: bool
    # Time only the numerical simulation. Model construction, power flow,
    # result export and plot generation are intentionally excluded.
    simulation_start_time_s: float = perf_counter()
    time_values, state_values, derivative_values, well_initialized, converged = solver.simulate(
        boundary_updater=problem,
    )
    # pr.disable()
    # pr.dump_stats("profile_grid_for_loads_all_workflow_23_second_v4.pstat")

    print("simulated")
    simulation_elapsed_time_s: float = perf_counter() - simulation_start_time_s
    print("Case 4 EMT well initialized: " + str(well_initialized))
    print("Case 4 EMT converged: " + str(converged))
    print("Case 4 EMT simulation elapsed time: " + f"{simulation_elapsed_time_s:.3f}" + " s")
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
        "simulation_elapsed_seconds=" + str(simulation_elapsed_time_s),
        "results_saved=False",
    ])
    solver_status_path: Path = output_folder / "solver_status.txt"
    solver_status_path.write_text("\n".join(solver_status_lines) + "\n", encoding="utf-8")
    signals: list[tuple[str, str, np.ndarray]] = collect_signals(
        problem, state_values, models, source_angle,
    )
    save_results(output_folder, time_values, state_values, derivative_values, signals)
    plot_results(output_folder, time_values, signals)
    # Only advertise complete results after every binary array, CSV and plot
    # has been written successfully. If exporting is interrupted, the status
    # remains explicit and the previous complete CSV is not truncated.
    solver_status_lines[-1] = "results_saved=True"
    solver_status_path.write_text("\n".join(solver_status_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
else:
    pass
