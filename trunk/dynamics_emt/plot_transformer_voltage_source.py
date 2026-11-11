"""Standalone ideal source -> coupled transformer -> resistor initialization audit.

Original PF, Explicit initialization, no events and no second PF. Run with:
.venv/bin/python trunk/dynamics_emt/plot_transformer_voltage_source.py
"""
from pathlib import Path
import sys
import argparse
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
import VeraGridEngine.api as gce
from VeraGridEngine.enumerations import (WindingType, ShuntConnectionType, VarPowerFlowReferenceType as Ref,
    EmtInitializationMethod, EmtSolverTypes, DynamicIntegrationMethod, SolverType)
from VeraGridEngine.Utils.Symbolic import symbolic as sym
from VeraGridEngine.Templates.Emt.buses.bus_emt_template import get_bus_emt_template
from VeraGridEngine.Utils.Symbolic.templates_common_functions import set_emt_model
from VeraGridEngine.Templates.Emt.sources.balanced_source_emt_template import get_balanced_3ph_voltage_source_emt_template
from VeraGridEngine.Templates.Emt.load_characteristics.load_RLC_emt_template import get_shunt_r_emt_template
from VeraGridEngine.Templates.Emt.transformers.transformer_emt_template import get_transformer_emt_template
from VeraGridEngine.Devices.Dynamic.static_parameter_mapping_unified import compute_transformer_equivalent_circuit_values
from VeraGridEngine.Simulations.EMT.emt_options import EmtOptions
from VeraGridEngine.Simulations.EMT.problems.emt_problem_dae import EmtProblemDae
from VeraGridEngine.Simulations.EMT.solvers.jit_symbolic_solver import JitSymbolicSolver
from VeraGridEngine.Simulations.PowerFlow.power_flow_driver import PowerFlowOptions


def build_grid():
    grid = gce.MultiCircuit(name='Ideal source transformer resistor', Sbase=2, fbase=50)
    source_bus = gce.Bus(name='Source', Vnom=10, is_slack=True)
    load_bus = gce.Bus(name='Load', Vnom=10)
    for bus in (source_bus, load_bus):
        grid.add_bus(bus)
        get_bus_emt_template(grid, bus)
    generator = gce.Generator(name='Ideal 50 Hz voltage source', vset=1)
    grid.add_generator(source_bus, generator)
    transformer = gce.Transformer2W(name='Coupled transformer', bus_from=source_bus, bus_to=load_bus,
        HV=10, LV=10, nominal_power=2, rate=2, r=.01, x=.1, g=.002, b=-.02)
    transformer.conn_f = transformer.conn_t = WindingType.FloatingStar
    grid.add_transformer2w(transformer)
    load = gce.Load(name='Resistor', G=1)
    load.conn = ShuntConnectionType.GroundedStar
    grid.add_load(load_bus, load)
    vf = grid.var_factory
    source = get_balanced_3ph_voltage_source_emt_template(vf).block
    theta = source.state_vars[0]
    # Replace the stock finite Norton impedance with exact voltage constraints.
    # Source currents remain algebraic unknowns, initialized from the original PF.
    source.algebraic_eqs = [v - sym.Const(np.sqrt(2))*sym.sin(theta + sym.Const(shift))
                           for v, shift in zip(source.in_vars, (0, -2*np.pi/3, 2*np.pi/3))]
    source.init_eqs = {theta: sym.Const(0)}
    set_emt_model(device=generator, model=source, var_factory=vf)
    block = get_transformer_emt_template(vf, conn_f=transformer.conn_f, conn_t=transformer.conn_t).block
    set_emt_model(device=transformer, model=block, var_factory=vf)
    resistor = get_shunt_r_emt_template(vf, phA=True, phB=True, phC=True).block
    # The stock load mapper uses P; this PF load explicitly uses conductance G.
    for child in resistor.get_all_blocks():
        for var in list(child.event_dict):
            if var.name.startswith(('R_A_', 'R_B_', 'R_C_')):
                child.event_dict[var] = sym.Const(grid.Sbase/load.G)
                phase = var.name[2]
                v = child.external_mapping[getattr(Ref, 'v_'+phase)]
                i = child.external_mapping[getattr(Ref, 'i_'+phase)]
                child.init_eqs[i] = -v/var
    set_emt_model(device=load, model=resistor, var_factory=vf)
    return grid, transformer


