# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
import cProfile
import pstats
import numpy as np
from pathlib import Path
from time import perf_counter
from typing import Any, cast

import sys
import os

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC_ROOT = os.path.join(REPO_ROOT, 'src')

if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import matplotlib.pyplot as plt
from matplotlib.figure import Figure

from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions

from VeraGridEngine.Utils.Symbolic.block import Block, build_name_to_vars_lookup
from VeraGridEngine.Utils.Symbolic.symbolic import Var

from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.PowerFlow3ph.power_flow_driver_3ph import PowerFlowDriver3Ph


from VeraGridEngine.Templates.Emt.line.pi_line_emt_template import get_pi_line_emt_template
from VeraGridEngine.Templates.Emt.load_characteristics.load_RLC_emt_template import get_shunt_r_emt_template
from VeraGridEngine.Templates.Emt.synchronous_machines.generator_emt_type_template import get_complete_generator_template_emt
from VeraGridEngine.Templates.Emt.buses.bus_emt_template import get_bus_emt_template
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model


from VeraGridEngine.Simulations.EMT.solvers.jit_symbolic_solver import JitSymbolicSolver
from VeraGridEngine.Simulations.EMT.solvers.solver_AD import JitAdSolver
from VeraGridEngine.Simulations.EMT.solvers.StructuralVectorizedSolver import StructuralVectorizedSolver
from VeraGridEngine.Simulations.EMT.solvers.structural_compiled_solver import StructuralCompiledSolver

from VeraGridEngine.Utils.Symbolic.diagnostic import NewtonTraceCollector
from VeraGridEngine.enumerations import DynamicIntegrationMethod, EmtSolverTypes, ShuntConnectionType, EmtInitializationMethod
import VeraGridEngine.api as gce

###########################################################################################################################
# Build VeraGrid object
###########################################################################################################################

profiler = cProfile.Profile()
profiler.enable()

def find_name_in_block(name: str, block: Block) -> Var:
    """Resolve one uniquely named variable from a complete block hierarchy.

    The symbolic templates can expose variables only through an input/output
    interface or an equation, and generated child names can end in an
    underscore when their instance suffix is empty. The canonical lookup
    covers every block interface and expression; the normalized fallback lets
    plotting code request the stable semantic name without depending on that
    empty suffix.

    :param name: Exact or underscore-normalized symbolic variable name.
    :param block: Root block whose complete hierarchy must be searched.
    :return: The unique symbolic variable matching the requested name.
    :raises ValueError: If the name is absent or identifies multiple variables.
    """
    variables_by_name: dict[str, list[Var]] = build_name_to_vars_lookup(block=block)
    exact_matches: list[Var] | None = variables_by_name.get(name, None)

    if exact_matches is not None:
        matching_variables: list[Var] = list(exact_matches)
    else:
        # An empty template instance name produces symbols such as ``i_d_``.
        # Ignore only trailing separators so meaningful internal underscores
        # remain part of the variable identity.
        normalized_name: str = name.rstrip("_")
        matching_variables = list()
        matching_uids: set[int] = set()
        stored_name: str
        stored_variables: list[Var]
        for stored_name, stored_variables in variables_by_name.items():
            if stored_name.rstrip("_") == normalized_name:
                stored_variable: Var
                for stored_variable in stored_variables:
                    if stored_variable.uid in matching_uids:
                        pass
                    else:
                        matching_variables.append(stored_variable)
                        matching_uids.add(stored_variable.uid)
            else:
                pass

    if len(matching_variables) == 1:
        variable: Var = matching_variables[0]
    elif len(matching_variables) == 0:
        available_names: str = ", ".join(sorted(variables_by_name.keys()))
        raise ValueError(
            f"Variable '{name}' was not found in block '{block.name}'. "
            f"Available names: {available_names}"
        )
    else:
        matching_names: str = ", ".join(variable.name for variable in matching_variables)
        raise ValueError(
            f"Variable name '{name}' is ambiguous in block '{block.name}': "
            f"{matching_names}"
        )

    return variable


def save_plot(figure: Figure, file_name: str) -> Path:
    """Save one demo figure in the script-specific results directory.

    The output directory is derived from this script's location, so plot files
    are written to the same repository location regardless of the process
    working directory used to launch the example.

    :param figure: Matplotlib figure to save.
    :param file_name: Descriptive PNG file name for the figure.
    :return: Absolute path of the saved PNG file.
    """
    # Keep all figures from this example together under the existing EMT
    # results tree, independently of the caller's current working directory.
    output_directory: Path = Path(__file__).resolve().parent / "plot_results" / Path(__file__).stem
    output_directory.mkdir(parents=True, exist_ok=True)
    output_path: Path = output_directory / file_name

    # Persist the figure before the existing non-blocking display call so the
    # diagnostic remains available even after the plot window is closed.
    figure.savefig(output_path, dpi=150)
    print(f"Saved EMT plot to: {output_path}")
    return output_path

grid = gce.MultiCircuit(Sbase=2.0, fbase=50.0)

# Buses
vnom = 10 #kV
bus0 = gce.Bus(name="Bus0", Vnom=vnom, is_slack=True)
bus1 = gce.Bus(name="Bus1", Vnom=vnom)

grid.add_bus(bus0)
grid.add_bus(bus1)

# Lines
line0 = gce.Line(name="line0", bus_from=bus0, bus_to=bus1, length=10, rate=900.0)


