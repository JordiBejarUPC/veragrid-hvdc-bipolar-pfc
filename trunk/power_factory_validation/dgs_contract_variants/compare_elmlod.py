"""Run native ElmLod exports in VeraGrid and compare only effective disturbances.

Native reference traces are never treated as an oracle if their voltage does
not change. Local-only runs are explicitly labelled when native events differ.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import traceback
import numpy as np
import VeraGridEngine.api as gce
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.Devices.Events.rms_event import RmsEvent
from VeraGridEngine.Devices.Events.rms_events_group import RmsEventsGroup
from VeraGridEngine.Templates.Rms.buses.shunt_template import get_shunt_template
from VeraGridEngine.enumerations import DynamicSimulationMode, VarPowerFlowReferenceType as Ref, RmsInitializationMethod
from VeraGridEngine.Simulations.Rms.rms_options import RmsOptions
from VeraGridEngine.Simulations.Rms.problems.rms_problem_dae import RmsProblemDae
from VeraGridEngine.Simulations.Rms.numerical.back_euler_fx import BackEulerImplicitIntegration


def read_trace(path):
    a=np.genfromtxt(path,delimiter=',',names=True)
    keep=np.r_[np.flatnonzero(np.diff(a['time_s'])>1e-10),len(a)-1]
    return {k:a[k][keep] for k in a.dtype.names}


def run(path,step):
    logger=Logger()
    grid=dgs_to_circuit(str(path),use_dynamic_information=True,dynamic_simulation_mode=DynamicSimulationMode.RMS,logger_=logger)
    load=next(d for d in grid.loads if d.name=='ElmLod bench')
    if not load.active or load.rms_template is None: raise ValueError('Missing active native load model')
    fault=gce.Shunt(name='ElmLod fault',G=0.,B=0.);grid.add_shunt(load.bus,fault)
    fault.rms_template=get_shunt_template(grid.var_factory,name='ElmLod fault',phasor=False)
    b=next(v for block in fault.rms_model.get_all_blocks() for v in block.event_dict if v.name=='b')
    group=RmsEventsGroup(name='ElmLod fault');grid.add_rms_events_group(group)
    for instant,value in [(.1,-load.bus.Vnom**2/grid.Sbase/50.),(.2,0.)]:
        grid.add_rms_event(RmsEvent(device=fault,parameter=b,time=instant,value=value,group=group,force_step_alignment=True))
    pf=gce.power_flow(grid,options=gce.PowerFlowOptions(tolerance=1e-9,max_iter=100,use_stored_guess=False))
    if not pf.converged:raise ValueError('Load flow failed')
    options=RmsOptions(time_step=step,simulation_time=.4,max_iter=100,tolerance=1e-8,initialization_method=RmsInitializationMethod.Explicit)
    problem=RmsProblemDae(grid=grid,options=options,pf_results=pf,logger=logger);problem.set_events_group(group)
    solver=BackEulerImplicitIntegration(problem=problem,t0=0.,t_end=.4,h=step,max_iter=100,tolerance=1e-8)
    times,values,initialized,converged=solver.simulate()
    if not initialized or not converged or not np.isfinite(values).all() or times[-1]<.4-1e-9:raise ValueError('Truncated or failed RMS trajectory')
    trace={'time_s':times}
    for key,ref,scale in [('load_p_mw',Ref.P,-grid.Sbase),('load_q_mvar',Ref.Q,-grid.Sbase),('voltage_pu',Ref.Vm,1.)]:
        v=load.rms_model.external_mapping[ref];trace[key]=values[:,problem.uid2idx_vars[v.uid]]*scale
    for block in load.rms_model.get_all_blocks():
        for v in block.state_vars:
            trace['state_'+v.name]=values[:,problem.uid2idx_vars[v.uid]]
    return trace,{'initialized':bool(initialized),'converged':bool(converged),'states':problem.get_states_number(),
                  'diagnostics':[{'message':e.msg,'device':str(e.device),'value':str(e.value)} for e in logger.entries]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--step',type=float,default=.001);parser.add_argument('--case')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((args.native/'manifest.json').read_text());report={'step_s':args.step,'files':[]}
    for record in manifest['files']:
        if record.get('code')!=0 or (args.case and args.case!=record['label']):continue
        row={'label':record['label'],'file':record['file']};report['files'].append(row)
        try:
            path=args.native/record['file']
            if hashlib.sha256(path.read_bytes()).hexdigest()!=record['sha256']:raise ValueError('Native export hash mismatch')
            trace,evidence=run(path,args.step);row.update(evidence)
            row['local_fault_completed']=True;row['trace']=path.stem+'_veragrid.csv'
            with (args.output/row['trace']).open('w',newline='') as stream:
                w=csv.writer(stream);w.writerow(trace);w.writerows(zip(*trace.values()))
            native=read_trace(args.native/record['trace'])
            row['native_disturbance_effective']=bool(np.ptp(native['voltage_pu'])>.02)
            row['native_trajectory_compared']=False
            if row['native_disturbance_effective'] and record.get('event',{}).get('kind')=='three_phase_fault':
                t=trace['time_s'];valid=(t>.001)
                for instant in [.1,.2]:valid&=abs(t-instant)>2.*args.step
                row['metrics']={k:{'max_error':float(np.max(abs(trace[k][valid]-np.interp(t[valid],native['time_s'],native[k])))),
                                   'final_error':float(trace[k][-1]-native[k][-1])} for k in ['load_p_mw','load_q_mvar','voltage_pu']}
                row['native_trajectory_compared']=True
            print(row['label'],'local passed','native compared',row['native_trajectory_compared'],flush=True)
        except Exception as e:
            row.update(error=str(e),traceback=traceback.format_exc());print(row['label'],'ERROR',str(e),flush=True)
        (args.output/'comparison.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':main()
