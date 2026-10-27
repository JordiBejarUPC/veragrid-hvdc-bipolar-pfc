# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Run the IEEE 14-bus VeraGrid RMS time-domain benchmark from PyCharm."""

from __future__ import annotations

from importlib.util import find_spec
from importlib.machinery import ModuleSpec
from pathlib import Path
from typing import List
from time import perf_counter
import cProfile as profile

import numpy as np
import pandas as pd


from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx_full_vectorized_numba_comp import BackEulerImplicitIntegrationFullVec
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from trunk.dynamics.small_signal.rms_dynamic_benchmark_common import RmsBenchmarkConfiguration

from VeraGridEngine.enumerations import DynamicIntegrationMethod
from VeraGridEngine.enumerations import ParamPowerFlowReferenceType
from VeraGridEngine.enumerations import RmsInitializationMethod
from VeraGridEngine.enumerations import VarPowerFlowReferenceType
from VeraGridEngine.Devices.Branches.line import Line
from VeraGridEngine.Devices.Branches.transformer import Transformer2W
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.Injections.load import Load
from VeraGridEngine.Devices.Injections.shunt import Shunt
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions

from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions

from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae_full_vectorized_numba_comp import RmsProblemDaeFullVec
from VeraGridEngine.Templates.Rms.line_rms_template import get_line_rms_template
from VeraGridEngine.Templates.Rms.load_rms_template import get_load_rms_template
from VeraGridEngine.Templates.Rms.shunt_template import get_shunt_template
from VeraGridEngine.Templates.Rms.transformer_rms_template import get_transformer2w_rms
from VeraGridEngine.Utils.Symbolic.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_rms_model
import VeraGridEngine.api as gce

from trunk.dynamics.small_signal.ieee14_rms_model_config import get_ieee14_genrou_rms_template
from trunk.dynamics.small_signal.ieee14_rms_model_config import get_ieee14_andes_style_state_labels
from trunk.dynamics.small_signal.rms_dynamic_benchmark_common import set_veragrid_initial_vector


def find_name_in_block(name: str, block: Block) -> Var | None:
    """Find a variable in a model and its children.

    :param name: Symbolic variable name.
    :param block: Dynamic model to search.
    :return: Matching variable, or None when absent.
    """
    # Search each collection independently without allocating a combined list.
    var: Var
    for collection in (block.algebraic_vars, block.state_vars, block.event_dict):
        for var in collection:
            if name == var.name:
                return var
            else:
                pass
    mdl: Block
    for mdl in block.children:
        result: Var | None = find_name_in_block(name, mdl)
        if result is not None:
            return result
        else:
            pass
    return None