# physical configuration (Overhead line tower)
tower = gce.OverheadLineType(name="Tower", Vnom=vnom)
wire = gce.Wire(name="Panther 30/7 ACSR",
                diameter=21.0,
                diameter_internal=9.0,
                is_tube=True,
                r=0.1363,
                max_current=1)
tower.add_wire_relationship(wire=wire, xpos=-12.65, ypos=27.5, phase=1)
tower.add_wire_relationship(wire=wire, xpos=0.0, ypos=27.5, phase=2)
tower.add_wire_relationship(wire=wire, xpos=12.65, ypos=27.5, phase=3)
tower.compute()

# Aplicar física a la línea
grid.add_wire(wire)
grid.add_overhead_line(tower)
line0.apply_template(tower, grid.Sbase, grid.fBase)

# load
# P=1.0
# Q= 0.999999
R_ph =100 #ohm
v_ph = vnom / (3**0.5)
P_ph = (v_ph**2) / R_ph # kv*kv/ohm = MW
print("P_ph=", P_ph)

# load = gce.Load(name="load",P1= P/3, P2= P/3, P3= P/3, Q1= Q/3, Q2= Q/3, Q3= Q/3)
load = gce.Load(name="load",P1= P_ph, P2= P_ph, P3= P_ph, Q1= 0.0, Q2= 0.0, Q3= 0.0)
load.conn = ShuntConnectionType.GroundedStar

# Generator
gen0 = gce.Generator(name="Gen0", vset=1.0, Snom=grid.Sbase, freq = 50, r1=0.001, x1=1.7)
# r1=Ra, x1=xd'

grid.add_line(line0)
grid.add_generator(bus=bus0, api_obj=gen0)
grid.add_load(bus=bus1, api_obj=load)

gce.save_file(grid=grid, filename="../../src/tests/data/dynamic_versions/emt_syst_static_6_8_1.veragrid")

for bus in grid.buses:
    get_bus_emt_template(grid, bus)

######################################################################################################
# Build EMT models
######################################################################################################

# generator
gen_mdl = get_complete_generator_template_emt(vf = grid.var_factory).block

# line
line_mdl = get_pi_line_emt_template(vf=grid.var_factory, phN = False, phA = True, phB = True, phC = True).block
# line_mdl = get_pi_line_emt_template(grid = grid, line = line0).block

# load
load_mdl = get_shunt_r_emt_template(vf=grid.var_factory, phA=True, phB=True, phC=True).block

######################################################################################################
# Add models to devices
######################################################################################################

set_emt_model(device=gen0, model=gen_mdl, var_factory= grid.var_factory)

set_emt_model(device=line0, model=line_mdl, var_factory= grid.var_factory)

set_emt_model(device=load, model=load_mdl, var_factory= grid.var_factory)

# connection with buses
# gen_mdl.connect([gen_mdl.in_vars[0]], [bus0.emt_model.out_vars[0]]) # v_A
# gen_mdl.connect([gen_mdl.in_vars[1]], [bus0.emt_model.out_vars[1]]) # v_B
# gen_mdl.connect([gen_mdl.in_vars[2]], [bus0.emt_model.out_vars[2]]) # v_C
#
#
# line_mdl.connect([line_mdl.in_vars[0]], [bus0.emt_model.out_vars[0]]) # line vf_A
# line_mdl.connect([line_mdl.in_vars[1]], [bus0.emt_model.out_vars[1]]) # line vf_B
# line_mdl.connect([line_mdl.in_vars[2]], [bus0.emt_model.out_vars[2]]) # line vf_C
#
# line_mdl.connect([line_mdl.in_vars[3]], [bus1.emt_model.out_vars[0]]) # line vt_A
# line_mdl.connect([line_mdl.in_vars[4]], [bus1.emt_model.out_vars[1]]) # line vt_B
# line_mdl.connect([line_mdl.in_vars[5]], [bus1.emt_model.out_vars[2]]) # line vt_C
#
# load_mdl.connect([load_mdl.in_vars[0]], [bus1.emt_model.out_vars[0]]) # v_A
# load_mdl.connect([load_mdl.in_vars[1]], [bus1.emt_model.out_vars[1]]) # v_B
# load_mdl.connect([load_mdl.in_vars[2]], [bus1.emt_model.out_vars[2]]) # v_C
#
# # external mapping
# big_gen1 = Block(children=[gen_mdl])
#
# big_gen1.external_mapping.update({VarPowerFlowReferenceType.P: gen_mdl.out_vars[0]})
# big_gen1.external_mapping.update({VarPowerFlowReferenceType.Q: gen_mdl.out_vars[1]})
#
# # attach emt models to Veragrid objects
# line0.emt_model= line_mdl
# load.emt_model= load_mdl
# gen0.emt_model= big_gen1

gce.save_file(grid=grid, filename="../../src/tests/data/dynamic_versions/emt_syst_6_8_1.veragrid")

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

# res = gce.power_flow(grid=grid, options=gce.PowerFlowOptions(three_phase_unbalanced=True))
power_flow = PowerFlowDriver3Ph(grid, pf_options)
power_flow.run()
res = power_flow.results
print("res.m (branch number)= ", res.m)
print("res.n (bus number)= ", res.n)
print("res.n_gen = ", res.n_gen)
print("res.n_load ", res.n_load)
print("res.bus_names = ", res.bus_names)
print("res.branch_names = ", res.branch_names)
print("res.load_names = ", res.load_names)
print("res.bus_types = ", res.bus_types)
print("res.voltage_A = ", res.voltage_A)
print("res.voltage_B = ", res.voltage_B)
print("res.voltage_C = ", res.voltage_C)
print("res.Sbus_A = ", res.Sbus_A)
print("res.Sbus_B = ", res.Sbus_B)
print("res.Sbus_C = ", res.Sbus_C)
print("res.Sf_A = ", res.Sf_A)
print("res.Sf_B = ", res.Sf_B)
print("res.Sf_C = ", res.Sf_C)
print("res.St_A = ", res.St_A)
print("res.St_B = ", res.St_B)
print("res.St_C = ", res.St_C)

