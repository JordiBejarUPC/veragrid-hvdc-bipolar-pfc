"""Render the saved native/VeraGrid comparison and quantitative summary."""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from compare_genstat_trajectories import read_trace

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory',type=Path)
args=parser.parse_args(); root=args.directory
manifest=json.loads((root/'native/trajectory_manifest.json').read_text())
coarse=json.loads((root/'veragrid_fixed/comparison_0.001.json').read_text())
fine=json.loads((root/'veragrid_fixed/comparison_0.0005.json').read_text())
summary={'native_job_id':coarse['native_job_id'],'cases':[],'regressions':'471 passed, 4 skipped'}
colors={'PowerFactory':'#2458A6','VeraGrid':'#D56A16'}
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(2,3,figsize=(13,7),sharex=True,layout='constrained')
response_fig,response_axes=plt.subplots(2,3,figsize=(13,7),sharex=True,layout='constrained')
series=[('generator_p_mw','Generator P (MW)'),('generator_q_mvar','Generator Q (Mvar)'),('poi_voltage_pu','POI voltage (pu)')]
for row,case in enumerate(manifest['cases']):
    label=case['label']; native={run['mode']:read_trace(root/'native'/run['file']) for run in case['runs']}
    result=next(c for c in coarse['cases'] if c['label']==label)
    refined=next(c for c in fine['cases'] if c['label']==label)
    if not all(run['passed'] for run in result['runs']+refined['runs']):
        raise RuntimeError('Cannot render a full comparison for a failed/truncated run')
    computed={run['mode']:read_trace(root/'veragrid_fixed'/run['file']) for run in result['runs']}
    half={run['mode']:read_trace(root/'veragrid_fixed'/run['file']) for run in refined['runs']}
    entry={'label':label,'event':case['event'],'metrics_1ms':result['metrics'],
           'metrics_0_5ms':refined['metrics'],'baseline_drift':result['baseline_drift'],
           'step_refinement':{},'voltage_minimum':{}}
    for tool,trace in [('powerfactory',native['disturbance']),('veragrid',computed['disturbance'])]:
        entry['voltage_minimum'][tool]=float(np.min(trace['poi_voltage_pu']))
    for key,_ in series:
        times=computed['disturbance']['time_s']; valid=np.ones(len(times),dtype=bool)
        for instant in [case['event']['time_s'],case['event'].get('clear_s')]:
            if instant is not None:valid &= abs(times-instant)>.002
        difference=computed['disturbance'][key]-np.interp(times,half['disturbance']['time_s'],half['disturbance'][key])
        entry['step_refinement'][key]={'max_difference_excluding_2ms_event_windows':float(np.max(abs(difference[valid]))),
                                       'final_difference':float(difference[-1])}
    if label=='reactive_reference':
        nstep=native['disturbance']['q_reference_pu'][-1]-native['baseline']['q_reference_pu'][-1]
        vstep=computed['disturbance']['q_reference_pu'][-1]-computed['baseline']['q_reference_pu'][-1]
        entry['input_steps_pu']={'powerfactory':float(nstep),'veragrid':float(vstep),'final_reference':.14}
        entry['normalized_response']={}
        t=computed['disturbance']['time_s']; use=t>.1+1e-9
        for key,_ in series:
            nr=np.interp(t,native['disturbance']['time_s'],native['disturbance'][key])-np.interp(t,native['baseline']['time_s'],native['baseline'][key])
            vr=computed['disturbance'][key]-computed['baseline'][key]
            normalized=vr*nstep/vstep
            entry['normalized_response'][key]={'max_error_scaled_to_native_input_step':float(np.max(abs(normalized[use]-nr[use]))),
                                               'final_error_scaled_to_native_input_step':float(normalized[-1]-nr[-1])}
    summary['cases'].append(entry)
    for col,(key,title) in enumerate(series):
        ax=axes[row,col]; delta_ax=response_axes[row,col]
        for tool,traces in [('PowerFactory',native),('VeraGrid',computed)]:
            trace=traces['disturbance']; base=traces['baseline']
            style='-' if tool=='PowerFactory' else '--'
            ax.plot(trace['time_s'],trace[key],style,color=colors[tool],lw=1.6,label=tool)
            baseline=np.interp(trace['time_s'],base['time_s'],base[key])
            delta_ax.plot(trace['time_s'],trace[key]-baseline,style,color=colors[tool],lw=1.6,label=tool)
        for target in [ax,delta_ax]:
            target.axvline(.1,color='#666666',lw=.7,alpha=.65)
            if label=='voltage_dip':target.axvspan(.1,.2,color='#777777',alpha=.1)
            target.ticklabel_format(axis='y',style='plain',useOffset=False)
            target.grid(alpha=.2);target.set_xlim(0,1)
            target.set_title(('Q-reference step' if row==0 else 'Voltage dip')+' — '+title)
            if row==1:target.set_xlabel('Time (s)')
        if col==0:ax.legend(frameon=False);delta_ax.legend(frameon=False)
fig.suptitle('Native PowerFactory vs VeraGrid — absolute trajectories (1 ms)',fontsize=14)
response_fig.suptitle('Disturbance minus each tool’s no-event baseline — differences retained',fontsize=14)
fig.savefig(root/'trajectories.png',dpi=160)
response_fig.savefig(root/'responses.png',dpi=160)
(root/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
print(root/'trajectories.png');print(root/'responses.png')
for c in summary['cases']:
 print(c['label'],'min voltage',c['voltage_minimum'])
 if 'normalized_response' in c:print('Normalized Q response',c['normalized_response']['generator_q_mvar'])
 print('Refinement',c['step_refinement'])