def _assign_ieee14_rms_models(grid: gce.MultiCircuit, event_generator: Generator) -> Block:
    """Assign ANDES-aligned RMS models to the IEEE14 grid.

    :param grid: VeraGrid network.
    :param event_generator: First generator whose rotor speed receives the event.
    :return: Dynamic model assigned to the event generator.
    """
    bus_list: List[object] = list(grid.buses)
    for bus in bus_list:
        initialize_bus_rms(bus, vf=grid.var_factory)

    generator_count: int = len(grid.generators)
    generator_index: int = 0
    while generator_index < generator_count:
        generator = grid.generators[generator_index]
        generator_block = get_ieee14_genrou_rms_template(
            vfactory=grid.var_factory,
            generator_index=generator_index,
            name=f"ieee14_gen_{generator_index + 1}",
        ).block

        grid.var_factory.add_connections(
            list((generator_block.in_vars[0],)),
            list((generator.bus.rms_model.out_vars[0],)),
        )
        grid.var_factory.add_connections(
            list((generator_block.in_vars[1],)),
            list((generator.bus.rms_model.out_vars[1],)),
        )

        generator_wrapper = generator_block

        generator.rms_model = generator_wrapper
        generator_index += 1

    line_count: int = len(grid.lines)
    line_index: int = 0
    while line_index < line_count:
        line = grid.lines[line_index]
        line_model = get_line_rms_template(grid.var_factory, name=f"ieee14_line_{line_index + 1}").block
        set_rms_model(device=line, model=line_model, var_factory=grid.var_factory)
        line_index += 1

    transformer_count: int = len(grid.transformers2w)
    transformer_index: int = 0
    while transformer_index < transformer_count:
        transformer = grid.transformers2w[transformer_index]
        # IEEE14 has non-unity taps, so its RMS network needs the transformer
        # equations rather than the symmetric line approximation used by Kundur.
        transformer_model = get_transformer2w_rms(grid.var_factory).block
        transformer_model.name = f"ieee14_transformer_{transformer_index + 1}"
        set_rms_model(device=transformer, model=transformer_model, var_factory=grid.var_factory)
        transformer_index += 1

    load_count: int = len(grid.loads)
    load_index: int = 0
    while load_index < load_count:
        load = grid.loads[load_index]
        load_model = get_load_rms_template(grid.var_factory, name=f"ieee14_load_{load_index + 1}").block
        set_rms_model(device=load, model=load_model, var_factory=grid.var_factory)
        load_index += 1

    shunt_count: int = len(grid.shunts)
    shunt_index: int = 0
    while shunt_index < shunt_count:
        shunt = grid.shunts[shunt_index]
        shunt_model = get_shunt_template(
            grid.var_factory,
            name=f"ieee14_shunt_{shunt_index + 1}",
            phasor=False,
        ).block
        shunt_vm = shunt_model.E(VarPowerFlowReferenceType.Vm)
        shunt_p = shunt_model.E(VarPowerFlowReferenceType.P)
        shunt_q = shunt_model.E(VarPowerFlowReferenceType.Q)
        shunt_g = shunt_model.api_obj_mapping[ParamPowerFlowReferenceType.g]
        shunt_b = shunt_model.api_obj_mapping[ParamPowerFlowReferenceType.b]
        shunt_model.event_dict[shunt_g] = grid.var_factory.add_const(
            value=shunt.G / grid.Sbase,
            name="g",
        )
        shunt_model.event_dict[shunt_b] = grid.var_factory.add_const(
            value=shunt.B / grid.Sbase,
            name="b",
        )
        shunt_model.init_eqs[shunt_p] = -shunt_g * shunt_vm ** 2
        shunt_model.init_eqs[shunt_q] = shunt_b * shunt_vm ** 2
        set_rms_model(device=shunt, model=shunt_model, var_factory=grid.var_factory)
        shunt_index += 1

    return event_generator.rms_model


def _get_andes_ieee14_case_directory() -> Path:
    """Locate the benchmark data without importing the ANDES runtime.

    :return: IEEE14 case directory in the active ANDES installation.
    :raises FileNotFoundError: If the ANDES package cannot be located.
    """
    # Resolve the installed package so case paths work across operating systems.
    package_spec: ModuleSpec | None = find_spec("andes")
    if package_spec is None or package_spec.origin is None:
        raise FileNotFoundError("The IEEE14 benchmark requires the ANDES case data in the active Python environment.")
    else:
        return Path(package_spec.origin).resolve().parent / "cases" / "ieee14"

def _get_andes_ieee14_full_xlsx_path() -> Path:
    """Return the ANDES IEEE14 full benchmark workbook path.

    :return: Workbook path in the active ANDES installation.
    """
    case_directory: Path = _get_andes_ieee14_case_directory()
    return case_directory / "ieee14_full.xlsx"