print(f"Converged: {res.converged}")
print(res.get_bus_df())
print(res.get_branch_df())

# ==============================================================================
# SELECT YOUR SOLVER HERE ("SYMBOLIC", "AD", "VECTORIZED", "COMPILED")
# ==============================================================================
CHOSEN_SOLVER = "SYMBOLIC"
RUN_ALL_SOLVERS = False
ENABLE_PLOTS = True
ENABLE_NEWTON_TRACE = False
DENSE_THRESHOLD = 0
SOLVER_VERBOSE = True

SOLVER_TYPE_MAP = {
    "SYMBOLIC": EmtSolverTypes.Symbolic,
    "AD": EmtSolverTypes.Automatic,
    "VECTORIZED": EmtSolverTypes.StructuralAD,
    "COMPILED": EmtSolverTypes.StructuralCompiled,
}

ALL_SOLVER_KEYS = ["SYMBOLIC", "AD", "VECTORIZED", "COMPILED"]

if CHOSEN_SOLVER not in SOLVER_TYPE_MAP:
    raise ValueError(f"Solver '{CHOSEN_SOLVER}' no reconocido. Usa SYMBOLIC, AD, VECTORIZED o COMPILED.")

options = EmtOptions(time_step = 5e-6, # 5e-7,
                     simulation_time =  0.01,  #5, # s
                     tolerance = 1e-6,
                     solver_type = SOLVER_TYPE_MAP[CHOSEN_SOLVER],
                     integration_method = DynamicIntegrationMethod.DaeTrapezoidal,
                     initialization_method=EmtInitializationMethod.Explicit,
                     # initialization_method=EmtInitializationMethod.PseudoTransient,
                     verbose = 1)


def create_problem() -> EmtProblemDae:
    local_problem = EmtProblemDae(grid=grid,
                                  options=options,
                                  pf_results_3ph=res,
                                  pf_results=None)

    if ENABLE_NEWTON_TRACE:
        local_problem.set_newton_trace_collector(NewtonTraceCollector())

    return local_problem


def create_solver(solver_key: str, local_problem: EmtProblemDae):
    if solver_key == "SYMBOLIC":
        return JitSymbolicSolver(problem = local_problem,
                                 t0 = 0.0,
                                 t_end = options.simulation_time,
                                 h = options.time_step,
                                 method=options.integration_method,
                                 pred_method=DynamicIntegrationMethod.OdeEuler,
                                 dense_threshold=DENSE_THRESHOLD,
                                 verbose = SOLVER_VERBOSE)

    if solver_key == "AD":
        return JitAdSolver(problem = local_problem,
                           t0 = 0.0,
                           t_end = options.simulation_time,
                           h = options.time_step,
                           method=options.integration_method,
                           pred_method=DynamicIntegrationMethod.OdeEuler,
                           dense_threshold=DENSE_THRESHOLD,
                           verbose = SOLVER_VERBOSE)

    if solver_key == "VECTORIZED":
        return StructuralVectorizedSolver(problem = local_problem,
                                          t0 = 0.0,
                                          t_end = options.simulation_time,
                                          h = options.time_step,
                                          method=options.integration_method,
                                          pred_method=DynamicIntegrationMethod.OdeEuler,
                                          dense_threshold=DENSE_THRESHOLD,
                                          verbose = SOLVER_VERBOSE,
                                          auto_vectorization=False)

    if solver_key == "COMPILED":
        return StructuralCompiledSolver(problem = local_problem,
                                    t0 = 0.0,
                                    t_end = options.simulation_time,
                                    h = options.time_step,
                                    method=options.integration_method,
                                    pred_method=DynamicIntegrationMethod.OdeEuler,
                                    dense_threshold=DENSE_THRESHOLD,
                                    verbose = SOLVER_VERBOSE,
                                    auto_build=False)

    raise ValueError(f"Solver '{solver_key}' no reconocido. Usa SYMBOLIC, AD, VECTORIZED o COMPILED.")


def build_solver_backend(solver_key: str, solver, local_problem: EmtProblemDae) -> None:
    use_dense_solver = local_problem.get_all_vars_number() <= DENSE_THRESHOLD
    use_sparse = not use_dense_solver

    if solver_key == "SYMBOLIC":
        solver.build_jit_kernel(options.integration_method)
        solver._build_jit_symbolic_hybrid(options.integration_method, use_sparse=use_sparse)

        if options.integration_method == DynamicIntegrationMethod.DaeTrapezoidal:
            solver.build_jit_kernel(DynamicIntegrationMethod.DaeBackEuler)
            solver._build_jit_symbolic_hybrid(DynamicIntegrationMethod.DaeBackEuler, use_sparse=use_sparse)
        return

    if solver_key == "AD":
        solver.build_jit_ad()
        return

    if solver_key == "VECTORIZED":
        solver.auto_detect_vectorization(options.integration_method)
        return

    if solver_key == "COMPILED":
        solver._build_vectorized_backend(options.integration_method)
        return

    raise ValueError(f"Solver '{solver_key}' no reconocido. Usa SYMBOLIC, AD, VECTORIZED o COMPILED.")


