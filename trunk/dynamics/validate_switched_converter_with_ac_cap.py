"""Compare hard-switched VSC startup with an explicit AC bus shunt capacitor."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import VeraGridEngine.api as gce
from VeraGridEngine.enumerations import ConverterControlType, SolverType
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.EMT.solvers.jit_symbolic_solver import JitSymbolicSolver
from VeraGridEngine.Templates.Emt.load_characteristics.load_RLC_emt_template import get_shunt_c_emt_template
from VeraGridEngine.Templates.Emt.synchronous_machines.thevenin_equivalent_emt_generator_template import get_generator_thevenin_rl_emt_template_with_ref
from VeraGridEngine.Templates.Emt.transformers.transformer_emt_template import get_transformer_emt_template
from VeraGridEngine.Templates.Emt.converters.converter_switched_emt_template import get_switched_emt_converter
from VeraGridEngine.Templates.Emt.dc_line.dc_load_emt_template import get_dc_load_emt_template
from VeraGridEngine.Templates.Emt.buses.bus_emt_template import get_bus_emt_template
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from VeraGridEngine.enumerations import DynamicIntegrationMethod, EmtSolverTypes, EmtInitializationMethod
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions


def find_var(name, block):
    for child in block.get_all_blocks():
        for var in child.get_all_vars():
            if var.name == name:
                return var
    raise KeyError(name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cap-mvar", type=float, default=5.0)
    parser.add_argument("--duration-ms", type=float, default=40.0)
    args = parser.parse_args()
    grid = gce.MultiCircuit(Sbase=100.0, fbase=50.0)
    ac_slack = gce.Bus(name="Bus1_AC", Vnom=230.0, is_slack=True)
    ac_vsc = gce.Bus(name="Bus2_AC", Vnom=230.0)
    dc_bus = gce.Bus(name="Bus3_DC", Vnom=320.0, is_dc=True)
    for bus in (ac_slack, ac_vsc, dc_bus):
        grid.add_bus(bus)
    gen = gce.Generator(name="Generator", vset=1.0, Snom=100.0, freq=50.0, r1=0.001, x1=0.4)
    trafo = gce.Transformer2W(name="Transformer", bus_from=ac_slack, bus_to=ac_vsc,
                                rate=100.0, r=0.01, x=0.1, tap_module=1.0, tap_phase=0.0)
    vsc = gce.VSC(name="VSC", bus_from=dc_bus, bus_to=ac_vsc, rate=100.0,
                  control1=ConverterControlType.Qac, control2=ConverterControlType.Vm_dc,
                  control1_val=0.0, control2_val=1.0)
    dc_load = gce.Load(name="DC_Load", P=30.0, Q=0.0)
    ac_cap = gce.Load(name="AC_Bus_Cap", P=0.0, Q=-abs(args.cap_mvar))
    grid.add_generator(ac_slack, gen)
    grid.add_transformer2w(trafo)
    grid.add_vsc(vsc)
    grid.add_load(dc_bus, dc_load)
    grid.add_load(ac_vsc, ac_cap)
    for bus in grid.buses:
        get_bus_emt_template(grid, bus)
    pf = gce.power_flow(grid=grid, options=PowerFlowOptions(
        solver_type=SolverType.NR, verbose=False, retry_with_other_methods=False,
        max_iter=25, tolerance=1e-5, control_q=False,
        control_taps_modules=False, control_taps_phase=False, orthogonalize_controls=False,
    ))
    set_emt_model(gen, get_generator_thevenin_rl_emt_template_with_ref(vf=grid.var_factory).block, grid.var_factory)
    set_emt_model(trafo, get_transformer_emt_template(vf=grid.var_factory, name=trafo.name).block.children[0], grid.var_factory)
    set_emt_model(vsc, get_switched_emt_converter(vf=grid.var_factory, name=vsc.name).block, grid.var_factory)
    set_emt_model(dc_load, get_dc_load_emt_template(vf=grid.var_factory, name="dc_load_emt_switched").block, grid.var_factory)
    set_emt_model(ac_cap, get_shunt_c_emt_template(vf=grid.var_factory, phA=True, phB=True, phC=True).block, grid.var_factory)
    options = EmtOptions(time_step=1e-5, simulation_time=args.duration_ms * 1e-3,
                         tolerance=1e-6, solver_type=EmtSolverTypes.Symbolic,
                         initialization_method=EmtInitializationMethod.Explicit,
                         integration_method=DynamicIntegrationMethod.DaeBackEuler, verbose=0)
    problem = EmtProblemDae(grid=grid, options=options, pf_results=pf, pf_results_3ph=None)
    solver = JitSymbolicSolver(problem=problem, t0=0.0, t_end=options.simulation_time,
                               h=options.time_step, method=options.integration_method,
                               pred_method=DynamicIntegrationMethod.OdeEuler,
                               dense_threshold=0, verbose=False)
    time, trajectory, _, initialized, converged = solver.simulate(boundary_updater=problem)
    print(f"power_flow_converged={pf.converged}, initialized={initialized}, converged={converged}")
    print(f"failed_substeps={solver.get_last_runtime_stats()['failed_substeps']}")
    fig, axes = plt.subplots(3, 1, figsize=(10, 7), sharex=True)
    for axis, name in zip(axes, ("v_dc", "i_d", "i_q")):
        idx = problem.get_var_idx(find_var(name, vsc.emt_model))
        values = trajectory[:, idx]
        axis.plot(time * 1e3, values)
        axis.set_ylabel(f"{name} (pu)")
        axis.grid(alpha=0.3)
        print(f"{name}: initial={values[0]:.9g}, final={values[-1]:.9g}, min={values.min():.9g}, max={values.max():.9g}")
        for end_ms in (20.0, 40.0, 60.0, 80.0, 100.0):
            if end_ms <= args.duration_ms:
                end = int(np.argmin(np.abs(time - end_ms * 1e-3)))
                start = int(np.argmin(np.abs(time - (end_ms - 20.0) * 1e-3)))
                print(f"cycle_delta_{name}_{end_ms:g}ms={values[end]-values[start]:+.9g}")
    axes[-1].set_xlabel("Time (ms)")
    fig.tight_layout()
    output = Path(__file__).with_name(f"switched_converter_ac_cap_{args.cap_mvar:g}mvar_{args.duration_ms:g}ms.png")
    fig.savefig(output, dpi=160)
    print(f"plot={output}")


if __name__ == "__main__":
    main()
