"""Run the switched EMT converter validation case and plot its initial states."""

from __future__ import annotations

import importlib.util
import argparse
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
TEST_FILE = ROOT / "src/tests/EMT/test_emt_system_validation.py"
OUTPUT = Path(__file__).with_name("switched_converter_initial_states.png")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration-ms", type=float, default=1.2)
    parser.add_argument("--time-step-us", type=float, default=10.0)
    parser.add_argument("--newton-max-iter", type=int, default=15)
    parser.add_argument("--trace-newton", action="store_true")
    parser.add_argument("--stop-ms", type=float)
    parser.add_argument("--handover-ms", type=float)
    parser.add_argument("--direct-pwm", action="store_true", help="Start with PWM fully applied at t=0")
    parser.add_argument("--i-kp", type=float)
    parser.add_argument("--i-ki", type=float)
    parser.add_argument("--pll-kp", type=float)
    parser.add_argument("--pll-ki", type=float)
    parser.add_argument("--vdc-kp", type=float)
    parser.add_argument("--vdc-ki", type=float)
    parser.add_argument("--q-kp", type=float)
    parser.add_argument("--q-ki", type=float)
    parser.add_argument("--switching-khz", type=float)
    parser.add_argument("--carrier-phase-deg", type=float, help="Override the initial triangle-carrier phase")
    parser.add_argument("--filter-x-pu", type=float, help="Override the switched converter series filter reactance")
    parser.add_argument("--carrier-cycle-stats", action="store_true", help="Report PWM-cycle means and ranges after handover")
    parser.add_argument("--integration", choices=("back-euler", "trapezoidal"), default="trapezoidal")
    parser.add_argument("--assert-steady-cycle", action="store_true",
                        help="Require the unswitched 0–20 ms cycle to return near its initialized state")
    parser.add_argument("--periodic-samples", type=int, default=0)
    args = parser.parse_args()
    if args.filter_x_pu is not None and args.filter_x_pu <= 0.0:
        parser.error("--filter-x-pu must be positive")
    if args.direct_pwm and (args.handover_ms is not None or args.switching_khz is None):
        parser.error("--direct-pwm requires --switching-khz and cannot use --handover-ms")
    if args.assert_steady_cycle and (args.duration_ms < 20.0 or args.handover_ms is None or args.handover_ms <= 20.0):
        parser.error("--assert-steady-cycle requires --duration-ms >= 20 and --handover-ms > 20")
    if args.duration_ms == 1.2 and args.time_step_us == 10.0:
        output = OUTPUT
    else:
        output = OUTPUT.with_name(
            f"switched_converter_{args.duration_ms:g}ms_{args.time_step_us:g}us.png"
        )
    if args.handover_ms is not None:
        output = output.with_name(f"{output.stem}_handover_{args.handover_ms:g}ms.png")
    if args.direct_pwm:
        output = output.with_name(f"{output.stem}_direct_pwm.png")
    if args.i_kp is not None or args.i_ki is not None:
        output = output.with_name(f"{output.stem}_ikp_{args.i_kp}_iki_{args.i_ki}.png")
    if args.integration != "back-euler":
        output = output.with_name(f"{output.stem}_{args.integration}.png")
    if args.pll_kp is not None or args.pll_ki is not None:
        output = output.with_name(f"{output.stem}_pllkp_{args.pll_kp}_pllki_{args.pll_ki}.png")
    if args.vdc_kp is not None or args.vdc_ki is not None:
        output = output.with_name(f"{output.stem}_vdckp_{args.vdc_kp}_vdcki_{args.vdc_ki}.png")
    if args.q_kp is not None or args.q_ki is not None:
        output = output.with_name(f"{output.stem}_qkp_{args.q_kp}_qki_{args.q_ki}.png")
    if args.switching_khz is not None:
        output = output.with_name(f"{output.stem}_fsw_{args.switching_khz:g}khz.png")
    if args.filter_x_pu is not None:
        output = output.with_name(f"{output.stem}_filterx_{args.filter_x_pu:g}pu.png")
    if args.carrier_phase_deg is not None:
        output = output.with_name(f"{output.stem}_carrier_{args.carrier_phase_deg:g}deg.png")
    spec = importlib.util.spec_from_file_location("emt_system_validation", TEST_FILE)
    assert spec and spec.loader
    case = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(case)

    original_simulate = case.JitSymbolicSolver.simulate
    original_power_flow = case.gce.power_flow
    original_options = case.get_switched_converter_emt_options
    original_template = case.get_switched_emt_converter
    original_problem = case.EmtProblemDae
    original_linspace = np.linspace
    captured = {}

    def capture_power_flow(*args, **kwargs):
        result = original_power_flow(*args, **kwargs)
        captured["power_flow"] = result
        return result

    def capture_problem(*problem_args, **problem_kwargs):
        problem = original_problem(*problem_args, **problem_kwargs)
        captured["problem"] = problem
        return problem

    def capture_simulation(solver, *simulate_args, **kwargs):
        problem = solver.problem
        solver.newton_max_iter = args.newton_max_iter
        if args.stop_ms is not None:
            solver.steps = min(solver.steps, round(args.stop_ms * 1e-3 / solver.h))
        if args.trace_newton:
            from VeraGridEngine.Utils.Symbolic.diagnostic import NewtonTraceCollector
            problem.set_newton_trace_collector(NewtonTraceCollector())
        captured["problem"] = problem
        captured["x0"] = problem.get_x0().copy()
        result = original_simulate(solver, *simulate_args, **kwargs)
        if args.stop_ms is not None:
            time, states, derivatives, well_initialized, converged = result
            result = (
                time[:solver.steps + 1], states[:solver.steps + 1],
                derivatives[:solver.steps + 1], well_initialized, converged,
            )
        captured["result"] = result
        captured["runtime_stats"] = solver.get_last_runtime_stats()
        return result

    def longer_options():
        options = original_options()
        options.simulation_time = args.duration_ms * 1e-3
        options.time_step = args.time_step_us * 1e-6
        if args.periodic_samples:
            options.initialization_method = case.EmtInitializationMethod.Auto
            options.init_periodic_samples = args.periodic_samples
        if args.integration == "trapezoidal":
            options.integration_method = case.DynamicIntegrationMethod.DaeTrapezoidal
        return options

    def configured_template(*template_args, **template_kwargs):
        template = original_template(*template_args, **template_kwargs)
        if any(value is not None for value in (args.handover_ms, args.i_kp, args.i_ki, args.pll_kp, args.pll_ki, args.vdc_kp, args.vdc_ki, args.q_kp, args.q_ki, args.switching_khz, args.filter_x_pu, args.carrier_phase_deg)):
            from VeraGridEngine.Utils.Symbolic.symbolic import Const
            for block in template.block.get_all_blocks():
                for variable in block.event_dict:
                    if variable.name == "t_enable_sw" and args.handover_ms is not None:
                        block.event_dict[variable] = Const(args.handover_ms * 1e-3)
                    elif variable.name == "i_kp" and args.i_kp is not None:
                        block.event_dict[variable] = Const(args.i_kp)
                    elif variable.name == "i_ki" and args.i_ki is not None:
                        block.event_dict[variable] = Const(args.i_ki)
                    elif variable.name == "pll_kp" and args.pll_kp is not None:
                        block.event_dict[variable] = Const(args.pll_kp)
                    elif variable.name == "pll_ki" and args.pll_ki is not None:
                        block.event_dict[variable] = Const(args.pll_ki)
                    elif variable.name == "vdc_kp" and args.vdc_kp is not None:
                        block.event_dict[variable] = Const(args.vdc_kp)
                    elif variable.name == "vdc_ki" and args.vdc_ki is not None:
                        block.event_dict[variable] = Const(args.vdc_ki)
                    elif variable.name == "q_kp" and args.q_kp is not None:
                        block.event_dict[variable] = Const(args.q_kp)
                    elif variable.name == "q_ki" and args.q_ki is not None:
                        block.event_dict[variable] = Const(args.q_ki)
                    elif variable.name == "omega_sw" and args.switching_khz is not None:
                        block.event_dict[variable] = Const(2.0 * np.pi * args.switching_khz * 1e3)
                    elif variable.name == "L_eq" and args.filter_x_pu is not None:
                        block.event_dict[variable] = Const(args.filter_x_pu)
                    elif variable.name == "carrier_phase" and args.carrier_phase_deg is not None:
                        block.event_dict[variable] = Const(np.deg2rad(args.carrier_phase_deg))
        if args.direct_pwm:
            from VeraGridEngine.Utils.Symbolic.symbolic import Const
            for block in template.block.get_all_blocks():
                for variable in block.mode_dict:
                    if variable.name == "switching_enabled_mode":
                        block.mode_dict[variable] = Const(1.0)
                    elif variable.name == "omega_sw_eff":
                        block.mode_dict[variable] = Const(2.0 * np.pi * args.switching_khz * 1e3)
                for variable in block.init_eqs:
                    if variable.name == "switching_blend":
                        block.init_eqs[variable] = Const(1.0)
                block.procedural_logic = [entry for entry in block.procedural_logic
                                          if entry.name not in ("startup_handover", "startup_carrier_handover")]
        return template

    def dense_gate_sampling(start, stop, num=50, *linspace_args, **linspace_kwargs):
        if num in (121, 1201) and start == 0.0:
            num = 12001
        return original_linspace(start, stop, num, *linspace_args, **linspace_kwargs)

    case.JitSymbolicSolver.simulate = capture_simulation
    case.gce.power_flow = capture_power_flow
    case.get_switched_converter_emt_options = longer_options
    case.get_switched_emt_converter = configured_template
    case.EmtProblemDae = capture_problem
    np.linspace = dense_gate_sampling
    try:
        try:
            case.test_switched_vsc_emt_passes_validation_and_switches_gates()
        except AssertionError:
            if "result" not in captured:
                if (args.handover_ms is None and not args.direct_pwm) or "problem" not in captured:
                    raise
                problem = captured["problem"]
                options = problem.options
                solver = case.JitSymbolicSolver(
                    problem=problem, t0=0.0, t_end=options.simulation_time,
                    h=options.time_step, method=options.integration_method,
                    pred_method=case.DynamicIntegrationMethod.OdeEuler,
                    dense_threshold=0, verbose=False,
                )
                capture_simulation(solver, boundary_updater=problem)
            print("validation assertion failed after simulation; retaining trajectory for diagnosis")
    finally:
        case.JitSymbolicSolver.simulate = original_simulate
        case.gce.power_flow = original_power_flow
        case.get_switched_converter_emt_options = original_options
        case.get_switched_emt_converter = original_template
        case.EmtProblemDae = original_problem
        np.linspace = original_linspace

    problem = captured["problem"]
    print(f"power flow converged={captured['power_flow'].converged}")
    x0 = captured["x0"]
    time, states, _, well_initialized, converged = captured["result"]
    runtime_stats = captured["runtime_stats"]
    print(f"failed substeps={int(runtime_stats['failed_substeps'])}, first failed time={runtime_stats['first_failed_time_s']:.9g} s")
    print(f"first failed times={runtime_stats['failed_substep_times_s'][:10]}")
    if args.trace_newton:
        collector = problem.get_newton_trace_collector()
        first_failure = runtime_stats["first_failed_time_s"]
        rows = [row for row in collector.residual_records if abs(row["t"] - first_failure) < 1e-12]
        if rows:
            print(f"first failure macro step={rows[0]['step']}, nominal start={rows[0]['step'] * args.time_step_us * 1e-6:.17g} s, event={first_failure:.17g} s")
            print(f"first failure residual sequence={[ (row['step'], row['newton_iter'], row['res_norm_inf']) for row in rows[:6] ]}")
            corrections = [row for row in collector.records if abs(row['t'] - first_failure) < 1e-12]
            print(f"first failure corrections={[ (row['step'], row['newton_iter'], row['dx_norm_inf']) for row in corrections[:6] ]}")
        for row in rows[-5:]:
            print(f"failure Newton iter={row['newton_iter']}, res={row['res_norm_inf']:.6g}, top={row['top'][:3]}")
    names = ("v_dc", "i_d", "i_q", "i_A", "i_B", "i_C")
    vsc = problem.grid.vsc_devices[0]
    if args.carrier_cycle_stats:
        if args.switching_khz is None:
            parser.error("--carrier-cycle-stats requires --switching-khz")
        period_s = 1.0 / (args.switching_khz * 1e3)
        start_s = 0.0 if args.direct_pwm else (args.handover_ms or 0.1) * 1e-3
        for cycle in range(int((time[-1] - start_s) / period_s)):
            cycle_start = start_s + cycle * period_s
            mask = (time >= cycle_start) & (time < cycle_start + period_s)
            if not np.any(mask):
                continue
            metrics = []
            for name in ("v_dc", "i_d", "i_q"):
                var = case._find_name_in_block(name, vsc.emt_model)
                values = states[mask, problem.get_var_idx(var)]
                metrics.append(f"{name} mean={np.mean(values):.9g} range={np.ptp(values):.9g}")
            print(f"carrier cycle {cycle} t={cycle_start*1e3:.5g} ms: " + ", ".join(metrics))

    fig, axes = plt.subplots(3, 2, figsize=(10, 8), sharex=True)
    for axis, name in zip(axes.flat, names):
        variable = case._find_name_in_block(name, vsc.emt_model)
        idx = problem.get_var_idx(variable)
        axis.plot(time * 1e3, states[:, idx], lw=1.4)
        axis.scatter([0], [x0[idx]], color="crimson", zorder=3, label="initialized state")
        axis.set_title(f"{name}: x₀ = {x0[idx]:.6g}")
        axis.set_ylabel("per unit")
        axis.grid(alpha=0.3)
        print(f"{name}: x0={x0[idx]:.9g}, first={states[0, idx]:.9g}, final={states[-1, idx]:.9g}")
        early_idx = int(np.searchsorted(time, 9e-5))
        print(f"  pre-handover t={time[early_idx]:.8g}: {states[early_idx, idx]:.9g}, delta={states[early_idx, idx]-x0[idx]:+.9g}")
    print("initial differential values:")
    for variable, value in zip(problem.get_diff_vars(), problem.get_dx0()):
        if abs(value) > 1e-6:
            print(f"  {variable.name}: {value:.9g}")
    for name in ("P", "P_f", "Q", "Q_f", "P_ref", "Q_ref", "Vdc_ref", "v_dc", "i_dc", "i_dc_conv", "P_loss", "P_loss0", "P_loss_i1", "P_loss_i2", "i_d_ref", "i_d", "i_q_ref", "i_q", "v_d", "v_q", "v_cmd_d", "v_cmd_q", "v_conv_a", "v_conv_b", "v_conv_c", "theta_pll", "switching_blend"):
        variable = case._find_name_in_block(name, vsc.emt_model)
        if variable is not None and variable.uid in problem._uid2idx_vars:
            idx = problem.get_var_idx(variable)
            print(f"initial {name}: {x0[idx]:.9g}; first step: {states[1, idx]:.9g}")
    for axis in axes[-1]:
        axis.set_xlabel("Time (ms)")
    fig.suptitle(f"Switched converter initial states | initialized={well_initialized}, converged={converged}")
    fig.tight_layout()
    fig.savefig(output, dpi=160)
    plt.close(fig)
    window_end = float(time[-1])
    window_start = max(0.0, window_end - 1.0e-3)
    zoom = (time >= window_start) & (time <= window_end)
    fig_switch, switch_axes = plt.subplots(3, 1, figsize=(11, 7), sharex=True)
    for phase, color in zip(("a", "b", "c"), ("tab:red", "tab:green", "tab:blue")):
        gate_var = case._find_name_in_block(f"gate_{phase}", vsc.emt_model)
        gate_idx = problem.get_var_idx(gate_var)
        switch_axes[0].step(time[zoom] * 1e3, states[zoom, gate_idx], where="post", label=f"gate {phase.upper()}", color=color)
    for name, label, color in (
        ("v_conv_a", "switched bridge voltage", "tab:blue"),
        ("v_ref_a_raw", "averaged reference", "tab:orange"),
        ("v_A", "AC bus voltage", "tab:green"),
    ):
        variable = case._find_name_in_block(name, vsc.emt_model)
        if variable is not None and variable.uid in problem._uid2idx_vars:
            switch_axes[1].plot(time[zoom] * 1e3, states[zoom, problem.get_var_idx(variable)], label=label, color=color, lw=1.1)
    current_var = case._find_name_in_block("i_A", vsc.emt_model)
    switch_axes[2].plot(time[zoom] * 1e3, states[zoom, problem.get_var_idx(current_var)], label="phase A current", color="tab:purple")
    for axis in switch_axes:
        axis.grid(alpha=0.3)
        axis.legend(loc="upper right")
    switch_axes[0].set_ylabel("gate state")
    switch_axes[1].set_ylabel("voltage (pu)")
    switch_axes[2].set_ylabel("current (pu)")
    switch_axes[2].set_xlabel("Time (ms)")
    fig_switch.tight_layout()
    switch_output = output.with_name(f"{output.stem}_switching.png")
    fig_switch.savefig(switch_output, dpi=180)
    plt.close(fig_switch)
    print(f"switching plot={switch_output}")
    for name in ("v_dc", "i_d", "i_q", "i_d_meas_f", "i_q_meas_f", "xi_id", "xi_iq", "xi_vdc", "xi_q", "P", "P_f", "Q_f", "i_dc", "i_dc_conv", "P_loss", "switching_blend", "i_ki_effective", "i_d_ref", "i_q_ref", "v_mag", "v_d_meas_f", "v_q_meas_f", "v_q_pll_f", "v_cmd_d", "v_cmd_q", "v_conv_d", "v_conv_q", "v_d", "v_q", "m_a_u", "m_a", "v_lim", "k_v_conv"):
        variable = case._find_name_in_block(name, vsc.emt_model)
        if variable is None or variable.uid not in problem._uid2idx_vars:
            continue
        idx = problem.get_var_idx(variable)
        windows = [(0.1, 1.0), (1.0, 5.0)]
        if args.duration_ms > 20.0:
            windows.extend([(5.0, 12.0), (12.0, 20.0), (20.0, 30.0), (30.0, args.duration_ms)])
        else:
            windows.append((5.0, args.duration_ms))
        for start_ms, end_ms in windows:
            mask = (time >= start_ms * 1e-3) & (time <= end_ms * 1e-3)
            if np.any(mask):
                values = states[mask, idx]
                print(f"{name} {start_ms:g}-{end_ms:g} ms: mean={np.mean(values):.9g}, min={np.min(values):.9g}, max={np.max(values):.9g}")
    cycle_deltas = {}
    for end_ms in (20.0, 40.0, 60.0, 80.0, 100.0):
        if end_ms > args.duration_ms:
            continue
        idx_end = int(np.argmin(np.abs(time - end_ms * 1e-3)))
        idx_start = int(np.argmin(np.abs(time - (end_ms - 20.0) * 1e-3)))
        for name in ("v_dc", "i_d", "i_q", "P_f"):
            variable = case._find_name_in_block(name, vsc.emt_model)
            idx = problem.get_var_idx(variable)
            delta = float(states[idx_end, idx] - states[idx_start, idx])
            cycle_deltas[(end_ms, name)] = delta
            print(f"cycle delta {name} {end_ms-20:g}-{end_ms:g} ms: {delta:+.9g}")
    if args.assert_steady_cycle:
        tolerances = {"v_dc": 1e-6, "i_d": 1e-5, "i_q": 1e-5, "P_f": 1e-5}
        for name, tolerance in tolerances.items():
            delta = cycle_deltas[(20.0, name)]
            assert abs(delta) < tolerance, f"{name} cycle delta {delta:+.9g} exceeds {tolerance:g}"
        print("steady-cycle check passed (0–20 ms, switching disabled)")
    print(f"samples={len(time)}, finite={np.isfinite(states).all()}, plot={output}")


if __name__ == "__main__":
    main()