def benchmark_all_solvers() -> None:
    print("\n" + "=" * 110)
    print("EMT SOLVER BENCHMARK (REAL DEMO)")
    print("=" * 110)
    print(f"time_step={options.time_step}, simulation_time={options.simulation_time}, dense_threshold={DENSE_THRESHOLD}")
    print(f"newton_trace={ENABLE_NEWTON_TRACE}, solver_verbose={SOLVER_VERBOSE}")

    results = list()
    reference_y = None

    for solver_key in ALL_SOLVER_KEYS:
        print(f"\n--- Running {solver_key} ---")

        t_problem_0 = perf_counter()
        local_problem = create_problem()
        problem_build_s = perf_counter() - t_problem_0

        t_solver_0 = perf_counter()
        solver = create_solver(solver_key, local_problem)
        solver_init_s = perf_counter() - t_solver_0

        t_build_0 = perf_counter()
        build_solver_backend(solver_key, solver, local_problem)
        solver_build_s = perf_counter() - t_build_0

        boundary_updater = cast(Any, local_problem)
        t_sim_0 = perf_counter()
        t_arr, y_arr, dy_arr, _, _  = solver.simulate(boundary_updater=boundary_updater)
        simulate_s = perf_counter() - t_sim_0

        if reference_y is None:
            max_abs_diff = 0.0
            reference_y = y_arr.copy()
        else:
            max_abs_diff = float(np.max(np.abs(y_arr - reference_y)))

        loop_time = solver.get_last_sim_loop_time()
        build_stats = solver.get_backend_build_stats()

        results.append({
            "solver": solver_key,
            "problem_build_s": problem_build_s,
            "solver_init_s": solver_init_s,
            "solver_build_s": solver_build_s,
            "simulate_s": simulate_s,
            "solver_total_s": solver_init_s + solver_build_s + simulate_s,
            "loop_s": float(loop_time) if loop_time == loop_time else np.nan,
            "max_abs_diff": max_abs_diff,
            "build_stats": build_stats,
            "steps": len(t_arr) - 1,
            "shape": y_arr.shape,
            "dy_shape": dy_arr.shape,
        })

    print("\n" + "-" * 140)
    print(f"{'Solver':<12}{'Problem[s]':>12}{'Init[s]':>12}{'Build[s]':>12}{'Sim[s]':>12}{'Total[s]':>12}{'Loop[s]':>12}{'MaxDiff':>18}")
    print("-" * 140)

    for item in results:
        print(f"{item['solver']:<12}{item['problem_build_s']:>12.6f}{item['solver_init_s']:>12.6f}{item['solver_build_s']:>12.6f}{item['simulate_s']:>12.6f}{item['solver_total_s']:>12.6f}{item['loop_s']:>12.6f}{item['max_abs_diff']:>18.3e}")

    fastest_total = min(results, key=lambda x: x["solver_total_s"])
    fastest_sim = min(results, key=lambda x: x["simulate_s"])

    print("\nFastest by solver total:", fastest_total["solver"], f"({fastest_total['solver_total_s']:.6f}s)")
    print("Fastest by simulate only:", fastest_sim["solver"], f"({fastest_sim['simulate_s']:.6f}s)")

    for item in results:
        if item["solver"] == "COMPILED" and item["build_stats"]:
            print("\nStructuralCompiled backend build stats")
            for key, value in item["build_stats"].items():
                print(f"  {key}: {value:.6f}s")
            break

    raise SystemExit(0)


if RUN_ALL_SOLVERS:
    benchmark_all_solvers()

problem = create_problem()


df = problem.get_init_guess_table()
print(f"init_guess_table\n{df}")

print(f"\n======================================")
print(f"Initializing Solver: {CHOSEN_SOLVER}")
print(f"======================================\n")

solver = create_solver(CHOSEN_SOLVER, problem)
build_solver_backend(CHOSEN_SOLVER, solver, problem)

# ==============================================================================
# RUN SIMULATION
# ==============================================================================
boundary_updater = cast(Any, problem)
t, y, dy, well_initialized , converged  = solver.simulate(boundary_updater=boundary_updater)

print(f"well_initialized = {well_initialized}")
print(f"converged = {converged}")

print("StructuralCompiled backend build stats")
for key, value in solver.get_backend_build_stats().items():
    print(f"  {key}: {value:.6f}s")


collector = problem.get_newton_trace_collector()
if collector:
    print(f"Newton iters : {len(collector.records)}")
    df = collector.to_dataframe()
    df.to_csv("newton_diagnostics_demo.csv", index=False)
    print("Diagnostics written to newton_diagnostics_demo.csv")

# ==============================================================================
# PROFILING REPORT
# ==============================================================================
profiler.disable()
stats = pstats.Stats(profiler).sort_stats('cumtime')
print("\n" + "="*50)
print("--- PROFILER REPORT (Top 15 slowest functions) ---")
print("="*50)
stats.print_stats(15)
print("="*50 + "\n")

if not ENABLE_PLOTS:
    print("Plotting disabled; stopping after solver/profiler report.")
    raise SystemExit(0)

# ==============================================================================
# PLOTTING
# ==============================================================================
xlim = options.simulation_time

t_end = options.simulation_time
h = options.time_step
steps: int = int(t_end / h)
tme: np.ndarray = np.linspace(0, t_end, steps)

