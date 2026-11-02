"""Compare saved BE and event-restarted trapezoidal PWM runs."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

base = Path(__file__).resolve().parent

def cycles(data, name, duration):
    idx = dict(zip(data['names'], data['indices']))[name]
    t, v = data['t'], data['y'][:, idx]
    edges = np.arange(round(duration / 1e-4)+1)*1e-4
    mean=[]
    for a,b in zip(edges[:-1],edges[1:]):
        mask=(t>a)&(t<b)
        tx=np.r_[a,t[mask],b]
        vx=np.r_[np.interp(a,t,v),v[mask],np.interp(b,t,v)]
        mean.append(np.trapezoid(vx,tx)/(b-a))
    return (edges[1:]+edges[:-1])/2,np.asarray(mean),float(data['x0'][idx]),idx

fig,axs=plt.subplots(3,1,figsize=(11,8),sharex=True)
report={}
for label,suffix,color in [('Backward Euler','', '#d55e00'),('Trapezoidal with event restart','_trap_restart','#0072b2')]:
    data=np.load(base/f'startup_phase_-90_5ms_1us_x0.32{suffix}.npz')
    report[label]={}
    for ax,name in zip(axs,['i_q','i_d','v_dc']):
        t,m,initial,idx=cycles(data,name,.005)
        scale=1e6 if name=='v_dc' else 1
        if suffix:
            ax.plot(data['t']*1000,(data['y'][:,idx]-initial)*scale,color=color,alpha=.18,lw=.5)
            ax.axhline(0,color='black',ls='--',lw=.8)
        ax.plot(t*1000,(m-initial)*scale,label=label,color=color,lw=2)
        ax.set_ylabel(f'{name} − initial '+('[µpu]' if scale==1e6 else '[pu]'))
        ax.grid(alpha=.25)
        report[label][name]={'max_abs_mean_error_pu':float(max(abs(m-initial))), 'final_mean_error_pu':float(m[-1]-initial)}
axs[0].legend()
axs[-1].set_xlabel('Time [ms]')
fig.suptitle('PWM initialization: integration-method comparison\n10 kHz PWM · 1 µs step · filter X = 0.32 pu · lines show cycle means')
fig.tight_layout()
fig.savefig(base/'switched_converter_integration_fix_5ms.png',dpi=170)
(base/'switched_converter_integration_fix_5ms.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
print('Short-run time-weighted mean iq in fifth cycle:')
for step,suffix in [(1,''),(.5,''),(.25,''),(1,'_trap_restart')]:
    data=np.load(base/f'startup_phase_-90_0.5ms_{step:g}us_x0.32{suffix}.npz')
    print(step,suffix,cycles(data,'i_q',.0005)[1][-1])
