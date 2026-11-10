"""Probe native AVR initialization; return failure when projection does not converge.

Run from the repository root with PYTHONPATH=src. This does not claim trajectory
parity or replace unresolved reference-machine dynamics in the exported network.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.enumerations import DynamicSimulationMode, RmsInitializationMethod, DynamicIntegrationMethod
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.initialization_rms import project_initial_algebraic_state


def check(path, run_step=False):
    grid = dgs_to_circuit(str(path), use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS)
    pf = gce.power_flow(grid)
    report = {'file': str(path), 'frequency_hz': grid.fBase, 'load_flow_converged': bool(pf.converged)}
    if not pf.converged:
        return report
    options = RmsOptions(time_step=.001, simulation_time=.001,
                         integration_method=DynamicIntegrationMethod.DaeBackEuler,
                         initialization_method=RmsInitializationMethod.Explicit, verbose=0)
    problem = RmsProblemDae(grid=grid, options=options, pf_results=pf)
    problem.set_events_group(RmsEventsGroup(name='Native AVR initialization check'))
    initial = problem.get_x0()
    differential = np.zeros(problem.get_diff_var_number())
    report.update(initial_finite=bool(np.isfinite(initial).all()), initial_vector_size=len(initial))
    projected, converged, residual = project_initial_algebraic_state(
        problem=problem, initial_values=initial, differential_values=differential,
        tolerance=1e-6, max_iter=100)
    residuals = problem.rhs_algebraic(projected, differential)
    report.update(projection_converged=bool(converged), projection_residual=float(residual))
    report['largest_residuals'] = [
        {'index': int(index), 'residual': float(residuals[index]),
         'equation': str(problem._algebraic_eqs[index])}
        for index in np.argsort(abs(residuals))[-8:]]
    state_residuals = (problem.rhs_state(projected, differential)
                       if problem.get_states_number() else np.zeros(0))
    report['state_equilibrium_residual'] = float(np.max(np.abs(state_residuals))) if len(state_residuals) else 0.
    if run_step and converged:
        from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
        solver = BackEulerImplicitIntegration(problem=problem, t0=0., t_end=.001, h=.001,
                                              max_iter=100, tolerance=1e-6)
        times, values, initialized, step_converged = solver.simulate()
        report['first_step'] = {'initialized': bool(initialized), 'converged': bool(step_converged),
                                'finite': bool(np.isfinite(values).all()), 'samples': len(times)}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', type=Path, default=Path(
        'src/tests/data/grids/DGS/native_options_pf2024/nine_bus_avr_pss.dgs'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--step', action='store_true', help='Also advance one 1 ms Backward Euler step')
    args = parser.parse_args()
    result = check(args.fixture, run_step=args.step)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result.get('projection_converged') else 1)