#
v_A_0 = find_name_in_block("v_A", bus0.emt_model)
v_B_0 = find_name_in_block("v_B", bus0.emt_model)
v_C_0 = find_name_in_block("v_C", bus0.emt_model)
v_A_0_plt = y[:, problem.get_var_idx(v_A_0)]
v_B_0_plt = y[:, problem.get_var_idx(v_B_0)]
v_C_0_plt = y[:, problem.get_var_idx(v_C_0)]

v_A_1 = find_name_in_block("v_A", bus1.emt_model)
v_B_1 = find_name_in_block("v_B", bus1.emt_model)
v_C_1 = find_name_in_block("v_C", bus1.emt_model)
v_A_1_plt = y[:, problem.get_var_idx(v_A_1)]
v_B_1_plt = y[:, problem.get_var_idx(v_B_1)]
v_C_1_plt = y[:, problem.get_var_idx(v_C_1)]

bus_voltage_figure: Figure = plt.figure(figsize=(12, 8))

plt.subplot(2, 1, 1)
plt.plot(tme, v_A_0_plt[:len(tme)], label='Voltage phase A bus 0', color='blue')
plt.plot(tme, v_B_0_plt[:len(tme)], label='Voltage phase B bus 0', color='red')
plt.plot(tme, v_C_0_plt[:len(tme)], label='Voltage phase C bus 0', color='green')
plt.title("Voltage bus 0")
plt.xlabel("Time")
plt.ylabel("Voltage [p.u.]")
plt.legend(loc='upper left')
plt.grid(True)

plt.subplot(2, 1, 2)
plt.plot(tme, v_A_1_plt[:len(tme)], label='Voltage phase A bus 1', color='blue')
plt.plot(tme, v_B_1_plt[:len(tme)], label='Voltage phase B bus 1', color='red')
plt.plot(tme, v_C_1_plt[:len(tme)], label='Voltage phase C bus 1', color='green')
plt.title("Voltage bus 1")
plt.xlabel("Time")
plt.ylabel("Voltage [p.u.]")
plt.legend(loc='upper left')
plt.grid(True)

bus_voltage_figure.tight_layout()
save_plot(figure=bus_voltage_figure, file_name="bus_voltages.png")
plt.show(block=False)

# The Sauer-Pai machine names its absolute electrical angle ``theta_abs_``;
# the resolver normalizes the empty instance suffix on both rotor variables.
theta: Var = find_name_in_block("theta_abs", gen_mdl)
omega_gen: Var = find_name_in_block("omega", gen_mdl)
theta_plt: np.ndarray = y[:, problem.get_var_idx(theta)]
omega_plt: np.ndarray = y[:, problem.get_var_idx(omega_gen)]

generator_speed_figure: Figure = plt.figure(figsize=(12, 8))

plt.subplot(2, 1, 1)
plt.plot(tme, theta_plt[:len(tme)], label='Theta generator [rad]', color='blue')
plt.title("Theta generator")
plt.xlabel("Time")
plt.ylabel("Theta generator [rad]")
plt.legend(loc='upper left')
plt.grid(True)
#
plt.subplot(2, 1, 2)
plt.plot(tme, omega_plt[:len(tme)], label='Speed generator [p.u.]', color='blue')
plt.title("Omega generator")
plt.xlabel("Time")
plt.ylabel("Omega generator [p.u.]")
plt.legend(loc='upper left')
plt.grid(True)

generator_speed_figure.tight_layout()
save_plot(figure=generator_speed_figure, file_name="generator_angle_and_speed.png")
plt.show(block=False)

i_A_gen = find_name_in_block("i_A", gen_mdl)
i_B_gen = find_name_in_block("i_B", gen_mdl)
i_C_gen = find_name_in_block("i_C", gen_mdl)
i_A_gen_plt = y[:, problem.get_var_idx(i_A_gen)]
i_B_gen_plt = y[:, problem.get_var_idx(i_B_gen)]
i_C_gen_plt = y[:, problem.get_var_idx(i_C_gen)]

# i_A_load = find_name_in_block("i_A_ZIP_Load_EMT_3ph", load_mdl)
# i_B_load = find_name_in_block("i_B_ZIP_Load_EMT_3ph", load_mdl)
# i_C_load = find_name_in_block("i_C_ZIP_Load_EMT_3ph", load_mdl)
i_A_load = find_name_in_block("i_A", load_mdl)
i_B_load = find_name_in_block("i_B", load_mdl)
i_C_load = find_name_in_block("i_C", load_mdl)
i_A_load_plt = y[:, problem.get_var_idx(i_A_load)]
i_B_load_plt = y[:, problem.get_var_idx(i_B_load)]
i_C_load_plt = y[:, problem.get_var_idx(i_C_load)]

injection_current_figure: Figure = plt.figure(figsize=(12, 8))

plt.subplot(2, 2, 1)
plt.plot(tme, i_A_gen_plt[:len(tme)], label='Current phase A from generator', color='blue')
plt.plot(tme, i_B_gen_plt[:len(tme)], label='Current phase B from generator', color='red')
plt.plot(tme, i_C_gen_plt[:len(tme)], label='Current phase C from generator', color='green')
plt.title("Current generator")
plt.xlabel("Time")
plt.ylabel("Current generator")
plt.legend(loc='upper left')
plt.grid(True)

