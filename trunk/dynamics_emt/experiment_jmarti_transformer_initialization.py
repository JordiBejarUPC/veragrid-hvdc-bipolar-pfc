"""Independent no-event Explicit EMT checks for JMarti and both transformer templates.

--model transformer selects the older coupled-winding template; --model xfmr
selects the separate leakage/core template with its default linear core.

Uses the balanced GFM island builder, never imports test fixtures. The second PF
uses a temporary copy with an exact positive-sequence terminal equivalent at
50 Hz; complex end shunts are represented by constant-admittance loads.
"""
from pathlib import Path
import argparse
import copy
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import plot_gfm_vsc_island as ex
from VeraGridEngine.Templates.Emt.line.jmarti_line_emt_template import get_jmarti_line_emt_template
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_runtime import JMartiHistoryRuntime, set_jmarti_block_fit_bundle, get_jmarti_block_fit_bundle
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_fit_workflow import build_jmarti_frequency_samples_from_line, build_jmarti_fit_bundle_from_frequency_samples
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_fit_options import JMartiFitOptions
from VeraGridEngine.Templates.Emt.transformers.transformer_emt_template import get_transformer_emt_template
from VeraGridEngine.Devices.Dynamic.static_parameter_mapping_unified import compute_transformer_equivalent_circuit_values
from VeraGridEngine.enumerations import WindingType
from VeraGridEngine.Templates.Emt.transformers.xfmr_emt_template import get_xfmr_emt_template


def project_positive(y):
    phase = np.exp(-2j*np.pi*np.arange(3)/3)
    return np.array([[np.vdot(phase,y[i:i+3,j:j+3]@phase)/3 for j in (0,3)] for i in (0,3)])


def jmarti_y(rt, frequency):
    """Frequency response of modal filters and interpolated propagation delays."""
    def complex_response(sign):
        advance=np.exp(sign*2j*np.pi*frequency*rt.h)
        blocks=np.zeros((2,2,rt.m),complex)
        for k,mode in enumerate(rt.runtime_data.get_mode_data()):
            yc=mode.get_yc_constant_term()+np.sum(mode.get_yc_beta()/(advance-mode.get_yc_alpha()))
            hr=mode.get_hres_constant_term()+np.sum(mode.get_hres_beta()/(advance-mode.get_hres_alpha()))
            fraction=np.clip(mode.get_residual_delay_s()/rt.h,0,1)
            delay=advance**(-mode.get_delay_step_count())*((1-fraction)+fraction/advance)
            propagation=hr*delay
            coupling=propagation
            blocks[:,:,k]=np.linalg.solve(np.array([[1,coupling],[coupling,1]]),
                                          yc*np.array([[1,-propagation],[-propagation,1]]))
        transform=rt.runtime_data.get_modal_transform()
        inverse=rt.runtime_data.get_modal_transform_inv()
        return np.block([[transform@np.diag(blocks[i,j])@inverse for j in range(2)] for i in range(2)])
    # The runtime exposes the real part of its complex filter outputs.
    # Fits need not have exact conjugate symmetry, so both frequency signs
    # contribute to the real-system terminal response.
    return project_positive((complex_response(1) + complex_response(-1).conj()) / 2)


def audit_jmarti(grid, line, runtime_y):
    """Compare the runtime equivalent with the nominal distributed RLGC line."""
    phase = np.exp(-2j*np.pi*np.arange(3)/3)
    zbase = line.bus_from.Vnom**2/grid.Sbase
    z = np.vdot(phase, line.template.z_nabc@phase)/3*line.length/zbase
    y = np.vdot(phase, line.template.y_nabc@phase)/3*line.length*zbase
    gamma = np.sqrt(z*y)
    yc = np.sqrt(y/z)
    reference = yc*np.array([[1/np.tanh(gamma), -1/np.sinh(gamma)],
                             [-1/np.sinh(gamma), 1/np.tanh(gamma)]])
    fit = get_jmarti_block_fit_bundle(line.emt_model)
    passivity = fit.get_passivity_report()
    return {
        "fit_input": "balanced nominal RLGC frequency sweep; no frequency-dependent conductor parameters",
        "runtime_vs_reference_relative_Y_difference": float(np.max(abs(runtime_y-reference))/np.max(abs(reference))),
        "maximum_reported_yc_fit_relative_error": float(max(f.get_max_relative_error() for f in fit.get_yc_fits())),
        "maximum_reported_propagation_fit_relative_error": float(max(f.get_max_relative_error() for f in fit.get_hres_fits())),
        "fit_passivity_checks_pass": bool(passivity.get_all_checks_pass()) if passivity else None,
    }


