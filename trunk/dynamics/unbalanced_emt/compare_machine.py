"""Compare explicit and periodic initialization of a machine on an asymmetric PI-line grid.

Run with myenv and PYTHONPATH=src. The default solves a periodic operating point;
--periodic-samples 0 reproduces the nonperiodic explicit seed for diagnosis.
"""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.enumerations import (
    DynamicIntegrationMethod, EmtInitializationMethod, EmtInitializationStatus,
    EmtSolverTypes, ShuntConnectionType, VarPowerFlowReferenceType as Ref,
)
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.EMT.solvers.jit_symbolic_solver import JitSymbolicSolver
from VeraGridEngine.Simulations.PowerFlow3ph.power_flow_driver_3ph import PowerFlowDriver3Ph
from VeraGridEngine.Templates.Emt.generator_emt_type_template import get_complete_generator_template_emt
from VeraGridEngine.Templates.Emt.load_RLC_emt_template import get_shunt_rlc_combo_emt_template
from VeraGridEngine.Templates.Emt.pi_line_emt_template import get_pi_line_emt_template
from VeraGridEngine.Utils.Symbolic.bus_emt_template import BusEmtTemplate, get_bus_emt_template
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model


def build_machine_grid(unequal):
    grid = gce.MultiCircuit(name='Unbalanced machine regression', Sbase=100., fbase=50.)
    source = gce.Bus(name='Source', Vnom=230., is_slack=True)
    demand = gce.Bus(name='Demand', Vnom=230.)
    for bus in (source, demand):
        grid.add_bus(bus)
        get_bus_emt_template(grid, bus)
    demand.emt_model = BusEmtTemplate(grid.var_factory, mask=np.ones(4, dtype=bool),
                                     is_dc=False, name='Demand_emt').block
    tower = gce.OverheadLineType(name='Untransposed tower', Vnom=230.)
    wire = gce.Wire(name='Wire', diameter=30., r=.08, max_current=2.)
    for phase, x, y in ((1,-8.,25.), (2,0.,32.), (3,8.,25.)):
        tower.add_wire_relationship(wire, xpos=x, ypos=y, phase=phase)
    tower.compute()
    line = gce.Line(name='PI line', bus_from=source, bus_to=demand, length=10.)
    line.apply_template(tower, grid.Sbase, grid.fBase)
    grid.add_line(line)
    generator = gce.Generator(name='Machine', vset=1.02, Snom=100., r1=.003, x1=1.8, freq=50.)
    generator.R0, generator.X0, generator.R2, generator.X2 = .003, .15, .003, .225
    grid.add_generator(source, generator)
    p = (30.,20.,10.) if unequal else (20.,20.,20.)
    q = (12.,8.,5.) if unequal else (25/3,25/3,25/3)
    load = gce.Load(name='RL load', P=60., Q=25., P1=p[0],P2=p[1],P3=p[2],Q1=q[0],Q2=q[1],Q3=q[2])
    load.conn = ShuntConnectionType.GroundedStar
    grid.add_load(demand, load)
    set_emt_model(generator, get_complete_generator_template_emt(grid.var_factory).block, grid.var_factory)
    set_emt_model(line, get_pi_line_emt_template(grid.var_factory, phN=False).block, grid.var_factory)
    set_emt_model(load, get_shunt_rlc_combo_emt_template(grid.var_factory, include_r=True,
                                                       include_l=True, include_c=False).block, grid.var_factory)
    pf = PowerFlowDriver3Ph(grid, gce.PowerFlowOptions(tolerance=1e-10, max_iter=50, control_q=False))
    pf.run()
    if not pf.results.converged:
        raise RuntimeError("Three-phase power flow did not converge")
    return grid, generator, pf.results



