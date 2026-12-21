"""Audit native converter startup without equating projection with equilibrium.

Run with PYTHONPATH=src. The JSON records import coverage, explicit startup,
algebraic Jacobian validity, projection, state equilibrium and an optional step.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Simulations.Rms.initialization_rms import project_initial_algebraic_state
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.enumerations import DynamicSimulationMode, DynamicIntegrationMethod, RmsInitializationMethod


def finite_number(value: float) -> float | None:
    """Keep diagnostic JSON portable when a failed equation returns NaN/Inf."""
    return float(value) if np.isfinite(value) else None


def audit(path: Path, run_step: bool = False) -> dict:
    """Audit one untouched native file and retain the failing construction stage."""
    report = {'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
              'domain': 'RMS balanced positive sequence', 'stage': 'import',
              'ready_for_steady_validation': False}
    logger = Logger()
    try:
        grid = dgs_to_circuit(str(path), use_dynamic_information=True,
                              dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
        report['converters'] = [{'name': device.name, 'active': bool(device.active),
                                  'template': device.rms_template.name if device.rms_template else None}
                                 for device in grid.vsc_devices]
        report['import_gaps'] = [{'device': entry.device, 'message': entry.msg, 'detail': str(entry.value)}
                                 for entry in logger.entries
                                 if 'could not' in entry.msg or 'kept inactive' in entry.msg]
        report['stage'] = 'load_flow'
        pf = gce.power_flow(grid)
        report['load_flow_converged'] = bool(pf.converged)
        if not pf.converged:
            return report
        report['stage'] = 'explicit_initialization'
        options = RmsOptions(time_step=.001, simulation_time=.001,
                             integration_method=DynamicIntegrationMethod.DaeBackEuler,
                             initialization_method=RmsInitializationMethod.Explicit, verbose=0)
        problem = RmsProblemDae(grid=grid, options=options, pf_results=pf)
        problem.set_events_group(RmsEventsGroup(name='Native converter initialization audit'))
        initial = problem.get_x0()
        differential = np.zeros(problem.get_diff_var_number())
        report['initial_finite'] = bool(np.isfinite(initial).all())
        report['initial_vector_size'] = len(initial)
        report['stage'] = 'algebraic_jacobian'
        jacobian = problem.get_j22(initial, differential, 1.).tocsr()
        report['initial_jacobian_finite'] = bool(np.isfinite(jacobian.data).all())
        bad_rows = []
        for index, equation in enumerate(problem._algebraic_eqs):
            row = jacobian.getrow(index)
            if not np.isfinite(row.data).all():
                bad_rows.append({'index': index, 'equation': str(equation),
                                 'variables': [{'name': variable.name,
                                                'value': finite_number(initial[problem.uid2idx_vars[variable.uid]])}
                                               for variable in equation.get_vars()
                                               if variable.uid in problem.uid2idx_vars]})
        report['nonfinite_jacobian_rows'] = bad_rows
        report['stage'] = 'algebraic_projection'
        if report['initial_jacobian_finite'] and report['initial_finite']:
            values, converged, residual = project_initial_algebraic_state(
                problem, initial, differential, tolerance=1e-6, max_iter=100)
            report['projection_attempted'] = True
        else:
            values = initial
            converged = False
            residual = np.max(np.abs(problem.rhs_algebraic(values, differential)))
            report['projection_attempted'] = False
            report['projection_blocker'] = 'Nonfinite initial values or algebraic Jacobian'
        report['projection_converged'] = bool(converged)
        report['projection_residual'] = finite_number(residual)
        residuals = problem.rhs_algebraic(values, differential)
        report['largest_algebraic_residuals'] = [
            {'index': int(index), 'residual': finite_number(residuals[index]),
             'equation': str(problem._algebraic_eqs[index])}
            for index in np.argsort(np.abs(residuals))[-8:]]
        state_rhs = problem.rhs_state(values, differential)
        state_norm = float(np.max(np.abs(state_rhs))) if len(state_rhs) else 0.
        report['state_equilibrium_residual'] = finite_number(state_norm)
        report['state_equilibrium'] = bool(np.isfinite(state_norm) and state_norm <= 1e-6)
        report['largest_state_residuals'] = [
            {'name': problem._state_vars[index].name, 'residual': finite_number(state_rhs[index])}
            for index in np.argsort(np.abs(state_rhs))[-8:]]
        if run_step and converged:
            report['stage'] = 'first_step'
            solver = BackEulerImplicitIntegration(problem=problem, t0=0., t_end=.001, h=.001,
                                                   max_iter=100, tolerance=1e-6)
            times, values, initialized, step_converged = solver.simulate()
            report['first_step'] = {'initialized': bool(initialized), 'converged': bool(step_converged),
                                    'finite': bool(np.isfinite(values).all()), 'samples': len(times)}
        report['ready_for_steady_validation'] = bool(
            converged and report['state_equilibrium'] and not report['import_gaps']
            and (not run_step or all(report['first_step'][key]
                                     for key in ('initialized', 'converged', 'finite'))))
        report['stage'] = 'complete'
    except Exception as error:
        report['error_type'] = type(error).__name__
        report['error'] = str(error)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--step', action='store_true')
    args = parser.parse_args()
    result = audit(args.fixture, run_step=args.step)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(0 if result['ready_for_steady_validation'] else 1)