plt.subplot(2, 2, 2)
# SIGNS IN LOAD ARE FLIPPED. FOR SIGN CONVENTION CURRENTS LEAVE INJECTIONS SO IN THE CASE OF THE LOAD
# THAT MEANS THE CURRENTS ARE NEGATIVE
plt.plot(tme, -i_A_load_plt[:len(tme)], label='Current phase A from load', color='blue')
plt.plot(tme, -i_B_load_plt[:len(tme)], label='Current phase B from load', color='red')
plt.plot(tme, -i_C_load_plt[:len(tme)], label='Current phase C from load', color='green')
plt.title("Current load")
plt.xlabel("Time")
plt.ylabel("Current load")
plt.legend(loc='upper left')
plt.grid(True)

injection_current_figure.tight_layout()
save_plot(figure=injection_current_figure, file_name="generator_and_load_currents.png")
plt.show(block=False)

# P_A_load = find_name_in_block("P_A_ZIP_Load_EMT_3ph", load_mdl)
# P_B_load = find_name_in_block("P_B_ZIP_Load_EMT_3ph", load_mdl)
# P_C_load = find_name_in_block("P_C_ZIP_Load_EMT_3ph", load_mdl)
# P_A_load_plt = y[:, problem.get_var_idx(P_A_load)]
# P_B_load_plt = y[:, problem.get_var_idx(P_B_load)]
# P_C_load_plt = y[:, problem.get_var_idx(P_C_load)]
# P_tot_load = P_A_load_plt +  P_B_load_plt + P_C_load_plt
#
# Q_A_load = find_name_in_block("Q_A_ZIP_Load_EMT_3ph", load_mdl)
# Q_B_load = find_name_in_block("Q_B_ZIP_Load_EMT_3ph", load_mdl)
# Q_C_load = find_name_in_block("Q_C_ZIP_Load_EMT_3ph", load_mdl)
# Q_A_load_plt = y[:, problem.get_var_idx(Q_A_load)]
# Q_B_load_plt = y[:, problem.get_var_idx(Q_B_load)]
# Q_C_load_plt = y[:, problem.get_var_idx(Q_C_load)]
# Q_tot_load = Q_A_load_plt +  Q_B_load_plt + Q_C_load_plt
#
# plt.figure(figsize=(12, 8))
#
# plt.subplot(2, 1, 1)
# plt.plot(tme, P_A_load_plt[:len(tme)], label='Active power phase A load', color='blue')
# plt.plot(tme, P_B_load_plt[:len(tme)], label='Active power phase B load', color='red')
# plt.plot(tme, P_C_load_plt[:len(tme)], label='Active power phase C load', color='green')
# # plt.plot(tme, P_tot_load[:len(tme)], label='Active power total load', color='black')
# plt.title("Active power load")
# plt.xlabel("Time")
# plt.ylabel("power load")
# plt.legend(loc='upper left')
# plt.grid(True)
# plt.legend()
#
# plt.subplot(2, 1, 2)
# plt.plot(tme, Q_A_load_plt[:len(tme)], label='Reactive power phase A load', color='blue')
# plt.plot(tme, Q_B_load_plt[:len(tme)], label='Reactive power phase B load', color='red')
# plt.plot(tme, Q_C_load_plt[:len(tme)], label='Reactive power phase C load', color='green')
# # plt.plot(tme, Q_tot_load[:len(tme)], label='Reactive power total load', color='black')
# plt.title("Reactive power load")
# plt.xlabel("Time")
# plt.ylabel("power load")
# plt.legend(loc='upper left')
# plt.grid(True)
# plt.legend()
#
# plt.tight_layout()
# print("Generating plots...")
# plt.show()

# Pm_gen = find_name_in_block("Pm_simple_emt_type_generator_template", gen_mdl)
Qe_gen = find_name_in_block("q_e", gen_mdl)
Pe_gen = find_name_in_block("p_e", gen_mdl)
Tm_gen = find_name_in_block("Tm", gen_mdl)
Te_gen = find_name_in_block("Te", gen_mdl)
# et_gen = find_name_in_block("et_simple_emt_type_generator_template", gen_mdl)
# Pm_gen_plt = y[:, problem.get_var_idx(Pm_gen)]
Qe_gen_plt = y[:, problem.get_var_idx(Qe_gen)]
Pe_gen_plt = y[:, problem.get_var_idx(Pe_gen)]
Tm_gen_plt = y[:, problem.get_var_idx(Tm_gen)]
Te_gen_plt = y[:, problem.get_var_idx(Te_gen)]
# et_gen_plt = y[:, problem.get_var_idx(et_gen)]

generator_power_figure: Figure = plt.figure(figsize=(12, 8))

plt.subplot(2, 2, 1)
# plt.plot(tme, Pm_gen_plt[:len(tme)], label='Mechanical power Pm from generator', color='blue')
plt.plot(tme, Pe_gen_plt[:len(tme)], label='Electrical power Pe from generator', color='red')
plt.plot(tme, Qe_gen_plt[:len(tme)], label='Electrical reactive power Qe from generator', color='purple')
plt.title("power generator")
plt.xlabel("Time")
plt.ylabel("power generator")
plt.legend(loc='upper left')
plt.grid(True)

plt.subplot(2, 2, 2)
plt.plot(tme, Tm_gen_plt[:len(tme)], label='Mechanical torque Tm from generator', color='blue')
plt.plot(tme, Te_gen_plt[:len(tme)], label='Electrical torque Te from generator', color='red')
plt.title("torque generator")
plt.xlabel("Time")
plt.ylabel("torque generator")
plt.legend(loc='upper left')
plt.grid(True)