def _build_ieee14_network_from_andes_case() -> tuple[gce.MultiCircuit, Generator]:
    """Build the IEEE14 network from the ANDES full benchmark workbook.

    :return: Network and its first generator, corresponding to GENROU 1.
    """
    workbook_path: Path = _get_andes_ieee14_full_xlsx_path()
    workbook: pd.ExcelFile = pd.ExcelFile(workbook_path)
    grid: gce.MultiCircuit = gce.MultiCircuit()

    bus_df: pd.DataFrame = pd.read_excel(workbook, sheet_name="Bus")
    slack_df: pd.DataFrame = pd.read_excel(workbook, sheet_name="Slack")
    pv_df: pd.DataFrame = pd.read_excel(workbook, sheet_name="PV")
    pq_df: pd.DataFrame = pd.read_excel(workbook, sheet_name="PQ")
    shunt_df: pd.DataFrame = pd.read_excel(workbook, sheet_name="Shunt")
    line_df: pd.DataFrame = pd.read_excel(workbook, sheet_name="Line")

    slack_bus_numbers: set[int] = set()
    slack_row_count: int = len(slack_df.index)
    slack_row_index: int = 0
    while slack_row_index < slack_row_count:
        slack_bus_numbers.add(int(slack_df.iloc[slack_row_index]["bus"]))
        slack_row_index += 1

    bus_map: dict[int, Bus] = dict()
    bus_row_count: int = len(bus_df.index)
    bus_row_index: int = 0
    while bus_row_index < bus_row_count:
        bus_row = bus_df.iloc[bus_row_index]
        bus_number: int = int(bus_row["idx"])
        bus = Bus(
            name=str(bus_row["name"]),
            Vnom=float(bus_row["Vn"]),
            vmin=float(bus_row["vmin"]),
            vmax=float(bus_row["vmax"]),
            Vm0=float(bus_row["v0"]),
            Va0=float(bus_row["a0"]),
            is_slack=bus_number in slack_bus_numbers,
        )
        grid.add_bus(bus)
        bus_map[bus_number] = bus
        bus_row_index += 1

    slack_generator_count: int = len(slack_df.index)
    slack_generator_index: int = 0
    while slack_generator_index < slack_generator_count:
        slack_row = slack_df.iloc[slack_generator_index]
        generator = Generator(
            name=str(slack_row["name"]),
            P=float(slack_row["p0"]) * 100.0,
            Q=float(slack_row["q0"]) * 100.0,
            vset=float(slack_row["v0"]),
            Snom=float(slack_row["Sn"]),
            Pmax=float(slack_row["pmax"]) * 100.0,
            Pmin=float(slack_row["pmin"]) * 100.0,
            # ANDES PFlow does not enforce the static-generator Q limits in this
            # benchmark. Wide limits prevent VeraGrid's result allocator from
            # clipping the Q value later consumed by GENROU initialization.
            Qmax=999900.0,
            Qmin=-999900.0,
            r1=float(slack_row["ra"]),
            x1=float(slack_row["xs"]),
            freq=60.0,
        )
        grid.add_generator(bus=bus_map[int(slack_row["bus"])], api_obj=generator)
        slack_generator_index += 1

    pv_generator_count: int = len(pv_df.index)
    pv_generator_index: int = 0
    while pv_generator_index < pv_generator_count:
        pv_row = pv_df.iloc[pv_generator_index]
        generator = Generator(
            name=str(pv_row["name"]),
            P=float(pv_row["p0"]) * 100.0,
            Q=float(pv_row["q0"]) * 100.0,
            vset=float(pv_row["v0"]),
            Snom=float(pv_row["Sn"]),
            Pmax=float(pv_row["pmax"]) * 100.0,
            Pmin=float(pv_row["pmin"]) * 100.0,
            # Match the effective ANDES PFlow configuration (no Q-limit
            # enforcement) so the dynamic seed uses the solved generator Q.
            Qmax=999900.0,
            Qmin=-999900.0,
            r1=float(pv_row["ra"]),
            x1=float(pv_row["xs"]),
            freq=60.0,
        )
        grid.add_generator(bus=bus_map[int(pv_row["bus"])], api_obj=generator)
        pv_generator_index += 1

    load_count: int = len(pq_df.index)
    load_index: int = 0
    while load_index < load_count:
        load_row = pq_df.iloc[load_index]
        load = Load(
            name=str(load_row["name"]),
            P=float(load_row["p0"]) * 100.0,
            Q=float(load_row["q0"]) * 100.0,
        )
        grid.add_load(bus=bus_map[int(load_row["bus"])], api_obj=load)
        load_index += 1

    shunt_count: int = len(shunt_df.index)
    shunt_index: int = 0
    while shunt_index < shunt_count:
        shunt_row = shunt_df.iloc[shunt_index]
        shunt = Shunt(
            name=str(shunt_row["name"]),
            G=float(shunt_row["g"]) * 100.0,
            B=float(shunt_row["b"]) * 100.0,
        )
        grid.add_shunt(bus=bus_map[int(shunt_row["bus"])], api_obj=shunt)
        shunt_index += 1

    line_count: int = len(line_df.index)
    line_index: int = 0
    while line_index < line_count:
        line_row = line_df.iloc[line_index]
        if float(line_row["trans"]) != 0.0:
            transformer = Transformer2W(
                name=str(line_row["name"]),
                bus_from=bus_map[int(line_row["bus1"])],
                bus_to=bus_map[int(line_row["bus2"])],
                HV=float(line_row["Vn1"]),
                LV=float(line_row["Vn2"]),
                nominal_power=float(line_row["Sn"]),
                rate=float(line_row["Sn"]),
                r=float(line_row["r"]),
                x=float(line_row["x"]),
                g=float(line_row["g"]),
                b=float(line_row["b"]),
                tap_module=float(line_row["tap"]),
                tap_phase=float(line_row["phi"]),
            )
            grid.add_transformer2w(transformer)
        else:
            line = Line(
                name=str(line_row["name"]),
                bus_from=bus_map[int(line_row["bus1"])],
                bus_to=bus_map[int(line_row["bus2"])],
                r=float(line_row["r"]),
                x=float(line_row["x"]),
                b=float(line_row["b"]),
                rate=float(line_row["Sn"]),
            )
            grid.add_line(line)
        line_index += 1

    return grid, grid.generators[0]