def transformer_y(branch, frequency):
    w=2*np.pi*frequency
    r1,r2,l1,l2,m,g=compute_transformer_equivalent_circuit_values(
        w,branch.R,branch.X,branch.G,branch.B,1.0,1.0,1e-12)
    z=np.array([[r1+1j*w*l1,1j*w*m],[1j*w*m,r2+1j*w*l2]])
    y=np.linalg.inv(z)
    y[0,0]+=g/2
    y[1,1]+=g/2
    return y


def build_case(kind,h,xfmr_rating=None):
    grid,vsc,*_=ex._build_dc_fed_gfm_island()
    line=grid.lines[-1]
    if kind=='jmarti':
        # Use the balanced tower's nominal RLGC matrices. The geometry-based
        # high-frequency Carson sweep overflows for this tower; the known-matrix
        # path gives a finite RLGC sweep while preserving its 50 Hz parameters.
        tower=line.template
        known=ex.gce.create_known_abc_overhead_template(
            name='Balanced nominal RLGC',z_nabc=tower.z_nabc.copy(),
            ysh_nabc=tower.y_nabc.copy(),phases=np.array([1,2,3]),
            Vnom=10,frequency=grid.fBase)
        line.apply_template(known,grid.Sbase,grid.fBase)
        block=get_jmarti_line_emt_template(grid.var_factory).block
        samples=build_jmarti_frequency_samples_from_line(
            line=line,phase_n=False,phase_a=True,phase_b=True,phase_c=True,
            low_hz=10,high_hz=5000,sample_count=64,
            nominal_frequency_hz=grid.fBase,sbase_mva=grid.Sbase)
        fit=build_jmarti_fit_bundle_from_frequency_samples(samples=samples,
            options=JMartiFitOptions(forced_model_order=4,vf_max_iterations=8))
        set_jmarti_block_fit_bundle(block,fit)
        ex.set_emt_model(device=line,model=block,var_factory=grid.var_factory)
        rt=JMartiHistoryRuntime(line,line.emt_model,h)
        y=jmarti_y(rt,grid.fBase)
        branch=line
    else:
        grid.lines.remove(line)
        branch=ex.gce.Transformer2W(name='Coupled transformer',bus_from=line.bus_from,bus_to=line.bus_to,
            HV=10,LV=10,nominal_power=grid.Sbase,rate=grid.Sbase,r=.01,x=.10,g=.002,b=-.02)
        branch.conn_f=branch.conn_t=WindingType.FloatingStar
        grid.add_transformer2w(branch)
        if kind == 'xfmr':
            branch.conn_f=branch.conn_t=WindingType.GroundedStar
            if xfmr_rating is not None:branch.Sn=xfmr_rating
            branch.fill_design_properties(Pcu=10.0*branch.Sn,Pfe=2.0*branch.Sn,
                I0=100*np.hypot(.002,.02),Vsc=100*np.hypot(.01,.1),Sbase=grid.Sbase)
            block=get_xfmr_emt_template(grid.var_factory,conn_f=branch.conn_f,conn_t=branch.conn_t).block
            series=1/(branch.R+1j*branch.X)
            # Linear core, balanced excitation: return-path flux is zero.
            # The current XFMR template uses full system-base G and terminal C=1e-6.
            cap=2j*np.pi*grid.fBase*1e-6
            y=np.array([[series+branch.G+1j*branch.B+cap,-series],[-series,series+cap]])
        else:
            block=get_transformer_emt_template(grid.var_factory,conn_f=branch.conn_f,conn_t=branch.conn_t).block
            y=transformer_y(branch,grid.fBase)
        ex.set_emt_model(device=branch,model=block,var_factory=grid.var_factory)
    return grid,vsc,branch,y


