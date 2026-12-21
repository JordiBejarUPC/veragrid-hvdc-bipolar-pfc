"""Diagnostic VSC run with PWM active from t=0 and no averaged handover.

This uses the existing explicit power-flow seed. It is not a PWM-periodic
initialization; the repository's Fourier initializer supports smooth autonomous
models and does not model carrier events.
"""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
TEST_FILE = ROOT / "src/tests/EMT/test_emt_system_validation.py"


class CapturedSimulation(Exception):
    """Stop the test case after recording its solver result."""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration-ms", type=float, default=12.0)
    parser.add_argument("--time-step-us", type=float, default=10.0)
    parser.add_argument("--initialization", choices=("explicit", "auto"), default="explicit")
    parser.add_argument("--initialization-only", action="store_true")
    args = parser.parse_args()

    spec = importlib.util.spec_from_file_location("emt_system_validation_no_handover", TEST_FILE)
    assert spec and spec.loader
    case = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(case)

    from VeraGridEngine.Utils.Symbolic.symbolic import Const

    original_template = case.get_switched_emt_converter
    original_options = case.get_switched_converter_emt_options
    original_simulate = case.JitSymbolicSolver.simulate
    original_problem = case.EmtProblemDae
    captured = {}

    def direct_pwm_template(*args_, **kwargs):
        template = original_template(*args_, **kwargs)
        root = template.block
        for var in list(root.event_dict):
            if var.name == "t_enable_sw":
                root.event_dict[var] = Const(0.0)
        for var in list(root.mode_dict):
            if var.name == "switching_enabled_mode":
                root.mode_dict[var] = Const(1.0)
            elif var.name == "omega_sw_eff":
                root.mode_dict[var] = Const(2.0 * np.pi * 1000.0)
        for var in list(root.init_eqs):
            if var.name == "switching_blend":
                root.init_eqs[var] = Const(1.0)
        root.procedural_logic = [
            entry for entry in root.procedural_logic
            if entry.name not in ("startup_handover", "startup_carrier_handover")
        ]
        return template

    def direct_pwm_options():
        options = original_options()
        options.simulation_time = args.duration_ms * 1e-3
        options.time_step = args.time_step_us * 1e-6
        if args.initialization == "auto":
            options.initialization_method = case.EmtInitializationMethod.Auto
        return options

    def capture_problem(*args_, **kwargs):
        problem = original_problem(*args_, **kwargs)
        captured["problem"] = problem
        return problem

    def capture_simulation(solver, *args_, **kwargs):
        captured["problem"] = solver.problem
        if args.initialization_only:
            raise CapturedSimulation
        captured["result"] = original_simulate(solver, *args_, **kwargs)
        captured["stats"] = solver.get_last_runtime_stats()
        raise CapturedSimulation

    case.get_switched_emt_converter = direct_pwm_template
    case.get_switched_converter_emt_options = direct_pwm_options
    case.EmtProblemDae = capture_problem
    case.JitSymbolicSolver.simulate = capture_simulation
    try:
        try:
            case.test_switched_vsc_emt_passes_validation_and_switches_gates()
        except CapturedSimulation:
            pass
        except AssertionError:
            if args.initialization != "auto" or "problem" not in captured:
                raise
            problem = captured["problem"]
            if args.initialization_only:
                report = problem.initialization_report
                print(f"initialization: requested={report.method_requested}, used={report.method_used}, status={report.status}, message={report.message}")
                return
            options = problem.options
            solver = case.JitSymbolicSolver(
                problem=problem, t0=0.0, t_end=options.simulation_time,
                h=options.time_step, method=options.integration_method,
                pred_method=case.DynamicIntegrationMethod.OdeEuler,
                dense_threshold=0, verbose=False,
            )
            captured["result"] = original_simulate(solver, boundary_updater=problem)
            captured["stats"] = solver.get_last_runtime_stats()
    finally:
        case.get_switched_emt_converter = original_template
        case.get_switched_converter_emt_options = original_options
        case.EmtProblemDae = original_problem
        case.JitSymbolicSolver.simulate = original_simulate

    problem = captured["problem"]
    time, trajectory, _, initialized, converged = captured["result"]
    stats = captured["stats"]
    report = problem.initialization_report
    print(
        f"initialization: requested={report.method_requested}, "
        f"used={report.method_used}, status={report.status}, message={report.message}"
    )
    print(f"initialized={initialized}, converged={converged}, samples={len(time)}")
    print(f"failed_substeps={int(stats['failed_substeps'])}, first_failed_time_s={stats['first_failed_time_s']}")
    print(f"first_failed_times_s={stats['failed_substep_times_s'][:10]}")

    vsc = problem.grid.vsc_devices[0]
    names = ("v_dc", "i_d", "i_q", "P_f")
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharex=True)
    for axis, name in zip(axes.flat, names):
        var = case._find_name_in_block(name, vsc.emt_model)
        values = trajectory[:, problem.get_var_idx(var)]
        axis.plot(time * 1e3, values, lw=1.0)
        axis.set_title(name)
        axis.set_ylabel("per unit")
        axis.grid(alpha=0.3)
        print(f"{name}: initial={values[0]:.9g}, final={values[-1]:.9g}, min={values.min():.9g}, max={values.max():.9g}")
    for axis in axes[-1]:
        axis.set_xlabel("Time (ms)")
    fig.suptitle(f"Switched VSC, PWM from t=0, {args.initialization} initialization")
    fig.tight_layout()
    output = Path(__file__).with_name(f"switched_converter_no_handover_{args.initialization}.png")
    fig.savefig(output, dpi=160)
    plt.close(fig)
    print(f"finite={np.isfinite(trajectory).all()}, plot={output}")


if __name__ == "__main__":
    main()
