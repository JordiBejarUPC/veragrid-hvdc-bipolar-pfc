"""Plot direct-PWM bridge voltages and expose a reusable short startup case."""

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


def run_case(cap_mvar=0.0, duration_ms=1.0, time_step_us=1.0, filter_x_pu=0.32):
    from VeraGridEngine.Utils.Symbolic.symbolic import Const
    if cap_mvar < 0 or min(duration_ms, time_step_us, filter_x_pu) <= 0:
        raise ValueError("Capacitor rating must be nonnegative; duration, timestep and filter must be positive")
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
    ac_cap = gce.Load(name="AC_Bus_Cap", P=0.0, Q=-abs(cap_mvar))
    grid.add_generator(ac_slack, gen)
    grid.add_transformer2w(trafo)
    grid.add_vsc(vsc)
    grid.add_load(dc_bus, dc_load)
    if cap_mvar > 0:
        grid.add_load(ac_vsc, ac_cap)
    for bus in grid.buses:
        get_bus_emt_template(grid, bus)
    pf = gce.power_flow(grid=grid, options=PowerFlowOptions(
        solver_type=SolverType.NR, verbose=False, retry_with_other_methods=False,
        max_iter=25, tolerance=1e-5, control_q=False,
        control_taps_modules=False, control_taps_phase=False, orthogonalize_controls=False,
    ))
    if not pf.converged:
        raise RuntimeError("Power flow did not converge")
    set_emt_model(gen, get_generator_thevenin_rl_emt_template_with_ref(vf=grid.var_factory).block, grid.var_factory)
    set_emt_model(trafo, get_transformer_emt_template(vf=grid.var_factory, name=trafo.name).block.children[0], grid.var_factory)
    set_emt_model(vsc, get_switched_emt_converter(vf=grid.var_factory, name=vsc.name).block, grid.var_factory)
    set_emt_model(dc_load, get_dc_load_emt_template(vf=grid.var_factory, name="dc_load_emt_switched").block, grid.var_factory)
    if cap_mvar > 0:
        set_emt_model(ac_cap, get_shunt_c_emt_template(vf=grid.var_factory, phA=True, phB=True, phC=True).block, grid.var_factory)
    for block in vsc.emt_model.get_all_blocks():
        for variable in block.event_dict:
            if variable.name == "L_eq":
                block.event_dict[variable] = Const(filter_x_pu)
            elif variable.name == "omega_sw":
                block.event_dict[variable] = Const(2 * np.pi * 10000)
        for variable in block.mode_dict:
            if variable.name == "switching_enabled_mode":
                block.mode_dict[variable] = Const(1.0)
            elif variable.name == "omega_sw_eff":
                block.mode_dict[variable] = Const(2 * np.pi * 10000)
        for variable in block.init_eqs:
            if variable.name == "switching_blend":
                block.init_eqs[variable] = Const(1.0)
        block.procedural_logic = [entry for entry in block.procedural_logic
                                  if entry.name not in ("startup_handover", "startup_carrier_handover")]
    options = EmtOptions(time_step=time_step_us * 1e-6, simulation_time=duration_ms * 1e-3,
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
    data = {name: trajectory[:, problem.get_var_idx(find_var(name, ac_vsc.emt_model if name in ("v_A", "v_B", "v_C") else vsc.emt_model))]
            for name in ("v_conv_a", "v_conv_b", "v_conv_c", "v_ref_a", "v_ref_b", "v_ref_c",
                         "v_A", "v_B", "v_C", "v_dc", "i_d", "i_q")}
    if not np.all(np.isfinite(trajectory)) or solver.get_last_runtime_stats()["failed_substeps"]:
        raise RuntimeError("Simulation contains failed steps or nonfinite values")
    return time, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration-ms", type=float, default=1.0)
    parser.add_argument("--time-step-us", type=float, default=1.0)
    args = parser.parse_args()
    t, data = run_case(duration_ms=args.duration_ms, time_step_us=args.time_step_us)
    fig, axes = plt.subplots(3, 1, figsize=(12, 8), sharex=True)
    for phase, color in zip("abc", ("tab:blue", "tab:orange", "tab:green")):
        axes[0].plot(t * 1000, data[f"v_conv_{phase}"], color=color, label=phase.upper(), lw=0.8)
        axes[1].plot(t * 1000, data[f"v_ref_{phase}"], color=color, label=phase.upper())
        axes[2].plot(t * 1000, data[f"v_{phase.upper()}"], color=color, label=phase.upper(), lw=0.8)
    for ax, label in zip(axes, ("Bridge output", "Voltage reference", "AC terminal")):
        ax.set_ylabel(label + " (pu)")
        ax.grid(alpha=0.3)
        ax.legend(loc="upper right", ncol=3)
    axes[-1].set_xlabel("Time (ms)")
    fig.suptitle(f"Direct PWM: 10 kHz, dt={args.time_step_us:g} µs, filter X=0.32 pu")
    fig.tight_layout()
    path = Path(__file__).with_suffix(".png")
    fig.savefig(path, dpi=160)
    np.savez(path.with_suffix(".npz"), time=t, **data)
    print(f"plot={path}", flush=True)


if __name__ == "__main__":
    main()