# plt.subplot(2, 2, 3)
# plt.plot(tme, et_gen_plt[:len(tme)], label='PI error at generator', color='blue')
# plt.title("et generator")
# plt.xlabel("Time")
# plt.ylabel("et generator")
# plt.legend(loc='upper left')
# plt.grid(True)
# plt.legend()

generator_power_figure.tight_layout()
save_plot(figure=generator_power_figure, file_name="generator_power_and_torque.png")
plt.show(block=False)

i_d_gen = find_name_in_block("i_d", gen_mdl)
i_q_gen = find_name_in_block("i_q", gen_mdl)
i_0_gen = find_name_in_block("i_0", gen_mdl)
i_f_gen = find_name_in_block("IRPu", gen_mdl)
v_d_gen = find_name_in_block("v_d", gen_mdl)
v_q_gen = find_name_in_block("v_q", gen_mdl)
v_0_gen = find_name_in_block("v_0", gen_mdl)
v_f_gen = find_name_in_block("Vf", gen_mdl)
i_d_gen_plt = y[:, problem.get_var_idx(i_d_gen)]
i_q_gen_plt = y[:, problem.get_var_idx(i_q_gen)]
i_0_gen_plt = y[:, problem.get_var_idx(i_0_gen)]
i_f_gen_plt = y[:, problem.get_var_idx(i_f_gen)]
v_d_gen_plt = y[:, problem.get_var_idx(v_d_gen)]
v_q_gen_plt = y[:, problem.get_var_idx(v_q_gen)]
v_0_gen_plt = y[:, problem.get_var_idx(v_0_gen)]
v_f_gen_plt = y[:, problem.get_var_idx(v_f_gen)]

generator_dq0_figure: Figure = plt.figure(figsize=(12, 8))

plt.subplot(2, 2, 1)
plt.plot(tme, i_d_gen_plt[:len(tme)], label='Current in the d axis generator', color='blue')
plt.plot(tme, i_q_gen_plt[:len(tme)], label='Current in the q axis generator', color='red')
plt.plot(tme, i_0_gen_plt[:len(tme)], label='Current in the 0 axis generator', color='green')
plt.title("currents in the dq0 axis in the generator")
plt.xlabel("Time")
plt.ylabel("dq0 currents generator")
plt.legend(loc='upper left')
plt.grid(True)

plt.subplot(2, 2, 2)
plt.plot(tme, i_f_gen_plt[:len(tme)], label='Field current in the generator', color='purple')
plt.title("Field current in the generator")
plt.xlabel("Time")
plt.ylabel("Field current")
plt.legend(loc='upper left')
plt.grid(True)

plt.subplot(2, 2, 3)
plt.plot(tme, v_d_gen_plt[:len(tme)], label='Voltage in the d axis generator', color='blue')
plt.plot(tme, v_q_gen_plt[:len(tme)], label='Voltage in the q axis generator', color='red')
plt.plot(tme, v_0_gen_plt[:len(tme)], label='Voltage in the 0 axis generator', color='green')
plt.title("Voltages in the dq0 axis in the generator")
plt.xlabel("Time")
plt.ylabel("dq0 Voltages generator")
plt.legend(loc='upper left')
plt.grid(True)

plt.subplot(2, 2, 4)
plt.plot(tme, v_f_gen_plt[:len(tme)], label='Field voltage in the generator', color='purple')
plt.title("Field voltage in the generator")
plt.xlabel("Time")
plt.ylabel("Field voltage")
plt.legend(loc='upper left')
plt.grid(True)

generator_dq0_figure.tight_layout()
save_plot(figure=generator_dq0_figure, file_name="generator_dq0_and_field_variables.png")
plt.show(block=False)



# The current pi-line template exposes terminal currents as ``if_*`` and
# ``it_*``. The former ``if_Pi_*``/``it_Pi_*`` names belonged to an older
# template and therefore could never be resolved in the current block.
i_f_A_line: Var = find_name_in_block("if_A", line0.emt_model)
i_f_B_line: Var = find_name_in_block("if_B", line0.emt_model)
i_f_C_line: Var = find_name_in_block("if_C", line0.emt_model)
i_f_A_line_plt = y[:, problem.get_var_idx(i_f_A_line)]
i_f_B_line_plt = y[:, problem.get_var_idx(i_f_B_line)]
i_f_C_line_plt = y[:, problem.get_var_idx(i_f_C_line)]

i_t_A_line: Var = find_name_in_block("it_A", line0.emt_model)
i_t_B_line: Var = find_name_in_block("it_B", line0.emt_model)
i_t_C_line: Var = find_name_in_block("it_C", line0.emt_model)
i_t_A_line_plt = y[:, problem.get_var_idx(i_t_A_line)]
i_t_B_line_plt = y[:, problem.get_var_idx(i_t_B_line)]
i_t_C_line_plt = y[:, problem.get_var_idx(i_t_C_line)]

terminal_current_figure: Figure = plt.figure(figsize=(12, 8))

plt.subplot(2, 2, 1)
plt.plot(tme, i_A_gen_plt[:len(tme)], label='Current phase A from generator', color='blue')
plt.plot(tme, i_B_gen_plt[:len(tme)], label='Current phase B from generator', color='red')
plt.plot(tme, i_C_gen_plt[:len(tme)], label='Current phase C from generator', color='green')
plt.title("Current generator")
plt.xlabel("Time")
plt.ylabel("Current generator")
plt.legend(loc='upper left')
plt.grid(True)

