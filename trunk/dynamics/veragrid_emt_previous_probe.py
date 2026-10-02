"""Probe the two-bus EMT GUI fixture under a selected engine checkout.

Examples::

    /home/pablo/myenv/bin/python trunk/dynamics/veragrid_emt_previous_probe.py
    /home/pablo/myenv/bin/python trunk/dynamics/veragrid_emt_previous_probe.py \
        --source-root /tmp/veragrid-pre-ptc --method pseudo-transient --label before

The source root must contain ``src/VeraGridEngine`` and the GUI equivalence
test. Each invocation imports one checkout, so compare revisions in separate
processes. The script saves the initialized vectors, full algebraic residuals,
and short no-event simulation traces as NPZ files in the output directory.
"""

import argparse
from copy import copy
import json
import os
import runpy
import sys
from pathlib import Path

import numpy as np


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--method", choices=("pseudo-transient", "explicit", "consistent-newton"), default="pseudo-transient")
    parser.add_argument("--power-flow", choices=("both", "balanced", "three_phase"), default="both")
    parser.add_argument("--label", default=None, help="Prefix for saved NPZ files")
    parser.add_argument("--output-dir", type=Path, default=Path("/tmp/veragrid_emt_probe"))
    parser.add_argument("--ptc-max-iter", type=int, default=60)
    parser.add_argument("--init-tolerance", type=float, default=1e-8)
    parser.add_argument("--time-step", type=float, default=5e-6)
    parser.add_argument("--simulation-time", type=float, default=2e-4)
    parser.add_argument("--zip-constant-power", action="store_true",
                        help="Use a constant-power EMT ZIP load to match the PF load model")
    args = parser.parse_args()

    root = args.source_root.resolve()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("VERAGRID_EMT_INIT_CACHE_DIR", str(output_dir / "init_cache"))
    sys.path.insert(0, str(root / "src"))
    fixture = runpy.run_path(str(root / "src/tests/GUI/test_dynamic_editor_gui_runtime_equivalence.py"))

    from VeraGridEngine.Devices.Events.emt_events_group import EmtEventsGroup
    from VeraGridEngine.Simulations.EMT.emt_driver import EmtSimulationDriver
    from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
    from VeraGridEngine.Simulations.EMT.initialization_emt import _build_constant_param_array
    from VeraGridEngine.Simulations.EMT.initialization_emt import validate_emt_periodic_initialization
    from VeraGridEngine.Simulations.EMT.initialization_emt import _emt_phase_groups, _emt_periodic_derivatives
    from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
    from VeraGridEngine.enumerations import DynamicIntegrationMethod, EmtInitializationMethod, EmtSolverTypes

    method = {
        "explicit": EmtInitializationMethod.Explicit,
        "pseudo-transient": EmtInitializationMethod.PseudoTransient,
        "consistent-newton": EmtInitializationMethod.ConsistentNewton,
    }[args.method]
    label = args.label or args.method.replace("-", "_")

    power_flows = ("balanced", "three_phase") if args.power_flow == "both" else (args.power_flow,)
    for pf_kind in power_flows:
        grid, generator, line, load = fixture["_build_two_bus_emt_grid"]()
        for bus in grid.buses:
            fixture["get_bus_emt_template"](grid, bus)
        factory = grid.var_factory
        fixture["set_emt_model"](
            device=generator,
            model=fixture["get_generator_thevenin_rl_emt_template_with_ref"](vf=factory).block,
            var_factory=factory,
        )
        fixture["set_emt_model"](
            device=line,
            model=fixture["get_pi_line_emt_template"](
                vf=factory, phN=False, phA=True, phB=True, phC=True
            ).block,
            var_factory=factory,
        )
        fixture["set_emt_model"](
            device=load,
            model=fixture["get_load_ZIP_emt_template"](
                vf=factory, phA=True, phB=True, phC=True
            ).block,
            var_factory=factory,
        )
        if args.zip_constant_power:
            for block in load.emt_model.get_all_blocks():
                for parameter in block.event_dict:
                    if parameter.name in ("a1", "a2", "a4", "a5"):
                        block.event_dict[parameter] = factory.add_const(0.0)
                    elif parameter.name in ("a3", "a6"):
                        block.event_dict[parameter] = factory.add_const(1.0)
        grid.add_emt_events_group(EmtEventsGroup(name="baseline"))

        if pf_kind == "balanced":
            pf = fixture["_run_balanced_pf"](grid)
            pf_args = {"pf_results": pf, "pf_results_3ph": None}
        else:
            pf = fixture["_run_emt_power_flow"](grid)
            pf_args = {"pf_results": None, "pf_results_3ph": pf}

        options = EmtOptions(
            time_step=args.time_step,
            simulation_time=args.simulation_time,
            tolerance=1e-6,
            solver_type=EmtSolverTypes.StructuralCompiled,
            integration_method=DynamicIntegrationMethod.DaeTrapezoidal,
            initialization_method=method,
            init_ptc_max_iter=args.ptc_max_iter,
            init_newton_tol=args.init_tolerance,
            verbose=0,
        )
        summary = {"label": label, "power_flow": pf_kind, "method_requested": args.method}
        try:
            problem = EmtProblemDae(grid=grid, options=options, **pf_args)
            report = problem.initialization_report
            summary.update(
                status=str(report.status),
                method_used=str(report.method_used),
                message=str(report.message),
                reported_initial_residual=float(report.initial_residual_inf),
                reported_final_residual=float(report.final_residual_inf),
            )

            x0 = np.asarray(problem.get_x0())
            dx0 = np.asarray(problem.get_dx0())
            np.savez(
                output_dir / f"init_{label}_{pf_kind}.npz",
                x0=x0,
                dx0=dx0,
                names=np.asarray([var.name for var in problem.state_and_algebraic_vars()]),
            )

            bindings = {uid: float(x0[index]) for uid, index in problem.uid2idx_vars.items()}
            bindings.update({uid: float(dx0[index]) for uid, index in problem.uid2idx_diff.items()})
            bindings.update({uid: float(problem.event_params_values[index])
                             for uid, index in problem.uid2idx_event_params.items()})
            constants = _build_constant_param_array(problem)
            bindings.update({uid: float(constants[index]) for uid, index in problem.uid2idx_params.items()})
            bindings[problem.glob_time.uid] = 0.0
            algebraic_residual = np.asarray([
                float(eq.eval_uid(bindings)) for eq in problem.get_algebraic_eqs()
            ])
            algebraic_vars = problem.get_algebraic_vars()
            algebraic_names = np.asarray([var.name for var in algebraic_vars])
            np.savez(
                output_dir / f"residual_{label}_{pf_kind}.npz",
                algebraic=algebraic_residual,
                names=algebraic_names,
            )
            summary["full_algebraic_residual_inf"] = float(np.max(np.abs(algebraic_residual)))
            largest = np.argsort(np.abs(algebraic_residual))[-3:][::-1]
            summary["largest_algebraic_residuals"] = [
                {
                    "variable": str(algebraic_names[index]),
                    "device": str(getattr(problem._vars2device.get(algebraic_vars[index].uid), "name", "")),
                    "residual": float(algebraic_residual[index]),
                }
                for index in largest
            ]
            periodic_report = validate_emt_periodic_initialization(
                problem=problem,
                blocks=problem._device_models_for_ptc,
                options=options,
                report=copy(report),
            )
            summary["periodic_status"] = str(periodic_report.status)
            summary["periodic_residual_inf"] = float(periodic_report.final_residual_inf)
            summary["periodic_message"] = str(periodic_report.message)
            children = [block for root_block in problem._device_models_for_ptc
                        for block in root_block.get_all_blocks()]
            children.extend(block for bus in grid.buses for block in bus.emt_model.get_all_blocks())
            groups = [group for block in children
                      for group in _emt_phase_groups(block.state_vars + block.algebraic_vars)]
            states = problem.get_state_vars()
            derivatives = _emt_periodic_derivatives(states, groups, 2 * np.pi * grid.fBase)
            state_residuals = np.asarray([
                float(eq.eval_uid(bindings) - derivatives[var.uid].eval_uid(bindings))
                for var, eq in zip(states, problem.get_state_eqs())
            ])
            state_largest = np.argsort(np.abs(state_residuals))[-5:][::-1]
            summary["largest_periodic_state_residuals"] = [
                {"variable": str(states[index].name),
                 "device": str(getattr(problem._vars2device.get(states[index].uid), "name", "")),
                 "residual": float(state_residuals[index]),
                 "rhs": float(problem.get_state_eqs()[index].eval_uid(bindings)),
                 "periodic_target": float(derivatives[states[index].uid].eval_uid(bindings))}
                for index in state_largest
            ]
        except Exception as exc:
            summary["initialization_exception"] = f"{type(exc).__name__}: {exc}"

        try:
            driver = EmtSimulationDriver(grid=grid, options=options, **pf_args)
            driver.run()
            if driver.results is not None:
                results = driver.results
                np.savez(
                    output_dir / f"trace_{label}_{pf_kind}.npz",
                    values=np.asarray(results.values),
                    names=np.asarray(results.variable_array),
                    time=np.asarray(results.time_array),
                )
                summary["converged"] = np.asarray(results.converged).tolist()
                summary["well_initialized"] = np.asarray(results.well_initialized).tolist()
        except Exception as exc:
            summary["simulation_exception"] = f"{type(exc).__name__}: {exc}"

        print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
