"""Run short native EMT simulations for the generator and legacy GFM power edits."""
from pathlib import Path
import sys
import traceback
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import VeraGridEngine.api as gce
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.EMT.solvers.jit_symbolic_solver import JitSymbolicSolver
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowDriver
from VeraGridEngine.Templates.Emt.synchronous_machines.generator_emt_type_template import get_simple_generator_emt_template, get_generator_emt_type_template
from VeraGridEngine.Templates.Emt.converters.emt_gfm_converter import build_emt_gfm_aggregated_model
from VeraGridEngine.Templates.Emt.line.pi_line_emt_template import get_pi_line_emt_template
from VeraGridEngine.Templates.Emt.load_characteristics.load_RLC_emt_template import get_shunt_r_emt_template
from VeraGridEngine.Templates.Emt.buses.bus_emt_template import get_bus_emt_template
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from VeraGridEngine.enumerations import DynamicIntegrationMethod, EmtInitializationMethod, EmtSolverTypes

CASES = (("simple", get_simple_generator_emt_template, "Pe", "Qe"),
         ("9-winding", get_generator_emt_type_template, "Pe", "Qe"),
         ("older GFM", build_emt_gfm_aggregated_model, "P", "Q"))


def run_case(label, factory, p_name, q_name):
    grid = gce.MultiCircuit(name=label, Sbase=100.0, fbase=50.0)
    source = gce.Bus(name="Source", Vnom=230.0, is_slack=True)
    demand = gce.Bus(name="Demand", Vnom=230.0)
    grid.add_bus(source)
    grid.add_bus(demand)
    line = gce.Line(name="Line", bus_from=source, bus_to=demand, rate=200.0, r=0.01, x=0.1)
    generator = gce.Generator(name="Source", vset=1.02, Snom=200.0, r1=0.01, x1=0.25,
                              r0=0.04, x0=0.6, r2=0.01, x2=0.25)
    load = gce.Load(name="Load", P=30.0, P1=10.0, P2=10.0, P3=10.0)
    grid.add_line(line)
    grid.add_generator(source, generator)
    grid.add_load(demand, load)
    for bus in grid.buses:
        get_bus_emt_template(grid, bus)
    template = factory(grid.var_factory)
    model = template.block if hasattr(template, "block") else template
    if label in {"simple", "9-winding"}:
        # Standalone machine ports require a governor and exciter. Hold their
        # inputs at nominal values for this isolated electrical startup check.
        torque, field = model.in_vars[3:5]
        model.in_vars = model.in_vars[:3]
        model.event_dict[torque] = grid.var_factory.add_const(0.3)
        model.event_dict[field] = grid.var_factory.add_const(1.0)
    set_emt_model(generator, model, grid.var_factory)
    set_emt_model(line, get_pi_line_emt_template(grid.var_factory, phN=False, phA=True, phB=True, phC=True).block, grid.var_factory)
    set_emt_model(load, get_shunt_r_emt_template(grid.var_factory, phA=True, phB=True, phC=True).block, grid.var_factory)
    pf = PowerFlowDriver(grid, gce.PowerFlowOptions(tolerance=1e-10, max_iter=50, control_q=False,
                                                    retry_with_other_methods=False, solver_type=gce.SolverType.NR))
    pf.run()
    assert bool(pf.results.converged), "power flow failed"
    h = 5e-6
    options = EmtOptions(time_step=h, simulation_time=1e-3, tolerance=1e-7,
                         solver_type=EmtSolverTypes.Symbolic,
                         integration_method=DynamicIntegrationMethod.DaeTrapezoidal,
                         initialization_method=EmtInitializationMethod.Explicit)
    problem = EmtProblemDae(grid=grid, options=options, pf_results=pf.results)
    solver = JitSymbolicSolver(problem=problem, t0=0.0, t_end=1e-3, h=h,
                               method=DynamicIntegrationMethod.DaeTrapezoidal,
                               pred_method=DynamicIntegrationMethod.OdeEuler,
                               dense_threshold=0, verbose=False)
    t, y, _, initialized, converged = solver.simulate(boundary_updater=problem)
    variables = {var.name: var for child in model.get_all_blocks()
                 for var in child.state_vars + child.algebraic_vars}
    p = y[:, problem.get_var_idx(variables[p_name])]
    q = y[:, problem.get_var_idx(variables[q_name])]
    pf_p = float(np.real(pf.results.Sbus[0]) / grid.Sbase)
    print(f"{label}: init={initialized}, converged={converged}, n={len(t)}, dt={h}, "
          f"P={p[0]:.6g}->{p[-1]:.6g}, Q={q[0]:.6g}->{q[-1]:.6g}, PF P={pf_p:.6g}", flush=True)
    assert initialized and converged and np.all(np.isfinite(y))
    assert abs(p[0] - pf_p) < 0.02


if __name__ == "__main__":
    for case in CASES:
        try:
            run_case(*case)
        except Exception as exc:
            print(f"{case[0]}: FAILED {type(exc).__name__}: {exc}", flush=True)
            traceback.print_exc()