plt.subplot(2, 2, 2)
# SIGNS IN LOAD ARE FLIPPED. FOR SIGN CONVENTION CURRENTS LEAVE INJECTIONS SO IN THE CASE OF THE LOAD
# THAT MEANS THE CURRENTS ARE NEGATIVE
plt.plot(tme, -i_A_load_plt[:len(tme)], label='Current phase A from load', color='blue')
plt.plot(tme, -i_B_load_plt[:len(tme)], label='Current phase B from load', color='red')
plt.plot(tme, -i_C_load_plt[:len(tme)], label='Current phase C from load', color='green')
plt.title("Current load")
plt.xlabel("Time")
plt.ylabel("Current load")
plt.legend(loc='upper left')
plt.grid(True)

plt.subplot(2, 2, 3)
plt.plot(tme, i_f_A_line_plt[:len(tme)], label='Current FROM phase A from line', color='blue')
plt.plot(tme, i_f_B_line_plt[:len(tme)], label='Current FROM phase B from line', color='red')
plt.plot(tme, i_f_C_line_plt[:len(tme)], label='Current FROM phase C from line', color='green')
plt.title("Current from line")
plt.xlabel("Time")
plt.ylabel("Current from")
plt.legend(loc='upper left')
plt.grid(True)

plt.subplot(2, 2, 4)
# SIGNS IN LOAD ARE FLIPPED. FOR SIGN CONVENTION CURRENTS LEAVE INJECTIONS SO IN THE CASE OF THE LOAD
# THAT MEANS THE CURRENTS ARE NEGATIVE
plt.plot(tme, -i_t_A_line_plt[:len(tme)], label='Current TO phase A from line', color='blue')
plt.plot(tme, -i_t_B_line_plt[:len(tme)], label='Current TO phase B from line', color='red')
plt.plot(tme, -i_t_C_line_plt[:len(tme)], label='Current TO phase C from line', color='green')
plt.title("Current to line")
plt.xlabel("Time")
plt.ylabel("Current to")
plt.legend(loc='upper left')
plt.grid(True)
plt.legend()

terminal_current_figure.tight_layout()
save_plot(figure=terminal_current_figure, file_name="device_and_line_terminal_currents.png")
plt.show(block=False)

i_ser_A = find_name_in_block("i_ser_A", line0.emt_model)
i_ser_B = find_name_in_block("i_ser_B", line0.emt_model)
i_ser_C = find_name_in_block("i_ser_C", line0.emt_model)
i_ser_A_plt = y[:, problem.get_var_idx(i_ser_A)]
i_ser_B_plt = y[:, problem.get_var_idx(i_ser_B)]
i_ser_C_plt = y[:, problem.get_var_idx(i_ser_C)]

i_f_cap_A = find_name_in_block("i_cap_f_A", line0.emt_model)
i_f_cap_B = find_name_in_block("i_cap_f_B", line0.emt_model)
i_f_cap_C = find_name_in_block("i_cap_f_C", line0.emt_model)
i_f_cap_A_plt = y[:, problem.get_var_idx(i_f_cap_A)]
i_f_cap_B_plt = y[:, problem.get_var_idx(i_f_cap_B)]
i_f_cap_C_plt = y[:, problem.get_var_idx(i_f_cap_C)]

i_t_cap_A = find_name_in_block("i_cap_t_A", line0.emt_model)
i_t_cap_B = find_name_in_block("i_cap_t_B", line0.emt_model)
i_t_cap_C = find_name_in_block("i_cap_t_C", line0.emt_model)
i_t_cap_A_plt = y[:, problem.get_var_idx(i_t_cap_A)]
i_t_cap_B_plt = y[:, problem.get_var_idx(i_t_cap_B)]
i_t_cap_C_plt = y[:, problem.get_var_idx(i_t_cap_C)]

line_current_figure: Figure = plt.figure(figsize=(12, 8))

plt.subplot(2, 2, 1)
plt.plot(tme, i_ser_A_plt[:len(tme)], label='Phase A series current line', color='blue')
plt.plot(tme, i_ser_B_plt[:len(tme)], label='Phase B series current line', color='red')
plt.plot(tme, i_ser_C_plt[:len(tme)], label='Phase C series current line', color='green')
plt.title("Series current in line")
plt.xlabel("Time")
plt.ylabel("Current")
plt.legend(loc='upper left')
plt.grid(True)
plt.legend()

plt.subplot(2, 2, 3)
plt.plot(tme, i_f_cap_A_plt[:len(tme)], label='Shunt current at from line phase A', color='blue')
plt.plot(tme, i_f_cap_B_plt[:len(tme)], label='Shunt current at from line phase B', color='red')
plt.plot(tme, i_f_cap_C_plt[:len(tme)], label='Shunt current at from line phase C', color='green')
plt.title("From shunt currents in line")
plt.xlabel("Time")
plt.ylabel("Current")
plt.legend(loc='upper left')
plt.grid(True)
plt.legend()

plt.subplot(2, 2, 4)
plt.plot(tme, i_t_cap_A_plt[:len(tme)], label='Shunt current at to line phase A', color='blue')
plt.plot(tme, i_t_cap_B_plt[:len(tme)], label='Shunt current at to line phase B', color='red')
plt.plot(tme, i_t_cap_C_plt[:len(tme)], label='Shunt current at to line phase C', color='green')
plt.title("To shunt currents in line")
plt.xlabel("Time")
plt.ylabel("Current")
plt.legend(loc='upper left')
plt.grid(True)
plt.legend()

line_current_figure.tight_layout()
save_plot(figure=line_current_figure, file_name="line_series_and_shunt_currents.png")
plt.show(block=False)
