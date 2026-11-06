"""Short, reusable PWM startup experiments using the validation network."""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def build_case(filter_x: float = 0.32, frequency: float = 10000.0, phase: float = 0.0):
    spec = importlib.util.spec_from_file_location("startup_case", ROOT / "src/tests/EMT/test_emt_system_validation.py")
    case = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(case)
    from VeraGridEngine.Utils.Symbolic.symbolic import Const

    original_template = case.get_switched_emt_converter

    def configured_template(*args, **kwargs):
        template = original_template(*args, **kwargs)
        for block in template.block.get_all_blocks():
            for var in block.event_dict:
                if var.name == "L_eq":
                    block.event_dict[var] = Const(filter_x)
                elif var.name == "omega_sw":
                    block.event_dict[var] = Const(2 * np.pi * frequency)
                elif var.name == "carrier_phase":
                    block.event_dict[var] = Const(phase)
            for var in block.mode_dict:
                if var.name == "switching_enabled_mode":
                    block.mode_dict[var] = Const(1.0)
                elif var.name == "omega_sw_eff":
                    block.mode_dict[var] = Const(2 * np.pi * frequency)
            for var in block.init_eqs:
                if var.name == "switching_blend":
                    block.init_eqs[var] = Const(1.0)
            block.procedural_logic = [entry for entry in block.procedural_logic
                                      if entry.name not in ("startup_handover", "startup_carrier_handover")]
        return template

    case.get_switched_emt_converter = configured_template
    started = time.perf_counter()
    problem = case._build_switched_vsc_validation_problem()
    print(f"problem construction {time.perf_counter() - started:.2f}s", flush=True)
    return case, problem


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration-ms", type=float, default=0.5)
    parser.add_argument("--step-us", type=float, default=1.0)
    parser.add_argument("--filter-x", type=float, default=0.32)
    parser.add_argument("--phases", type=float, nargs="+", default=[0.0, -90.0])
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--method", choices=["be", "trap"], default="be")
    parser.add_argument("--tag", default="")
    args = parser.parse_args()
    case, problem = build_case(filter_x=args.filter_x, phase=np.deg2rad(args.phases[0]))
    solver = case.JitSymbolicSolver(
        problem=problem, t0=0.0, t_end=args.duration_ms * 1e-3, h=args.step_us * 1e-6,
        method=(case.DynamicIntegrationMethod.DaeBackEuler if args.method == "be"
                else case.DynamicIntegrationMethod.DaeTrapezoidal),
        pred_method=case.DynamicIntegrationMethod.OdeEuler, dense_threshold=0, verbose=False,
    )
    x0, dx0 = problem.get_x0().copy(), problem.get_dx0().copy()
    vsc = problem.grid.vsc_devices[0]
    names = ("i_d", "i_q", "v_dc", "v_q_meas_f", "v_q_pll_f", "i_q_meas_f", "v_cmd_q", "v_conv_q", "theta_pll")
    indices = {name: problem.get_var_idx(case._find_name_in_block(name, vsc.emt_model)) for name in names}
    for phase in args.phases:
        for variable in problem.get_variable_parameters():
            if variable.name == "carrier_phase":
                problem._set_runtime_parameter_value_by_uid(variable.uid, float(np.deg2rad(phase)))
        started = time.perf_counter()
        if args.profile:
            import cProfile
            profiler = cProfile.Profile()
            profiler.enable()
        t, y, dy, initialized, converged = solver.simulate(x0=x0, dx0=dx0, boundary_updater=problem)
        if args.profile:
            profiler.disable()
            profiler.dump_stats(f"/tmp/pwm_startup_{phase:g}.prof")
        print(f"phase={phase:g}, elapsed={time.perf_counter()-started:.2f}s, converged={converged}, stats={solver.get_last_runtime_stats()}", flush=True)
        for k in range(round(args.duration_ms * 10)):
            mask = (t >= k * 1e-4 - 1e-12) & (t < (k + 1) * 1e-4 - 1e-12)
            print(f"cycle {k}: " + ", ".join(f"{name}={np.mean(y[mask, indices[name]]):+.9g}" for name in names[:6]), flush=True)
        suffix = ("_trap" if args.method == "trap" else "") + ("_" + args.tag if args.tag else "")
        output = Path(__file__).with_name(f"startup_phase_{phase:g}_{args.duration_ms:g}ms_{args.step_us:g}us_x{args.filter_x:g}{suffix}.npz")
        np.savez(output, t=t, y=y, dy=dy, names=np.asarray(names), indices=np.asarray(list(indices.values())), x0=x0,
                 all_names=np.asarray([var.name for var in problem.get_state_vars()+problem.get_algebraic_vars()]),
                 all_uids=np.asarray([var.uid for var in problem.get_state_vars()+problem.get_algebraic_vars()]))
        print(output, flush=True)


if __name__ == "__main__":
    main()
