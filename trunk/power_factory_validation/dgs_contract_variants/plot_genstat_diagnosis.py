"""Plot matched native/internal traces and the isolated fault-meter intervention."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from compare_genstat_trajectories import read_trace

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
parser.add_argument('--topology-first', action='store_true')
parser.add_argument('--limstate-fixed', action='store_true')
args = parser.parse_args()
root = args.directory
native = read_trace(root/'internal_native/voltage_dip_disturbance_powerfactory.csv')
original_directory = 'topology_before_binding_seeded' if args.limstate_fixed else 'matched_internal_uncorrected'
original = read_trace(root/original_directory/'voltage_dip_disturbance_veragrid_0.001.csv')
original_label = 'VeraGrid: before state-limit fix' if args.limstate_fixed else 'VeraGrid: late-shunt setup'
corrected_directory = 'limstate_fixed' if args.limstate_fixed else ('topology_before_binding_seeded' if args.topology_first else 'matched_internal_veragrid')
corrected = read_trace(root/corrected_directory/'voltage_dip_disturbance_veragrid_0.001.csv')
corrected_label = 'VeraGrid: bounded integral state' if args.limstate_fixed else ('VeraGrid: topology first, switch mapping' if args.topology_first else 'VeraGrid: meter KCL diagnostic')

def find(trace, suffix, contains=''):
    return next(key for key in trace if key.endswith(suffix) and contains in key)

def q_state(trace):
    error = find(trace, '__E_Q', '[Kp+Ki/s]')
    prefix = error.removesuffix('__E_Q')
    return next(key for key in trace if key.startswith(prefix+'__') and key.endswith('__x'))

panels = [
    ('POI reactive-power measurement (pu, 9.1 MVA)', 'poi_q_pu', 'poi_q_pu'),
    ('Q-controller error (pu)', 'Common_Model_ PPC_FINAL__E_Q', find(original,'__E_Q')),
    ('Plant Q command (pu)', 'plant_q_command_pu', 'plant_q_command_pu'),
    ('Q-controller integral state (pu)', 'Common_Model_ PPC_FINAL__xq', q_state(original)),
    ('Ride-through flag', 'idq_lim__VRT_Flag', find(original,'__VRT_Flag','idq_lim_DSL_V4')),
    ('Generator reactive power (Mvar)', 'generator_q_mvar', 'generator_q_mvar'),
]
plt.rcParams.update({'font.size':10, 'axes.spines.top':False, 'axes.spines.right':False})
fig, axes = plt.subplots(2,3,figsize=(14,8),layout='constrained')
for ax,(title,nkey,vkey) in zip(axes.flat,panels):
    for name,trace,key,color,style in [
        ('PowerFactory',native,nkey,'#2458A6','-'),
        (original_label,original,vkey,'#C55B15','--'),
        (corrected_label,corrected,vkey,'#20834C','-.'),
    ]:
        ax.plot(trace['time_s'],trace[key],style,color=color,lw=1.6,label=name)
    ax.axvspan(.1,.2,color='grey',alpha=.12)
    ax.grid(alpha=.2); ax.set_title(title); ax.set_xlabel('Time (s)')
    ax.ticklabel_format(axis='y',style='plain',useOffset=False)
    if 'integral' in title: ax.axhline(.45,color='black',lw=.8,ls=':',label='Upper state limit: 0.45')
    ax.legend(frameon=False,fontsize=8)
fig.suptitle('Fault comparison: bounded integral state restores post-fault recovery' if args.limstate_fixed else 'Fault comparison: topology assembled before meter binding; remaining integral-state windup' if args.topology_first else 'Fault comparison: missing meter contribution, then integral-state windup',fontsize=14)
figure_name = 'limstate_fixed_comparison.png' if args.limstate_fixed else ('topology_first_comparison.png' if args.topology_first else 'controller_diagnosis.png')
fig.savefig(root/figure_name,dpi=160)
report={'native_job_id':'0531e7289afa43e7ae851123d186de38','samples':{}}
for instant in [.101,.11,.199,.3,1.]:
    entry={}
    for label,trace in [('powerfactory',native),('veragrid_imported',original),('veragrid_limstate_fixed' if args.limstate_fixed else ('veragrid_topology_first' if args.topology_first else 'veragrid_meter_diagnostic'),corrected)]:
        index=int(abs(trace['time_s']-instant).argmin())
        keys={'meter_q_pu':'poi_q_pu','plant_q_pu':'plant_q_command_pu','generator_q_mvar':'generator_q_mvar'}
        keys['q_integral_state_pu']='Common_Model_ PPC_FINAL__xq' if label=='powerfactory' else q_state(trace)
        entry[label]={name:float(trace[key][index]) for name,key in keys.items()}
    report['samples'][str(instant)]=entry
(root/('limstate_fixed_samples.json' if args.limstate_fixed else ('topology_first_samples.json' if args.topology_first else 'diagnosis_samples.json'))).write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report['samples']['0.199'],indent=2))
print(json.dumps(report['samples']['1.0'],indent=2))
print(root/figure_name)
