"""Compare ordinary PF, phasor correction, and equivalent-line PF on the GFM island.

This prototype supports balanced AC buses, RL and Bergeron lines, constant
admittance loads, and prescribed VSC AC voltages. It reads the grid topology;
it does not use the island-specific nodal equations or any test fixture.
Both trajectories use Explicit initialization, identical steps, and no events.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import plot_gfm_vsc_island as example


def bergeron_y(runtime, frequency):
    """Return the two-port admittance implied by the actual delay recurrence."""
    n = runtime.m
    eye = np.eye(n)
    plus = (eye + runtime.H_red) / 2.0
    minus = (eye - runtime.H_red) / 2.0
    delay = np.exp(-2j * np.pi * frequency * runtime.n_delay * runtime.h)
    g = runtime.Gc_red
    left = np.block([[eye + delay * minus, delay * plus],
                     [delay * plus, eye + delay * minus]])
    right = np.block([[g - delay * minus @ g, -delay * plus @ g],
                      [-delay * plus @ g, g - delay * minus @ g]])
    yabc = np.linalg.solve(left, right)
    if runtime.active_ph != ["A", "B", "C"]:
        raise ValueError("Prototype requires ABC Bergeron lines without neutral")
    phase = np.exp(-2j * np.pi * np.arange(3) / 3.0)
    return np.array([[np.vdot(phase, yabc[i:i+3, j:j+3] @ phase) / 3.0
                      for j in (0, 3)] for i in (0, 3)])


def align_phasors(grid, pf, h):
    """Newton-correct all free AC voltages together using EMT line stamps."""
    result = copy.deepcopy(pf)
    ac = [bus for bus in grid.buses if not bus.is_dc]
    index = {bus: k for k, bus in enumerate(ac)}
    ybus = np.zeros((len(ac), len(ac)), complex)
    stamps = []
    for line in grid.lines:
        if line.bus_from not in index or line.bus_to not in index:
            raise ValueError("Prototype only supports AC line branches")
        if "bergeron" in str(line.emt_model.name).lower():
            runtime = example.BergeronHistoryRuntime(
                line=line, line_block=line.emt_model, h=h,
                sbase=grid.Sbase, fbase=grid.fBase,
            )
            stamp = bergeron_y(runtime, grid.fBase)
        else:
            if abs(line.B) > 1e-12:
                raise ValueError("Prototype RL stamp requires zero shunt capacitance")
            admittance = 1.0 / (line.R + 1j * line.X)
            stamp = admittance * np.array([[1, -1], [-1, 1]])
        ends = [index[line.bus_from], index[line.bus_to]]
        ybus[np.ix_(ends, ends)] += stamp
        stamps.append((line, ends, stamp))
    for load in grid.loads:
        if load.bus not in index:
            continue
        if any(abs(value) > 1e-12 for value in (load.P, load.Q, load.Ir, load.Ii)):
            raise ValueError("Prototype supports constant-admittance loads only")
        ybus[index[load.bus], index[load.bus]] += (load.G - 1j * load.B) / grid.Sbase
    fixed = {index[vsc.bus_to] for vsc in grid.vsc_devices if vsc.bus_to in index}
    if not fixed:
        raise ValueError("Prototype needs a VSC AC voltage boundary")
    free = [k for k in range(len(ac)) if k not in fixed]
    voltage = np.array([pf.voltage[grid.buses.index(bus)] for bus in ac])
    original_voltage = voltage.copy()
    residual = lambda v: ybus[free, :] @ v
    residual_before = float(np.max(np.abs(residual(voltage))))
    jacobian = ybus[np.ix_(free, free)]
    iterations = 0
    while np.max(np.abs(residual(voltage))) > 1e-11 and iterations < 10:
        voltage[free] += np.linalg.solve(jacobian, -residual(voltage))
        iterations += 1
    residual_after = float(np.max(np.abs(residual(voltage))))
    if residual_after > 1e-11:
        raise RuntimeError(f"Phasor Newton did not converge: {residual_after}")
    # Verify that a nearby imperfect PF guess reaches the same solution.
    perturbed = original_voltage.copy()
    perturbed[free] *= 1.005 * np.exp(0.005j)
    perturbed[free] += np.linalg.solve(jacobian, -residual(perturbed))
    np.testing.assert_allclose(perturbed, voltage, atol=1e-11, rtol=0)
    for bus, k in index.items():
        result.voltage[grid.buses.index(bus)] = voltage[k]
    for line, ends, stamp in stamps:
        terminal_voltage = voltage[ends]
        currents = stamp @ terminal_voltage
        branch = grid.lines.index(line)
        result.Sf[branch] = terminal_voltage[0] * np.conj(currents[0]) * grid.Sbase
        result.St[branch] = terminal_voltage[1] * np.conj(currents[1]) * grid.Sbase
    # Source current is the total network demand at each prescribed bus.
    source_current = ybus @ voltage
    for k, vsc in enumerate(grid.vsc_devices):
        bus = index[vsc.bus_to]
        export = voltage[bus] * np.conj(source_current[bus]) * grid.Sbase
        result.St_vsc[k] = -export
        result.Pfp_vsc[k] = export.real
        result.Pfn_vsc[k] = 0.0
    return result, {
        "newton_iterations": iterations,
        "phasor_kcl_before_pu": residual_before,
        "phasor_kcl_after_pu": residual_after,
        "maximum_voltage_correction_pu": float(np.max(np.abs(voltage-original_voltage))),
        "perturbed_seed_solution_error_pu": float(np.max(np.abs(perturbed-voltage))),
    }


def second_power_flow(grid, original, h):
    """Match positive-sequence terminal Y with a temporary ordinary pi line."""
    corrected, _ = align_phasors(grid, original, h)
    saved = []
    guesses = [(bus, bus.Vm0, bus.Va0) for bus in grid.buses]
    equivalents = []
    try:
        for bus, voltage in zip(grid.buses, original.voltage):
            bus.Vm0, bus.Va0 = float(abs(voltage)), float(np.angle(voltage))
        for line in grid.lines:
            if "bergeron" not in str(line.emt_model.name).lower():
                continue
            runtime = example.BergeronHistoryRuntime(
                line=line, line_block=line.emt_model, h=h,
                sbase=grid.Sbase, fbase=grid.fBase)
            y = bergeron_y(runtime, grid.fBase)
            series = -(y[0, 1] + y[1, 0]) / 2
            z = 1 / series
            shunt = y[0, 0] + y[1, 1] - 2 * series
            reconstructed = np.array([[series + 0.5j*shunt.imag, -series],
                                      [-series, series + 0.5j*shunt.imag]])
            saved.append((line, line.R, line.X, line.B))
            line.R, line.X, line.B = float(z.real), float(z.imag), float(shunt.imag)
            equivalents.append(dict(R=line.R, X=line.X, B=line.B,
                omitted_shunt_G=float(shunt.real),
                maximum_Y_error=float(np.max(abs(y-reconstructed)))))
        result = example.gce.power_flow(grid=grid, options=example.PowerFlowOptions(
            solver_type=example.SolverType.NR, tolerance=1e-11, max_iter=50,
            use_stored_guess=True, verbose=False, retry_with_other_methods=True))
        if not result.converged:
            raise RuntimeError("Equivalent-line power flow failed")
    finally:
        for line, r, x, b in saved:
            line.R, line.X, line.B = r, x, b
        for bus, vm, va in guesses:
            bus.Vm0, bus.Va0 = vm, va
    return result, dict(equivalent_lines=equivalents,
        voltage_difference_from_phasor_newton_pu=float(np.max(abs(result.voltage-corrected.voltage))),
        export_difference_from_phasor_newton_pu=float(abs(result.St_vsc[0]-corrected.St_vsc[0])/grid.Sbase))


def run_case(aligned, h, duration, integration_method=None):
    grid, vsc, *_ = example._build_dc_fed_gfm_island()
    if aligned == "symmetric":
        # Diagnostic change of physical model: cyclic averaging removes phase asymmetry.
        for line in grid.lines:
            if "bergeron" in str(line.emt_model.name).lower():
                for name in ("_z_nabc", "_y_nabc"):
                    matrix = getattr(line.template, name)
                    if matrix.shape != (3, 3):
                        raise ValueError("Symmetry diagnostic requires ABC matrices")
                    setattr(line.template, name, sum(
                        np.roll(np.roll(matrix, k, 0), k, 1) for k in range(3)) / 3)
    pf = example.gce.power_flow(grid=grid, options=example.PowerFlowOptions(
        solver_type=example.SolverType.NR, tolerance=1e-9, max_iter=50,
        verbose=False, retry_with_other_methods=True,
    ))
    if not pf.converged:
        raise RuntimeError("Ordinary power flow failed")
    original_export = float(-pf.St_vsc[0].real / grid.Sbase)
    report = {}
    if aligned == "newton":
        pf, report = align_phasors(grid, pf, h)
    elif aligned in ("second_pf", "symmetric"):
        pf, report = second_power_flow(grid, pf, h)
    options = example.EmtOptions(
        time_step=h, simulation_time=duration, tolerance=1e-8,
        solver_type=example.EmtSolverTypes.Symbolic,
        initialization_method=example.EmtInitializationMethod.Explicit,
        integration_method=(integration_method or example.DynamicIntegrationMethod.DaeBackEuler), verbose=0,
    )
    problem = example.EmtProblemDae(grid=grid, options=options, pf_results=pf, pf_results_3ph=None)
    solver = example.JitSymbolicSolver(
        problem=problem, t0=0.0, t_end=duration, h=h,
        method=options.integration_method,
        pred_method=example.DynamicIntegrationMethod.OdeEuler,
        dense_threshold=0, verbose=False,
    )
    t, y, dy, *_ = solver.simulate(boundary_updater=problem)
    if not np.all(np.isfinite(y)) or not np.all(np.isfinite(dy)):
        raise RuntimeError("Non-finite trajectory")
    traces = {name: y[:, problem.get_var_idx(example._find_name_in_block(name, vsc.emt_model))]
              for name in ("Pe", "Qe", "omega", "Epk", "i_A", "i_B", "i_C")}
    cycle = int(round(1.0 / grid.fBase / h))
    times = t[-cycle:]
    fit = np.column_stack((np.ones(cycle), times-times.mean(),
                          np.sin(2*np.pi*50*times), np.cos(2*np.pi*50*times)))
    currents = np.column_stack([traces[name][-cycle:] for name in ("i_A", "i_B", "i_C")])
    coeff = np.linalg.lstsq(fit, currents, rcond=None)[0]
    phasors = (coeff[2] + 1j*coeff[3]) / np.sqrt(2)
    phase = np.exp(-2j*np.pi*np.arange(3)/3)
    positive = np.vdot(phase, phasors)/3
    negative = np.vdot(phase.conj(), phasors)/3
    report["current_negative_to_positive_ratio"] = float(abs(negative/positive))
    fit100 = np.column_stack((np.ones(cycle), times-times.mean(),
                             np.sin(2*np.pi*100*times), np.cos(2*np.pi*100*times)))
    for name in ("Pe", "Qe"):
        c = np.linalg.lstsq(fit100, traces[name][-cycle:], rcond=None)[0]
        report[name + "_100hz_peak_amplitude_pu"] = float(np.hypot(c[2], c[3]))
    report.update({
        "step_s": h, "original_pf_export_pu": original_export,
        "seed_export_pu": float(-pf.St_vsc[0].real / grid.Sbase),
        "initial_pe_pu": float(traces["Pe"][0]),
        "last_cycle_mean_pe_pu": float(np.mean(traces["Pe"][-cycle:])),
        "initial_to_last_cycle_pe_offset_pu": float(abs(traces["Pe"][0] - np.mean(traces["Pe"][-cycle:]))),
        "cycle_mean_pe_drift_pu": float(abs(np.mean(traces["Pe"][:cycle]) - np.mean(traces["Pe"][cycle:2*cycle]))),
        "max_omega_error_pu": float(np.max(np.abs(traces["omega"] - 1))),
        "epk_drift_pu": float(traces["Epk"][-1] - traces["Epk"][0]),
        "phase_current_cycle_error_pu": float(np.max(np.abs(traces["i_A"][cycle:2*cycle] - traces["i_A"][:cycle]))),
    })
    return t, traces, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-symmetric-diagnostic", action="store_true")
    parser.add_argument("--integration", choices=("backward-euler", "trapezoidal"),
                        default="backward-euler")
    parser.add_argument("--step", type=float, default=5e-6)
    parser.add_argument("--duration", type=float, default=0.06)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.step <= 0 or args.duration < 0.04:
        parser.error("Use a positive step and at least two 50 Hz cycles")
    if not np.isclose(0.02 / args.step, round(0.02 / args.step), atol=1e-8, rtol=0):
        parser.error("For this cycle comparison, the step must divide 20 ms")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    tracked = [example.REPO_ROOT / "src/VeraGridEngine/Templates/Emt/bergeron_line_emt_template.py",
               example.REPO_ROOT / "src/VeraGridEngine/Simulations/EMT/problems/emt_problem_dae.py"]
    hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked}
    method = (example.DynamicIntegrationMethod.DaeTrapezoidal
              if args.integration == "trapezoidal"
              else example.DynamicIntegrationMethod.DaeBackEuler)
    reports = {"source_sha256": hashes, "integration": args.integration}
    fig, axes = plt.subplots(4, 1, figsize=(10, 10), sharex=True, constrained_layout=True)
    cases = [("baseline", "Ordinary PF"), ("newton", "PF + phasor Newton"),
             ("second_pf", "Second PF (equivalent pi)")]
    if args.include_symmetric_diagnostic:
        cases.append(("symmetric", "Symmetric line (diagnostic)"))
    for aligned, label in cases:
        t, traces, report = run_case(aligned, args.step, args.duration, method)
        reports[label] = report
        print(label, json.dumps(report), flush=True)
        np.savez_compressed(args.output_dir / (aligned + ".npz"),
                            time=t, **traces)
        for axis, name in zip(axes, ("Pe", "Qe", "omega", "Epk")):
            if name == "omega":
                values = (traces[name] - 1.0) * 1e6
                ylabel = "(omega − 1) × 10⁶ pu"
            elif name == "Epk":
                values = (traces[name] - traces[name][0]) * 1e6
                ylabel = "Epk change (10⁻⁶ pu)"
            else:
                values = traces[name]
                ylabel = f"{name} (pu)"
            axis.plot(t * 1e3, values, label=label, lw=1)
            axis.set_ylabel(ylabel)
            axis.grid(alpha=0.25)
    axes[0].legend()
    axes[-1].set_xlabel("Time (ms)")
    fig.suptitle(f"Undisturbed GFM island — Explicit init, {args.integration}, {args.step*1e6:g} µs step")
    fig.savefig(args.output_dir / "phasor_alignment.png", dpi=160)
    reports["source_unchanged_during_run"] = all(
        hashlib.sha256(path.read_bytes()).hexdigest() == hashes[str(path)] for path in tracked)
    (args.output_dir / "phasor_alignment.json").write_text(json.dumps(reports, indent=2))
    if not reports["source_unchanged_during_run"]:
        raise RuntimeError("Engine files changed during comparison; rerun on a stable checkout")


if __name__ == "__main__":
    main()
