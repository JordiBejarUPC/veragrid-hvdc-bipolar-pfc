"""Shared two-bus builders and diagnostics for pseudo-transient experiments."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import VeraGridEngine.api as gce
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.initialization_emt import run_emt_native_initialization
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.Rms.initialization_rms import (
    _build_constant_param_array,
    _collect_initialization_problem,
)
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Templates.Emt.load_characteristics.load_RLC_emt_template import get_shunt_r_emt_template
from VeraGridEngine.Templates.Emt.line.pi_line_emt_template import get_pi_line_emt_template
from VeraGridEngine.Templates.Emt.synchronous_machines.thevenin_equivalent_emt_generator_template import (
    get_generator_thevenin_rl_emt_template_with_ref,
)
from VeraGridEngine.Templates.Emt.buses.bus_emt_template import get_bus_emt_template
from VeraGridEngine.Utils.Symbolic.compiled_functions import SymbolicJacobian, SymbolicVector
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from VeraGridEngine.enumerations import (
    DynamicIntegrationMethod,
    EmtInitializationMethod,
    EmtInitializationStatus,
    EmtSolverTypes,
    RmsInitializationMethod,
    ShuntConnectionType,
)
from trunk.dynamics.model_validation.rms_consistent_newton_two_bus import build_grid as build_rms_grid


def power_flow(grid: gce.MultiCircuit):
    result = gce.power_flow(
        grid,
        options=gce.PowerFlowOptions(
            solver_type=gce.SolverType.NR,
            retry_with_other_methods=False,
            tolerance=1e-8,
            max_iter=50,
            control_q=False,
            distributed_slack=False,
        ),
    )
    if not result.converged:
        raise RuntimeError("two-bus power flow did not converge")
    return result


def run_line_admittance_validation() -> None:
    """Compare static PF and EMT line admittances and save matrices and plots.

    The companion script accepts --steps, --tolerance and --output through its
    command-line interface. This entry point uses that same interface.
    """
    from trunk.dynamics.pseudotransient.validate_line_admittances import main
    main()


def run_branch_model_validation() -> None:
    """Audit transformer admittances and ideal-converter PF consistency."""
    from trunk.dynamics.pseudotransient.validate_branch_models import main
    main()


def run_rms_model_wise() -> None:
    """Run the established per-model RMS pseudo-transient path."""
    grid, _ = build_rms_grid(set())
    problem = RmsProblemDae(
        grid=grid,
        options=gce.RmsOptions(
            initialization_method=RmsInitializationMethod.PseudoTransient,
            tolerance=1e-7,
            max_iter=100,
            verbose=0,
        ),
        pf_results=power_flow(grid),
    )
    problem.set_events_group(RmsEventsGroup("initial residual validation"))
    x0 = problem.get_x0()
    dx0 = problem.get_dx0()
    state_residual = np.asarray(problem.rhs_state(x0, dx0), dtype=float)
    algebraic_residual = np.asarray(problem.rhs_algebraic(x0, dx0), dtype=float)
    state_norm = float(np.linalg.norm(state_residual, np.inf))
    algebraic_norm = float(np.linalg.norm(algebraic_residual, np.inf))
    tolerance = 1e-7
    if state_norm > tolerance or algebraic_norm > tolerance:
        largest_rows = sorted(
            enumerate(algebraic_residual), key=lambda item: abs(item[1]), reverse=True
        )[:5]
        row_summary = "; ".join(
            f"{idx}: {value:.3e} ({problem._algebraic_eqs[idx]})"
            for idx, value in largest_rows
        )
        raise RuntimeError(
            "RMS model-wise PTC produced an inconsistent global initial point: "
            f"state={state_norm:.3e}, algebraic={algebraic_norm:.3e}; {row_summary}"
        )
    print(
        f"PASS RMS model-wise pseudo-transient: vars={len(x0)}, "
        f"state={state_norm:.3e}, algebraic={algebraic_norm:.3e}"
    )


def run_rms_system_wide() -> None:
    """Exercise the former backward-Euler system-wide RMS PTC implementation."""
    grid, _ = build_rms_grid(set())
    problem = RmsProblemDae(
        grid=grid,
        options=gce.RmsOptions(
            initialization_method=RmsInitializationMethod.Explicit,
            tolerance=1e-7,
            max_iter=100,
        ),
        pf_results=power_flow(grid),
    )
    # Make two generator states unresolved so the mass block is exercised.
    for var in problem.state_vars:
        if var.name in {"omega", "delta"}:
            problem.init_guess.pop(var.uid, None)
    payload = _collect_initialization_problem(problem, fix_pf_bus_voltages=False)
    if payload is None:
        raise RuntimeError("no reduced RMS initialization problem was collected")
    unknown_vars, equations = payload
    n_state = sum(var in problem.state_vars for var in unknown_vars)
    state_mask = np.r_[np.ones(n_state), np.zeros(len(unknown_vars) - n_state)]
    x_full = problem.get_x0()
    dx = problem.get_dx0()
    runtime = problem.get_eventparams0()
    constants = _build_constant_param_array(problem)
    residual_fn = SymbolicVector(
        equations, problem.get_compiler_names_dict(), problem.get_alias_names_dict(),
        problem.VARS_NAME, problem.DIFF_NAME, problem.VARIABLE_PARAMS_NAME,
        problem.CONSTANT_PARAMS_NAME,
    )
    jacobian_fn = SymbolicJacobian(
        equations, unknown_vars, problem.get_compiler_names_dict(),
        problem.get_alias_names_dict(), problem.VARS_NAME, problem.DIFF_NAME,
        problem.VARIABLE_PARAMS_NAME, problem.CONSTANT_PARAMS_NAME,
    )
    reduced = np.asarray([x_full[problem.uid2idx_vars[v.uid]] for v in unknown_vars])

    def evaluate(values):
        for idx, var in enumerate(unknown_vars):
            x_full[problem.uid2idx_vars[var.uid]] = values[idx]
        return residual_fn(x_full, dx, runtime, constants).copy()

    previous = reduced.copy()
    dtau = 1.0
    initial_norm = float(np.linalg.norm(evaluate(reduced), np.inf))
    converged_iteration = None
    for iteration in range(200):
        steady_residual = evaluate(reduced)
        steady_norm = float(np.linalg.norm(steady_residual, np.inf))
        if steady_norm <= 1e-7:
            converged_iteration = iteration
            break
        pseudo_residual = steady_residual + state_mask * ((reduced - previous) / dtau)
        jacobian = jacobian_fn(x_full, dx, runtime, constants, 1.0).toarray()
        matrix = jacobian + np.diag(state_mask / dtau)
        step, *_ = np.linalg.lstsq(matrix, -pseudo_residual, rcond=None)
        trial = reduced + step
        trial_pseudo_residual = (
            evaluate(trial) + state_mask * ((trial - previous) / dtau)
        )
        if np.linalg.norm(trial_pseudo_residual, np.inf) < np.linalg.norm(pseudo_residual, np.inf):
            previous = reduced.copy()
            reduced = trial
            dtau = min(dtau * 2.0, 10.0)
        else:
            dtau = max(dtau * 0.5, 1e-6)
    if converged_iteration is None:
        raise RuntimeError(f"RMS system-wide PTC failed: residual={np.linalg.norm(evaluate(reduced), np.inf):.3e}")

    # Validate the reduced solution against the complete assembled DAE.  This is
    # deliberately independent of the PTC acceptance residual: it includes all
    # state equations, including explicitly seeded states, and the original
    # algebraic rows before the slack-row gauge replacement.
    evaluate(reduced)
    zero_dx = np.zeros_like(dx)
    full_state_fn = SymbolicVector(
        list(problem.state_eqs), problem.get_compiler_names_dict(),
        problem.get_alias_names_dict(), problem.VARS_NAME, problem.DIFF_NAME,
        problem.VARIABLE_PARAMS_NAME, problem.CONSTANT_PARAMS_NAME,
    )
    full_algebraic_fn = SymbolicVector(
        list(problem.algebraic_eqs), problem.get_compiler_names_dict(),
        problem.get_alias_names_dict(), problem.VARS_NAME, problem.DIFF_NAME,
        problem.VARIABLE_PARAMS_NAME, problem.CONSTANT_PARAMS_NAME,
    )
    full_state_residual = np.asarray(
        full_state_fn(x_full, zero_dx, runtime, constants), dtype=float
    )
    full_algebraic_residual = np.asarray(
        full_algebraic_fn(x_full, zero_dx, runtime, constants), dtype=float
    )
    state_norm = float(np.linalg.norm(full_state_residual, np.inf))
    algebraic_norm = float(np.linalg.norm(full_algebraic_residual, np.inf))
    print(
        f"PASS RMS system-wide reduced PTC: iterations={converged_iteration}, "
        f"initial={initial_norm:.3e}, reduced_final={steady_norm:.3e}"
    )
    print(
        f"Full steady-state check: state_rhs={state_norm:.3e}, "
        f"algebraic_rhs={algebraic_norm:.3e}"
    )
    for idx in np.argsort(np.abs(full_state_residual))[::-1][:5]:
        if abs(full_state_residual[idx]) > 1e-7:
            print(
                f"  state {problem.state_vars[int(idx)].name}: "
                f"{full_state_residual[int(idx)]:+.6e}"
            )
    for idx in np.argsort(np.abs(full_algebraic_residual))[::-1][:5]:
        if abs(full_algebraic_residual[idx]) > 1e-7:
            variable_name = (
                problem.algebraic_vars[int(idx)].name
                if int(idx) < len(problem.algebraic_vars)
                else f"row[{int(idx)}]"
            )
            print(f"  algebraic {variable_name}: {full_algebraic_residual[int(idx)]:+.6e}")


def build_emt_problem(method: EmtInitializationMethod) -> EmtProblemDae:
    """Build the EMT counterpart of the two-bus source-line-load grid."""
    grid = gce.MultiCircuit(name="two_bus_ptc", Sbase=100.0, fbase=50.0)
    source_bus = gce.Bus(name="Bus0", Vnom=90.0, is_slack=True)
    load_bus = gce.Bus(name="Bus1", Vnom=90.0)
    grid.add_bus(source_bus)
    grid.add_bus(load_bus)
    generator = gce.Generator(name="Gen0", vset=1.0, Snom=900.0, freq=50.0)
    load = gce.Load(name="Load1", P=10.0, Q=0.0, P1=10 / 3, P2=10 / 3, P3=10 / 3)
    load.conn = ShuntConnectionType.GroundedStar
    line = gce.Line(
        name="Line0-1", bus_from=source_bus, bus_to=load_bus,
        r=0.029585798816568046, x=0.07100591715976332, b=0.0, rate=900.0,
    )
    grid.add_generator(source_bus, generator)
    grid.add_load(load_bus, load)
    grid.add_line(line)
    for bus in grid.buses:
        get_bus_emt_template(grid, bus)
    set_emt_model(
        generator,
        get_generator_thevenin_rl_emt_template_with_ref(grid.var_factory).block,
        grid.var_factory,
    )
    set_emt_model(
        line,
        get_pi_line_emt_template(grid.var_factory, phN=False, phA=True, phB=True, phC=True).block,
        grid.var_factory,
    )
    set_emt_model(
        load,
        get_shunt_r_emt_template(grid.var_factory, phA=True, phB=True, phC=True).block,
        grid.var_factory,
    )
    options = EmtOptions(
        time_step=1e-5,
        simulation_time=0.02,
        solver_type=EmtSolverTypes.Symbolic,
        integration_method=DynamicIntegrationMethod.DaeBackEuler,
        initialization_method=method,
        tolerance=1e-6,
        verbose=0,
    )
    return EmtProblemDae(grid=grid, options=options, pf_results=power_flow(grid), pf_results_3ph=None)


def run_emt_model_wise() -> None:
    problem = build_emt_problem(EmtInitializationMethod.PseudoTransient)
    report = problem.initialization_report
    if report.status != EmtInitializationStatus.RESOLVED:
        raise RuntimeError(report.message)
    print(f"PASS EMT model-wise: residual={report.final_residual_inf:.3e}")


def run_emt_system_wide() -> None:
    problem = build_emt_problem(EmtInitializationMethod.Explicit)
    # Direct invocation selects the older reduced system-wide implementation.
    problem.options.initialization_method = EmtInitializationMethod.PseudoTransient
    for var in problem.get_state_vars():
        problem.init_guess.pop(var.uid, None)
    report = run_emt_native_initialization(problem=problem, options=problem.options)
    if report.status != EmtInitializationStatus.RESOLVED:
        raise RuntimeError(
            f"{report.message} initial={report.initial_residual_inf:.3e}, "
            f"final={report.final_residual_inf:.3e}, steps={report.pseudo_transient_steps}"
        )
    print(
        f"PASS EMT system-wide: steps={report.pseudo_transient_steps}, "
        f"residual={report.final_residual_inf:.3e}"
    )