def run_ieee14_rms(configuration: RmsBenchmarkConfiguration | None = None) -> tuple[np.ndarray, np.ndarray, bool, bool]:
    """Run the IEEE14 RMS benchmark with an additive first-machine speed jump.

    :param configuration: Optional numerical and event settings.
    :return: Time/state trajectory and initialization/convergence flags.
    """

    pr = profile.Profile()
    pr.disable()


    grid: gce.MultiCircuit
    event_generator: Generator
    grid, event_generator = _build_ieee14_network_from_andes_case()
    generator_model: Block = _assign_ieee14_rms_models(grid, event_generator)
    omega: Var | None = find_name_in_block("omega", generator_model)
    event_time: float = 0.2 if configuration is None else configuration.event_time
    event_step: float = 1.0e-4 if configuration is None else configuration.event_state_step_pu

    pf_options = PowerFlowOptions(
        solver_type=gce.SolverType.NR,
        retry_with_other_methods=False,
        verbose=0,
        initialize_with_existing_solution=True,
        tolerance=1e-6,
        max_iter=25,
        control_q=False,
        control_taps_modules=True,
        control_taps_phase=True,
        control_remote_voltage=True,
        orthogonalize_controls=True,
        apply_temperature_correction=True,
        branch_impedance_tolerance_mode=gce.BranchImpedanceMode.Specified,
        distributed_slack=False,
        ignore_single_node_islands=False,
        trust_radius=1.0,
        backtracking_parameter=0.05,
        use_stored_guess=False,
        initialize_angles=False,
        generate_report=False,
    )
    power_flow = PowerFlowDriver(grid, pf_options)
    power_flow.run()
    pf_results = power_flow.results

    rms_options: RmsOptions = RmsOptions(time_step=0.001 if configuration is None else configuration.time_step,
                         simulation_time=1 if configuration is None else configuration.simulation_time,
                         tolerance=1e-6 if configuration is None else configuration.integration_tolerance,
                         integration_method=DynamicIntegrationMethod.DaeBackEuler,
                         initialization_method=RmsInitializationMethod.Explicit,
                         use_init_values=False,
                         max_iter=1000 if configuration is None else configuration.maximum_iterations,
                         verbose=0)

    problem: RmsProblemDaeFullVec = RmsProblemDaeFullVec(
        grid=grid,
        options=rms_options,
        pf_results=pf_results,
        logger=Logger(),
    )

    # Resolve the model symbol against the DAE state order, independently of names elsewhere.
    if omega is None:
        raise ValueError("The first IEEE14 generator model has no omega variable.")
    else:
        pass
    omega_index: int | None = None
    state_index: int
    state_variable: Var
    for state_index, state_variable in enumerate(problem.state_vars):
        if state_variable.uid == omega.uid:
            omega_index = state_index
            break
        else:
            pass
    labels: list[str] = get_ieee14_andes_style_state_labels()
    if omega_index is None or labels[omega_index] != "omega GENROU 1":
        raise ValueError("The event target is not the differential state omega GENROU 1.")
    else:
        pass
    if 0.0 < event_time < rms_options.simulation_time:
        pass
    else:
        raise ValueError("The rotor-speed event must occur inside the simulation interval.")

    # State jumps are applied between integrations, not as parameter events.
    events_group: RmsEventsGroup = RmsEventsGroup(name="simulation1")
    grid.add_rms_events_group(events_group)
    compilation_start: float = perf_counter()
    problem.set_events_group(rms_events_group=events_group)
    compilation_seconds: float = perf_counter() - compilation_start
    print(f"RMS category AD preparation: {compilation_seconds:.6f} s; "
          f"groups={len(problem.get_category_ad_backend().get_statistics())}")
    problem.reset_boundary_update_state(0.0)

    solver: BackEulerImplicitIntegrationFullVec = BackEulerImplicitIntegrationFullVec(
        problem=problem,
        t0=0.0,
        t_end=event_time,
        h=rms_options.time_step,
        max_iter=rms_options.max_iter,
        tolerance=rms_options.tolerance,
    )
    pre_event_start: float = perf_counter()
    pr.enable()
    pre_event_output: tuple[np.ndarray, np.ndarray, bool, bool] = solver.simulate()
    pr.disable()
    pre_event_seconds: float = perf_counter() - pre_event_start
    if not pre_event_output[3] or not np.isclose(pre_event_output[0][-1], event_time):
        return pre_event_output
    else:
        pass

    # Preserve every accepted variable and add the jump only to the target rotor speed.
    accepted_values: np.ndarray = pre_event_output[1][-1, :]
    set_veragrid_initial_vector(problem=problem, values=accepted_values)
    problem.init_guess[omega.uid] = float(accepted_values[omega_index]) + event_step

    post_event_solver: BackEulerImplicitIntegrationFullVec = BackEulerImplicitIntegrationFullVec(
        problem=problem,
        t0=event_time,
        t_end=rms_options.simulation_time,
        h=rms_options.time_step,
        max_iter=rms_options.max_iter,
        tolerance=rms_options.tolerance,
    )
    post_event_start: float = perf_counter()
    pr.enable()
    post_event_output: tuple[np.ndarray, np.ndarray, bool, bool] = post_event_solver.simulate()
    pr.disable()
    post_event_seconds: float = perf_counter() - post_event_start
    pr.dump_stats("profile_ieee14_v5.pstat")
    print(f"RMS integration (both segments): {pre_event_seconds + post_event_seconds:.6f} s")
    # Retain the post-jump sample at the shared boundary without duplicating time.
    return (
        np.concatenate((pre_event_output[0][:-1], post_event_output[0])),
        np.vstack((pre_event_output[1][:-1, :], post_event_output[1])),
        pre_event_output[2] and post_event_output[2],
        pre_event_output[3] and post_event_output[3],
    )



if __name__ == "__main__":
    run_ieee14_rms()
else:
    pass