def run_case(unequal, samples, dt, cycles, output):
    grid, generator, pf = build_machine_grid(unequal)
    method = EmtInitializationMethod.ConsistentNewton if samples else EmtInitializationMethod.Explicit
    options = EmtOptions(time_step=dt, simulation_time=cycles / grid.fBase, tolerance=1e-8,
                         solver_type=EmtSolverTypes.Symbolic,
                         integration_method=DynamicIntegrationMethod.DaeTrapezoidal,
                         initialization_method=method, init_periodic_samples=samples, verbose=0)
    problem = EmtProblemDae(grid=grid, options=options, pf_results_3ph=pf)
    solver = JitSymbolicSolver(problem=problem, t0=0., t_end=options.simulation_time, h=dt,
                              method=options.integration_method,
                              pred_method=DynamicIntegrationMethod.OdeEuler, dense_threshold=0, verbose=False)
    time, values, derivatives, initialized, converged = solver.simulate(boundary_updater=problem)
    cycle = round(1 / (grid.fBase * dt))
    if not initialized or not converged or len(time) < cycles * cycle:
        raise RuntimeError("Machine simulation did not complete")
    if not np.all(np.isfinite(values)) or not np.all(np.isfinite(derivatives)):
        raise RuntimeError("Machine simulation returned nonfinite values")

    # Names select diagnostic outputs only; initialization uses the model mappings.
    names = ['i_A', 'i_B', 'i_C', 'i_d_', 'i_q_', 'i_0_',
             'psi_d_', 'psi_q_', 'psi_0_', 'Te', 'omega_']
    columns = []
    for name in names:
        matches = [var for block in generator.emt_model.get_all_blocks()
                   for var in block.state_vars + block.algebraic_vars if var.name == name]
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one machine output {name}")
        columns.append(problem.get_var_idx(matches[0]))
    traces = values[:, columns]
    difference = traces[cycle:] - traces[:-cycle]
    # Check the entire assembled system, including controllers, line and load.
    checked_columns = [problem.get_var_idx(var)
                       for var in problem.get_state_vars() + problem.get_algebraic_vars()
                       if not var.name.startswith('theta_abs_')]
    system_difference = values[cycle:, checked_columns] - values[:-cycle, checked_columns]
    worst_error = float(np.max(np.abs(system_difference)))
    label = f"machine_{'unequal' if unequal else 'equal'}_{'periodic' if samples else 'explicit'}"
    report = dict(case=label, initialized=bool(initialized), converged=bool(converged),
                  init_message=problem.initialization_report.message,
                  init_residual=float(problem.initialization_report.final_residual_inf),
                  periodic_samples=samples, time_step=dt,
                  first_cycle_error=dict(zip(names, np.max(np.abs(difference[:cycle]), axis=0).tolist())),
                  max_system_cycle_error=worst_error, initialized_periodic=worst_error < 1e-5)
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / f'{label}.npz', time=time, traces=traces, names=names)
    figure, axes = plt.subplots(4, 2, figsize=(13, 13), constrained_layout=True)
    for row, indices in enumerate(((0, 1, 2), (3, 4, 5), (6, 7, 8), (9, 10))):
        for index in indices:
            axes[row, 0].plot(time * 1000, traces[:, index], label=names[index], linewidth=.8)
            axes[row, 1].plot(time[cycle:] * 1000, difference[:, index], label=names[index], linewidth=.8)
        for ax in axes[row]:
            ax.legend()
            ax.grid(alpha=.3)
            ax.set(xlabel='Time (ms)', ylabel='pu')
    axes[0, 0].set_title('Time series')
    axes[0, 1].set_title('One-cycle difference x(t) − x(t − T)')
    figure.suptitle(label + ' — PI line, no events')
    figure.savefig(output / f'{label}.png', dpi=140)
    plt.close(figure)
    (output / f'{label}.json').write_text(json.dumps(report, indent=2) + '\n')
    if samples and not report['initialized_periodic']:
        raise RuntimeError(f"Periodic initialization failed waveform check: {worst_error:.3e}")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--periodic-samples', type=int, default=33)
    parser.add_argument('--time-step', type=float, default=1e-5)
    parser.add_argument('--cycles', type=int, default=5)
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'machine_results')
    args = parser.parse_args()
    if args.periodic_samples != 0 and (args.periodic_samples < 3 or args.periodic_samples % 2 == 0):
        parser.error('Periodic samples must be zero or an odd number of at least three')
    if args.cycles < 3 or not np.isfinite(args.time_step) or args.time_step <= 0:
        parser.error('Use at least three cycles and a finite positive time step')
    if abs(1 / (50 * args.time_step) - round(1 / (50 * args.time_step))) > 1e-8:
        parser.error('The time step must divide 20 ms exactly')
    reports = []
    for unequal in (False, True):
        report = run_case(unequal, args.periodic_samples, args.time_step, args.cycles, args.output)
        reports.append(report)
        print(json.dumps(report, indent=2), flush=True)
        (args.output / 'summary.json').write_text(json.dumps(reports, indent=2) + '\n')


if __name__ == '__main__':
    main()