def power_flow(grid):
    pf=ex.gce.power_flow(grid=grid,options=ex.PowerFlowOptions(
        solver_type=ex.SolverType.NR,tolerance=1e-11,max_iter=50,
        use_stored_guess=True,verbose=False,retry_with_other_methods=False))
    if not pf.converged:raise RuntimeError('PF failed')
    return pf


def second_pf(grid,branch,y,original):
    # These experiments have unit taps and reciprocal positive-sequence two-ports.
    np.testing.assert_allclose(y[0,1],y[1,0],atol=1e-10)
    equivalent=copy.deepcopy(grid)
    target=next(b for b in equivalent.get_branches() if b.idtag==branch.idtag)
    series=-y[0,1]
    z=1/series
    target.R,target.X=float(z.real),float(z.imag)
    target.B=0
    if hasattr(target,'G'):target.G=0
    for k,bus in enumerate((target.bus_from,target.bus_to)):
        shunt=y[k,k]-series
        equivalent.add_load(bus,ex.gce.Load(name=f'EMT equivalent shunt {k}',
            G=float(shunt.real*grid.Sbase),B=float(shunt.imag*grid.Sbase)))
    for bus,v in zip(equivalent.buses,original.voltage):bus.Vm0,bus.Va0=float(abs(v)),float(np.angle(v))
    pf=power_flow(equivalent)
    # Independent nodal check of the temporary PF representation (all loads
    # in this experiment are resistors). Fail before EMT if shunt signs differ.
    ac=[bus for bus in grid.buses if not bus.is_dc]
    indices={bus:k for k,bus in enumerate(ac)}
    network=np.zeros((len(ac),len(ac)),complex)
    for item in grid.get_branches():
        if item.bus_from not in indices or item.bus_to not in indices:continue
        stamp=y if item is branch else np.array([[1,-1],[-1,1]])/(item.R+1j*item.X)
        ij=[indices[item.bus_from],indices[item.bus_to]]
        network[np.ix_(ij,ij)]+=stamp
    for load in grid.loads:
        if load.bus in indices:network[indices[load.bus],indices[load.bus]]+=load.G/grid.Sbase
    voltage=np.array([pf.voltage[grid.buses.index(bus)] for bus in ac])
    fixed={indices[v.bus_to] for v in grid.vsc_devices}
    free=[k for k in range(len(ac)) if k not in fixed]
    np.testing.assert_allclose(network[free]@voltage,0,atol=1e-9)
    # Added end loads belong electrically to the tested branch for EMT seeding.
    ends=[grid.buses.index(branch.bus_from),grid.buses.index(branch.bus_to)]
    v=pf.voltage[ends];current=y@v
    idx=grid.get_branches().index(branch)
    pf.Sf[idx]=v[0]*current[0].conjugate()*grid.Sbase
    pf.St[idx]=v[1]*current[1].conjugate()*grid.Sbase
    return pf