def run(step, duration, output):
    grid, transformer = build_grid()
    pf = gce.power_flow(grid, options=PowerFlowOptions(solver_type=SolverType.NR,
        tolerance=1e-11, max_iter=50, retry_with_other_methods=False))
    if not pf.converged:
        raise RuntimeError('PF did not converge')
    w = 2*np.pi*grid.fBase
    r1,r2,l1,l2,m,g = compute_transformer_equivalent_circuit_values(w,
        transformer.R,transformer.X,transformer.G,transformer.B,1.,1.,1e-12)
    y = np.linalg.inv([[r1+1j*w*l1,1j*w*m],[1j*w*m,r2+1j*w*l2]]) + np.eye(2)*g/2
    v_exact = np.array([1, -y[1,0]/(y[1,1]+.5)])
    power_exact = v_exact*np.conj(y@v_exact)
    options = EmtOptions(time_step=step, simulation_time=duration, tolerance=1e-9,
        solver_type=EmtSolverTypes.Symbolic, initialization_method=EmtInitializationMethod.Explicit,
        integration_method=DynamicIntegrationMethod.DaeTrapezoidal, verbose=0)
    problem = EmtProblemDae(grid=grid, options=options, pf_results=pf, pf_results_3ph=None)
    solver = JitSymbolicSolver(problem=problem,t0=0,t_end=duration,h=step,
        method=options.integration_method,pred_method=DynamicIntegrationMethod.OdeEuler,dense_threshold=0,verbose=False)
    t, values, derivatives, *_ = solver.simulate(boundary_updater=problem)
    assert np.all(np.isfinite(values)) and np.all(np.isfinite(derivatives))
    assert np.isclose(t[-1],duration)
    def trace(prefix):
        return np.column_stack([values[:,problem.get_var_idx(transformer.emt_model.external_mapping[
            getattr(Ref,prefix+'_'+phase)])] for phase in 'ABC'])
    v, i, vl = trace('vf'), trace('if'), trace('vt')
    p = np.sum(v*i,axis=1)/3
    q = ((v[:,1]-v[:,2])*i[:,0]+(v[:,2]-v[:,0])*i[:,1]+(v[:,0]-v[:,1])*i[:,2])/(3*np.sqrt(3))
    n = round(.02/step)
    report = dict(step_s=step, duration_s=duration, second_pf=False, initialization='Explicit',
        pf_source_power_pu=[float(pf.Sf[0].real/grid.Sbase),float(pf.Sf[0].imag/grid.Sbase)],
        analytic_emt_source_power_pu=[float(power_exact[0].real),float(power_exact[0].imag)],
        pf_load_voltage_pu=float(abs(pf.voltage[1])), analytic_emt_load_voltage_pu=float(abs(v_exact[1])),
        terminal_current_mismatch_pu=float(np.max(abs(y@pf.voltage-np.conj(np.array([pf.Sf[0],pf.St[0]])/grid.Sbase/pf.voltage)))))
    for name,a,target in [('P',p,power_exact[0].real),('Q',q,power_exact[0].imag)]:
        report[name] = dict(initial=float(a[0]),last_cycle_mean=float(a[-n:].mean()),
            last_cycle_peak_to_peak=float(np.ptp(a[-n:])),maximum_departure_from_initial=float(np.max(abs(a-a[0]))),
            last_cycle_mean_error_vs_analytic=float(a[-n:].mean()-target))
    output.mkdir(parents=True,exist_ok=True)
    (output/'report.json').write_text(json.dumps(report,indent=2))
    np.savez_compressed(output/'trajectory.npz',time=t,v_source=v,v_load=vl,i_from=i,P=p,Q=q)
    fig,axes=plt.subplots(4,1,figsize=(11,11),sharex=True)
    axes[0].plot(t*1000,vl); axes[0].set_ylabel('Load voltage [pu]')
    axes[1].plot(t*1000,i); axes[1].set_ylabel('Primary current [pu]')
    for ax,a,target,pft,label in [(axes[2],p,power_exact[0].real,pf.Sf[0].real/grid.Sbase,'P'),
                                 (axes[3],q,power_exact[0].imag,pf.Sf[0].imag/grid.Sbase,'Q')]:
        ax.plot(t*1000,a,label='EMT'); ax.axhline(pft,color='k',ls='--',label='Original PF')
        ax.axhline(target,color='tab:red',ls=':',label='Analytic EMT steady state')
        ax.set_ylabel(label+' [pu]'); ax.ticklabel_format(useOffset=False,axis='y'); ax.legend()
    for ax in axes: ax.grid(alpha=.25)
    axes[-1].set_xlabel('Time [ms]')
    fig.suptitle('Ideal 50 Hz source → coupled transformer → resistor\nOriginal PF / Explicit initialization / trapezoidal')
    fig.tight_layout(); fig.savefig(output/'timeseries.png',dpi=160); plt.close(fig)
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--step',type=float,default=5e-6)
    parser.add_argument('--duration',type=float,default=.06)
    parser.add_argument('--output',type=Path,default=Path(__file__).parent/'results'/'transformer_voltage_source')
    args=parser.parse_args()
    run(args.step,args.duration,args.output)