def run(kind,corrected,h,duration,out,xfmr_rating=None):
    grid,vsc,branch,ybranch=build_case(kind,h,xfmr_rating)
    pf=power_flow(grid)
    original=pf
    ends=[grid.buses.index(branch.bus_from),grid.buses.index(branch.bus_to)]
    idx=grid.get_branches().index(branch)
    vp=pf.voltage[ends]
    ip=np.conj(np.array([pf.Sf[idx],pf.St[idx]])/grid.Sbase/vp)
    mismatch=float(np.max(abs(ybranch@vp-ip)))
    if corrected:pf=second_pf(grid,branch,ybranch,pf)
    options=ex.EmtOptions(time_step=h,simulation_time=duration,tolerance=1e-8,
        solver_type=ex.EmtSolverTypes.Symbolic,initialization_method=ex.EmtInitializationMethod.Explicit,
        integration_method=ex.DynamicIntegrationMethod.DaeTrapezoidal,verbose=0)
    problem=ex.EmtProblemDae(grid=grid,options=options,pf_results=pf,pf_results_3ph=None)
    solver=ex.JitSymbolicSolver(problem=problem,t0=0,t_end=duration,h=h,
        method=options.integration_method,pred_method=ex.DynamicIntegrationMethod.OdeEuler,dense_threshold=0,verbose=False)
    t,values,derivatives,*_=solver.simulate(boundary_updater=problem)
    if not np.all(np.isfinite(values)) or not np.all(np.isfinite(derivatives)):
        raise RuntimeError('Nonfinite trajectory')
    if not np.isclose(t[-1],duration):raise RuntimeError('Simulation ended early')
    traces={key:values[:,problem.get_var_idx(ex._find_name_in_block(key,vsc.emt_model))]
            for key in ('Pe','Qe','omega','Epk','i_A','i_B','i_C')}
    n=round(.02/h)
    report={'model':kind,'template':('xfmr_emt_template' if kind=='xfmr' else 'transformer_emt_template' if kind=='transformer' else 'jmarti_line_emt_template'),'second_pf':corrected,'step_s':h,
        'original_pf_terminal_current_mismatch_pu':mismatch,
        'original_pf_source_power_pu':[float(-original.St_vsc[0].real/grid.Sbase),float(-original.St_vsc[0].imag/grid.Sbase)],
        'seed_source_power_pu':[float(-pf.St_vsc[0].real/grid.Sbase),float(-pf.St_vsc[0].imag/grid.Sbase)],
        'maximum_voltage_correction_pu':float(np.max(abs(pf.voltage-original.voltage))),
        'max_frequency_deviation_pu':float(np.max(abs(traces['omega']-1))),
        'phase_current_first_to_second_cycle_error_pu':float(np.max(abs(traces['i_A'][n:2*n]-traces['i_A'][:n])))}
    if kind == 'jmarti':report['model_audit'] = audit_jmarti(grid,branch,ybranch)
    for key in ('Pe','Qe'):
        report[key+'_maximum_departure_from_initial']=float(np.max(abs(traces[key]-traces[key][0])))
        report[key+'_initial']=float(traces[key][0])
        report[key+'_last_cycle_mean']=float(np.mean(traces[key][-n:]))
        report[key+'_offset']=float(abs(traces[key][0]-np.mean(traces[key][-n:])))
        report[key+'_last_cycle_peak_to_peak']=float(np.ptp(traces[key][-n:]))
    name=kind+('_second_pf' if corrected else '_original_pf')
    np.savez_compressed(out/(name+'.npz'),time=t,**traces)
    (out/(name+'.json')).write_text(json.dumps(report,indent=2))
    print(json.dumps(report),flush=True)
    return t,traces,report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',choices=['jmarti','transformer','xfmr','all'],default='all')
    parser.add_argument('--xfmr-rating',type=float,default=None)
    parser.add_argument('--step',type=float,default=5e-6)
    parser.add_argument('--duration',type=float,default=.06)
    parser.add_argument('--output-dir',type=Path,default=Path(__file__).parent/'results/jmarti_transformer_initialization')
    args=parser.parse_args()
    if args.step<=0 or args.duration<.04 or not np.isclose(.02/args.step,round(.02/args.step)):
        parser.error('Use a positive step dividing 20 ms and duration of at least 40 ms')
    args.output_dir.mkdir(parents=True,exist_ok=True)
    for kind in (['jmarti','transformer','xfmr'] if args.model=='all' else [args.model]):
        fig,axes=plt.subplots(3,1,figsize=(10,8),sharex=True,constrained_layout=True)
        for corrected in (False,True):
            t,traces,report=run(kind,corrected,args.step,args.duration,args.output_dir,args.xfmr_rating)
            for ax,key in zip(axes,('Pe','Qe','omega')):
                ax.plot(t*1000,traces[key],label='Second PF' if corrected else 'Original PF')
                ax.set_ylabel(key+' (pu)');ax.grid(alpha=.25)
        axes[0].legend();axes[-1].set_xlabel('Time (ms)')
        fig.suptitle(kind+' — Explicit initialization, trapezoidal, no events')
        fig.savefig(args.output_dir/(kind+'.png'),dpi=160);plt.close(fig)

if __name__=='__main__':main()
